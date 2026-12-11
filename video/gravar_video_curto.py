"""Grava a versão curta do vídeo demonstrativo do AgendaFácil, com foco na execução.

Quase todo o tempo de tela mostra a API, os testes e o Locust rodando de verdade;
os slides ficam reduzidos ao que o enunciado pede (contexto, pontos de injeção,
métricas e conclusão).

Reaproveita o motor de video/gravar_video.py (gravação quadro a quadro, legendas,
Swagger, terminal ao vivo, verificações e montagem) e troca só o roteiro, o arquivo
de saída e a pasta das tomadas (<VIDEO_TAKES>/curto, separada da versão completa).
Cada capítulo continua sendo uma tomada contínua e só é aceito se o resultado na
tela for o esperado. O vídeo sai no padrão BT.709 (yuv420p), que toca em celular.

Uso, na raiz do projeto, com o ambiente virtual ativo:
    python video/gravar_video_curto.py                     # grava tudo e monta o MP4
    python video/gravar_video_curto.py --capitulos 1 4     # regrava só alguns capítulos
    python video/gravar_video_curto.py --montar            # só junta os segmentos gravados
"""
import asyncio
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from video import estudio, slides  # noqa: E402
from video import gravar_video as gv  # noqa: E402
from video.gravar_video import (API, LOCUST, PYTEST_OPCOES, STUDIO, aguardar_usuarios,  # noqa: E402
                                conferir, get_json, python_step, swagger_passo)

SAIDA = ROOT / "video" / "AgendaFacil-video-curto.mp4"
FILTRO_VIDEO = ["-vf", "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,"
                       "format=yuv420p,setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709"]


def tempo_slide(sid: str) -> float:
    """Tempo de leitura do slide (mesma regra da versão completa), sem contar o rodapé."""
    html = re.sub(r"<div class='foot'>.*?</div>", " ", estudio.SLIDES[sid], flags=re.S)
    return max(7.0, estudio.plain_words(html) / 3.3 + 2.5)


async def mostrar(d: gv.Diretor, sid: str):
    await d.slide(sid, tempo_slide(sid))


async def secao(d: gv.Diretor, numero: int):
    d.secao = numero
    d.marca(f"{numero}. {slides.SECOES[numero - 1][0]}")
    await d.slide(f"curto-sec{numero}", 3.0)


# --------------------------------------------------------------------------- capítulos
async def capitulo_0(d: gv.Diretor):
    d.marca("Abertura")
    await mostrar(d, "curto-abertura")


