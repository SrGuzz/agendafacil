"""Estúdio de gravação do vídeo demonstrativo (usado só para produzir o vídeo).

Servidor web local que o navegador gravado visita:
- /slide/{id}  cartões e slides de cada parte do vídeo;
- /code        arquivos do projeto com destaque de sintaxe;
- /term/{sid}  terminal que EXECUTA comandos reais do projeto e mostra a saída
               ao vivo. O comando exibido é exatamente o executado; "python" é o
               interpretador do ambiente virtual do projeto.
- /evid/...    arquivos de evidencias/ (relatórios HTML já gerados).
"""
import asyncio
import codecs
import html
import json
import os
import re
import subprocess
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_for_filename

ROOT = Path(__file__).resolve().parents[1]
FONT_UI = '"Segoe UI", "Inter", system-ui, sans-serif'
FONT_MONO = '"Cascadia Mono", "Cascadia Code", Consolas, "Courier New", monospace'

# --------------------------------------------------------------------------- estilo base
BASE_CSS = f"""
:root {{ --bg:#0b1220; --panel:#121b2f; --line:#24324f; --fg:#e8eef8; --muted:#9fb0c9;
        --green:#22c55e; --blue:#38bdf8; --amber:#f59e0b; --red:#f87171; --violet:#a78bfa; }}
* {{ box-sizing:border-box; }}
html, body {{ margin:0; width:1920px; height:1080px; overflow:hidden; }}
body {{ background:radial-gradient(1400px 800px at 10% 0%, #15243f 0%, #0b1220 62%);
        color:var(--fg); font-family:{FONT_UI}; }}
@keyframes entra {{ from {{ opacity:0; transform:translateY(14px); }} to {{ opacity:1; transform:none; }} }}
"""

SLIDE_CSS = BASE_CSS + f"""
.slide {{ height:1080px; padding:78px 120px 150px; display:flex; flex-direction:column;
          animation:entra .6s ease both; }}
.kicker {{ color:var(--blue); font-size:25px; font-weight:700; letter-spacing:4px;
           text-transform:uppercase; margin-bottom:14px; }}
h1 {{ font-size:62px; line-height:1.1; margin:0 0 30px; font-weight:750; letter-spacing:-.5px; }}
h2 {{ font-size:36px; margin:0 0 16px; color:var(--blue); font-weight:650; }}
p, li {{ font-size:33px; line-height:1.42; }}
p {{ margin:0 0 18px; }}
ul {{ margin:0; padding-left:38px; }} li {{ margin:0 0 12px; }}
li::marker {{ color:var(--green); }}
b, strong {{ color:#fff; }}
.muted {{ color:var(--muted); }}
.ok {{ color:var(--green); font-weight:700; }} .bad {{ color:var(--red); font-weight:700; }}
.warn {{ color:var(--amber); font-weight:700; }}
code, .mono {{ font-family:{FONT_MONO}; font-size:.9em; color:#c7d2fe; }}
table {{ border-collapse:collapse; width:100%; font-size:28px; }}
th, td {{ padding:13px 18px; border-bottom:1px solid var(--line); text-align:left; vertical-align:top; }}
th {{ color:var(--muted); font-weight:650; font-size:24px; text-transform:uppercase; letter-spacing:1px; }}
td.num, th.num {{ text-align:right; font-variant-numeric:tabular-nums; }}
.grid2 {{ display:grid; grid-template-columns:1fr 1fr; gap:46px; }}
.grid3 {{ display:grid; grid-template-columns:1fr 1fr 1fr; gap:34px; }}
.card {{ background:rgba(18,27,47,.88); border:1px solid var(--line); border-radius:22px; padding:30px 34px; }}
.card h2 {{ font-size:32px; }}
.card li, .card p {{ font-size:28px; }}
.tag {{ display:inline-block; padding:3px 14px; border-radius:999px; font-size:22px; font-weight:700; }}
.t-ok {{ background:rgba(34,197,94,.16); color:var(--green); }}
.t-bad {{ background:rgba(248,113,113,.16); color:var(--red); }}
.t-rule {{ background:rgba(56,189,248,.16); color:var(--blue); }}
.foot {{ position:absolute; left:120px; right:120px; bottom:46px; display:flex; justify-content:space-between;
         color:#6f81a0; font-size:22px; }}
.section {{ height:1080px; display:flex; flex-direction:column; justify-content:center; padding:0 160px;
            animation:entra .7s ease both; }}
.section .num {{ font-size:180px; font-weight:800; color:var(--green); line-height:1; }}
.section .tit {{ font-size:86px; font-weight:750; margin:18px 0 26px; }}
.section .sub {{ font-size:36px; color:var(--muted); max-width:1500px; line-height:1.4; }}
.flow {{ display:flex; align-items:center; gap:22px; font-size:28px; }}
.flow .box {{ background:#13213b; border:1px solid #2c4066; border-radius:16px; padding:18px 24px; text-align:center; }}
.flow .arrow {{ color:var(--green); font-size:40px; }}
"""


