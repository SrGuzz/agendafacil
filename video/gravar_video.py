"""Grava o vídeo demonstrativo do AgendaFácil (sem narração, com legendas na tela).

Um navegador Chrome sem janela (headless) é pilotado pelo Playwright e gravado
quadro a quadro via DevTools (Page.startScreencast). Tudo o que aparece
executando é real: a API sobe de verdade, o Swagger chama a API, os testes e o
Locust rodam no momento da gravação. Cada capítulo só é aceito se os resultados
forem os esperados (códigos HTTP, "11 passed", "7 passed" etc.); senão é regravado.

Uso, na raiz do projeto, com o ambiente virtual ativo:
    pip install -r video/requirements-video.txt
    python video/gravar_video.py                    # grava tudo e monta o MP4
    python video/gravar_video.py --capitulos 2 3    # regrava só alguns capítulos
    python video/gravar_video.py --montar           # só junta os segmentos gravados

Requer o Google Chrome instalado e o ffmpeg no PATH.
"""
import argparse
import asyncio
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path
from urllib.parse import quote

import uvicorn
from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from video import estudio, slides  # noqa: E402
from video.estudio import Step  # noqa: E402

STUDIO = "http://127.0.0.1:8765"
API = "http://127.0.0.1:8000"
LOCUST = "http://127.0.0.1:8089"
SAIDA = ROOT / "video" / "AgendaFacil-video-demonstrativo.mp4"
TAKES = Path(os.environ.get("VIDEO_TAKES", Path(tempfile.gettempdir()) / "agendafacil-video"))
DEMO_DB = ROOT / "demo-video.db"
# VIDEO_RAPIDO=1: ensaio com pausas curtas, só para testar a automação (não é o vídeo final).
RAPIDO = os.environ.get("VIDEO_RAPIDO") == "1"
# Filtro de vídeo usado ao codificar cada capítulo. O roteiro curto (gravar_video_curto.py) troca
# por um que converte para o padrão BT.709 de faixa limitada, que qualquer celular reproduz.
FILTRO_VIDEO = ["-vf", "format=yuv420p"]

# Legenda fixa na parte de baixo da tela, injetada em todas as páginas gravadas.
LEGENDA_JS = r"""
(() => {
  const css = `#__capbar{position:fixed;left:0;right:0;bottom:0;z-index:2147483647;display:none;
    align-items:center;gap:24px;padding:22px 52px 24px;background:rgba(8,13,26,.95);
    border-top:3px solid #22c55e;font-family:"Segoe UI",system-ui,sans-serif;
    box-shadow:0 -10px 30px rgba(0,0,0,.35);zoom:1 !important}
  #__capbar .chap{flex:none;color:#07210f;background:#22c55e;font-weight:800;font-size:21px;
    padding:7px 16px;border-radius:999px;white-space:nowrap}
  #__capbar .txt{color:#f1f5f9;font-size:29px;line-height:1.32;font-weight:500}
  #__capbar .txt b{color:#fff;font-weight:750}
  #__capbar .txt code{font-family:"Cascadia Mono",Consolas,monospace;font-size:.92em;color:#93c5fd}`;
  function mount(){
    if (document.getElementById('__capbar')) return;
    const st = document.createElement('style'); st.textContent = css;
    document.documentElement.appendChild(st);
    const bar = document.createElement('div'); bar.id = '__capbar';
    bar.innerHTML = '<span class="chap"></span><span class="txt"></span>';
    document.documentElement.appendChild(bar);
  }
  window.__cap = (text, chap) => {
    mount(); const bar = document.getElementById('__capbar');
    if (!text) { bar.style.display = 'none'; return; }
    const c = bar.querySelector('.chap'); c.textContent = chap || ''; c.style.display = chap ? '' : 'none';
    bar.querySelector('.txt').innerHTML = text; bar.style.display = 'flex';
  };
})();
"""


def palavras(texto: str) -> int:
    return len(re.findall(r"\w+", re.sub(r"<[^>]+>", " ", texto)))


def leitura(texto: str, minimo: float = 4.0) -> float:
    """Tempo para ler uma legenda sem narração (cerca de 3 palavras por segundo, mais folga)."""
    return max(minimo, palavras(texto) / 3.0 + 1.5)


class Falha(AssertionError):
    """O que apareceu na tela não é o que a legenda afirma: o capítulo é regravado."""


