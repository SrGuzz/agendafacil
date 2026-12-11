# AgendaFácil: Trabalho Final de Teste de Software

API REST para agendamento de serviços. Sobre ela foram aplicadas três técnicas
de teste: **BDD**, **Fault Injection** e **teste de desempenho**.

> **Autoria:** Albert Luis Pereira de Jesus (trabalho individual)
>
> **Vídeos demonstrativos** (sem narração, com legendas; capítulos abaixo): versão curta
> [`video/AgendaFacil-video-curto.mp4`](video/AgendaFacil-video-curto.mp4) (6 min 35 s, foco na execução)
> e versão completa [`video/AgendaFacil-video-demonstrativo.mp4`](video/AgendaFacil-video-demonstrativo.mp4)
> (15 min 24 s).

## Resumo

| Desafio | O que foi feito | Resultado |
|---|---|---|
| **1. BDD** | 7 cenários em Gherkin (português), executados como 11 casos com pytest-bdd: sucesso, falha e regras de negócio | 11/11 passando. Mutações na RN04 foram detectadas pelos cenários. |
| **2. Fault Injection** | 7 cenários automatizados: exceções no commit, na consulta e na verificação de conflito, erro inesperado após o INSERT, **lock real** do SQLite e **latência com concorrência** | 7/7 passando. **O FI-07 encontrou um defeito real** (agendamento duplicado sob concorrência), que foi corrigido com `BEGIN IMMEDIATE`. |
| **3. Desempenho** | Locust, `GET /appointments/availability`, A = 10 usuários e B = 30 usuários, 1 min cada, mais um experimento complementar C com 4 workers | A: 378 req/s, média 26 ms, p95 38 ms, 0% de erros. B: 410 req/s, média 73 ms, p95 97 ms, 0% de erros. C: 800 req/s. |

## Vídeo demonstrativo

Há duas versões. As duas cobrem os cinco itens pedidos no enunciado, são **sem narração** (as
explicações aparecem em cartões e legendas na tela) e mostram a API, o Swagger, os testes e o Locust
**executando de verdade**, gravados em 11/12/2026.

| Versão | Arquivo | Duração | Perfil |
|---|---|---|---|
| **Curta** | [`video/AgendaFacil-video-curto.mp4`](video/AgendaFacil-video-curto.mp4) | 6 min 35 s | foco na execução: cerca de 63% do tempo mostra o sistema e os testes rodando ou o código |
| **Completa** | [`video/AgendaFacil-video-demonstrativo.mp4`](video/AgendaFacil-video-demonstrativo.mp4) | 15 min 24 s | inclui slides de estratégia, análise e melhorias de cada desafio |

### Versão curta

| Tempo | Parte |
|---|---|
| 00:00 | Abertura |
| 00:12 | **1. Apresentação do sistema:** contexto, funcionalidades e tecnologias |
| 00:35 | API iniciada ao vivo e RF01 a RF05 executados no Swagger, com as regras de negócio |
| 02:07 | **2. BDD:** cenários em Gherkin |
| 02:31 | Execução ao vivo dos testes BDD (11 de 11) |
| 02:43 | **3. Fault Injection:** pontos de injeção e a injeção no código |
| 03:24 | Execução ao vivo dos testes de Fault Injection (7 de 7) |
| 03:39 | FI-07: defeito reproduzido ao vivo, correção e teste passando |
| 04:07 | Discussão dos resultados e melhorias |
| 04:25 | **4. Teste de desempenho:** Locust ao vivo com 10 e depois 30 usuários |
| 05:26 | Relatórios oficiais, métricas e comparação dos experimentos A e B |
| 06:06 | **5. Conclusão:** aprendizados, limitações e melhorias |

### Versão completa

