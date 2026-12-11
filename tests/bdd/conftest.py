"""Definições de passos (step definitions) dos cenários BDD.

Os passos conversam com a API exclusivamente via HTTP (TestClient), ou seja,
testam o comportamento observável pelo cliente da API.
"""
import pytest
from pytest_bdd import given, parsers, then, when

from tests.conftest import day_at, tomorrow_at

UNKNOWN_SERVICE_ID = 999_999


@pytest.fixture
def ctx():
    """Estado compartilhado entre os passos de um cenário."""
    return {}


def service_id_by_name(client, name: str) -> int:
    services = client.get("/services").json()
    return next((s["id"] for s in services if s["name"] == name), UNKNOWN_SERVICE_ID)


def available_starts(client, service_name: str) -> list[str]:
    service_id = service_id_by_name(client, service_name)
    response = client.get("/appointments/availability",
                          params={"service_id": service_id, "date": tomorrow_at("00:00")[:10]})
    assert response.status_code == 200, response.text
    return [slot["start_at"] for slot in response.json()["available_slots"]]


def create_appointment(client, name, contact, service_name, when_iso):
    return client.post("/appointments", json={
        "client_name": name,
        "client_contact": contact,
        "service_id": service_id_by_name(client, service_name),
        "start_at": when_iso,
    })


# ----------------------------------------------------------------- Dado (Given)
@given(parsers.parse('que o serviço "{service}" está cadastrado com duração de {minutes:d} minutos'))
def service_registered(client, service, minutes):
    services = {s["name"]: s for s in client.get("/services").json()}
    assert service in services, f"Serviço {service} não cadastrado"
    assert services[service]["duration_minutes"] == minutes


@given(parsers.parse('que o horário das "{hhmm}" de amanhã está disponível para o serviço "{service}"'))
def slot_is_available(client, hhmm, service):
    assert tomorrow_at(hhmm) in available_starts(client, service)


@given(parsers.parse('que existe um agendamento ativo do serviço "{service}" para amanhã às "{hhmm}"'))
def existing_active_appointment(client, ctx, service, hhmm):
    response = create_appointment(client, "Cliente Existente", "(11) 90000-0000",
                                  service, tomorrow_at(hhmm))
    assert response.status_code == 201, response.text
    ctx["appointment"] = response.json()


@given(parsers.parse('que existe um agendamento do serviço "{service}" para amanhã às "{hhmm}" '
                     'que já foi cancelado'))
def existing_cancelled_appointment(client, ctx, service, hhmm):
    existing_active_appointment(client, ctx, service, hhmm)
    response = client.patch(f"/appointments/{ctx['appointment']['id']}/cancel")
    assert response.status_code == 200, response.text


# --------------------------------------------------------------- Quando (When)
@when(parsers.re(r'o cliente "(?P<name>[^"]*)" com contato "(?P<contact>[^"]*)" solicita o serviço '
                 r'"(?P<service>[^"]*)" para (?P<day>amanhã|ontem) às "(?P<hhmm>\d\d:\d\d)"'))
def request_appointment(client, ctx, name, contact, service, day, hhmm):
    ctx["response"] = create_appointment(client, name, contact, service, day_at(day, hhmm))


@when("o cliente solicita o cancelamento desse agendamento")
def request_cancellation(client, ctx):
    ctx["response"] = client.patch(f"/appointments/{ctx['appointment']['id']}/cancel")


@when(parsers.parse("o cliente solicita o cancelamento do agendamento {appointment_id:d}"))
def request_cancellation_by_id(client, ctx, appointment_id):
    ctx["response"] = client.patch(f"/appointments/{appointment_id}/cancel")


# ---------------------------------------------------------------- Então (Then)
@then(parsers.parse('o sistema deve confirmar o agendamento com status "{status}"'))
def appointment_confirmed(client, ctx, status):
    response = ctx["response"]
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["status"] == status
    # Confirmação real: o agendamento pode ser consultado pelo id (RF03).
    stored = client.get(f"/appointments/{body['id']}")
    assert stored.status_code == 200
    assert stored.json()["status"] == status


@then(parsers.parse('o agendamento deve terminar às "{hhmm}"'))
def appointment_ends_at(ctx, hhmm):
    assert ctx["response"].json()["end_at"] == tomorrow_at(hhmm)


@then(parsers.parse('o horário das "{hhmm}" de amanhã não deve mais aparecer como disponível '
                    'para o serviço "{service}"'))
def slot_not_available(client, hhmm, service):
    assert tomorrow_at(hhmm) not in available_starts(client, service)


@then(parsers.parse('o horário das "{hhmm}" de amanhã deve voltar a aparecer como disponível '
                    'para o serviço "{service}"'))
def slot_available_again(client, hhmm, service):
    assert tomorrow_at(hhmm) in available_starts(client, service)


@then(parsers.parse("o sistema deve rejeitar a solicitação com status HTTP {status:d}"))
def request_rejected(ctx, status):
    assert ctx["response"].status_code == status, ctx["response"].text


@then("deve informar que o horário não está disponível")
def informs_unavailable(ctx):
    body = ctx["response"].json()
    assert body["erro"] == "HORARIO_INDISPONIVEL"
    assert "não está disponível" in body["mensagem"]


@then(parsers.parse('deve informar o erro "{code}"'))
def informs_error(ctx, code):
    assert ctx["response"].json()["erro"] == code


@then(parsers.re(r"deve existir apenas (?P<count>\d+) agendamentos? ativos?"))
def active_count(client, count):
    active = client.get("/appointments", params={"status": "ATIVO"}).json()
    assert len(active) == int(count)


@then("não deve existir nenhum agendamento cadastrado")
def no_appointments(client):
    assert client.get("/appointments").json() == []


@then(parsers.parse('o sistema deve atualizar o status do agendamento para "{status}"'))
def status_updated(client, ctx, status):
    assert ctx["response"].status_code == 200, ctx["response"].text
    assert ctx["response"].json()["status"] == status
    assert ctx["response"].json()["cancelled_at"] is not None
    stored = client.get(f"/appointments/{ctx['appointment']['id']}").json()
    assert stored["status"] == status


@then(parsers.parse('um novo cliente deve conseguir agendar o serviço "{service}" para amanhã às "{hhmm}"'))
def new_client_can_book(client, service, hhmm):
    response = create_appointment(client, "Novo Cliente", "novo@email.com", service, tomorrow_at(hhmm))
    assert response.status_code == 201, response.text
    assert response.json()["status"] == "ATIVO"