def conferir(condicao: bool, mensagem: str):
    if not condicao:
        raise Falha(mensagem)


# --------------------------------------------------------------------------- gravador
class Gravador:
    """Recebe os quadros do Chrome (CDP screencast) com o horário de cada um."""

    def __init__(self, page, pasta: Path):
        self.page = page
        self.pasta = pasta
        self.quadros: list[tuple[Path, float]] = []
        self.fim = 0.0
        self.cdp = None

    async def iniciar(self):
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.cdp = await self.page.context.new_cdp_session(self.page)
        self.cdp.on("Page.screencastFrame", self._quadro)
        await self.cdp.send("Page.startScreencast", {"format": "jpeg", "quality": 92,
                                                     "maxWidth": 1920, "maxHeight": 1080,
                                                     "everyNthFrame": 1})

    def _quadro(self, params: dict):
        instante = params.get("metadata", {}).get("timestamp") or time.time()
        arquivo = self.pasta / f"{len(self.quadros):06d}.jpg"
        arquivo.write_bytes(base64.b64decode(params["data"]))
        self.quadros.append((arquivo, float(instante)))
        asyncio.ensure_future(self.cdp.send("Page.screencastFrameAck", {"sessionId": params["sessionId"]}))

    async def parar(self):
        self.fim = time.time()
        await self.cdp.send("Page.stopScreencast")
        await asyncio.sleep(0.3)
        await self.cdp.detach()

    @property
    def inicio(self) -> float:
        return self.quadros[0][1]

    def codificar(self, destino: Path, fps: int = 30) -> float:
        """Gera o MP4 do capítulo em taxa constante, respeitando o tempo real.

        Para cada instante k/fps desde o primeiro quadro, envia ao ffmpeg o quadro
        que estava na tela naquele momento. A duração do MP4 é igual ao tempo de
        parede da gravação, por construção.
        """
        conferir(len(self.quadros) > 1, "poucos quadros gravados")
        total = self.fim - self.inicio
        destino.parent.mkdir(parents=True, exist_ok=True)
        ffmpeg = subprocess.Popen(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(fps),
             "-c:v", "mjpeg", "-i", "-", *FILTRO_VIDEO, "-c:v", "libx264", "-preset", "medium",
             "-crf", "23", "-tune", "stillimage", "-g", str(fps * 10), "-movflags", "+faststart", "-an",
             str(destino)], stdin=subprocess.PIPE)
        indice, atual, dados = 0, -1, b""
        for k in range(int(round(total * fps))):
            instante = self.inicio + k / fps
            while indice + 1 < len(self.quadros) and self.quadros[indice + 1][1] <= instante:
                indice += 1
            if indice != atual:
                dados, atual = self.quadros[indice][0].read_bytes(), indice
            ffmpeg.stdin.write(dados)
        ffmpeg.stdin.close()
        conferir(ffmpeg.wait() == 0, "ffmpeg falhou ao codificar o capítulo")
        return total


# --------------------------------------------------------------------------- direção
class Diretor:
    def __init__(self, page):
        self.page = page
        self.secao = 0
        self.marcas: list[tuple[str, float]] = []

    async def pausa(self, segundos: float):
        await asyncio.sleep(min(segundos, 0.6) if RAPIDO else segundos)

    def marca(self, rotulo: str):
        self.marcas.append((rotulo, time.time()))

    async def legenda(self, texto: str, segundos: float | None = None, esperar: bool = True):
        capitulo = f"{self.secao} · {slides.SECOES[self.secao - 1][0]}" if self.secao else ""
        await self.page.evaluate("([t, c]) => window.__cap(t, c)", [texto, capitulo])
        if esperar:
            await self.pausa(segundos if segundos is not None else leitura(texto))

    async def ir(self, url: str):
        await self.page.goto(url, wait_until="load")

    async def slide(self, sid: str, segundos: float | None = None):
        await self.ir(f"{STUDIO}/slide/{sid}")
        if segundos is None:
            segundos = max(7.0, estudio.plain_words(estudio.SLIDES[sid]) / 3.3 + 2.5)
        await self.pausa(segundos)

    async def secao_inicio(self, numero: int):
        self.secao = numero
        self.marca(f"{numero}. {slides.SECOES[numero - 1][0]}")
        await self.slide(f"sec{numero}", 5.0)

    async def codigo(self, arquivo: str, titulo: str, focos: list[tuple[int, int, str]]):
        await self.ir(f"{STUDIO}/code?f={quote(arquivo)}&t={quote(titulo)}")
        await self.pausa(0.8)
        for inicio, fim, texto in focos:
            await self.page.evaluate("([a, b]) => window.__focus(a, b)", [inicio, fim])
            await self.legenda(texto)

    async def terminal(self, titulo: str, passos: list[Step], legenda: str,
                       depois: str | None = None, limite: float = 300) -> estudio.Session:
        sessao = estudio.new_session(titulo, passos)
        await self.ir(f"{STUDIO}/term/{sessao.id}")
        await self.legenda(legenda, esperar=False)
        inicio = time.monotonic()
        await asyncio.wait_for(sessao.done.wait(), limite)
        restante = leitura(legenda) - (time.monotonic() - inicio)
        await self.pausa(max(restante, 0) + 2.0)
        if depois:
            await self.legenda(depois)
        return sessao