async def capitulo_1(d: gv.Diretor):
    await secao(d, 1)
    d.marca("1. Contexto, funcionalidades e tecnologias")
    await mostrar(d, "curto-sistema")

    if gv.DEMO_DB.exists():
        gv.DEMO_DB.unlink()
    d.marca("1. API iniciada ao vivo")
    await d.terminal(
        "API AgendaFácil",
        [python_step("python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000",
                     env={"DATABASE_URL": "sqlite:///./demo-video.db"}, background=True,
                     ready=r"Uvicorn running on",
                     note="Sobe a API com um banco SQLite novo, só para esta demonstração")],
        "A API sobe ao vivo, com um banco novo e os 5 serviços do catálogo.")

    d.marca("1. Funcionalidades executando no Swagger")
    await d.ir(f"{API}/docs")
    await d.page.wait_for_selector(".opblock")
    await d.page.evaluate("document.body.style.zoom = '1.25'")
    await d.legenda("No <b>Swagger</b>, cada funcionalidade é chamada de verdade.")

    texto = await swagger_passo(d, "<b>RF01 · Consultar serviços</b>: <code>GET /services</code> → 5 serviços, "
                                   "com preço e duração.",
                                "get", "/services", 200)
    conferir(len(json.loads(texto)) == 5, "esperava 5 serviços")

    texto = await swagger_passo(d, "<b>RF05 · Disponibilidade</b> em 15/01/2030 (Corte de cabelo, 30 min): "
                                   "10:00 está livre.",
                                "get", "/appointments/availability", 200,
                                params={"service_id": 1, "date": "2030-01-15"}, fechar=False)
    conferir("2030-01-15T10:00:00" in texto, "10:00 deveria estar livre")

    texto = await swagger_passo(d, "<b>RF02 · Agendar</b>: Maria Silva às 10:00 → <b>201 Created</b>, ATIVO, "
                                   "término às 10:30.",
                                "post", "/appointments", 201,
                                corpo={"client_name": "Maria Silva", "client_contact": "(11) 99999-0000",
                                       "service_id": 1, "start_at": "2030-01-15T10:00:00"}, fechar=False)
    conferir('"status":"ATIVO"' in texto.replace(" ", ""), "agendamento deveria estar ATIVO")

    await swagger_passo(d, "<b>RN04 · Conflito</b>: João pede 10:15, dentro de 10:00–10:30 → "
                           "<b>409 HORARIO_INDISPONIVEL</b>.",
                        "post", "/appointments", 409,
                        corpo={"client_name": "João Souza", "client_contact": "joao@email.com",
                               "service_id": 1, "start_at": "2030-01-15T10:15:00"}, fechar=False)
    await swagger_passo(d, "<b>RN01</b>: nome em branco → <b>422 DADOS_CLIENTE_OBRIGATORIOS</b>.",
                        "post", "/appointments", 422,
                        corpo={"client_name": "  ", "client_contact": "(11) 98888-7777",
                               "service_id": 1, "start_at": "2030-01-15T11:00:00"}, fechar=False)
    await swagger_passo(d, "<b>RN03</b>: data no passado → <b>422 DATA_PASSADA</b>.",
                        "post", "/appointments", 422,
                        corpo={"client_name": "Ana Lima", "client_contact": "(11) 97777-6666",
                               "service_id": 1, "start_at": "2020-01-15T10:00:00"})

    texto = await swagger_passo(d, "<b>RF03 · Consultar agendamentos</b>: só o válido foi gravado; os pedidos "
                                   "rejeitados não deixaram registro.",
                                "get", "/appointments", 200)
    conferir(len(json.loads(texto)) == 1, "deveria haver 1 agendamento")

    texto = await swagger_passo(d, "<b>RF04 · Cancelar</b>: <code>PATCH /appointments/1/cancel</code> → "
                                   "status CANCELADO.",
                                "patch", "/appointments/{appointment_id}/cancel", 200,
                                params={"appointment_id": 1}, fechar=False)
    conferir("CANCELADO" in texto, "deveria estar CANCELADO")
    await swagger_passo(d, "<b>RN05</b>: cancelar de novo → <b>409 AGENDAMENTO_JA_CANCELADO</b>.",
                        "patch", "/appointments/{appointment_id}/cancel", 409,
                        params={"appointment_id": 1})

    texto = await swagger_passo(d, "<b>RN06</b>: o cancelamento liberou o horário; as 10:00 voltaram para a lista.",
                                "get", "/appointments/availability", 200,
                                params={"service_id": 1, "date": "2030-01-15"}, fechar=False)
    conferir("2030-01-15T10:00:00" in texto, "10:00 deveria ter voltado")


async def capitulo_2(d: gv.Diretor):
    await secao(d, 2)
    d.marca("2. Cenários em Gherkin")
    await d.codigo("tests/bdd/features/agendamento.feature", "Gherkin em português", [
        (10, 16, "Cenário de <b>sucesso</b>: horário livre → agendamento confirmado, e o horário deixa de "
                 "aparecer como livre."),
        (18, 24, "Cenário de <b>regra de negócio</b> (RN04): pedido que cai dentro de outro agendamento → "
                 "HTTP 409."),
        (33, 46, "Cenários de <b>falha</b>: Esquema do Cenário com 5 exemplos de dados inválidos "
                 "(RN01, RN02, RN03 e RN08)."),
    ])

    d.marca("2. Execução dos testes BDD")
    sessao = await d.terminal(
        "Desafio 1 · BDD",
        [python_step(f"python -m pytest tests/bdd -v --gherkin-terminal-reporter {PYTEST_OPCOES}")],
        "Execução ao vivo de todos os cenários BDD.",
        depois="Resultado: <b>11 de 11</b> casos passaram (7 cenários; o esquema gera 5 casos).")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "11 passed" in resultado.output, "BDD deveria ter 11 passed")


