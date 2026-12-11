# Desafio 1: BDD, especificação e automação de cenários

## Ferramentas

- **pytest-bdd 9** lê arquivos `.feature` em Gherkin **em português**
  (`# language: pt`: `Funcionalidade`, `Contexto`, `Cenário`, `Esquema do Cenário`,
  `Dado`, `Quando`, `Então`, `E`).
- Os passos (`tests/bdd/conftest.py`) falam com a API **somente por HTTP**
  (`TestClient` do FastAPI). O teste verifica o que um cliente da API vê, e não
  detalhes internos.
- Cada cenário roda com um banco SQLite novo, em arquivo temporário, e com o
  relógio fixado em 14/01/2030 09:00. Por isso os cenários são independentes e
  repetíveis.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `tests/bdd/features/agendamento.feature` | Cenários de agendamento (RF01, RF02, RF05, RN01 a RN04 e RN08) |
| `tests/bdd/features/cancelamento.feature` | Cenários de cancelamento (RF04, RN05 e RN06) |
| `tests/bdd/conftest.py` | Definição dos passos `Dado` / `Quando` / `Então` |
| `tests/bdd/test_agendamento.py`, `test_cancelamento.py` | Ligam os `.feature` ao pytest |

## Cenários implementados

São 7 cenários escritos, que viram **11 casos executados**, porque o
"Esquema do Cenário" tem 5 exemplos.

| # | Cenário | Tipo | Regras |
|---|---|---|---|
| 1 | Agendamento realizado com sucesso | **Sucesso** | RF01, RF02, RF05 |
| 2 | Impedir agendamento em horário ocupado | **Regra de negócio** / falha | RN04 |
| 3 | Permitir agendamento que começa exatamente quando o anterior termina | **Regra de negócio** (valor-limite) | RN04 |
| 4 | Rejeitar agendamento que viola regras de validação (5 exemplos) | **Falha** | RN01, RN02, RN03, RN08 |
| 5 | Cancelar agendamento libera o horário | **Sucesso** + regra de negócio | RF04, RN06 |
| 6 | Impedir o cancelamento de um agendamento já cancelado | **Falha** | RN05 |
| 7 | Impedir o cancelamento de um agendamento inexistente | **Falha** | RN05 |

### Exemplo: cenário de sucesso

```gherkin
Contexto:
  Dado que o serviço "Corte de cabelo" está cadastrado com duração de 30 minutos

Cenário: Agendamento realizado com sucesso
  Dado que o horário das "10:00" de amanhã está disponível para o serviço "Corte de cabelo"
  Quando o cliente "Maria Silva" com contato "(11) 99999-0000" solicita o serviço "Corte de cabelo" para amanhã às "10:00"
  Então o sistema deve confirmar o agendamento com status "ATIVO"
  E o agendamento deve terminar às "10:30"
  E o horário das "10:00" de amanhã não deve mais aparecer como disponível para o serviço "Corte de cabelo"
```

### Exemplo: regra de negócio (RN04, conflito considerando a duração)

```gherkin
Cenário: Impedir agendamento em horário ocupado
  Dado que existe um agendamento ativo do serviço "Corte de cabelo" para amanhã às "10:00"
  Quando o cliente "João Souza" com contato "joao@email.com" solicita o serviço "Corte de cabelo" para amanhã às "10:15"
  Então o sistema deve rejeitar a solicitação com status HTTP 409
  E deve informar que o horário não está disponível
  E deve existir apenas 1 agendamento ativo
```

O pedido das 10:15 não coincide com o horário de início do agendamento
existente (10:00), mas cai dentro da duração dele (10:00 às 10:30). Por isso o
cenário confirma que a RN04 considera a **duração** do serviço.

### Exemplo: falha com vários exemplos

```gherkin
Esquema do Cenário: Rejeitar agendamento que viola regras de validação
  Quando o cliente "<nome>" com contato "<contato>" solicita o serviço "<servico>" para <dia> às "<hora>"
  Então o sistema deve rejeitar a solicitação com status HTTP 422
  E deve informar o erro "<erro>"
  E não deve existir nenhum agendamento cadastrado
```

Os exemplos cobrem nome vazio, contato vazio, serviço inexistente ("Tatuagem"),
data passada ("ontem") e horário que termina depois das 18:00 (17:45 + 30 min).

## Os testes realmente detectam defeitos?

Para confirmar que os cenários não passam "por acaso", foram feitas duas
mutações manuais e temporárias no código da RN04:

| Mutação introduzida | Cenário que falhou |
|---|---|
| Trocar `fim > início` por `fim >= início` (horários adjacentes passam a conflitar) | Cenário 3: começar exatamente quando o anterior termina |
| Considerar também agendamentos cancelados na verificação de conflito | Cenário 5: cancelar libera o horário |

Nos dois casos o cenário correspondente falhou. Depois o código foi restaurado.

## Como executar

```powershell
python -m pytest tests/bdd -v
```

## Evidências

Ficam em `evidencias/bdd/`:

- `saida-pytest.txt`: saída do terminal com cada cenário e o resultado;
- `relatorio.html`: relatório HTML (pytest-html);
- `cucumber.json`: relatório no formato Cucumber JSON (gerado pelo pytest-bdd);
- `junit.xml`: relatório JUnit, para ferramentas de CI.
