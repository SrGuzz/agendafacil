"""Carga inicial de serviços (catálogo do RF01)."""
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Service

DEFAULT_SERVICES = [
    ("Corte de cabelo", "Corte masculino ou feminino com lavagem", Decimal("50.00"), 30),
    ("Barba", "Modelagem e acabamento de barba com toalha quente", Decimal("35.00"), 30),
    ("Manicure", "Cuidado completo das unhas das mãos", Decimal("40.00"), 60),
    ("Massagem relaxante", "Sessão de massagem relaxante corporal", Decimal("120.00"), 60),
    ("Coloração", "Coloração completa dos cabelos", Decimal("150.00"), 90),
]


def seed_services(session: Session) -> None:
    if session.scalar(select(func.count()).select_from(Service)):
        return
    for name, description, price, duration in DEFAULT_SERVICES:
        session.add(Service(name=name, description=description, price=price,
                            duration_minutes=duration))
    session.commit()