def page(title: str, body: str, css: str = SLIDE_CSS, script: str = "") -> HTMLResponse:
    return HTMLResponse(
        f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
        f"<style>{css}</style></head><body>{body}<script>{script}</script></body></html>")


# --------------------------------------------------------------------------- slides
SLIDES: dict[str, str] = {}  # id -> HTML (preenchido por cenas.py)


def plain_words(fragment: str) -> int:
    text = re.sub(r"<[^>]+>", " ", fragment)
    return len(re.findall(r"\w+", text))


# --------------------------------------------------------------------------- terminal
@dataclass
class Step:
    display: str                     # comando como aparece na tela (igual ao executado)
    argv: list[str]                  # comando executado ("python" -> sys.executable)
    env: dict[str, str] = field(default_factory=dict)
    background: bool = False         # servidor: continua rodando depois de ficar pronto
    ready: str | None = None         # regex que indica "pronto" (para background)
    ready_url: str | None = None     # URL que responde 200 quando o processo está pronto
    note: str = ""                   # comentário exibido acima do comando


@dataclass
class StepResult:
    exit_code: int | None
    output: str
    seconds: float


class Session:
    def __init__(self, title: str, steps: list[Step]):
        self.id = uuid.uuid4().hex[:10]
        self.title = title
        self.steps = steps
        self.events: list[dict] = []
        self.cond = asyncio.Condition()
        self.started = False
        self.done = asyncio.Event()
        self.results: list[StepResult] = []
        self.procs: list[asyncio.subprocess.Process] = []
        self.started_at: datetime | None = None

    async def emit(self, event: dict):
        async with self.cond:
            self.events.append(event)
            self.cond.notify_all()

    async def run(self):
        self.started_at = datetime.now()
        await self.emit({"type": "start", "at": self.started_at.strftime("%d/%m/%Y %H:%M:%S")})
        try:
            for index, step in enumerate(self.steps):
                await self._run_step(index, step)
        except Exception as exc:  # noqa: BLE001 - erro do estúdio, não do projeto
            await self.emit({"type": "out", "text": f"\n[estúdio] erro: {exc}\n"})
        finally:
            await self.emit({"type": "done"})
            self.done.set()

    async def _run_step(self, index: int, step: Step):
        env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1",
               "PYTHONUNBUFFERED": "1", "COLUMNS": "136", **step.env}
        argv = [sys.executable if a == "python" else a for a in step.argv]
        await self.emit({"type": "cmd", "index": index, "display": step.display,
                         "env": step.env, "note": step.note})
        started = time.perf_counter()
        proc = await asyncio.create_subprocess_exec(
            *argv, cwd=ROOT, env=env, stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)
        self.procs.append(proc)
        decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
        output: list[str] = []
        ready = asyncio.Event()

        async def pump():
            while True:
                chunk = await proc.stdout.read(4096)
                if not chunk:
                    break
                text = decoder.decode(chunk)
                if text:
                    output.append(text)
                    await self.emit({"type": "out", "text": text})
                    if step.ready and re.search(step.ready, "".join(output)):
                        ready.set()
            rest = decoder.decode(b"", final=True)
            if rest:
                output.append(rest)
                await self.emit({"type": "out", "text": rest})

        pump_task = asyncio.create_task(pump())
        if step.background and step.ready_url:
            asyncio.create_task(self._poll_url(step.ready_url, ready))
        if step.background:
            waiter = asyncio.create_task(ready.wait())
            ended = asyncio.create_task(proc.wait())
            await asyncio.wait({waiter, ended}, timeout=60, return_when=asyncio.FIRST_COMPLETED)
            if not ready.is_set():
                raise RuntimeError(f"processo não ficou pronto: {step.display}")
            seconds = time.perf_counter() - started
            self.results.append(StepResult(None, "".join(output), seconds))
            await self.emit({"type": "ready", "index": index, "secs": round(seconds, 1)})
        else:
            code = await proc.wait()
            await pump_task
            seconds = time.perf_counter() - started
            self.results.append(StepResult(code, "".join(output), seconds))
            await self.emit({"type": "exit", "index": index, "code": code, "secs": round(seconds, 1)})

    @staticmethod
    async def _poll_url(url: str, ready: asyncio.Event):
        import urllib.request

        def ok() -> bool:
            try:
                with urllib.request.urlopen(url, timeout=1) as resp:
                    return resp.status == 200
            except OSError:
                return False

        for _ in range(240):
            if await asyncio.to_thread(ok):
                ready.set()
                return
            await asyncio.sleep(0.25)

    def kill(self):
        for proc in self.procs:
            if proc.returncode is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                               capture_output=True, check=False)