# --------------------------------------------------------------------------- Swagger
async def swagger_abrir(d: Diretor, metodo: str, caminho: str):
    page = d.page
    op = page.locator(f".opblock-{metodo}").filter(
        has=page.locator(f'.opblock-summary-path[data-path="{caminho}"]')).first
    await op.evaluate("el => el.scrollIntoView({block: 'start', behavior: 'smooth'})")
    await d.pausa(0.7)
    if not await op.locator(".opblock-body").count():
        await op.locator(".opblock-summary").first.click()
        await op.locator(".opblock-body").wait_for()
        await d.pausa(0.6)
    botao = op.locator(".try-out__btn", has_text=re.compile("try it out", re.I))
    if await botao.count():
        await botao.first.click()
        await d.pausa(0.5)
    return op


async def swagger_fechar(d: Diretor, op):
    if await op.locator(".opblock-body").count():
        await op.locator(".opblock-summary").first.click()
        await d.pausa(0.4)


async def swagger_executar(d: Diretor, op, metodo: str, status: int, params: dict | None = None,
                           corpo: dict | None = None) -> str:
    page = d.page
    for nome, valor in (params or {}).items():
        campo = op.locator(f'input[placeholder="{nome}"]')
        await campo.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'smooth'})")
        await campo.fill("")
        await campo.type(str(valor), delay=45)
    if corpo is not None:
        area = op.locator("textarea.body-param__text")
        await area.fill(json.dumps(corpo, ensure_ascii=False, indent=2))
        await area.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'smooth'})")
        await d.pausa(2.6)
    async with page.expect_response(
            lambda r: r.url.startswith(API) and r.request.method == metodo.upper()
            and "openapi" not in r.url) as info:
        await op.locator("button.execute").click()
    resposta = await info.value
    texto = await resposta.text()
    conferir(resposta.status == status, f"Swagger {metodo.upper()} esperava {status}, veio {resposta.status}: {texto}")
    bloco = op.locator(".live-responses-table .response").first
    await bloco.wait_for()
    await d.pausa(0.4)
    await bloco.evaluate("el => el.scrollIntoView({block: 'center', behavior: 'smooth'})")
    return texto


async def swagger_passo(d: Diretor, legenda: str, metodo: str, caminho: str, status: int,
                        params: dict | None = None, corpo: dict | None = None, fechar: bool = True) -> str:
    inicio = time.monotonic()
    await d.legenda(legenda, esperar=False)
    op = await swagger_abrir(d, metodo, caminho)
    texto = await swagger_executar(d, op, metodo, status, params, corpo)
    await d.pausa(max(leitura(legenda) - (time.monotonic() - inicio), 3.5) + 1.0)
    if fechar:
        await swagger_fechar(d, op)
    return texto


def get_json(url: str):
    with urllib.request.urlopen(url, timeout=5) as resp:
        return json.loads(resp.read().decode("utf-8"))


async def aguardar_usuarios(quantidade: int, limite: float = 20) -> dict:
    """Consulta o Locust até ele confirmar a quantidade de usuários (tempo real, sem atalhos)."""
    fim = time.monotonic() + limite
    estado = {}
    while time.monotonic() < fim:
        estado = await asyncio.to_thread(get_json, f"{LOCUST}/stats/requests")
        if estado.get("user_count") == quantidade:
            return estado
        await asyncio.sleep(0.5)
    raise Falha(f"Locust não chegou a {quantidade} usuários (está em {estado.get('user_count')})")


