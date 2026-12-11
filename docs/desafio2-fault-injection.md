# Desafio 2: Fault Injection (injeção de falhas)

## Estratégia

A falha é provocada na **fronteira entre a aplicação e o banco de dados**, que é
onde sistemas reais costumam falhar (lock, disco, conexão, latência). A
requisição continua entrando **pela API HTTP**, como um cliente faria. Assim
dá para observar ao mesmo tempo:

1. **a resposta ao cliente**: o código HTTP é adequado? A mensagem é clara?
   Algum detalhe interno vaza?
2. **a consistência dos dados depois da falha**: verificada com **novas**
   requisições, depois que a falha deixa de existir. Sobrou dado parcial? O
   status mudou indevidamente? As regras de negócio continuam valendo? O
   sistema se recupera?

Mecanismos usados:

- `unittest.mock.patch.object` para substituir métodos da camada de repositório
  (`app/repositories.py`) por versões que lançam exceções ou atrasam;
- um **lock real** no arquivo SQLite, aberto por uma conexão externa (FI-06),
  sem nenhum mock;
- **concorrência real**: duas requisições simultâneas em threads separadas
  (FI-07).

As exceções simuladas são do mesmo tipo que o driver lança em falhas reais
(`sqlalchemy.exc.OperationalError`).

Código: `tests/fault_injection/test_fault_injection.py`. São **7 cenários**,
todos automatizados.

## Mecanismo de tolerância a falhas da aplicação

Todas as operações rodam dentro de `AgendaService._unit_of_work()` (`app/services.py`):

- qualquer `SQLAlchemyError` provoca `rollback` e vira `503 SERVICO_INDISPONIVEL`
  com mensagem amigável;
- qualquer outro erro também provoca `rollback` e chega ao handler genérico,
  que responde `500 ERRO_INTERNO`, sem stack trace;
- o `commit` só acontece depois de todas as validações (RN07).

## Cenários

### FI-01: falha ao persistir o agendamento (RF02)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `POST /appointments`, em `AppointmentRepository.commit()`. O INSERT já foi enviado ao banco (`flush`) e todas as validações passaram. |
| Falha introduzida | `OperationalError("database is locked")` no commit |
| Comportamento esperado | `503 SERVICO_INDISPONIVEL`. A transação é desfeita: nenhum agendamento gravado e o horário continua livre. Uma nova tentativa funciona. |
| Verificações | Código e corpo da resposta; nada vazou na resposta; `GET /appointments` vazio; horário presente em `/availability`; nova tentativa retorna `201` |
| Resultado | **Passou.** A aplicação se comportou como esperado. |

### FI-02: falha ao gravar o cancelamento (RF04)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `PATCH /appointments/{id}/cancel`, em `AppointmentRepository.commit()`, depois de o objeto já ter sido alterado para `CANCELADO` **em memória** |
| Falha introduzida | `OperationalError("disk I/O error")` |
| Comportamento esperado | `503`. No banco o agendamento continua `ATIVO`, com `cancelled_at` nulo, e o horário continua ocupado (a RN04 continua bloqueando outro cliente com `409`). O cancelamento pode ser refeito depois. |
| Resultado | **Passou.** O status alterado em memória não chegou ao banco, porque o rollback descartou a mudança. |

### FI-03: falha na verificação de conflito (RF05 / RN04)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `AppointmentRepository.find_active_overlapping()`, a consulta que implementa a RN04, usada pelo `POST /appointments` e pelo `GET /appointments/availability` |
| Falha introduzida | `OperationalError("no such table: appointments")` |
| Comportamento esperado | **Fail-closed** (RN07): se não consegue verificar conflitos, o sistema **não** confirma o agendamento. Os dois endpoints respondem `503` e o horário já ocupado continua com um único agendamento ativo. |
| Resultado | **Passou.** Uma implementação ingênua, que tratasse o erro como "nenhum conflito encontrado", teria permitido um agendamento duplicado. |

### FI-04: banco indisponível na consulta de serviços (RF01)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `GET /services`, em `ServiceRepository.list_all()` |
| Falha introduzida | `OperationalError("unable to open database file")` |
| Comportamento esperado | `503` com mensagem amigável e sem detalhes internos. Quando o banco volta, a API se recupera sozinha, sem reiniciar. |
| Resultado | **Passou.** |

### FI-05: erro inesperado (bug) depois do INSERT (RF02)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `AppointmentRepository.add()`: o INSERT original é executado e em seguida é lançado um erro que **não** é de banco |
| Falha introduzida | `RuntimeError` logo após o `flush` (simula um bug num passo posterior) |
| Comportamento esperado | `500 ERRO_INTERNO` genérico. O INSERT que já tinha chegado ao banco é desfeito: nenhum agendamento "fantasma" e o horário continua livre. |
| Resultado | **Passou.** |

### FI-06: banco bloqueado por outra conexão (lock real)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `POST /appointments`, no próprio arquivo SQLite. Uma conexão externa abre `BEGIN EXCLUSIVE`, como faria um backup ou um script de manutenção. **Sem mock.** |
| Falha introduzida | Lock real. A aplicação foi configurada com `DB_LOCK_TIMEOUT=1` (1 segundo). |
| Comportamento esperado | A API espera no máximo o timeout, responde `503` e não grava nada. Quando o lock é liberado, o mesmo pedido é aceito. |
| Resultado | **Passou.** A resposta chegou em cerca de 1 s. Com o valor padrão (15 s), o cliente ficaria 15 s esperando (veja as melhorias abaixo). |