| Tempo | Parte |
|---|---|
| 00:00 | Abertura |
| 00:50 | **1. Apresentação do sistema:** contexto, requisitos, regras e tecnologias |
| 02:22 | API iniciada ao vivo e demonstração de RF01 a RF05 no Swagger |
| 04:05 | **2. BDD:** cenários em Gherkin |
| 05:55 | Execução ao vivo dos testes BDD (11 de 11) |
| 06:17 | **3. Fault Injection:** pontos de injeção e código de um teste |
| 08:10 | Execução ao vivo dos testes de Fault Injection (7 de 7) |
| 09:01 | FI-07: defeito reproduzido ao vivo, correção e teste passando |
| 10:12 | **4. Teste de desempenho:** planejamento e scripts |
| 11:11 | Locust ao vivo com 10 e depois 30 usuários |
| 12:29 | Relatórios oficiais, métricas e comparação dos experimentos A e B |
| 14:39 | **5. Conclusão:** aprendizados, limitações e melhorias |

O checklist que liga cada item pedido no enunciado ao momento de cada vídeo, e as instruções para gerar
os vídeos de novo, estão em [docs/roteiro-video.md](docs/roteiro-video.md).

## Tecnologias

| Camada | Tecnologia |
|---|---|
| Backend | Python 3.12, FastAPI, Uvicorn |
| Persistência | SQLite em arquivo, via SQLAlchemy 2 |
| Testes automatizados | pytest |
| BDD | pytest-bdd, com Gherkin em português |
| Fault Injection | `unittest.mock`, lock real do SQLite e concorrência com threads |
| Teste de desempenho | Locust |
| Documentação da API | Swagger (OpenAPI), gerado pelo FastAPI em `/docs` |
| Relatórios | pytest-html, JUnit XML, Cucumber JSON, relatórios HTML do Locust |

## Estrutura do repositório

```
agendafacil/
├── app/                        Código-fonte da API
│   ├── main.py                 Rotas HTTP, tratamento de erros, create_app()
│   ├── services.py             Regras de negócio (RN01 a RN08) e transações
│   ├── repositories.py         Acesso a dados: ponto de injeção de falhas
│   ├── models.py, schemas.py   Entidades (SQLAlchemy) e contratos (Pydantic)
│   ├── database.py             Engine, sessões e controle de transação do SQLite
│   ├── errors.py, seed.py      Erros de domínio e serviços pré-cadastrados
├── tests/
│   ├── conftest.py             Banco temporário por teste e relógio fixo
│   ├── bdd/features/*.feature  Cenários BDD (Desafio 1)
│   ├── bdd/conftest.py         Definição dos passos Dado / Quando / Então
│   └── fault_injection/        Testes de injeção de falhas (Desafio 2)
├── performance/                Scripts de carga (Desafio 3)
│   ├── locustfile.py           Usuário virtual do Locust
│   ├── seed_perf.py            Massa de dados idêntica para cada experimento
│   └── run_experiments.py      Orquestra os experimentos A, B (e C)
├── docs/                       Documentação de cada desafio e do vídeo
├── evidencias/                 Saídas e relatórios das execuções reais
├── video/                      Vídeos demonstrativos (MP4) e o gerador automatizado
├── requirements.txt, pytest.ini
└── Dockerfile, docker-compose.yml (opcionais)
```

## Documentação

- [Funcionalidades, regras de negócio e decisões de projeto](docs/requisitos-e-regras.md)
- [Desafio 1: BDD](docs/desafio1-bdd.md)
- [Desafio 2: Fault Injection](docs/desafio2-fault-injection.md)
- [Desafio 3: Teste de desempenho](docs/desafio3-desempenho.md)
- [Vídeos demonstrativos: capítulos, checklist do enunciado e como foram gerados](docs/roteiro-video.md)

## Instalação

Pré-requisito: **Python 3.12** (3.11 ou mais recente deve funcionar).

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

No Linux ou macOS, ative com `source .venv/bin/activate`.

> **Windows:** se o `pip` acusar `No module named ...` ou erro de caminho
> longo, mova o projeto para um caminho curto (por exemplo `C:\projetos\agendafacil`).
> O Windows limita caminhos a 260 caracteres.

## Executar a API

```powershell
uvicorn app.main:create_app --factory --port 8000
```