def python_step(display: str, **kw) -> Step:
    """Passo cujo comando exibido é exatamente o executado ("python" = interpretador do venv)."""
    return Step(display=display, argv=display.split(), **kw)


PYTEST_OPCOES = "--no-header --color=yes -p no:cacheprovider"


# --------------------------------------------------------------------------- capítulos
async def capitulo_0(d: Diretor):
    d.marca("Abertura")
    await d.slide("abertura")
    await d.slide("roteiro")


async def capitulo_1(d: Diretor):
    await d.secao_inicio(1)
    await d.slide("sistema")
    await d.slide("regras")
    await d.slide("tecnologias")

    if DEMO_DB.exists():
        DEMO_DB.unlink()
    d.marca("1. API iniciada ao vivo")
    await d.terminal(
        "API AgendaFácil",
        [python_step("python -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000",
                     env={"DATABASE_URL": "sqlite:///./demo-video.db"}, background=True,
                     ready=r"Uvicorn running on",
                     note="Sobe a API com um banco SQLite novo, só para esta demonstração")],
        "A API é iniciada com um banco novo. Os 5 serviços do catálogo são cadastrados "
        "automaticamente na primeira execução.")

    d.marca("1. Demonstração no Swagger")
    await d.ir(f"{API}/docs")
    await d.page.wait_for_selector(".opblock")
    await d.page.evaluate("document.body.style.zoom = '1.25'")
    await d.legenda("O <b>Swagger</b> é gerado pela própria API: um grupo por requisito (RF01 a RF05). "
                    "A seguir, cada funcionalidade é chamada de verdade.")

    texto = await swagger_passo(d, "<b>RF01 · Consultar serviços</b>: <code>GET /services</code> devolve os "
                                   "5 serviços com nome, descrição, preço e duração.",
                                "get", "/services", 200)
    conferir(len(json.loads(texto)) == 5, "esperava 5 serviços")

    texto = await swagger_passo(d, "<b>RF05 · Disponibilidade</b>: horários livres em 15/01/2030 para o "
                                   "serviço 1 (Corte de cabelo, 30 min). O horário das 10:00 está livre.",
                                "get", "/appointments/availability", 200,
                                params={"service_id": 1, "date": "2030-01-15"}, fechar=False)
    conferir("2030-01-15T10:00:00" in texto, "10:00 deveria estar livre")

    texto = await swagger_passo(d, "<b>RF02 · Realizar agendamento</b>: Maria Silva às 10:00 → "
                                   "<b>201 Created</b>, status ATIVO e término calculado às 10:30.",
                                "post", "/appointments", 201,
                                corpo={"client_name": "Maria Silva", "client_contact": "(11) 99999-0000",
                                       "service_id": 1, "start_at": "2030-01-15T10:00:00"}, fechar=False)
    conferir('"status":"ATIVO"' in texto.replace(" ", ""), "agendamento deveria estar ATIVO")

    await swagger_passo(d, "<b>RN04 · Conflito de horário</b>: João Souza pede 10:15, que cai dentro de "
                           "10:00–10:30 → <b>409 HORARIO_INDISPONIVEL</b>.",
                        "post", "/appointments", 409,
                        corpo={"client_name": "João Souza", "client_contact": "joao@email.com",
                               "service_id": 1, "start_at": "2030-01-15T10:15:00"}, fechar=False)
    await swagger_passo(d, "<b>RN01</b>: nome do cliente em branco → <b>422 DADOS_CLIENTE_OBRIGATORIOS</b>.",
                        "post", "/appointments", 422,
                        corpo={"client_name": "  ", "client_contact": "(11) 98888-7777",
                               "service_id": 1, "start_at": "2030-01-15T11:00:00"}, fechar=False)
    await swagger_passo(d, "<b>RN03</b>: data no passado (2020) → <b>422 DATA_PASSADA</b>.",
                        "post", "/appointments", 422,
                        corpo={"client_name": "Ana Lima", "client_contact": "(11) 97777-6666",
                               "service_id": 1, "start_at": "2020-01-15T10:00:00"})

    texto = await swagger_passo(d, "<b>RF03 · Consultar agendamentos</b>: só o agendamento válido foi gravado; "
                                   "os pedidos rejeitados não deixaram nenhum registro.",
                                "get", "/appointments", 200)
    conferir(len(json.loads(texto)) == 1, "deveria haver 1 agendamento")

    texto = await swagger_passo(d, "<b>RF04 · Cancelar</b>: <code>PATCH /appointments/1/cancel</code> → "
                                   "status CANCELADO, com a data do cancelamento.",
                                "patch", "/appointments/{appointment_id}/cancel", 200,
                                params={"appointment_id": 1}, fechar=False)
    conferir("CANCELADO" in texto, "deveria estar CANCELADO")
    await swagger_passo(d, "<b>RN05</b>: cancelar de novo o mesmo agendamento → "
                           "<b>409 AGENDAMENTO_JA_CANCELADO</b>.",
                        "patch", "/appointments/{appointment_id}/cancel", 409,
                        params={"appointment_id": 1})

    texto = await swagger_passo(d, "<b>RN06</b>: o cancelamento liberou o horário. As 10:00 voltaram para a "
                                   "lista de horários livres.",
                                "get", "/appointments/availability", 200,
                                params={"service_id": 1, "date": "2030-01-15"}, fechar=False)
    conferir("2030-01-15T10:00:00" in texto, "10:00 deveria ter voltado")