SESSIONS: dict[str, Session] = {}


def new_session(title: str, steps: list[Step]) -> Session:
    session = Session(title, steps)
    SESSIONS[session.id] = session
    return session


def kill_all():
    for session in SESSIONS.values():
        session.kill()


TERM_CSS = BASE_CSS + f"""
body {{ background:#0a0f1c; }}
.win {{ position:absolute; inset:34px 40px 150px; background:#0d1424; border:1px solid #263553;
        border-radius:18px; overflow:hidden; display:flex; flex-direction:column;
        box-shadow:0 30px 80px rgba(0,0,0,.45); }}
.bar {{ display:flex; align-items:center; gap:14px; padding:16px 24px; background:#111b30;
        border-bottom:1px solid #263553; font-size:22px; color:#9fb0c9; }}
.dot {{ width:15px; height:15px; border-radius:50%; }}
.bar .t {{ margin-left:12px; color:#e8eef8; font-weight:650; }}
.bar .r {{ margin-left:auto; }}
#out {{ flex:1; overflow:hidden; padding:20px 28px; font-family:{FONT_MONO}; font-size:21px;
        line-height:1.42; white-space:pre-wrap; word-break:break-word; color:#d6deeb; }}
.cmd {{ color:#7dd3fc; font-weight:700; }}
.cmd::before {{ content:"> "; color:#22c55e; }}
.env {{ color:#fbbf24; }}
.note {{ color:#8b9bb8; font-style:italic; }}
.st-ok {{ color:#22c55e; font-weight:700; }} .st-bad {{ color:#f87171; font-weight:700; }}
.st-run {{ color:#fbbf24; font-weight:700; }}
.a-b {{ font-weight:700; }}
.a-30 {{ color:#6b7280; }} .a-31,.a-91 {{ color:#f87171; }} .a-32,.a-92 {{ color:#4ade80; }}
.a-33,.a-93 {{ color:#facc15; }} .a-34,.a-94 {{ color:#60a5fa; }} .a-35,.a-95 {{ color:#c084fc; }}
.a-36,.a-96 {{ color:#22d3ee; }} .a-37,.a-97 {{ color:#f3f4f6; }} .a-90 {{ color:#94a3b8; }}
"""

