# Funcionalidades, regras de negócio e decisões de projeto

## Funcionalidades implementadas

Todos os cinco requisitos do catálogo foram implementados, porque os três desafios
precisam deles: o BDD cobre agendar e cancelar, o Fault Injection atua em
consultar, agendar, cancelar e verificar disponibilidade, e o teste de desempenho
usa a verificação de disponibilidade.

| Requisito | Endpoint | Descrição |
|---|---|---|
| RF01 | `GET /services` | Lista os serviços com nome, descrição, preço e duração. |
| RF02 | `POST /appointments` | Cria um agendamento (cliente, contato, serviço e data/hora de início). |
| RF03 | `GET /appointments` | Lista agendamentos. Filtros opcionais: `status=ATIVO\|CANCELADO` e `date=AAAA-MM-DD`. |
| RF03 | `GET /appointments/{id}` | Consulta um agendamento específico. |
| RF04 | `PATCH /appointments/{id}/cancel` | Cancela um agendamento ativo. |
| RF05 | `GET /appointments/availability?service_id=&date=` | Lista os horários livres do dia para o serviço. |
| infra | `GET /health` | Verificação de saúde, usada pelos scripts de desempenho. |

A documentação interativa (Swagger) fica em `http://localhost:8000/docs`.

## Regras de negócio

| Regra | Como foi implementada | Resposta em caso de violação |
|---|---|---|
| **RN01**: nome e contato obrigatórios | Os campos são obrigatórios e não podem ficar em branco (espaços são removidos antes de validar). | `422 DADOS_CLIENTE_OBRIGATORIOS` (campo vazio) ou `422 DADOS_INVALIDOS` (campo ausente no JSON) |
| **RN02**: só serviços cadastrados | O `service_id` é buscado no banco antes de gravar. | `422 SERVICO_NAO_CADASTRADO` |
| **RN03**: nada de datas passadas | O início precisa ser **posterior** ao instante atual. Agendar para "hoje" é permitido se o horário ainda não passou. | `422 DATA_PASSADA` |
| **RN04**: sem conflito entre agendamentos ativos | O fim é calculado como início + duração do serviço. Há conflito quando `início_novo < fim_existente` **e** `fim_novo > início_existente`, considerando só agendamentos `ATIVO`. Horários adjacentes (um termina às 10:30 e outro começa às 10:30) **não** conflitam. | `409 HORARIO_INDISPONIVEL` |
| **RN05**: só cancela o que existe e está ativo | — | `404 AGENDAMENTO_NAO_ENCONTRADO` ou `409 AGENDAMENTO_JA_CANCELADO` |
| **RN06**: cancelar libera o horário | O cancelamento é lógico: o status vira `CANCELADO` e o registro fica no histórico. Como a RN04 só considera agendamentos ativos, o horário volta a ficar livre na hora. | — |
| **RN07**: só confirma depois de validar | Validação e gravação acontecem numa única transação. O `commit` só ocorre depois de todas as verificações; qualquer erro desfaz tudo (`rollback`). Nas escritas, a transação começa com `BEGIN IMMEDIATE`, para que a verificação de conflito e a gravação sejam atômicas (ver FI-07). | `503 SERVICO_INDISPONIVEL` (falha de banco) ou `500 ERRO_INTERNO` (erro inesperado) |

### Regra complementar (criada neste trabalho)

| Regra | Descrição | Resposta |
|---|---|---|
| **RN08**: horário de funcionamento | O atendimento começa e termina entre **08:00 e 18:00** do mesmo dia. Exemplo: um corte de 30 min às 17:45 terminaria às 18:15, então é rejeitado. | `422 FORA_DO_HORARIO_DE_FUNCIONAMENTO` |

## Decisões de projeto

- **Tecnologias:** Python 3.12, FastAPI, SQLAlchemy 2 e SQLite em arquivo
  (persistência real sem precisar instalar banco). Testes com pytest e
  pytest-bdd (Gherkin em português), injeção de falhas com `unittest.mock` e
  lock real do SQLite, desempenho com Locust.
- **Arquitetura em camadas:** `main.py` (rotas HTTP) → `services.py` (regras de
  negócio) → `repositories.py` (acesso a dados). A camada de repositório é a
  "costura" onde os testes de Fault Injection colocam as falhas.
- **Formato de erro padronizado:** toda falha responde com
  `{"erro": "<CÓDIGO>", "mensagem": "<texto para o usuário>"}`, sem stack trace
  nem detalhes internos.
- **Horário local:** datas e horas são tratadas como horário local, sem fuso.
  Se o cliente mandar uma data com fuso, ela é convertida para o horário local.
  Segundos e microssegundos são descartados.
- **Agenda única:** o sistema tem um único profissional ou recurso, então dois
  serviços quaisquer não podem se sobrepor. Esta é a leitura mais direta da RN04
  ("não devem existir dois agendamentos ativos no mesmo horário").
- **Grade da disponibilidade:** o RF05 oferece horários a cada 30 minutos dentro
  do expediente, para a duração do serviço escolhido. Já o `POST` aceita
  qualquer minuto, desde que respeite RN03, RN04 e RN08.
- **Relógio injetável:** `create_app(now=...)` permite que os testes fixem o
  "agora" (14/01/2030 09:00), deixando a RN03 e a disponibilidade
  determinísticas em qualquer data de execução.
- **Fora do escopo** (como o enunciado permite): autenticação, pagamento,
  notificações e interface gráfica.

## Serviços pré-cadastrados (seed)

| id | Serviço | Preço | Duração |
|---:|---|---:|---:|
| 1 | Corte de cabelo | R$ 50,00 | 30 min |
| 2 | Barba | R$ 35,00 | 30 min |
| 3 | Manicure | R$ 40,00 | 60 min |
| 4 | Massagem relaxante | R$ 120,00 | 60 min |
| 5 | Coloração | R$ 150,00 | 90 min |