async def capitulo_3(d: gv.Diretor):
    await secao(d, 3)
    d.marca("3. Pontos de injeção e cenários")
    await mostrar(d, "curto-fi")

    d.marca("3. Injeção de falha no código (FI-02)")
    await d.codigo("tests/fault_injection/test_fault_injection.py", "FI-02 · cancelamento", [
        (101, 114, "<b>Injeção</b> no FI-02: o commit passa a lançar <code>OperationalError</code>. O teste exige "
                   "<b>503</b> e confere, com novas requisições, que o agendamento continua ATIVO."),
    ])

    d.marca("3. Execução dos testes de Fault Injection")
    sessao = await d.terminal(
        "Desafio 2 · Fault Injection",
        [python_step(f"python -m pytest tests/fault_injection -v {PYTEST_OPCOES}")],
        "Execução ao vivo dos 7 cenários de injeção de falhas.",
        depois="Resultado: <b>7 de 7</b> passaram, incluindo o lock real do SQLite (FI-06) e a "
               "concorrência (FI-07).")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "7 passed" in resultado.output, "FI deveria ter 7 passed")

    d.marca("3. FI-07: defeito reproduzido ao vivo")
    sessao = await d.terminal(
        "FI-07 sem a correção",
        [python_step(f"python -m pytest tests/fault_injection -k fi07 -p video.sem_correcao_fi07 "
                     f"--tb=short {PYTEST_OPCOES}",
                     note="Plugin de teste que desliga a correção só durante esta execução "
                          "(nenhum arquivo da aplicação é alterado)")],
        "<b>FI-07 sem a correção</b>: os dois clientes recebem 201 para o mesmo horário e o teste falha. "
        "Um defeito real de concorrência.")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 1 and "'Cliente A': 201, 'Cliente B': 201" in resultado.output,
             "FI-07 sem correção deveria mostrar dois 201")

    d.marca("3. FI-07: correção e teste passando")
    await d.codigo("app/repositories.py", "a correção", [
        (59, 66, "<b>Correção</b>: escritas começam com <code>BEGIN IMMEDIATE</code>, que reserva o lock "
                 "<b>antes</b> de verificar o conflito."),
    ])
    sessao = await d.terminal(
        "FI-07 com a correção",
        [python_step(f"python -m pytest tests/fault_injection -k fi07 -v {PYTEST_OPCOES}")],
        "Com a correção: um cliente recebe 201, o outro espera e recebe 409. O teste passa.")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "1 passed" in resultado.output, "FI-07 corrigido deveria passar")

    d.marca("3. Discussão dos resultados")
    await mostrar(d, "curto-fi-resultado")