TERM_JS = r"""
const out = document.getElementById('out');
const clock = document.getElementById('clock');
let carry = '', state = {fg:null, bold:false};
function esc(s){ return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;'); }
function addHTML(h){ out.insertAdjacentHTML('beforeend', h); out.scrollTop = out.scrollHeight; }
function ansi(text){
  text = carry + text; carry = '';
  const cut = text.lastIndexOf('\x1b');
  if (cut >= 0 && !/m/.test(text.slice(cut))) { carry = text.slice(cut); text = text.slice(0, cut); }
  const re = /\x1b\[([0-9;]*)m/g; let last = 0, m, html = '';
  const span = s => { if(!s) return ''; const c = [];
    if (state.fg) c.push('a-'+state.fg); if (state.bold) c.push('a-b');
    return c.length ? `<span class="${c.join(' ')}">${esc(s)}</span>` : esc(s); };
  while ((m = re.exec(text))) {
    html += span(text.slice(last, m.index)); last = re.lastIndex;
    for (const p of (m[1] || '0').split(';').map(Number)) {
      if (p === 0) state = {fg:null, bold:false}; else if (p === 1) state.bold = true;
      else if (p === 22) state.bold = false; else if (p === 39) state.fg = null;
      else if ((p>=30&&p<=37)||(p>=90&&p<=97)) state.fg = p;
    }
  }
  html += span(text.slice(last)); addHTML(html);
}
const es = new EventSource(location.pathname + '/stream');
es.onmessage = (e) => {
  const ev = JSON.parse(e.data);
  if (ev.type === 'start') clock.textContent = 'execução real · iniciada em ' + ev.at;
  else if (ev.type === 'cmd') {
    let h = (out.childNodes.length ? '\n' : '');
    if (ev.note) h += `<span class="note"># ${esc(ev.note)}</span>\n`;
    for (const [k,v] of Object.entries(ev.env||{})) h += `<span class="env">${esc(k)}=${esc(v)}</span>\n`;
    h += `<span class="cmd">${esc(ev.display)}</span>\n`; addHTML(h); state = {fg:null, bold:false};
  } else if (ev.type === 'out') ansi(ev.text);
  else if (ev.type === 'exit') {
    const ok = ev.code === 0;
    addHTML(`\n<span class="${ok?'st-ok':'st-bad'}">${ok?'✔':'✖'} processo encerrado · código de saída ${ev.code} · ${String(ev.secs).replace('.',',')} s</span>\n`);
  } else if (ev.type === 'ready')
    addHTML(`<span class="st-run">● servidor em execução (pronto em ${String(ev.secs).replace('.',',')} s)</span>\n`);
  else if (ev.type === 'done') { es.close(); document.body.dataset.done = '1'; }
};
"""

CODE_CSS = BASE_CSS + f"""
body {{ background:#0a0f1c; }}
.win {{ position:absolute; inset:34px 40px 150px; background:#0d1117; border:1px solid #263553;
        border-radius:18px; overflow:hidden; display:flex; flex-direction:column;
        box-shadow:0 30px 80px rgba(0,0,0,.45); }}
.bar {{ display:flex; align-items:center; gap:16px; padding:16px 26px; background:#111b30;
        border-bottom:1px solid #263553; font-size:23px; color:#9fb0c9; }}
.bar .f {{ color:#e8eef8; font-family:{FONT_MONO}; font-weight:600; }}
.bar .r {{ margin-left:auto; color:#7dd3fc; }}
#code {{ flex:1; overflow:hidden; position:relative; }}
.highlight {{ margin:0; }}
.highlight pre {{ margin:0; padding:18px 0 400px; font-family:{FONT_MONO}; font-size:23px; line-height:1.5;
                 background:transparent !important; }}
.highlight pre > span[id^="L-"] {{ display:block; padding:0 28px 0 0; transition:background .35s, opacity .35s; }}
.ln {{ display:inline-block; width:74px; text-align:right; padding-right:22px; color:#4b5a75; user-select:none; }}
.dim span[id^="L-"] {{ opacity:.35; }}
.dim span[id^="L-"].hl {{ opacity:1; background:rgba(56,189,248,.10); box-shadow:inset 5px 0 0 #38bdf8; }}
"""