### FI-07: latência na verificação + requisições concorrentes (RN04)

| Item | Descrição |
|---|---|
| Funcionalidade / ponto | `AppointmentRepository.find_active_overlapping()` |
| Falha introduzida | **Atraso de 300 ms** depois da consulta de conflitos (banco lento), enquanto **dois clientes** pedem o mesmo horário ao mesmo tempo |
| Comportamento esperado | Exatamente um pedido confirmado (`201`) e o outro rejeitado (`409`). Nunca podem existir dois agendamentos ativos sobrepostos. |
| Resultado **antes da correção** | **FALHOU. Defeito real encontrado:** as duas requisições receberam `201` e o mesmo horário ficou com dois agendamentos ativos, violando a RN04. Evidência: `evidencias/fault-injection/fi07-antes-da-correcao.txt`. |
| Causa raiz | Condição de corrida do tipo *check-then-act*. O driver `sqlite3` do Python só abre a transação no primeiro `INSERT`, então o `SELECT` que verifica o conflito ficava fora da proteção. As duas requisições viam o horário livre e as duas gravavam. Sem a latência injetada a janela é de microssegundos, e por isso o defeito não aparecia nos testes funcionais. |
| Correção aplicada | A aplicação passou a controlar o `BEGIN` (`app/database.py`). Operações de escrita (agendar e cancelar) começam com **`BEGIN IMMEDIATE`** (`AppointmentRepository.begin_write()`), que reserva o lock de escrita **antes** da verificação. A segunda requisição espera a primeira terminar e então encontra o conflito. Leituras continuam com `BEGIN DEFERRED`, sem bloquear umas às outras. |
| Resultado **depois da correção** | **Passou**, de forma estável (repetido 8 vezes seguidas). Evidência: `evidencias/fault-injection/saida-pytest.txt`. |

## Análise geral

- A estratégia de uma **transação única com rollback** funcionou em todos os
  cenários de exceção (FI-01 a FI-05). Nenhum dado parcial ficou gravado, os
  status não ficaram inconsistentes e as regras de negócio continuaram valendo
  durante e depois das falhas.
- O **formato de erro padronizado** evitou vazamento de detalhes internos. Os
  testes verificam que `Traceback`, `OperationalError` e `sqlalchemy` não
  aparecem nas respostas.
- A aplicação se **recupera sozinha** quando a falha some: não fica sessão nem
  conexão "envenenada", e todos os cenários confirmam que uma nova tentativa
  funciona.
- O cenário mais valioso foi o **FI-07**: a injeção de latência revelou um
  defeito de concorrência que os testes funcionais e os cenários BDD não tinham
  como pegar. Esse é exatamente o tipo de problema que aparece em produção sob
  carga.

## Possíveis melhorias

1. **Retry automático para falhas transitórias.** `database is locked` costuma
   durar milissegundos. Uma ou duas novas tentativas internas, com *backoff*,
   evitariam muitos `503`. O 503 também poderia vir com o cabeçalho `Retry-After`.
2. **Idempotência no `POST /appointments`.** Se a resposta se perder (timeout
   do cliente), o cliente não sabe se o agendamento foi criado. Um cabeçalho
   `Idempotency-Key` evitaria duplicidade em novas tentativas. No cancelamento,
   devolver `200` quando o agendamento já está cancelado tornaria a nova
   tentativa segura.
3. **Timeout de lock menor e modo WAL** (FI-06). Com o padrão de 15 s, o cliente
   pode esperar demais. Um timeout de 2 a 3 s junto com
   `PRAGMA journal_mode=WAL` (leituras não bloqueiam escritas) reduz espera e
   erros.
4. **Garantia no próprio banco** (FI-07). A correção atual vale para SQLite.
   Num PostgreSQL com várias instâncias da API, o ideal é uma *exclusion
   constraint* (`EXCLUDE USING gist (tsrange(start_at, end_at) WITH &&) WHERE
   (status = 'ATIVO')`), que torna o conflito impossível independentemente da
   aplicação.
5. **Health check com o banco.** `/health` responde "ok" mesmo com o banco fora
   (FI-04). Um endpoint de *readiness* que testa o banco permitiria ao
   orquestrador tirar a instância do ar.
6. **Observabilidade.** Incluir um identificador de correlação (`request_id`)
   no corpo do erro e nos logs, para ligar a reclamação de um usuário ao log da
   falha; e expor métricas de 5xx.

## Como executar

```powershell
python -m pytest tests/fault_injection -v
```

## Evidências

Ficam em `evidencias/fault-injection/`:

- `fi07-antes-da-correcao.txt`: execução do FI-07 mostrando o defeito
  (dois `201` para o mesmo horário);
- `saida-pytest.txt`: execução completa dos 7 cenários depois da correção;
- `relatorio.html` e `junit.xml`: relatórios da mesma execução;
- `log-falhas-api.txt`: o que a API registra em log quando as falhas acontecem.
