# Resultados dos experimentos de desempenho

Executado em 2026-12-11T08:26:56 | Windows-11-10.0.26300-SP0 | 22 núcleos lógicos | Python 3.12.5

Endpoint: `GET /appointments/availability?service_id={1..5}&date=2030-01-15`

| Métrica | Experimento A (10 usuários) | Experimento B (30 usuários) | Variação B vs A |
|---|---:|---:|---:|
| Requisições totais | 22490 | 24361 | +8.3% |
| Tempo médio de resposta (ms) | 26.11 | 72.85 | +179.0% |
| Mediana (ms) | 26.0 | 71.0 | +173.1% |
| **p95 (ms)** | 38.0 | 97.0 | +155.3% |
| p99 (ms) | 48.0 | 110.0 | +129.2% |
| Máximo (ms) | 267.67 | 357.43 | +33.5% |
| **Requisições por segundo (RPS)** | 378.47 | 410.27 | +8.4% |
| **Taxa de erros (%)** | 0.0 | 0.0 | - |