async def capitulo_4(d: gv.Diretor):
    await secao(d, 4)
    d.marca("4. Experimentos ao vivo no Locust")
    await d.terminal(
        "Teste de desempenho · demonstração",
        [python_step("python performance/seed_perf.py performance/demo-video-perf.db",
                     note="Mesma massa de dados dos experimentos oficiais, em um banco separado"),
         python_step("python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8001 "
                     "--no-access-log", env={"DATABASE_URL": "sqlite:///./performance/demo-video-perf.db"},
                     background=True, ready=r"Uvicorn running on"),
         python_step("python -m locust -f performance/locustfile.py --host http://127.0.0.1:8001 "
                     "--web-host 127.0.0.1 --web-port 8089 --skip-log-setup",
                     background=True, ready_url=f"{LOCUST}/")],
        "Carga em <code>GET /appointments/availability</code>: experimento A com 10 usuários e B com 30. "
        "Preparando banco, API e Locust.")

    page = d.page
    await d.ir(f"{LOCUST}/")
    await page.wait_for_selector('input[name="userCount"]')
    await page.evaluate("document.body.style.zoom = '1.2'")
    await d.legenda("Demonstração <b>encurtada</b> do experimento A: <b>10 usuários</b> simultâneos.", esperar=False)
    await page.fill('input[name="userCount"]', "")
    await page.type('input[name="userCount"]', "10", delay=120)
    await page.fill('input[name="spawnRate"]', "")
    await page.type('input[name="spawnRate"]', "10", delay=120)
    await d.pausa(1.0)
    await page.click('button[type="submit"]')
    await d.pausa(6)
    await d.legenda("Métricas ao vivo: requisições, falhas, mediana, p95, média e RPS.", esperar=False)
    await d.pausa(5)
    await page.get_by_role("tab", name="Charts").click()
    await d.pausa(8)
    estado = await aguardar_usuarios(10)
    conferir(estado["fail_ratio"] == 0, "Locust A com falhas")

    await d.legenda("Experimento B: <b>30 usuários</b>. O RPS quase não sobe e o tempo de resposta aumenta.",
                    esperar=False)
    await page.get_by_role("button", name=re.compile("edit", re.I)).click()
    usuarios = page.locator('input[name="userCount"]:visible')
    await usuarios.wait_for()
    await usuarios.fill("")
    await usuarios.type("30", delay=120)
    rampa = page.locator('input[name="spawnRate"]:visible')
    await rampa.fill("")
    await rampa.type("30", delay=120)
    await d.pausa(1.0)
    await page.get_by_role("button", name=re.compile("update", re.I)).click()
    await aguardar_usuarios(30)
    await d.pausa(14)
    estado = await asyncio.to_thread(get_json, f"{LOCUST}/stats/requests")
    conferir(estado["user_count"] == 30 and estado["fail_ratio"] == 0, "Locust B com falhas")

    await page.get_by_role("button", name=re.compile("stop", re.I)).click()
    await d.pausa(1.0)
    await page.get_by_role("tab", name="Statistics").click()
    await d.legenda("Parado com <b>0% de falhas</b>. A gravação de tela disputa CPU com a API; por isso os "
                    "números oficiais vêm das execuções de 1 minuto.")

    d.marca("4. Relatórios oficiais (1 minuto)")
    for nome, quantidade in (("A", 10), ("B", 30)):
        await d.ir(f"{STUDIO}/evid/desempenho/exp-{nome}.html")
        await page.wait_for_timeout(1200)
        await page.evaluate("document.body.style.zoom = '1.35'")
        await d.legenda(f"Relatório oficial do <b>experimento {nome}</b> ({quantidade} usuários, 1 minuto), "
                        f"salvo em <code>evidencias/desempenho/</code>.")

    d.marca("4. Métricas e comparação")
    await mostrar(d, "curto-perf")


async def capitulo_5(d: gv.Diretor):
    await secao(d, 5)
    d.marca("5. Aprendizados, limitações e melhorias")
    await mostrar(d, "curto-conclusao")
    d.marca("Encerramento")
    await d.slide("encerramento", 5.0)


CAPITULOS = [capitulo_0, capitulo_1, capitulo_2, capitulo_3, capitulo_4, capitulo_5]


def main():
    # O motor lê estas configurações em tempo de execução: trocá-las aqui não afeta a versão completa.
    gv.CAPITULOS = CAPITULOS
    gv.SAIDA = SAIDA
    gv.TAKES = gv.TAKES / "curto"
    gv.FILTRO_VIDEO = FILTRO_VIDEO
    gv.__doc__ = __doc__  # o --help mostra a descrição da versão curta
    gv.main()


if __name__ == "__main__":
    main()
