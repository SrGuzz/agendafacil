"""Desafio 2 - Fault Injection (injeção de falhas).

Cada teste segue o roteiro pedido no enunciado:
  1. funcionalidade e ponto de processamento escolhidos;
  2. falha introduzida;
  3. comportamento esperado;
  4. execução automatizada (requisição HTTP real contra a API);
  5. verificação da resposta E da consistência dos dados depois da falha;
  6. a análise e as melhorias ficam em docs/desafio2-fault-injection.md.

As falhas são injetadas com unittest.mock na camada de repositório (fronteira
com o banco de dados) ou diretamente no SQLite (lock real), enquanto o teste
entra pela API como um cliente faria.
"""
import sqlite3
import threading
import time
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.main import create_app
from app.repositories import AppointmentRepository, ServiceRepository
from tests.conftest import FIXED_NOW, TOMORROW, tomorrow_at

pytestmark = pytest.mark.fault_injection


def db_error(message: str) -> OperationalError:
    """Exceção idêntica à que o driver do SQLite lança em falhas reais."""
    return OperationalError("INJECTED FAULT", {}, Exception(message))


def booking(start: str = "10:00", service_id: int = 1, name: str = "Maria Silva") -> dict:
    return {"client_name": name, "client_contact": "(11) 99999-0000",
            "service_id": service_id, "start_at": tomorrow_at(start)}


def free_slots(client, service_id: int = 1) -> list[str]:
    response = client.get("/appointments/availability",
                          params={"service_id": service_id, "date": TOMORROW.isoformat()})
    assert response.status_code == 200
    return [s["start_at"] for s in response.json()["available_slots"]]


def assert_controlled_error(response, status: int, code: str):
    """A resposta deve ser um erro JSON controlado, sem detalhes internos."""
    assert response.status_code == status, response.text
    body = response.json()
    assert body["erro"] == code
    assert body["mensagem"]
    text = response.text
    for leak in ("Traceback", "INJECTED FAULT", "sqlalchemy", "OperationalError"):
        assert leak not in text, f"detalhe interno vazou na resposta: {leak}"


# ---------------------------------------------------------------------------
# FI-01 | RF02 Realizar agendamento | falha no COMMIT da persistência
# ---------------------------------------------------------------------------
def test_fi01_falha_ao_persistir_agendamento_nao_deixa_dado_parcial(client):
    """Ponto de injeção: AppointmentRepository.commit(), chamado depois que o
    INSERT já foi enviado ao banco (flush) e todas as validações passaram.

    Falha: OperationalError("database is locked") no commit.
    Esperado: HTTP 503 controlado; transação desfeita (nenhum agendamento
    gravado, horário continua livre) e nova tentativa funciona.
    """
    with patch.object(AppointmentRepository, "commit",
                      side_effect=db_error("database is locked")) as faulty_commit:
        response = client.post("/appointments", json=booking("10:00"))

    assert faulty_commit.called, "a falha não foi exercitada"
    assert_controlled_error(response, 503, "SERVICO_INDISPONIVEL")

    # Consistência: nada foi gravado e o horário continua disponível.
    assert client.get("/appointments").json() == []
    assert tomorrow_at("10:00") in free_slots(client)

    # Recuperação: sem a falha, a mesma solicitação é aceita normalmente.
    retry = client.post("/appointments", json=booking("10:00"))
    assert retry.status_code == 201
    assert len(client.get("/appointments").json()) == 1


