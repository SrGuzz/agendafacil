# Vídeos demonstrativos

Há duas versões, gravadas ao vivo pelo mesmo gerador e **sem narração**: as
explicações aparecem em cartões e em legendas na parte de baixo da tela. As duas
cobrem os cinco itens que o enunciado pede para o vídeo. A versão curta é a
entregue; a completa fica como material complementar.

| Versão | Arquivo | Duração |
|---|---|---|
| **Curta, com foco na execução (versão entregue)** | [`video/AgendaFacil-video-curto.mp4`](../video/AgendaFacil-video-curto.mp4) | 6 min 35 s |
| Completa, com mais explicações (complementar) | [`video/AgendaFacil-video-demonstrativo.mp4`](../video/AgendaFacil-video-demonstrativo.mp4) | 15 min 24 s |

## Versão curta

Arquivo: [`video/AgendaFacil-video-curto.mp4`](../video/AgendaFacil-video-curto.mp4)
(MP4, 1920×1080, 6 min 35 s).

Feita para mostrar o sistema funcionando: as cinco funcionalidades e as regras de
negócio chamadas ao vivo no Swagger, os testes BDD e de Fault Injection
executando, o defeito do FI-07 reproduzido e corrigido, e o Locust com 10 e
depois 30 usuários. Os slides ficam reduzidos ao que o enunciado pede; cerca de
63% do tempo mostra a aplicação e os testes executando ou o código. Foi
gravada em 11/12/2026, e cada um dos seis capítulos é uma tomada contínua, sem
cortes. O arquivo usa o padrão de cor BT.709 (yuv420p), que toca também em
celular.

### Capítulos

| Tempo | Parte |
|---|---|
| 00:00 | Abertura |
| 00:12 | **1. Apresentação do sistema** |
| 00:15 | 1. Contexto, funcionalidades e tecnologias |
| 00:35 | 1. API iniciada ao vivo |
| 00:43 | 1. Funcionalidades executando no Swagger |
| 02:07 | **2. BDD** |
| 02:10 | 2. Cenários em Gherkin |
| 02:31 | 2. Execução dos testes BDD |
| 02:43 | **3. Fault Injection** |
| 02:46 | 3. Pontos de injeção e cenários |
| 03:14 | 3. Injeção de falha no código (FI-02) |
| 03:24 | 3. Execução dos testes de Fault Injection |
| 03:39 | 3. FI-07: defeito reproduzido ao vivo |
| 03:51 | 3. FI-07: correção e teste passando |
| 04:07 | 3. Discussão dos resultados |
| 04:25 | **4. Teste de desempenho** |
| 04:28 | 4. Experimentos ao vivo no Locust |
| 05:26 | 4. Relatórios oficiais (1 minuto) |
| 05:40 | 4. Métricas e comparação |
| 06:06 | **5. Conclusão** |
| 06:09 | 5. Aprendizados, limitações e melhorias |
| 06:30 | Encerramento |

### O que o enunciado pede e onde aparece

| Item pedido para o vídeo | Onde aparece |
|---|---|
| **1. Apresentação do sistema:** contextualização, funcionalidades escolhidas e tecnologias | slide de apresentação com RF01 a RF05 e as tecnologias (00:15); cada RF chamado ao vivo no Swagger (00:43) |
| **2. BDD:** apresentação de cenários implementados | cenários de sucesso, de regra de negócio e de falha destacados no `.feature` (02:10) |
| demonstração da execução | `pytest tests/bdd` ao vivo, 11 de 11 passando (02:31) |
| **3. Fault Injection:** pontos de injeção | slide dos pontos de injeção e dos 7 cenários (02:46) e a injeção no código do FI-02 (03:14) |
| demonstração dos testes | `pytest tests/fault_injection` ao vivo, 7 de 7 passando (03:24); FI-07 sem a correção (03:39) e com ela (03:51) |
| discussão dos resultados | slide de resultados e melhorias (04:07) |
| **4. Teste de desempenho:** demonstração dos experimentos | Locust ao vivo com 10 e depois 30 usuários (04:28) e relatórios oficiais de 1 minuto (05:26) |
| apresentação das métricas e comparação dos resultados | tabela A × B com tempo médio, p95, RPS e taxa de erros, e a análise (05:40) |
| **5. Conclusão:** aprendizados, limitações e melhorias | slide de conclusão (06:09) |
| Evidências reais, não só slides | cerca de 63% do tempo mostra a aplicação e os testes executando ou o código |

## Versão completa

Arquivo: [`video/AgendaFacil-video-demonstrativo.mp4`](../video/AgendaFacil-video-demonstrativo.mp4)
(MP4, 1920×1080, 15 min 24 s).

O vídeo é **sem narração**: as explicações aparecem em cartões e em legendas na
parte de baixo da tela. Tudo o que aparece executando (a API, o Swagger, os
testes e o Locust) foi **gravado ao vivo** em 11/12/2026. Cada um dos seis
capítulos (abertura e as cinco partes) é uma tomada contínua, sem cortes; o
vídeo final é só a junção dessas seis tomadas, em ordem. A abertura e a parte 1
foram regravadas mais tarde no mesmo dia, para incluir a autoria e ajustar o
texto da RN08; por isso os horários que aparecem nelas (terminal e Swagger) são
posteriores aos das outras partes.

### Capítulos