async def capitulo_2(d: Diretor):
    await d.secao_inicio(2)
    await d.slide("bdd-abordagem")
    d.marca("2. Cenários em Gherkin")
    await d.codigo("tests/bdd/features/agendamento.feature", "Gherkin em português", [
        (1, 9, "Arquivo <code>.feature</code>: a funcionalidade e o <b>Contexto</b>, que vale para todos os "
               "cenários (serviço Corte de cabelo, 30 minutos)."),
        (10, 16, "Cenário de <b>sucesso</b>: horário livre → agendamento confirmado, término às 10:30, e o "
                 "horário sai da lista de disponíveis."),
        (18, 24, "Cenário de <b>regra de negócio</b> (RN04): 10:15 cai dentro do agendamento das 10:00–10:30 "
                 "→ rejeitado com HTTP 409."),
        (26, 31, "Regra de negócio no limite: começar às 10:30, exatamente quando o anterior termina, é "
                 "permitido."),
        (33, 46, "Cenários de <b>falha</b>: um Esquema do Cenário com 5 exemplos (RN01, RN02, RN03 e RN08). "
                 "Nenhum agendamento pode ser gravado."),
    ])
    await d.codigo("tests/bdd/features/cancelamento.feature", "Gherkin em português", [
        (10, 16, "Cancelamento (RF04 e RN06): o status muda para CANCELADO e outro cliente consegue "
                 "agendar o mesmo horário."),
        (18, 29, "Falhas (RN05): não é possível cancelar duas vezes, nem cancelar um agendamento "
                 "inexistente (404)."),
    ])
    await d.codigo("tests/bdd/conftest.py", "definição dos passos", [
        (72, 75, "Cada frase vira uma função Python. O passo <b>Quando</b> envia um POST real para a API."),
        (118, 127, "Os passos <b>Então</b> conferem o código HTTP e o erro devolvido pela API."),
    ])

    d.marca("2. Execução dos testes BDD")
    sessao = await d.terminal(
        "Desafio 1 · BDD",
        [python_step(f"python -m pytest tests/bdd -v --gherkin-terminal-reporter {PYTEST_OPCOES}")],
        "Execução ao vivo de todos os cenários BDD.",
        depois="Resultado: <b>11 de 11</b> casos passaram (7 cenários; o Esquema do Cenário gera 5 casos).")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "11 passed" in resultado.output, "BDD deveria ter 11 passed")

    await d.ir(f"{STUDIO}/evid/bdd/relatorio.html")
    await d.page.wait_for_timeout(1200)
    await d.page.evaluate("document.body.style.zoom = '1.5'")
    await d.legenda("Evidência salva no repositório: relatório HTML em <code>evidencias/bdd/</code>, junto da "
                    "saída do terminal, do JUnit XML e do Cucumber JSON.")


