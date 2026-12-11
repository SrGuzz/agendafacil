"""Cria um banco novo e idêntico para cada experimento de desempenho.

Massa de dados:
- os 5 serviços padrão;
- cerca de 60 dias úteis de agenda a partir de 2030-01-01, com agendamentos
  ativos e cancelados (374 registros), para que a consulta não rode em uma
  tabela vazia;
- o dia-alvo 2030-01-15 com agenda parcialmente ocupada.

O gerador usa semente fixa, então A e B rodam exatamente sobre os mesmos dados.
"""
import random
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.database import Base, build_session_factory  # noqa: E402
from app.models import STATUS_ATIVO, STATUS_CANCELADO, Appointment, Service  # noqa: E402
from app.seed import seed_services  # noqa: E402


def build(db_path: Path) -> int:
    if db_path.exists():
        db_path.unlink()
    engine, session_factory = build_session_factory(f"sqlite:///{db_path}")
    Base.metadata.create_all(engine)
    rng = random.Random(42)
    total = 0
    with session_factory() as session:
        seed_services(session)
        services = session.query(Service).all()
        day = datetime(2030, 1, 1)
        for _ in range(84):
            if day.weekday() < 5:
                slot = day.replace(hour=8)
                while slot.hour < 17:
                    service = rng.choice(services)
                    end = slot + timedelta(minutes=service.duration_minutes)
                    if end.hour > 18 or (end.hour == 18 and end.minute > 0):
                        break
                    if rng.random() < 0.6:
                        cancelled = rng.random() < 0.15
                        session.add(Appointment(
                            client_name=f"Cliente {total}", client_contact=f"(11) 9{total:08d}",
                            service_id=service.id, start_at=slot, end_at=end,
                            status=STATUS_CANCELADO if cancelled else STATUS_ATIVO,
                            created_at=datetime(2029, 12, 1),
                            cancelled_at=datetime(2029, 12, 2) if cancelled else None,
                        ))
                        total += 1
                    slot = end
            day += timedelta(days=1)
        session.commit()
    engine.dispose()
    return total


if __name__ == "__main__":
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("performance/perf.db")
    print(f"{build(path)} agendamentos gerados em {path}")
