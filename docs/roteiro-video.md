# Vídeo demonstrativo

Arquivo: [`video/AgendaFacil-video-demonstrativo.mp4`](../video/AgendaFacil-video-demonstrativo.mp4)
(MP4, 1920×1080, 15 min 22 s).

O vídeo é **sem narração**: as explicações aparecem em cartões e em legendas na
parte de baixo da tela. Tudo o que aparece executando (a API, o Swagger, os
testes e o Locust) foi **gravado ao vivo** em 11/12/2026. Cada um dos seis
capítulos (abertura e as cinco partes) é uma tomada contínua, sem cortes; o
vídeo final é só a junção dessas seis tomadas, em ordem.

## Capítulos

| Tempo | Parte |
|---|---|
| 00:00 | Abertura |
| 00:48 | **1. Apresentação do sistema** |
| 02:20 | 1. API iniciada ao vivo |
| 02:30 | 1. Demonstração no Swagger |
| 04:03 | **2. BDD** |
| 04:45 | 2. Cenários em Gherkin |
| 05:53 | 2. Execução dos testes BDD |
| 06:15 | **3. Fault Injection** |
| 07:33 | 3. Código de um teste (FI-02) |
| 08:08 | 3. Execução dos testes de Fault Injection |
| 08:59 | 3. FI-07: defeito reproduzido e corrigido |
| 10:10 | **4. Teste de desempenho** |
| 10:45 | 4. Scripts de carga |
| 11:09 | 4. Demonstração ao vivo no Locust |
| 12:27 | 4. Relatórios oficiais (1 minuto) |
| 12:59 | 4. Métricas e comparação |
| 14:37 | **5. Conclusão** |
| 15:15 | Encerramento |

## O que o enunciado pede e onde aparece

| Item pedido para o vídeo | Onde aparece |
|---|---|
| **1. Apresentação do sistema:** contextualização do AgendaFácil | slide "O que é o AgendaFácil" (00:53) |
| funcionalidades escolhidas | tabela RF01 a RF05 (00:53) e regras RN01 a RN08 (01:23); cada RF chamado ao vivo no Swagger (02:30) |
| tecnologias utilizadas | slide "Como o sistema foi construído" (01:53) |
| **2. BDD:** apresentação de cenários implementados | arquivos `.feature` com cada cenário destacado (04:45) |
| demonstração da execução | `pytest tests/bdd` ao vivo, 11 de 11 passando (05:53) |
| **3. Fault Injection:** pontos de injeção | slides de estratégia e dos 7 cenários, e o código do FI-02 (06:15 a 08:08) |
| demonstração dos testes | `pytest tests/fault_injection` ao vivo, 7 de 7 passando (08:08) |
| discussão dos resultados | FI-07: defeito reproduzido ao vivo, correção e teste passando (08:59); slide de análise e melhorias |
| **4. Teste de desempenho:** demonstração dos experimentos | scripts, Locust ao vivo com 10 e depois 30 usuários (10:45 a 12:27) |
| apresentação das métricas | relatórios oficiais de 1 minuto e tabela com tempo médio, p95, RPS e taxa de erros (12:27 a 14:37) |
| comparação dos resultados | slide "O que mudou de 10 para 30 usuários" e experimento complementar C (12:27 a 14:37) |
| **5. Conclusão:** aprendizados, limitações e melhorias | slide de conclusão (14:37) |
| Evidências reais, não só slides | cerca de 7 dos 15 minutos mostram a aplicação e os testes executando (terminal, Swagger, Locust e relatórios, cerca de 4,5 min) ou o código-fonte do projeto (cerca de 2,5 min); os slides trazem o contexto e a análise |

## Como o vídeo foi produzido

O script [`video/gravar_video.py`](../video/gravar_video.py) pilota o Google
Chrome sem janela (via Playwright) e grava a tela quadro a quadro pelo DevTools.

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
| `video/gravar_video.py` | roteiro dos capítulos, gravação, verificações e montagem do MP4 |
| `video/estudio.py` | servidor local com slides, visualizador de código e terminal ao vivo |
| `video/slides.py` | conteúdo dos slides |
| `video/sem_correcao_fi07.py` | plugin de pytest usado só para reproduzir o defeito do FI-07 |
| `video/requirements-video.txt` | dependência extra (Playwright) |

## Como gerar o vídeo novamente

Requisitos: Google Chrome instalado, ffmpeg no PATH e o ambiente virtual do
projeto.

```powershell
pip install -r video/requirements-video.txt
```

```powershell
python video/gravar_video.py
```

Leva cerca de 20 minutos. Para regravar só alguns capítulos e depois montar:

```powershell
python video/gravar_video.py --capitulos 2 3
```

```powershell
python video/gravar_video.py --montar
```

Para incluir os nomes da equipe no vídeo, edite o slide `abertura` em
`video/slides.py` antes de gravar.