async def capitulo_3(d: Diretor):
    await d.secao_inicio(3)
    await d.slide("fi-estrategia")
    await d.slide("fi-cenarios")
    d.marca("3. Código de um teste (FI-02)")
    await d.codigo("tests/fault_injection/test_fault_injection.py", "FI-02 · cancelamento", [
        (90, 98, "<b>FI-02</b>: falha ao gravar o cancelamento. O docstring registra o ponto de injeção, a "
                 "falha e o comportamento esperado."),
        (101, 103, "<b>Injeção</b>: <code>patch.object</code> troca o commit do repositório por uma função que "
                   "lança <code>OperationalError</code> (disk I/O error)."),
        (105, 106, "<b>Resposta</b>: tem de ser um 503 controlado, sem stack trace nem detalhes internos."),
        (108, 114, "<b>Consistência</b>, com novas requisições: continua ATIVO, sem data de cancelamento, e o "
                   "horário segue ocupado (409)."),
        (116, 120, "<b>Recuperação</b>: sem a falha, o mesmo cancelamento funciona e libera o horário."),
    ])

    d.marca("3. Execução dos testes de Fault Injection")
    sessao = await d.terminal(
        "Desafio 2 · Fault Injection",
        [python_step(f"python -m pytest tests/fault_injection -v {PYTEST_OPCOES}")],
        "Execução ao vivo dos 7 cenários de injeção de falhas.",
        depois="Resultado: <b>7 de 7</b> passaram, incluindo o FI-06 (lock real do arquivo SQLite) e o "
               "FI-07 (dois clientes simultâneos).")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "7 passed" in resultado.output, "FI deveria ter 7 passed")

    await d.slide("fi07-defeito")
    d.marca("3. FI-07: defeito reproduzido e corrigido")
    sessao = await d.terminal(
        "FI-07 sem a correção",
        [python_step(f"python -m pytest tests/fault_injection -k fi07 -p video.sem_correcao_fi07 "
                     f"--tb=short {PYTEST_OPCOES}",
                     note="Plugin de teste que desliga a correção só durante esta execução "
                          "(nenhum arquivo da aplicação é alterado)")],
        "Reproduzindo o defeito ao vivo: <b>sem a correção</b>, os dois clientes recebem 201 para o mesmo "
        "horário e o teste falha.")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 1 and "'Cliente A': 201, 'Cliente B': 201" in resultado.output,
             "FI-07 sem correção deveria mostrar dois 201")

    await d.codigo("app/database.py", "a correção", [
        (43, 65, "<b>Correção</b> (<code>app/database.py</code>): a aplicação passa a controlar o "
                 "<code>BEGIN</code> das transações do SQLite."),
    ])
    await d.codigo("app/repositories.py", "a correção", [
        (59, 66, "Escritas começam com <code>BEGIN IMMEDIATE</code>: o lock é reservado <b>antes</b> de "
                 "verificar o conflito."),
    ])
    await d.codigo("app/services.py", "a correção", [
        (72, 74, "Agendar e cancelar chamam <code>begin_write()</code> antes de qualquer leitura."),
    ])
    sessao = await d.terminal(
        "FI-07 com a correção",
        [python_step(f"python -m pytest tests/fault_injection -k fi07 -v {PYTEST_OPCOES}")],
        "Com a correção: um cliente recebe 201, o outro espera e recebe 409. O teste passa.")
    resultado = sessao.results[0]
    conferir(resultado.exit_code == 0 and "1 passed" in resultado.output, "FI-07 corrigido deveria passar")

    await d.slide("fi-analise")