| Tempo | Parte |
|---|---|
| 00:00 | Abertura |
| 00:50 | **1. Apresentação do sistema** |
| 02:22 | 1. API iniciada ao vivo |
| 02:32 | 1. Demonstração no Swagger |
| 04:05 | **2. BDD** |
| 04:47 | 2. Cenários em Gherkin |
| 05:55 | 2. Execução dos testes BDD |
| 06:17 | **3. Fault Injection** |
| 07:35 | 3. Código de um teste (FI-02) |
| 08:10 | 3. Execução dos testes de Fault Injection |
| 09:01 | 3. FI-07: defeito reproduzido e corrigido |
| 10:12 | **4. Teste de desempenho** |
| 10:47 | 4. Scripts de carga |
| 11:11 | 4. Demonstração ao vivo no Locust |
| 12:29 | 4. Relatórios oficiais (1 minuto) |
| 13:01 | 4. Métricas e comparação |
| 14:39 | **5. Conclusão** |
| 15:17 | Encerramento |

### O que o enunciado pede e onde aparece

| Item pedido para o vídeo | Onde aparece |
|---|---|
| **1. Apresentação do sistema:** contextualização do AgendaFácil | slide "O que é o AgendaFácil" (00:56) |
| funcionalidades escolhidas | tabela RF01 a RF05 (00:56) e regras RN01 a RN08 (01:25); cada RF chamado ao vivo no Swagger (02:32) |
| tecnologias utilizadas | slide "Como o sistema foi construído" (01:58) |
| **2. BDD:** apresentação de cenários implementados | arquivos `.feature` com cada cenário destacado (04:47) |
| demonstração da execução | `pytest tests/bdd` ao vivo, 11 de 11 passando (05:55) |
| **3. Fault Injection:** pontos de injeção | slides de estratégia e dos 7 cenários, e o código do FI-02 (06:17 a 08:10) |
| demonstração dos testes | `pytest tests/fault_injection` ao vivo, 7 de 7 passando (08:10) |
| discussão dos resultados | FI-07: defeito reproduzido ao vivo, correção e teste passando (09:01); slide de análise e melhorias |
| **4. Teste de desempenho:** demonstração dos experimentos | scripts, Locust ao vivo com 10 e depois 30 usuários (10:47 a 12:29) |
| apresentação das métricas | relatórios oficiais de 1 minuto e tabela com tempo médio, p95, RPS e taxa de erros (12:29 a 14:39) |
| comparação dos resultados | slide "O que mudou de 10 para 30 usuários" e experimento complementar C (12:29 a 14:39) |
| **5. Conclusão:** aprendizados, limitações e melhorias | slide de conclusão (14:39) |
| Evidências reais, não só slides | cerca de 7 dos 15 minutos mostram a aplicação e os testes executando (terminal, Swagger, Locust e relatórios, cerca de 4,5 min) ou o código-fonte do projeto (cerca de 2,5 min); os slides trazem o contexto e a análise |

## Como os vídeos foram produzidos

O script [`video/gravar_video.py`](../video/gravar_video.py) pilota o Google
Chrome sem janela (via Playwright) e grava a tela quadro a quadro pelo DevTools.
A versão curta usa o mesmo motor, com o roteiro em
[`video/gravar_video_curto.py`](../video/gravar_video_curto.py). Os pontos abaixo
valem para as duas versões.

- **Ao vivo:** a API sobe de verdade; o Swagger chama a API; o pytest e o Locust
  rodam no momento da gravação. A janela de terminal mostra o comando exato que
  foi executado, a hora de início e o código de saída.
- **Verificado:** cada capítulo só é aceito se o resultado for o esperado
  (código HTTP de cada chamada, `11 passed`, `7 passed`, os dois `201` do FI-07
  sem a correção etc.). Se algo der diferente, o capítulo é regravado.
- **Fonte única dos números:** os slides de desempenho leem
  `evidencias/desempenho/resultados.json`, a mesma fonte dos documentos. Pode
  haver diferença só no arredondamento da última casa: o tempo médio de B
  (72,85 ms no JSON) aparece como 72,8 ms no vídeo e 72,9 ms nos documentos.
- **Sem alterar a aplicação:** para mostrar o defeito do FI-07, um plugin de
  teste ([`video/sem_correcao_fi07.py`](../video/sem_correcao_fi07.py)) desliga
  a correção só dentro daquela execução do pytest.
- **Sem tocar nas evidências:** a demonstração de carga usa um banco separado
  (`performance/demo-video-perf.db`) e a interface web do Locust; os resultados
  oficiais continuam sendo os de `evidencias/desempenho/`.

Arquivos do gerador:

| Arquivo | Papel |
|---|---|
| `video/gravar_video.py` | motor de gravação, verificações e montagem do MP4, e o roteiro da versão completa |
| `video/gravar_video_curto.py` | roteiro da versão curta, que reaproveita o motor do `gravar_video.py` |
| `video/estudio.py` | servidor local com slides, visualizador de código e terminal ao vivo |
| `video/slides.py` | conteúdo dos slides das duas versões |
| `video/sem_correcao_fi07.py` | plugin de pytest usado só para reproduzir o defeito do FI-07 |
| `video/requirements-video.txt` | dependência extra (Playwright) |

## Como gerar os vídeos novamente

Requisitos: Google Chrome instalado, ffmpeg no PATH e o ambiente virtual do
projeto.

```powershell
pip install -r video/requirements-video.txt
```

```powershell
python video/gravar_video.py
```

Leva cerca de 20 minutos. A versão curta leva cerca de 10:

```powershell
python video/gravar_video_curto.py
```

Nos dois scripts, para regravar só alguns capítulos e depois montar:

```powershell
python video/gravar_video.py --capitulos 2 3
```

```powershell
python video/gravar_video.py --montar
```

A autoria aparece na abertura das duas versões (constante `AUTORIA` em `video/slides.py`).
Depois de alterar um slide, basta regravar o capítulo em que ele aparece (por
exemplo, `--capitulos 0` para a abertura) e rodar `--montar`.