# ---------------------------------------------------------------------------
# FI-02 | RF04 Cancelar agendamento | falha ao gravar a mudança de status
# ---------------------------------------------------------------------------
def test_fi02_falha_ao_cancelar_preserva_status_ativo_e_horario_ocupado(client):
    """Ponto de injeção: AppointmentRepository.commit() durante o cancelamento,
    depois de o status ter sido alterado para CANCELADO em memória.

    Falha: OperationalError("disk I/O error").
    Esperado: HTTP 503; o agendamento continua ATIVO no banco (o status em
    memória não "vaza"), o horário continua ocupado (RN04 preservada) e o
    cancelamento pode ser refeito depois.
    """
    created = client.post("/appointments", json=booking("10:00")).json()

    with patch.object(AppointmentRepository, "commit",
                      side_effect=db_error("disk I/O error")) as faulty_commit:
        response = client.patch(f"/appointments/{created['id']}/cancel")

    assert faulty_commit.called
    assert_controlled_error(response, 503, "SERVICO_INDISPONIVEL")

    # Consistência: status inalterado e horário ainda bloqueado.
    stored = client.get(f"/appointments/{created['id']}").json()
    assert stored["status"] == "ATIVO"
    assert stored["cancelled_at"] is None
    assert tomorrow_at("10:00") not in free_slots(client)
    conflict = client.post("/appointments", json=booking("10:00", name="Outro Cliente"))
    assert conflict.status_code == 409

    # Recuperação: o cancelamento funciona quando o banco volta.
    retry = client.patch(f"/appointments/{created['id']}/cancel")
    assert retry.status_code == 200
    assert retry.json()["status"] == "CANCELADO"
    assert tomorrow_at("10:00") in free_slots(client)


# ---------------------------------------------------------------------------
# FI-03 | RF05 Verificar disponibilidade | falha na verificação de conflitos
# ---------------------------------------------------------------------------
def test_fi03_falha_na_verificacao_de_conflito_nao_confirma_agendamento(client):
    """Ponto de injeção: AppointmentRepository.find_active_overlapping(), a
    consulta que implementa a RN04, usada tanto no POST quanto na consulta
    de disponibilidade.

    Falha: OperationalError("no such table: appointments") (ex.: banco
    corrompido ou migração incompleta).
    Esperado (RN07, "fail-closed"): sem conseguir verificar conflitos o
    sistema NÃO pode confirmar o agendamento; ambos os endpoints respondem
    503 e nenhum dado é gravado.
    """
    client.post("/appointments", json=booking("10:00"))  # horário já ocupado

    with patch.object(AppointmentRepository, "find_active_overlapping",
                      side_effect=db_error("no such table: appointments")):
        create = client.post("/appointments", json=booking("10:00", name="Outro Cliente"))
        availability = client.get("/appointments/availability",
                                  params={"service_id": 1, "date": TOMORROW.isoformat()})

    assert_controlled_error(create, 503, "SERVICO_INDISPONIVEL")
    assert_controlled_error(availability, 503, "SERVICO_INDISPONIVEL")

    # Consistência: continua existindo um único agendamento ativo no horário.
    active = client.get("/appointments", params={"status": "ATIVO"}).json()
    assert len(active) == 1
    assert active[0]["client_name"] == "Maria Silva"


# ---------------------------------------------------------------------------
# FI-04 | RF01 Consultar serviços | banco indisponível na leitura
# ---------------------------------------------------------------------------
def test_fi04_banco_indisponivel_na_consulta_de_servicos(client):
    """Ponto de injeção: ServiceRepository.list_all().

    Falha: OperationalError("unable to open database file").
    Esperado: HTTP 503 com mensagem amigável, sem stack trace; a API se
    recupera sozinha quando o banco volta (nenhum estado "envenenado").
    """
    with patch.object(ServiceRepository, "list_all",
                      side_effect=db_error("unable to open database file")):
        response = client.get("/services")

    assert_controlled_error(response, 503, "SERVICO_INDISPONIVEL")

    recovered = client.get("/services")
    assert recovered.status_code == 200
    assert len(recovered.json()) == 5


