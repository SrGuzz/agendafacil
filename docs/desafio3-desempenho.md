# Desafio 3: Teste de desempenho

## Planejamento

| Item | Escolha | Justificativa |
|---|---|---|
| Ferramenta | **Locust 2.48** em modo headless | Escrita em Python, como o resto do projeto. Gera CSV (métricas e série temporal) e relatório HTML com gráficos. |
| Endpoint | `GET /appointments/availability?service_id={1..5}&date=2030-01-15` (RF05) | É a leitura mais custosa da API: busca o serviço, consulta os agendamentos ativos do dia e calcula a grade de horários. Um POST foi descartado de propósito: as respostas `409` legítimas (horário ocupado) contaminariam a taxa de erros. |
| Perfil de carga | Cada usuário virtual dispara requisições em sequência, **sem tempo de espera** (como VUs do k6 sem `sleep`). Todos começam juntos (*spawn rate* = nº de usuários). | Os 10 ou 30 usuários ficam ativos durante o minuto inteiro, e a diferença entre A e B mostra o limite de vazão da aplicação. |
| Massa de dados | Banco **recriado** antes de cada experimento (`performance/seed_perf.py`, semente fixa): 5 serviços e 374 agendamentos em cerca de 60 dias úteis | Garante condições equivalentes entre A e B. |
| Servidor | Nova instância do `uvicorn` a cada experimento, 1 worker, sem `--reload` e sem log de acesso | A e B partem do mesmo estado, sem cache aquecido. |
| Ambiente | Windows 11, Intel 22 núcleos lógicos, Python 3.12.5. Gerador de carga e API na **mesma máquina**. | Veja as limitações abaixo. |

Scripts:

- `performance/locustfile.py`: o comportamento do usuário virtual;
- `performance/seed_perf.py`: a massa de dados;
- `performance/run_experiments.py`: orquestra tudo (cria o banco, sobe a API,
  roda o Locust, derruba a API e extrai as métricas).

## Resultados

Experimentos obrigatórios, de 1 minuto cada, executados em 11/12/2026:

| Métrica | **A**: 10 usuários | **B**: 30 usuários | Variação B vs A |
|---|---:|---:|---:|
| Requisições totais | 22.490 | 24.361 | +8,3% |
| **Tempo médio de resposta** | **26,1 ms** | **72,9 ms** | **+179%** |
| Mediana | 26 ms | 71 ms | +173% |
| **Percentil 95 (p95)** | **38 ms** | **97 ms** | **+155%** |
| Percentil 99 | 48 ms | 110 ms | +129% |
| Máximo | 268 ms | 357 ms | +34% |
| **Requisições por segundo (RPS)** | **378,5** | **410,3** | **+8,4%** |
| **Taxa de erros** | **0%** | **0%** | igual |

Fonte: `evidencias/desempenho/resultados.md` e `resultados.json`, extraídos de
`exp-A_stats.csv` e `exp-B_stats.csv`.

Evolução ao longo do minuto (amostras a cada 10 s, de `exp-*_stats_history.csv`):

| Momento | A: RPS | A: p95 | B: RPS | B: p95 |
|---|---:|---:|---:|---:|
| 10 s | 379 | 37 ms | 394 | 92 ms |
| 20 s | 417 | 34 ms | 419 | 93 ms |
| 30 s | 389 | 37 ms | 411 | 96 ms |
| 40 s | 370 | 39 ms | 426 | 93 ms |
| 50 s | 353 | 39 ms | 412 | 96 ms |

## Análise

1. **A vazão não acompanhou a carga.** Triplicar os usuários (10 → 30) aumentou
   o RPS só em 8%, de cerca de 380 para cerca de 410 req/s. Ou seja, **já com 10
   usuários a instância estava perto do limite de vazão**, em torno de 400 req/s
   neste hardware.
2. **O tempo de resposta cresceu na mesma proporção dos usuários.** A média
   passou de 26 para 73 ms (cerca de 2,8 vezes) e o p95 de 38 para 97 ms. É o
   comportamento previsto pela Lei de Little para um sistema saturado
   (usuários ≈ vazão × tempo de resposta):
   - A: 378,5 req/s × 0,0261 s ≈ **9,9 usuários**;
   - B: 410,3 req/s × 0,0729 s ≈ **29,9 usuários**.

   O servidor processa cerca de 400 requisições por segundo, então o tempo
   extra de B é **tempo de fila**. Cada requisição não ficou mais lenta; ela só
   esperou mais para ser atendida.
3. **Sem erros e sem degradação relevante ao longo do tempo.** A taxa de erros
   foi 0% nos dois experimentos. Em A, o RPS oscilou entre 353 e 417 req/s, com
   uma leve queda nos últimos segundos, e o p95 ficou entre 34 e 39 ms. Em B, o
   RPS ficou entre 394 e 426 req/s e o p95 entre 92 e 96 ms. Não há crescimento
   contínuo da latência nem erros que indiquem vazamento de memória ou
   esgotamento de conexões ou de locks. A aplicação **degradou de forma suave**
   (mais latência) em vez de falhar.
4. **Limitação identificada:** a API roda num único processo Python, e o GIL
   faz o processamento de CPU de todas as requisições acontecer em série.
   Somado ao custo de serialização JSON e do ORM por requisição, isso limita uma
   instância a cerca de 400 req/s. Para este sistema o número é confortável (um
   estabelecimento real não recebe 400 consultas por segundo), mas define o teto
   de escala vertical de uma instância.

### Experimento complementar C: validando a melhoria proposta

Para testar a hipótese do item 4, o experimento B foi repetido com a **mesma
carga (30 usuários, 1 minuto, mesma massa)** e **4 workers** do uvicorn:
`python performance/run_experiments.py --complementar`.

