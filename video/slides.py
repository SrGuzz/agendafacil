"""Conteúdo dos slides do vídeo demonstrativo.

Os números de desempenho são lidos de evidencias/desempenho/*.json (mesma fonte
dos documentos), para que o vídeo nunca divirja das evidências.
"""
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PERF = ROOT / "evidencias" / "desempenho"
AUTORIA = "Albert Luis Pereira de Jesus"  # trabalho individual

SECOES = [
    ("Apresentação do sistema", "Contexto do AgendaFácil, funcionalidades escolhidas, tecnologias e a API "
                                "funcionando ao vivo no Swagger."),
    ("BDD", "Cenários escritos em Gherkin, em português, e a execução automatizada deles."),
    ("Fault Injection", "Onde as falhas são injetadas, a execução dos testes e o defeito real que eles encontraram."),
    ("Teste de desempenho", "Experimentos com 10 e 30 usuários simultâneos, métricas coletadas e comparação."),
    ("Conclusão", "Principais aprendizados, limitações identificadas e melhorias propostas."),
]


def br(value: float, casas: int = 1) -> str:
    return f"{value:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def variacao(a: float, b: float) -> str:
    return f"{(b - a) / a * 100:+.0f}%" if a else "-"


def rodape(secao: int | None) -> str:
    direita = f"{secao} · {SECOES[secao - 1][0]}" if secao else ""
    return (f"<div class='foot'><span>AgendaFácil · Trabalho Final de Teste de Software</span>"
            f"<span>{direita}</span></div>")


def slide(conteudo: str, secao: int | None = None, extra_style: str = "") -> str:
    return f"<div class='slide' style='{extra_style}'>{conteudo}</div>{rodape(secao)}"


def compacto(conteudo: str, secao: int | None = None, zoom: float = 1.25) -> str:
    """Slide da versão curta: pouco texto, ampliado para ficar legível também no celular."""
    return slide(f"<div style='zoom:{zoom}'>{conteudo}</div>", secao)