async def capitulo_4(d: Diretor):
    await d.secao_inicio(4)
    await d.slide("perf-plano")
    d.marca("4. Scripts de carga")
    await d.codigo("performance/locustfile.py", "script do Locust", [
        (22, 23, "Usuário virtual do Locust, <b>sem pausa</b> entre as requisições."),
        (25, 40, "Cada requisição consulta a disponibilidade de um serviço sorteado. Resposta diferente de 200 "
                 "conta como <b>erro</b>."),
    ])
    await d.codigo("performance/run_experiments.py", "orquestra os experimentos", [
        (51, 70, "Os experimentos oficiais rodam por este script: recria o banco, sobe uma API nova e roda o "
                 "Locust por 1 minuto, com todos os usuários de uma vez."),
    ])

    d.marca("4. Demonstração ao vivo no Locust")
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
        "Preparando a demonstração: massa de dados, API na porta 8001 e Locust com interface web.")

    page = d.page
    await d.ir(f"{LOCUST}/")
    await page.wait_for_selector('input[name="userCount"]')
    await page.evaluate("document.body.style.zoom = '1.2'")
    await d.legenda("Demonstração <b>encurtada</b> do experimento A: <b>10 usuários</b> simultâneos.", esperar=False)
    await page.fill('input[name="userCount"]', "")
    await page.type('input[name="userCount"]', "10", delay=120)
    await page.fill('input[name="spawnRate"]', "")
    await page.type('input[name="spawnRate"]', "10", delay=120)
    await d.pausa(1.2)
    await page.click('button[type="submit"]')
    await d.pausa(9)
    await d.legenda("Estatísticas ao vivo: requisições, falhas, mediana, p95, média e RPS. "
                    "Agora o gráfico ao longo do tempo.", esperar=False)
    await d.pausa(6)
    await page.get_by_role("tab", name="Charts").click()
    await d.pausa(14)
    estado = await aguardar_usuarios(10)
    conferir(estado["fail_ratio"] == 0, "Locust A com falhas")

    await d.legenda("Subindo para <b>30 usuários</b> (experimento B): o RPS quase não sobe e o tempo de "
                    "resposta aumenta.", esperar=False)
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
    estado = await aguardar_usuarios(30)
    await d.pausa(24)
    estado = await asyncio.to_thread(get_json, f"{LOCUST}/stats/requests")
    conferir(estado["user_count"] == 30 and estado["fail_ratio"] == 0, "Locust B com falhas")

    await page.get_by_role("button", name=re.compile("stop", re.I)).click()
    await d.pausa(1.0)
    await page.get_by_role("tab", name="Statistics").click()
    await d.legenda("Teste parado, com <b>0% de falhas</b>. Aqui a gravação de tela disputa CPU com a API; "
                    "por isso os números oficiais vêm das execuções de 1 minuto, a seguir.")

    d.marca("4. Relatórios oficiais (1 minuto)")
    for nome, usuarios in (("A", 10), ("B", 30)):
        await d.ir(f"{STUDIO}/evid/desempenho/exp-{nome}.html")
        await page.wait_for_timeout(1500)
        await page.evaluate("document.body.style.zoom = '1.35'")
        await d.legenda(f"Relatório oficial do <b>experimento {nome}</b> ({usuarios} usuários, 1 minuto), gerado "
                        f"pelo Locust e salvo em <code>evidencias/desempenho/</code>.")
        await page.evaluate("""() => {
            const alvo = [...document.querySelectorAll('h1,h2,h3,h4,h5,h6,p,span,div')]
              .find(el => el.childElementCount === 0 && el.textContent.trim() === 'Charts');
            if (alvo) alvo.scrollIntoView({block: 'start', behavior: 'smooth'});
            else window.scrollBy({top: 900, behavior: 'smooth'});
        }""")
        await d.legenda("Gráficos da execução: requisições por segundo, tempos de resposta e número de usuários.",
                        segundos=7)

    d.marca("4. Métricas e comparação")
    await d.slide("perf-resultados")
    await d.slide("perf-analise")
    await d.slide("perf-melhorias")


async def capitulo_5(d: Diretor):
    await d.secao_inicio(5)
    await d.slide("conclusao")
    d.marca("Encerramento")
    await d.slide("encerramento", 7.0)


CAPITULOS = [capitulo_0, capitulo_1, capitulo_2, capitulo_3, capitulo_4, capitulo_5]


# --------------------------------------------------------------------------- execução
def segmento(numero: int) -> Path:
    return TAKES / "segmentos" / f"cap{numero}.mp4"


def duracao(arquivo: Path) -> float:
    saida = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                            str(arquivo)], capture_output=True, text=True, check=True).stdout
    return float(saida.strip())


