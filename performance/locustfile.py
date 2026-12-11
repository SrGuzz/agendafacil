"""Desafio 3 - Script de carga (Locust).

Endpoint testado: GET /appointments/availability (RF05).
Escolhido por ser o endpoint de leitura com mais trabalho: busca o serviço,
consulta os agendamentos ativos do dia no banco e calcula os horários livres.

Cada usuário virtual executa requisições em sequência, sem tempo de espera
entre elas (carga contínua, como os VUs do k6 sem "sleep"). Assim, a diferença
entre 10 e 30 usuários simultâneos revela o limite de vazão da aplicação.

Execução isolada (com a API já rodando em http://127.0.0.1:8001):
    locust -f performance/locustfile.py --headless -u 10 -r 10 -t 1m --host http://127.0.0.1:8001
"""
import random

from locust import HttpUser, constant, task

TARGET_DATE = "2030-01-15"  # dia populado pelo performance/seed_perf.py
SERVICE_IDS = [1, 2, 3, 4, 5]


class AgendaFacilUser(HttpUser):
    wait_time = constant(0)

    @task
    def consultar_disponibilidade(self):
        service_id = random.choice(SERVICE_IDS)
        with self.client.get(
            "/appointments/availability",
            params={"service_id": service_id, "date": TARGET_DATE},
            name="GET /appointments/availability",
            catch_response=True,
        ) as response:
            if response.status_code != 200:
                response.failure(f"HTTP {response.status_code}")
            elif "available_slots" not in response.text:
                response.failure("resposta sem a lista de horários")
            else:
                response.success()