- Swagger: <http://localhost:8000/docs>
- O banco `agendafacil.db` é criado na pasta atual, com 5 serviços pré-cadastrados.
- Para usar outro arquivo de banco, defina `DATABASE_URL`, por exemplo
  `$env:DATABASE_URL="sqlite:///./outro.db"`.

Exemplos em PowerShell (com a API rodando):

```powershell
Invoke-RestMethod http://localhost:8000/services
```

```powershell
Invoke-RestMethod -Method Post http://localhost:8000/appointments -ContentType "application/json" -Body '{"client_name":"Maria Silva","client_contact":"(11) 99999-0000","service_id":1,"start_at":"2030-01-15T10:00:00"}'
```

```powershell
Invoke-RestMethod "http://localhost:8000/appointments/availability?service_id=1&date=2030-01-15"
```

```powershell
Invoke-RestMethod -Method Patch http://localhost:8000/appointments/1/cancel
```

### Endpoints

| Método | Endpoint | Requisito |
|---|---|---|
| GET | `/services` | RF01 |
| POST | `/appointments` | RF02 |
| GET | `/appointments?status=ATIVO&date=2030-01-15` | RF03 |
| GET | `/appointments/{id}` | RF03 |
| PATCH | `/appointments/{id}/cancel` | RF04 |
| GET | `/appointments/availability?service_id=1&date=2030-01-15` | RF05 |

## Executar os testes

Todos os testes (BDD e Fault Injection, 18 casos, cerca de 4 s):

```powershell
python -m pytest -v
```

Só o Desafio 1 (BDD), com a saída em formato Gherkin:

```powershell
python -m pytest tests/bdd -v --gherkin-terminal-reporter
```

Só o Desafio 2 (Fault Injection):

```powershell
python -m pytest tests/fault_injection -v
```

Para gerar os relatórios de evidência (HTML, JUnit e Cucumber JSON):

```powershell
python -m pytest tests/bdd --html=evidencias/bdd/relatorio.html --self-contained-html --junitxml=evidencias/bdd/junit.xml --cucumberjson=evidencias/bdd/cucumber.json
```

```powershell
python -m pytest tests/fault_injection --html=evidencias/fault-injection/relatorio.html --self-contained-html --junitxml=evidencias/fault-injection/junit.xml
```

Os testes **não** precisam da API rodando: cada teste sobe a aplicação em
memória, com um banco SQLite temporário próprio.

## Executar o teste de desempenho

O script recria o banco, sobe a API na porta 8001, roda o Locust e grava tudo em
`evidencias/desempenho/`. Não é preciso deixar a API rodando antes.

Experimentos A (10 usuários) e B (30 usuários), cerca de 2,5 minutos:

```powershell
python performance/run_experiments.py
```

Experimento complementar C (30 usuários, 4 workers):

```powershell
python performance/run_experiments.py --complementar
```

Ensaio rápido, por exemplo para o vídeo:

```powershell
python performance/run_experiments.py --duration 15s --out ensaio-desempenho
```

Também dá para usar a interface web do Locust, com a API já rodando na porta 8000:

```powershell
locust -f performance/locustfile.py --host http://localhost:8000
```

Depois, abra <http://localhost:8089>.

## Docker (opcional)

```powershell
docker compose up --build
```

A API fica em <http://localhost:8000/docs>, e o banco fica no volume `agenda-data`.

> O Dockerfile segue o padrão oficial da imagem `python:3.12-slim`, mas **não foi
> validado** no ambiente em que o trabalho foi desenvolvido (Docker Desktop
> parado). A execução recomendada e validada é a com o ambiente virtual Python.

## Evidências

| Pasta | Conteúdo |
|---|---|
| `evidencias/bdd/` | Saída do terminal, relatório HTML, Cucumber JSON e JUnit dos cenários BDD |
| `evidencias/fault-injection/` | Saída antes e depois da correção do FI-07, relatório HTML, JUnit e log de erros da API durante as falhas |
| `evidencias/desempenho/` | Relatórios HTML do Locust (A, B, C), CSVs de métricas e série temporal, logs e resultados consolidados |