CODE_JS = r"""
const box = document.getElementById('code');
function lines(){ return [...document.querySelectorAll('span[id^="L-"]')]; }
window.__focus = (a, b) => {
  const ls = lines(); box.classList.add('dim');
  ls.forEach((el, i) => el.classList.toggle('hl', i+1 >= a && i+1 <= b));
  const first = ls[a-1]; if (!first) return;
  const target = Math.max(0, first.offsetTop - 120);
  box.scrollTo({top: target, behavior: 'smooth'});
};
window.__clear = () => { box.classList.remove('dim'); lines().forEach(el => el.classList.remove('hl')); };
window.__top = (line) => { const el = lines()[line-1]; if (el) box.scrollTo({top: Math.max(0, el.offsetTop-30), behavior:'smooth'}); };
"""


def render_code(rel_path: str) -> tuple[str, int]:
    path = (ROOT / rel_path).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise HTTPException(404)
    source = path.read_text(encoding="utf-8")
    lexer = get_lexer_for_filename(path.name, source)
    formatter = HtmlFormatter(style="github-dark", linespans="L", nowrap=False, cssclass="highlight")
    body = highlight(source, lexer, formatter)
    # números de linha como prefixo de cada linha (mantém o id L-n do pygments)
    counter = iter(range(1, 100000))
    body = re.sub(r'(<span id="L-\d+">)', lambda m: f'{m.group(1)}<span class="ln">{next(counter)}</span>', body)
    css = formatter.get_style_defs(".highlight")
    return f"<style>{css}</style>{body}", source.count("\n") + 1


# --------------------------------------------------------------------------- app
app = FastAPI()
app.mount("/evid", StaticFiles(directory=ROOT / "evidencias", html=True), name="evid")


@app.get("/blank")
def blank():
    return page("AgendaFácil", "")


@app.get("/slide/{slide_id}")
def get_slide(slide_id: str):
    if slide_id not in SLIDES:
        raise HTTPException(404)
    return page(slide_id, SLIDES[slide_id])


@app.get("/code")
def get_code(f: str, t: str = ""):
    code_html, total = render_code(f)
    body = (f"<div class='win'><div class='bar'><span class='f'>{html.escape(f)}</span>"
            f"<span class='r'>{html.escape(t)}</span></div><div id='code'>{code_html}</div></div>")
    return page(f, body, CODE_CSS, CODE_JS)


@app.get("/term/{sid}")
def get_term(sid: str):
    session = SESSIONS.get(sid)
    if not session:
        raise HTTPException(404)
    body = ("<div class='win'><div class='bar'><span class='dot' style='background:#f87171'></span>"
            "<span class='dot' style='background:#fbbf24'></span><span class='dot' style='background:#4ade80'></span>"
            f"<span class='t'>Terminal · {html.escape(session.title)}</span><span class='r' id='clock'></span></div>"
            "<div id='out'></div></div>")
    return page(session.title, body, TERM_CSS, TERM_JS)


@app.get("/term/{sid}/stream")
async def term_stream(sid: str):
    session = SESSIONS.get(sid)
    if not session:
        raise HTTPException(404)
    if not session.started:
        session.started = True
        asyncio.create_task(session.run())

    async def gen():
        sent = 0
        while True:
            async with session.cond:
                while sent >= len(session.events):
                    await session.cond.wait()
                batch = session.events[sent:]
                sent = len(session.events)
            for event in batch:
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
            if any(e["type"] == "done" for e in batch):
                return

    return StreamingResponse(gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