async def gravar(capitulos: list[int], tentativas: int = 3):
    estudio.SLIDES.update(slides.build_slides(date.today()))
    servidor = uvicorn.Server(uvicorn.Config(estudio.app, host="127.0.0.1", port=8765,
                                             log_level="warning", lifespan="off"))
    tarefa = asyncio.create_task(servidor.serve())
    while not servidor.started:
        await asyncio.sleep(0.1)
    marcas_path = TAKES / "marcas.json"
    marcas = json.loads(marcas_path.read_text(encoding="utf-8")) if marcas_path.exists() else {}
    try:
        async with async_playwright() as p:
            navegador = await p.chromium.launch(channel="chrome", headless=True, args=["--hide-scrollbars"])
            contexto = await navegador.new_context(viewport={"width": 1920, "height": 1080},
                                                   device_scale_factor=1, locale="pt-BR")
            await contexto.add_init_script(LEGENDA_JS)
            for numero in capitulos:
                for tentativa in range(1, tentativas + 1):
                    page = await contexto.new_page()
                    page.set_default_timeout(30000)
                    await page.goto(f"{STUDIO}/blank")
                    pasta = TAKES / "quadros" / f"cap{numero}-t{tentativa}-{int(time.time())}"
                    gravador = Gravador(page, pasta)
                    diretor = Diretor(page)
                    await gravador.iniciar()
                    print(f"[capítulo {numero}] tentativa {tentativa}...", flush=True)
                    try:
                        await CAPITULOS[numero](diretor)
                        await gravador.parar()
                    except Exception as exc:  # noqa: BLE001
                        print(f"[capítulo {numero}] FALHOU: {exc!r}", flush=True)
                        try:
                            await page.screenshot(path=str(TAKES / f"falha-cap{numero}-t{tentativa}.png"))
                        except Exception:  # noqa: BLE001
                            pass
                        await gravador.parar()
                        estudio.kill_all()
                        await page.close()
                        shutil.rmtree(pasta, ignore_errors=True)
                        if tentativa == tentativas:
                            raise
                        continue
                    estudio.kill_all()
                    await page.close()
                    segundos = gravador.codificar(segmento(numero))
                    marcas[str(numero)] = [(rotulo, round(max(t - gravador.inicio, 0), 1))
                                   for rotulo, t in diretor.marcas]
                    marcas_path.write_text(json.dumps(marcas, ensure_ascii=False, indent=2), encoding="utf-8")
                    shutil.rmtree(pasta, ignore_errors=True)
                    print(f"[capítulo {numero}] ok: {segundos:.1f} s gravados, "
                          f"MP4 com {duracao(segmento(numero)):.1f} s", flush=True)
                    break
            await navegador.close()
    finally:
        estudio.kill_all()
        servidor.should_exit = True
        await tarefa
        for arquivo in (DEMO_DB, ROOT / "performance" / "demo-video-perf.db"):
            if arquivo.exists():
                arquivo.unlink()


def montar() -> Path:
    segmentos = [segmento(n) for n in range(len(CAPITULOS))]
    faltando = [s.name for s in segmentos if not s.exists()]
    if faltando:
        raise SystemExit(f"segmentos faltando: {faltando}")
    lista = TAKES / "segmentos.ffconcat"
    lista.write_text("ffconcat version 1.0\n" + "".join(f"file '{s.as_posix()}'\n" for s in segmentos),
                     encoding="utf-8")
    SAIDA.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lista), "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000",
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "32k", "-shortest",
                    "-movflags", "+faststart", str(SAIDA)], check=True)

    # capítulos do vídeo (para o README)
    marcas = json.loads((TAKES / "marcas.json").read_text(encoding="utf-8"))
    inicio, linhas = 0.0, []
    for numero, arquivo in enumerate(segmentos):
        for rotulo, t in marcas.get(str(numero), []):
            total = int(inicio + t)
            linhas.append(f"{total // 60:02d}:{total % 60:02d}  {rotulo}")
        inicio += duracao(arquivo)
    (TAKES / "capitulos.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8")
    print("\n".join(linhas))
    print(f"\nVídeo: {SAIDA} · {duracao(SAIDA) / 60:.1f} min · {SAIDA.stat().st_size / 1e6:.1f} MB")
    return SAIDA


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--capitulos", type=int, nargs="*", help="capítulos a gravar (0 a 5)")
    parser.add_argument("--montar", action="store_true", help="só junta os segmentos já gravados")
    args = parser.parse_args()
    TAKES.mkdir(parents=True, exist_ok=True)
    if not args.montar:
        capitulos = args.capitulos if args.capitulos else list(range(len(CAPITULOS)))
        asyncio.run(gravar(capitulos))
        if args.capitulos:
            return
    montar()


if __name__ == "__main__":
    main()
