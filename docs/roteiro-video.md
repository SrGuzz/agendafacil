# Roteiro do vídeo demonstrativo (sugestão: 10 a 12 minutos)

O enunciado pede evidências reais e não aceita um vídeo só de slides. Por isso
cada parte abaixo mostra o terminal, o Swagger ou um relatório de verdade.
Antes de gravar, deixe dois terminais abertos na raiz do projeto, com o
ambiente virtual ativado (`.\.venv\Scripts\Activate.ps1`).

## 1. Apresentação do sistema (cerca de 1 min 30 s)

- **Fala:** "O AgendaFácil é uma API REST de agendamento de serviços.
  Implementamos os cinco requisitos do catálogo, as regras RN01 a RN07 e uma
  regra nossa, a RN08, de horário de funcionamento. A stack é Python, FastAPI,
  SQLite, pytest-bdd e Locust."
- **Tela:** a estrutura de pastas no VS Code (`app/`, `tests/`, `performance/`,
  `docs/`, `evidencias/`).
- **Tela:** suba a API e abra o Swagger.

  ```powershell
  uvicorn app.main:create_app --factory --port 8000
  ```

  No navegador, `http://localhost:8000/docs`.
- **Demonstração ao vivo no Swagger:**
  1. `GET /services`;
  2. `POST /appointments` com uma data futura (`201`);
  3. o mesmo `POST` de novo (`409 HORARIO_INDISPONIVEL`);
  4. `GET /appointments/availability`;
  5. `PATCH /appointments/{id}/cancel`.

## 2. BDD (cerca de 2 min 30 s)

- **Tela:** abra `tests/bdd/features/agendamento.feature` e leia um cenário de
  sucesso, um de regra de negócio (o das 10:15, que cai dentro da duração do
  agendamento das 10:00) e o Esquema do Cenário de falhas.
- **Tela:** mostre em `tests/bdd/conftest.py` como um passo vira uma requisição HTTP.
- **Execução ao vivo:**

  ```powershell
  python -m pytest tests/bdd -v
  ```

  Resultado esperado: 11 casos passando.
- **Fala:** explique a mutação. Troque `>` por `>=` em
  `app/repositories.py` (`Appointment.end_at > start_at`), rode de novo,
  mostre o cenário de horários adjacentes falhando e desfaça a mudança.
- **Tela:** abra `evidencias/bdd/relatorio.html`.

## 3. Fault Injection (cerca de 3 min)

- **Tela:** mostre a tabela de cenários em `docs/desafio2-fault-injection.md` e
  o código de um teste, por exemplo o FI-02, apontando os três blocos: injeta
  a falha, verifica a resposta e verifica a consistência.
- **Execução ao vivo:**

  ```powershell
  python -m pytest tests/fault_injection -v
  ```

  Resultado esperado: 7 testes passando.
- **Ponto alto, o FI-07:**
  1. Mostre `evidencias/fault-injection/fi07-antes-da-correcao.txt`
     (`{'Cliente A': 201, 'Cliente B': 201}`, ou seja, duplo agendamento).
  2. Explique a causa: verificar e depois gravar sem lock (*check-then-act*).
  3. Mostre a correção em `app/database.py` e `app/repositories.py`
     (`BEGIN IMMEDIATE`).
  4. Mostre o teste passando agora.
- **Fala:** as melhorias propostas (retry, idempotência, WAL, *exclusion constraint*).

## 4. Teste de desempenho (cerca de 3 min)

- **Tela:** abra `performance/locustfile.py` (endpoint, sem tempo de espera) e
  `performance/run_experiments.py` (banco recriado e servidor novo a cada
  experimento).
- **Execução ao vivo:** para caber no vídeo, rode um ensaio curto e diga que os
  resultados oficiais são os de 1 minuto.

  ```powershell
  python performance/run_experiments.py --duration 15s
  ```

- **Tela:** abra `evidencias/desempenho/exp-A.html` e `exp-B.html` (gráficos
  do Locust) e a tabela comparativa em `docs/desafio3-desempenho.md`.
- **Fala:** compare A e B. A vazão quase não muda, o tempo de resposta cresce
  junto com a fila e não há erros. Explique a limitação (1 worker, GIL,
  SQLite) e as melhorias.

## 5. Conclusão (cerca de 1 min)

- **Aprendizados:** BDD como especificação executável; o Fault Injection
  encontrou um defeito de concorrência que nenhum teste funcional pegaria; o
  teste de desempenho mostrou o limite de vazão de uma instância.
- **Limitações:** SQLite com um único escritor; gerador de carga na mesma
  máquina; sem autenticação.
- **Melhorias:** PostgreSQL com *exclusion constraint*, vários workers, cache
  da disponibilidade, retry e idempotência.