# ---------------------------------------------------------------------------
# FI-05 | RF02 Realizar agendamento | erro inesperado (bug) após o INSERT
# ---------------------------------------------------------------------------
def test_fi05_erro_inesperado_apos_insert_e_desfeito(client):
    """Ponto de injeção: AppointmentRepository.add(). O INSERT é executado
    (flush) e, em seguida, um erro que NÃO é de banco é lançado, simulando
    um bug em um passo posterior do processamento.

    Falha: RuntimeError depois do flush.
    Esperado: HTTP 500 genérico (sem detalhes internos) e rollback do INSERT
    já enviado ao banco: nenhum agendamento "fantasma" fica gravado.
    """
    original_add = AppointmentRepository.add

    def add_then_crash(self, appointment):
        original_add(self, appointment)  # o INSERT chega ao banco
        assert appointment.id is not None
        raise RuntimeError("INJECTED FAULT: bug após o INSERT")

    with patch.object(AppointmentRepository, "add", add_then_crash):
        response = client.post("/appointments", json=booking("10:00"))

    assert_controlled_error(response, 500, "ERRO_INTERNO")
    assert client.get("/appointments").json() == []
    assert tomorrow_at("10:00") in free_slots(client)


# ---------------------------------------------------------------------------
# FI-06 | RF02 Realizar agendamento | lock REAL do banco por outro processo
# ---------------------------------------------------------------------------
def test_fi06_banco_bloqueado_por_outra_conexao(tmp_path, monkeypatch):
    """Ponto de injeção: o próprio arquivo SQLite. Uma conexão externa abre
    uma transação EXCLUSIVE (como faria um backup ou um script de
    manutenção), sem nenhum mock na aplicação.

    Falha: lock real "database is locked" após o timeout de espera (1 s).
    Esperado: a API espera no máximo o timeout configurado, responde 503 e
    não grava nada; quando o lock é liberado, tudo volta a funcionar.
    """
    monkeypatch.setenv("DB_LOCK_TIMEOUT", "1")
    db_file = tmp_path / "locked.db"
    app = create_app(f"sqlite:///{db_file}", now=lambda: FIXED_NOW)

    external = sqlite3.connect(db_file, isolation_level=None)
    try:
        with TestClient(app, raise_server_exceptions=False) as client:
            external.execute("BEGIN EXCLUSIVE")
            started = time.perf_counter()
            response = client.post("/appointments", json=booking("10:00"))
            elapsed = time.perf_counter() - started
            external.execute("ROLLBACK")

            assert_controlled_error(response, 503, "SERVICO_INDISPONIVEL")
            assert 0.9 <= elapsed < 5, f"tempo de espera inesperado: {elapsed:.2f}s"

            assert client.get("/appointments").json() == []
            assert client.post("/appointments", json=booking("10:00")).status_code == 201
    finally:
        external.close()
        app.state.engine.dispose()


# ---------------------------------------------------------------------------
# FI-07 | RF02 + RN04 | latência na verificação de conflito com concorrência
# ---------------------------------------------------------------------------
def test_fi07_latencia_na_verificacao_nao_permite_agendamento_duplicado(app):
    """Ponto de injeção: AppointmentRepository.find_active_overlapping().

    Falha: atraso de 300 ms logo após a consulta de conflitos (banco lento),
    enquanto dois clientes tentam reservar o MESMO horário ao mesmo tempo.
    Esperado (RN04): exatamente um pedido é confirmado (201) e o outro é
    rejeitado (409). Nunca podem existir dois agendamentos ativos sobrepostos.
    """
    original_check = AppointmentRepository.find_active_overlapping

    def slow_check(self, start_at, end_at):
        result = original_check(self, start_at, end_at)
        time.sleep(0.3)  # janela entre "verificar" e "gravar"
        return result

    results: dict[str, int] = {}

    def book(name: str):
        with TestClient(app, raise_server_exceptions=False) as own_client:
            results[name] = own_client.post("/appointments",
                                            json=booking("10:00", name=name)).status_code

    with patch.object(AppointmentRepository, "find_active_overlapping", slow_check):
        threads = [threading.Thread(target=book, args=(n,)) for n in ("Cliente A", "Cliente B")]
        for t in threads:
            t.start()
            time.sleep(0.05)
        for t in threads:
            t.join(timeout=30)

    with TestClient(app) as client:
        active = client.get("/appointments", params={"status": "ATIVO"}).json()

    assert sorted(results.values()) == [201, 409], f"respostas: {results}"
    assert len(active) == 1, f"agendamentos ativos sobrepostos: {len(active)}"