def build_slides(data_gravacao: date) -> dict[str, str]:
    perf = json.loads((PERF / "resultados.json").read_text(encoding="utf-8"))
    a, b = perf["experimentos"]
    c = json.loads((PERF / "resultados-complementar.json").read_text(encoding="utf-8"))
    hoje = data_gravacao.strftime("%d/%m/%Y")

    s: dict[str, str] = {}

    # ------------------------------------------------------------------ abertura
    s["abertura"] = slide(f"""
      <div style="margin-top:96px">
        <div class="kicker">Trabalho Final · Teste de Software</div>
        <h1 style="font-size:120px;margin-bottom:24px">AgendaFácil</h1>
        <p style="font-size:42px;color:var(--muted);max-width:1500px">API REST de agendamento de serviços,
          avaliada com <b>BDD</b>, <b>Fault Injection</b> e <b>Teste de Desempenho</b>.</p>
        <p style="font-size:40px;margin-top:34px">Trabalho individual de <b>{AUTORIA}</b></p>
        <div class="card" style="margin-top:46px;max-width:1500px;border-color:#2f6b47">
          <p style="font-size:31px;margin:0">Vídeo <b>sem narração</b>: as explicações aparecem em cartões e
          legendas na tela. A API, os testes e a carga aparecem <b>executando de verdade</b>, gravados
          nesta máquina em {hoje}.</p>
        </div>
      </div>""")

    itens = "".join(
        f"<tr><td style='width:90px'><span class='tag t-ok'>{i}</span></td><td><b>{t}</b><br>"
        f"<span class='muted' style='font-size:25px'>{d}</span></td></tr>"
        for i, (t, d) in enumerate(SECOES, start=1))
    s["roteiro"] = slide(f"""
      <div class="kicker">Roteiro</div>
      <h1>O que este vídeo mostra</h1>
      <table style="font-size:31px">{itens}</table>""")

    for i, (titulo, sub) in enumerate(SECOES, start=1):
        s[f"sec{i}"] = (f"<div class='section'><div class='num'>{i}</div><div class='tit'>{titulo}</div>"
                        f"<div class='sub'>{sub}</div></div>{rodape(None)}")

    # ------------------------------------------------------------------ 1. sistema
    s["sistema"] = slide("""
      <div class="kicker">Contexto</div>
      <h1>O que é o AgendaFácil</h1>
      <p>Sistema simplificado para agendar serviços (corte, barba, manicure, massagem e coloração),
         exposto como <b>API REST</b> e com os dados gravados em <b>SQLite</b>.
         O escopo cobre <b>todos os 5 requisitos</b> do catálogo:</p>
      <table style="margin-top:14px">
        <tr><th>Requisito</th><th>Funcionalidade</th><th>Endpoint</th></tr>
        <tr><td><b>RF01</b></td><td>Consultar serviços (nome, descrição, preço e duração)</td><td><code>GET /services</code></td></tr>
        <tr><td><b>RF02</b></td><td>Realizar agendamento</td><td><code>POST /appointments</code></td></tr>
        <tr><td><b>RF03</b></td><td>Consultar agendamentos</td><td><code>GET /appointments</code> · <code>/appointments/{id}</code></td></tr>
        <tr><td><b>RF04</b></td><td>Cancelar agendamento</td><td><code>PATCH /appointments/{id}/cancel</code></td></tr>
        <tr><td><b>RF05</b></td><td>Verificar disponibilidade de horários</td><td><code>GET /appointments/availability</code></td></tr>
      </table>""", 1)

    s["regras"] = slide("""
      <div class="kicker">Regras de negócio</div>
      <h1>Regras aplicadas pela API</h1>
      <table>
        <tr><th>Regra</th><th>Descrição</th><th>Se violada</th></tr>
        <tr><td><b>RN01</b></td><td>Nome e contato do cliente são obrigatórios</td><td><code>422</code></td></tr>
        <tr><td><b>RN02</b></td><td>Só serviços cadastrados podem ser agendados</td><td><code>422</code></td></tr>
        <tr><td><b>RN03</b></td><td>Nada de datas ou horários no passado</td><td><code>422</code></td></tr>
        <tr><td><b>RN04</b></td><td>Sem sobreposição entre agendamentos ativos, considerando a duração</td><td><code>409</code></td></tr>
        <tr><td><b>RN05</b></td><td>Só cancela agendamento que existe e ainda está ativo</td><td><code>404 / 409</code></td></tr>
        <tr><td><b>RN06</b></td><td>Cancelar libera o horário</td><td>-</td></tr>
        <tr><td><b>RN07</b></td><td>Só confirma após todas as validações, numa transação única com rollback</td><td><code>503 / 500</code></td></tr>
        <tr><td><b>RN08</b></td><td><span class="muted">(regra complementar)</span> atendimento entre 08:00 e 18:00</td><td><code>422</code></td></tr>
      </table>""", 1)

    s["tecnologias"] = slide("""
      <div class="kicker">Tecnologias e arquitetura</div>
      <h1>Como o sistema foi construído</h1>
      <div class="grid2">
        <table>
          <tr><td class="muted">Backend</td><td><b>Python 3.12 · FastAPI</b></td></tr>
          <tr><td class="muted">Persistência</td><td><b>SQLite · SQLAlchemy 2</b></td></tr>
          <tr><td class="muted">Testes</td><td><b>pytest</b></td></tr>
          <tr><td class="muted">BDD</td><td><b>pytest-bdd</b> (Gherkin em português)</td></tr>
          <tr><td class="muted">Fault Injection</td><td><b>unittest.mock</b>, lock real, threads</td></tr>
          <tr><td class="muted">Desempenho</td><td><b>Locust</b></td></tr>
          <tr><td class="muted">Documentação</td><td><b>Swagger</b> (OpenAPI)</td></tr>
        </table>
        <div>
          <div class="flow" style="flex-direction:column;align-items:stretch;gap:12px">
            <div class="box">Cliente HTTP (Swagger, testes, Locust)</div><div class="arrow" style="text-align:center">↓</div>
            <div class="box"><b>Rotas</b> · <code>main.py</code></div><div class="arrow" style="text-align:center">↓</div>
            <div class="box"><b>Regras de negócio</b> · <code>services.py</code></div><div class="arrow" style="text-align:center">↓</div>
            <div class="box" style="border-color:#f59e0b"><b>Repositórios</b> · <code>repositories.py</code><br>
              <span style="font-size:22px;color:#f59e0b">ponto onde os testes injetam falhas</span></div>
            <div class="arrow" style="text-align:center">↓</div>
            <div class="box"><b>SQLite</b> (arquivo)</div>
          </div>
        </div>
      </div>""", 1)

    # ------------------------------------------------------------------ 2. BDD
    s["bdd-abordagem"] = slide("""
      <div class="kicker">Desafio 1 · BDD</div>
      <h1>Comportamento especificado e executado</h1>
      <div class="grid2" style="grid-template-columns:.9fr 1.1fr">
        <ul>
          <li>Cenários em <b>Gherkin, em português</b>: Dado / Quando / Então</li>
          <li><b>pytest-bdd</b> liga cada passo a uma função Python</li>
          <li>Os passos usam a API <b>só por HTTP</b>, como um cliente</li>
          <li>Banco novo por cenário e relógio fixo: execução <b>repetível</b></li>
        </ul>
        <table style="font-size:25px">
          <tr><th>Cenário</th><th>Tipo</th></tr>
          <tr><td>Agendamento realizado com sucesso</td><td><span class="tag t-ok">Sucesso</span></td></tr>
          <tr><td>Impedir agendamento em horário ocupado</td><td><span class="tag t-rule">Regra RN04</span></td></tr>
          <tr><td>Começar exatamente quando o anterior termina</td><td><span class="tag t-rule">Regra RN04</span></td></tr>
          <tr><td>Rejeitar dados inválidos (5 exemplos)</td><td><span class="tag t-bad">Falha</span> RN01 RN02 RN03 RN08</td></tr>
          <tr><td>Cancelar libera o horário</td><td><span class="tag t-ok">Sucesso</span> RN06</td></tr>
          <tr><td>Cancelar agendamento já cancelado</td><td><span class="tag t-bad">Falha</span> RN05</td></tr>
          <tr><td>Cancelar agendamento inexistente</td><td><span class="tag t-bad">Falha</span> RN05</td></tr>
        </table>
      </div>
      <p class="muted" style="margin-top:26px;font-size:28px">7 cenários escritos, executados como 11 casos de teste.</p>""", 2)

    # ------------------------------------------------------------------ 3. Fault Injection
    s["fi-estrategia"] = slide("""
      <div class="kicker">Desafio 2 · Fault Injection</div>
      <h1>Onde e como as falhas entram</h1>
      <div class="grid2">
        <div class="card"><h2>Pontos de injeção</h2><ul>
          <li>Fronteira com o banco: métodos dos <b>repositórios</b> e o <b>commit</b> da transação</li>
          <li><b>Lock real</b> no arquivo SQLite, aberto por outra conexão (sem mock)</li>
          <li><b>Lentidão</b> no banco com <b>dois clientes simultâneos</b></li></ul></div>
        <div class="card"><h2>O que cada teste verifica</h2><ul>
          <li><b>Resposta</b>: 503 ou 500 controlado, sem detalhes internos</li>
          <li><b>Consistência</b> dos dados depois da falha, com novas requisições</li>
          <li><b>Recuperação</b>: uma nova tentativa funciona</li></ul></div>
      </div>
      <p style="margin-top:30px;font-size:29px" class="muted">Mecanismo da aplicação: cada operação roda numa
         transação única; qualquer erro provoca <b>rollback</b> antes da resposta.</p>""", 3)

    s["fi-cenarios"] = slide("""
      <div class="kicker">Desafio 2 · Fault Injection</div>
      <h1>Os 7 cenários automatizados</h1>
      <table style="font-size:25px">
        <tr><th>ID</th><th>Funcionalidade</th><th>Falha injetada</th><th>Comportamento esperado</th></tr>
        <tr><td><b>FI-01</b></td><td>RF02 Agendar</td><td>erro no commit ("database is locked")</td><td>503, nada gravado, horário livre</td></tr>
        <tr><td><b>FI-02</b></td><td>RF04 Cancelar</td><td>erro ao gravar o status ("disk I/O error")</td><td>503, continua ATIVO e ocupado</td></tr>
        <tr><td><b>FI-03</b></td><td>RF05 · RN04</td><td>erro na verificação de conflito</td><td>503, não confirma (fail-closed)</td></tr>
        <tr><td><b>FI-04</b></td><td>RF01 Serviços</td><td>banco indisponível na leitura</td><td>503 amigável e recuperação</td></tr>
        <tr><td><b>FI-05</b></td><td>RF02 Agendar</td><td>bug depois do INSERT (RuntimeError)</td><td>500 genérico, INSERT desfeito</td></tr>
        <tr><td><b>FI-06</b></td><td>RF02 Agendar</td><td>lock real por outra conexão</td><td>503 em cerca de 1 s, nada gravado</td></tr>
        <tr><td><b>FI-07</b></td><td>RF02 · RN04</td><td>lentidão + 2 clientes no mesmo horário</td><td>um 201 e um 409</td></tr>
      </table>""", 3)

    s["fi07-defeito"] = slide("""
      <div class="kicker">Desafio 2 · FI-07</div>
      <h1>A injeção de falhas encontrou um defeito real</h1>
      <div class="grid2" style="grid-template-columns:1.05fr .95fr">
        <div class="card">
          <h2>O que acontecia</h2>
          <table style="font-size:25px">
            <tr><th>Cliente A</th><th>Cliente B</th></tr>
            <tr><td>verifica 10:00: <span class="ok">livre</span></td><td></td></tr>
            <tr><td class="muted">(banco lento)</td><td>verifica 10:00: <span class="ok">livre</span></td></tr>
            <tr><td>grava → <b>201</b></td><td></td></tr>
            <tr><td></td><td>grava → <b>201</b></td></tr>
          </table>
          <p style="font-size:27px;margin-top:18px"><span class="bad">Dois agendamentos ativos às 10:00</span>,
             violando a RN04.</p>
        </div>
        <div>
          <p style="font-size:29px"><b>Causa:</b> verificar e gravar não eram atômicos (<i>check-then-act</i>).
             O driver do SQLite só abria a transação no INSERT.</p>
          <p style="font-size:29px"><b>Por que ninguém via:</b> sem a lentidão injetada, a janela dura
             microssegundos; os testes funcionais não pegavam.</p>
          <p style="font-size:29px"><b>Correção:</b> escritas começam com <code>BEGIN IMMEDIATE</code>, que reserva
             o lock antes da verificação. O segundo cliente espera e recebe <b>409</b>.</p>
        </div>
      </div>""", 3)

    s["fi-analise"] = slide("""
      <div class="kicker">Desafio 2 · Análise</div>
      <h1>Resultados e melhorias</h1>
      <div class="grid2">
        <div class="card"><h2>Comportamento observado</h2><ul>
          <li><b>7 de 7</b> cenários passando</li>
          <li>Nenhum dado parcial gravado; regras preservadas durante e depois das falhas</li>
          <li>Erros 503 e 500 controlados, sem stack trace</li>
          <li>A API se recupera sozinha quando a falha some</li>
          <li>FI-07: defeito de concorrência <b>encontrado e corrigido</b></li></ul></div>
        <div class="card"><h2>Melhorias propostas</h2><ul>
          <li>Retry automático para falhas transitórias e <code>Retry-After</code></li>
          <li><code>Idempotency-Key</code> no POST de agendamento</li>
          <li>Timeout de lock menor e modo WAL no SQLite</li>
          <li>Em PostgreSQL: <i>exclusion constraint</i> contra sobreposição</li>
          <li>Health check que testa o banco; <code>request_id</code> nos erros</li></ul></div>
      </div>""", 3)

    # ------------------------------------------------------------------ 4. desempenho
    s["perf-plano"] = slide(f"""
      <div class="kicker">Desafio 3 · Teste de desempenho</div>
      <h1>Planejamento dos experimentos</h1>
      <table>
        <tr><td class="muted" style="width:330px">Ferramenta</td><td><b>Locust</b> (relatórios CSV e HTML)</td></tr>
        <tr><td class="muted">Endpoint</td><td><code>GET /appointments/availability</code> (RF05), a leitura mais custosa</td></tr>
        <tr><td class="muted">Perfil de carga</td><td>usuários sem pausa entre requisições, todos iniciados juntos</td></tr>
        <tr><td class="muted">Massa de dados</td><td>banco recriado a cada experimento, com os mesmos {a['agendamentos_na_base']} agendamentos</td></tr>
        <tr><td class="muted">Servidor</td><td>instância nova do uvicorn, 1 worker</td></tr>
        <tr><td class="muted">Experimentos</td><td><b>A</b>: {a['usuarios']} usuários · 1 minuto &nbsp;&nbsp; <b>B</b>: {b['usuarios']} usuários · 1 minuto</td></tr>
        <tr><td class="muted">Métricas</td><td>tempo médio, <b>p95</b>, requisições por segundo (<b>RPS</b>) e <b>taxa de erros</b></td></tr>
      </table>""", 4)

    def linha(rot, chave, casas=1, sufixo="", destaque=False):
        va, vb = a[chave], b[chave]
        st = " style='background:rgba(56,189,248,.07)'" if destaque else ""
        return (f"<tr{st}><td>{'<b>' + rot + '</b>' if destaque else rot}</td>"
                f"<td class='num'>{br(va, casas)}{sufixo}</td><td class='num'>{br(vb, casas)}{sufixo}</td>"
                f"<td class='num'>{variacao(va, vb)}</td></tr>")

    s["perf-resultados"] = slide(f"""
      <div class="kicker">Desafio 3 · Resultados oficiais (1 minuto cada)</div>
      <h1>Experimento A × Experimento B</h1>
      <table style="font-size:31px">
        <tr><th>Métrica</th><th class="num">A · {a['usuarios']} usuários</th><th class="num">B · {b['usuarios']} usuários</th><th class="num">Variação</th></tr>
        {linha('Requisições totais', 'requisicoes', 0)}
        {linha('Tempo médio de resposta', 'tempo_medio_ms', 1, ' ms', True)}
        {linha('Percentil 95 (p95)', 'p95_ms', 0, ' ms', True)}
        {linha('Percentil 99 (p99)', 'p99_ms', 0, ' ms')}
        {linha('Requisições por segundo (RPS)', 'rps', 1, '', True)}
        <tr style='background:rgba(56,189,248,.07)'><td><b>Taxa de erros</b></td><td class='num'>{br(a['taxa_erros_pct'], 0)}%</td>
            <td class='num'>{br(b['taxa_erros_pct'], 0)}%</td><td class='num'>igual</td></tr>
      </table>
      <p class="muted" style="margin-top:22px;font-size:25px">Fonte: evidencias/desempenho/resultados.json ·
         executados em {a['inicio'][8:10]}/{a['inicio'][5:7]}/{a['inicio'][:4]}</p>""", 4)

    little_a = a["rps"] * a["tempo_medio_ms"] / 1000
    little_b = b["rps"] * b["tempo_medio_ms"] / 1000
    s["perf-analise"] = slide(f"""
      <div class="kicker">Desafio 3 · Comparação</div>
      <h1>O que mudou de 10 para 30 usuários</h1>
      <ul>
        <li><b>Vazão quase igual:</b> {br(a['rps'])} → {br(b['rps'])} req/s ({variacao(a['rps'], b['rps'])}).
            Com 10 usuários a API já estava perto do limite, cerca de 400 req/s.</li>
        <li><b>Tempo de resposta triplicou:</b> média {br(a['tempo_medio_ms'])} → {br(b['tempo_medio_ms'])} ms;
            p95 {br(a['p95_ms'], 0)} → {br(b['p95_ms'], 0)} ms.</li>
        <li><b>Lei de Little</b> (usuários ≈ vazão × tempo): {br(a['rps'])} × {br(a['tempo_medio_ms'] / 1000, 3)} s ≈ {br(little_a)}
            e {br(b['rps'])} × {br(b['tempo_medio_ms'] / 1000, 3)} s ≈ {br(little_b)}. O tempo extra é <b>fila</b>.</li>
        <li><b>0% de erros</b> e sem piora ao longo do minuto: degradação suave, sem falhas.</li>
        <li><b>Limitação:</b> um único processo Python atende as requisições em série (GIL).</li>
      </ul>""", 4)

    s["perf-melhorias"] = slide(f"""
      <div class="kicker">Desafio 3 · Melhorias</div>
      <h1>Validando a melhoria proposta</h1>
      <div class="grid2">
        <div class="card"><h2>Experimento complementar C</h2>
          <p>{c['usuarios']} usuários, 1 minuto, <b>{c['workers_uvicorn']} workers</b> do uvicorn:</p><ul>
          <li>RPS: {br(b['rps'])} → <b>{br(c['rps'])}</b> ({variacao(b['rps'], c['rps'])})</li>
          <li>Tempo médio: {br(b['tempo_medio_ms'])} → <b>{br(c['tempo_medio_ms'])} ms</b></li>
          <li>Na 2ª metade, o próprio Locust saturou a CPU (alerta registrado no log)</li></ul></div>
        <div class="card"><h2>Propostas de melhoria</h2><ul>
          <li>Mais workers ou réplicas (validado no experimento C)</li>
          <li>Cache da disponibilidade, invalidado ao agendar ou cancelar</li>
          <li>Consultas mais enxutas e JSON mais rápido</li>
          <li>PostgreSQL com pool para carga de escrita</li>
          <li>Locust distribuído e limite de p95 no CI</li></ul></div>
      </div>""", 4)

    # ------------------------------------------------------------------ 5. conclusão
    s["conclusao"] = slide("""
      <div class="kicker">Conclusão</div>
      <h1>Aprendizados, limitações e melhorias</h1>
      <div class="grid3">
        <div class="card"><h2>Aprendizados</h2><ul>
          <li>BDD transforma requisitos em especificação executável</li>
          <li>Fault Injection achou um defeito de concorrência invisível aos testes funcionais</li>
          <li>O teste de carga mostrou o limite de uma instância e onde está o gargalo</li></ul></div>
        <div class="card"><h2>Limitações</h2><ul>
          <li>SQLite aceita um escritor por vez</li>
          <li>Gerador de carga na mesma máquina da API</li>
          <li>Uma execução por experimento</li>
          <li>Sem autenticação e sem interface gráfica (fora do escopo)</li></ul></div>
        <div class="card"><h2>Melhorias</h2><ul>
          <li>PostgreSQL com <i>exclusion constraint</i></li>
          <li>Mais workers e cache da disponibilidade</li>
          <li>Retry, idempotência e health check com o banco</li>
          <li>Testes de carga com escrita, rodando no CI</li></ul></div>
      </div>""", 5)

    s["encerramento"] = slide("""
      <div style="margin-top:200px;text-align:center">
        <h1 style="font-size:110px">Obrigado!</h1>
        <p style="font-size:38px;color:var(--muted)">Código, documentação, testes e evidências:</p>
        <p style="font-size:52px;margin-top:10px"><b>github.com/SrGuzz/agendafacil</b></p>
      </div>""")
    # ------------------------------------------------------------------ versão curta
    # Slides compactos do roteiro curto (video/gravar_video_curto.py): pouco texto, porque o
    # tempo de tela vai para a API, os testes e o Locust executando.
    s["curto-abertura"] = slide(f"""
      <div style="margin-top:150px">
        <div class="kicker">Trabalho Final · Teste de Software</div>
        <h1 style="font-size:120px;margin-bottom:24px">AgendaFácil</h1>
        <p style="font-size:44px;color:var(--muted)">Versão curta: o sistema e os testes <b>executando ao vivo</b>.</p>
        <p style="font-size:40px;margin-top:34px">Trabalho individual de <b>{AUTORIA}</b></p>
        <p class="muted" style="font-size:30px;margin-top:44px">Sem narração, com legendas. Gravado em {hoje}.</p>
      </div>""")

    for i, (titulo, _) in enumerate(SECOES, start=1):
        s[f"curto-sec{i}"] = (f"<div class='section'><div class='num'>{i}</div><div class='tit'>{titulo}</div>"
                              f"</div>{rodape(None)}")

    s["curto-sistema"] = compacto("""
      <div class="kicker">1 · Apresentação do sistema</div>
      <h1>AgendaFácil: agendamento de serviços</h1>
      <p class="muted" style="font-size:30px">Salão fictício: API REST, dados em SQLite e 8 regras de negócio.</p>
      <div class="grid2" style="grid-template-columns:1.35fr .65fr;gap:40px;margin-top:10px">
        <table style="font-size:27px">
          <tr><td><b>RF01</b></td><td>Consultar serviços</td><td><code>GET /services</code></td></tr>
          <tr><td><b>RF02</b></td><td>Realizar agendamento</td><td><code>POST /appointments</code></td></tr>
          <tr><td><b>RF03</b></td><td>Consultar agendamentos</td><td><code>GET /appointments</code></td></tr>
          <tr><td><b>RF04</b></td><td>Cancelar agendamento</td><td><code>PATCH /appointments/{id}/cancel</code></td></tr>
          <tr><td><b>RF05</b></td><td>Verificar disponibilidade</td><td><code>GET /appointments/availability</code></td></tr>
        </table>
        <div class="card"><h2>Tecnologias</h2><ul>
          <li>Python · FastAPI</li><li>SQLAlchemy · SQLite</li><li>pytest · pytest-bdd</li>
          <li>Locust</li><li>Swagger</li></ul></div>
      </div>""", 1, zoom=1.2)

    s["curto-fi"] = compacto("""
      <div class="kicker">3 · Fault Injection</div>
      <h1>Pontos de injeção e os 7 cenários</h1>
      <div class="grid2" style="grid-template-columns:.9fr 1.1fr;gap:40px">
        <div class="card"><h2>Onde a falha entra</h2><ul>
          <li><b>Repositórios</b> e <b>commit</b> (mock)</li>
          <li><b>Lock real</b> no arquivo SQLite</li>
          <li><b>Lentidão</b> com 2 clientes ao mesmo tempo</li></ul>
          <p style="margin-top:22px">Cada teste confere a resposta, os dados e a recuperação.</p></div>
        <table style="font-size:27px">
          <tr><td><b>FI-01</b></td><td>commit falha ao agendar</td></tr>
          <tr><td><b>FI-02</b></td><td>commit falha ao cancelar</td></tr>
          <tr><td><b>FI-03</b></td><td>erro ao checar conflito</td></tr>
          <tr><td><b>FI-04</b></td><td>banco fora do ar na leitura</td></tr>
          <tr><td><b>FI-05</b></td><td>erro depois do INSERT</td></tr>
          <tr><td><b>FI-06</b></td><td>lock real do SQLite</td></tr>
          <tr><td><b>FI-07</b></td><td>lentidão + 2 clientes</td></tr>
        </table>
      </div>""", 3)

    s["curto-fi-resultado"] = compacto("""
      <div class="kicker">3 · Fault Injection · discussão</div>
      <h1>O que os testes mostraram</h1>
      <div class="grid2">
        <div class="card"><h2>Resultados</h2><ul>
          <li><b>7 de 7</b> cenários passando</li>
          <li>Nenhum dado parcial gravado (<b>rollback</b>)</li>
          <li>Erros 503 e 500 sem detalhes internos</li>
          <li><b>FI-07</b>: defeito real encontrado e corrigido</li></ul></div>
        <div class="card"><h2>Melhorias propostas</h2><ul>
          <li>Retry e <code>Idempotency-Key</code> no agendamento</li>
          <li>PostgreSQL com <i>exclusion constraint</i></li>
          <li>Health check que testa o banco</li></ul></div>
      </div>""", 3, zoom=1.3)

    s["curto-perf"] = compacto(f"""
      <div class="kicker">4 · Resultados oficiais · 1 minuto cada</div>
      <h1>Experimento A × Experimento B</h1>
      <table style="font-size:31px">
        <tr><th>Métrica</th><th class="num">A · {a['usuarios']} usuários</th><th class="num">B · {b['usuarios']} usuários</th><th class="num">Variação</th></tr>
        {linha('Tempo médio de resposta', 'tempo_medio_ms', 1, ' ms', True)}
        {linha('Percentil 95 (p95)', 'p95_ms', 0, ' ms', True)}
        {linha('Requisições por segundo (RPS)', 'rps', 1, '', True)}
        <tr style='background:rgba(56,189,248,.07)'><td><b>Taxa de erros</b></td><td class='num'>{br(a['taxa_erros_pct'], 0)}%</td>
            <td class='num'>{br(b['taxa_erros_pct'], 0)}%</td><td class='num'>igual</td></tr>
      </table>
      <p style="margin-top:34px;font-size:31px"><b>RPS quase igual</b> e <b>tempo de resposta quase triplicado</b>:
         com 10 usuários a API já estava perto do limite, e o excedente vira fila.</p>""", 4)

    s["curto-conclusao"] = compacto("""
      <div class="kicker">5 · Conclusão</div>
      <h1>Aprendizados, limitações e melhorias</h1>
      <div class="grid3">
        <div class="card"><h2>Aprendizados</h2><ul>
          <li>BDD transforma requisito em teste executável</li>
          <li>Fault Injection achou um defeito real</li>
          <li>A carga mostrou o limite de uma instância</li></ul></div>
        <div class="card"><h2>Limitações</h2><ul>
          <li>SQLite: um escritor por vez</li>
          <li>Carga gerada na mesma máquina</li>
          <li>Uma execução por experimento</li></ul></div>
        <div class="card"><h2>Melhorias</h2><ul>
          <li>PostgreSQL com <i>exclusion constraint</i></li>
          <li>Mais workers e cache (com 4 workers o RPS quase dobrou)</li>
          <li>Retry e idempotência</li></ul></div>
      </div>""", 5, zoom=1.2)
    return s