| Métrica | B: 30 usuários, 1 worker | **C: 30 usuários, 4 workers** | Variação C vs B |
|---|---:|---:|---:|
| RPS | 410,3 | **800,1** | **+95%** |
| Tempo médio | 72,9 ms | **35,4 ms** | **−51%** |
| Mediana | 71 ms | **21 ms** | −70% |
| p95 | 97 ms | 89 ms | −8% |
| p99 | 110 ms | 230 ms | +109% |
| Máximo | 357 ms | 1.684 ms | +371% |
| Taxa de erros | 0% | 0% | igual |

Na média do minuto, a vazão **dobrou** e o tempo médio caiu pela metade, o que
confirma que o gargalo em A e B era o processo único da API. A série temporal
(`exp-C_stats_history.csv`) mostra mais um detalhe:

| Trecho do experimento C | RPS | p95 | p99 |
|---|---:|---:|---:|
| 3 s a 30 s | cerca de 960 a 1.010 | 53 a 66 ms | 67 a 83 ms |
| 31 s a 60 s | caiu até cerca de 630 | subiu até 160 ms | subiu até cerca de 500 ms |

Exatamente aos 30 s (08:28:01) o Locust registrou no log
`CPU usage above 90%! This may constrain your throughput and may even give
inconsistent response time measurements` (`exp-C-locust.log`). Ou seja, com 4
workers a API ficou tão rápida que **o gargalo passou para o gerador de carga**:
um único processo do Locust, na mesma máquina, não conseguiu mais disparar e
medir requisições no mesmo ritmo. Por isso a cauda (p99 e máximo) da segunda
metade não é confiável e o ganho real dos 4 workers é **pelo menos** o
observado (até cerca de 2,5 vezes na primeira metade).

Esse aviso **não** apareceu em A nem em B (`exp-A-locust.log`, `exp-B-locust.log`),
o que reforça que, nos experimentos obrigatórios, o limite medido era da API e
não do Locust.

Fonte: `evidencias/desempenho/resultados-complementar.json`, `exp-C.html`.

## Limitações do experimento

- **Gerador de carga e API na mesma máquina:** disputam CPU, o que pode
  subestimar a vazão. Isso aconteceu de fato no experimento C (alerta de CPU do
  Locust). Para cargas maiores, o Locust deve rodar em modo distribuído
  (`--processes`) ou em outra máquina.
- **Uma execução por experimento:** a diferença de +8% de RPS entre A e B está
  dentro da variação esperada entre execuções (um ensaio curto de A, de 8 s,
  chegou a cerca de 480 req/s). Por isso a conclusão se apoia no que é
  inequívoco: a vazão **não** triplicou e a latência **triplicou**. Para
  comparar vazões com precisão, cada experimento deveria ser repetido 3 a 5
  vezes, informando a média e o desvio.
- **Medição de laboratório:** sem latência de rede real; os tempos medidos são
  essencialmente tempo de processamento mais fila.
- **SQLite:** adequado para o escopo do trabalho, mas permite um único escritor
  por vez. Um teste de carga com escritas (POST) mostraria contenção de lock bem
  antes da leitura.

## Propostas de melhoria

1. **Mais processos (escala horizontal):** `uvicorn --workers N` ou várias
   réplicas atrás de um balanceador. **Validado no experimento C: +95% de
   vazão na média do minuto, até cerca de 2,5 vezes enquanto o gerador de carga
   não estava saturado.**
2. **Cache da disponibilidade:** a resposta de `/availability` muda só quando
   um agendamento do dia é criado ou cancelado. Um cache em memória ou Redis,
   invalidado nesses eventos, evitaria a consulta ao banco na maioria das
   requisições.
3. **Reduzir o custo por requisição:** consultar só as colunas necessárias
   (`start_at`, `end_at`) em vez de carregar entidades completas do ORM, e usar
   um serializador JSON mais rápido (`orjson`).
4. **Trocar SQLite por PostgreSQL** com pool de conexões, principalmente se o
   próximo passo for testar carga de escrita.
5. **Índice composto já existente:** `(status, start_at)` atende à consulta de
   conflitos. Com volumes maiores, vale conferir o plano de execução
   (`EXPLAIN QUERY PLAN`).
6. **Monitoramento contínuo:** rodar o mesmo script no CI com um limite (por
   exemplo, p95 < 100 ms com 30 usuários) para detectar regressões de
   desempenho.

## Como reproduzir

```powershell
python performance/run_experiments.py                 # experimentos A e B (cerca de 2,5 min)
python performance/run_experiments.py --complementar  # experimento C (cerca de 1 min)
python performance/run_experiments.py --duration 15s --out ensaio-desempenho  # ensaio rápido, sem tocar nas evidências
```

Os números variam de uma máquina para outra. O que deve se repetir é o
**comportamento**: vazão estável, latência proporcional ao número de usuários e
nenhum erro.

## Evidências

Ficam em `evidencias/desempenho/`:

| Arquivo | Conteúdo |
|---|---|
| `exp-A.html`, `exp-B.html`, `exp-C.html` | Relatórios do Locust com gráficos de RPS, tempos e usuários |
| `exp-*_stats.csv` | Métricas finais por endpoint (média, percentis, RPS, falhas) |
| `exp-*_stats_history.csv` | Série temporal, uma linha por segundo |
| `exp-*_failures.csv`, `exp-*_exceptions.csv` | Falhas e exceções (vazios: 0 erros) |
| `exp-*-locust.log`, `exp-*-servidor.log` | Saída do Locust e do servidor |
| `resultados.md`, `resultados.json`, `resultados-complementar.json` | Métricas consolidadas |
| `execucao-completa.txt`, `execucao-complementar.txt` | Saída do script orquestrador |
