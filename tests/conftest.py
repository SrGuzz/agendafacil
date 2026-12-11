"""Fixtures compartilhadas por todos os testes.

Cada teste recebe uma aplicação nova, ligada a um banco SQLite em arquivo
temporário (isolamento total entre cenários), e um relógio fixo, para que as
regras que dependem de "agora" (RN03, disponibilidade) sejam determinísticas.
"""
from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

# "Agora" controlado: segunda-feira, 14/01/2030, 09:00.
FIXED_NOW = datetime(2030, 1, 14, 9, 0)
TOMORROW = (FIXED_NOW + timedelta(days=1)).date()
YESTERDAY = (FIXED_NOW - timedelta(days=1)).date()


@pytest.fixture
def app(tmp_path):
    application = create_app(f"sqlite:///{tmp_path / 'test.db'}", now=lambda: FIXED_NOW)
    yield application
    application.state.engine.dispose()


@pytest.fixture
def client(app):
    # raise_server_exceptions=False: erros inesperados chegam ao teste como a
    # resposta HTTP 500 que o cliente real receberia, e não como exceção Python.
    with TestClient(app, raise_server_exceptions=False) as test_client:
        yield test_client


def tomorrow_at(hhmm: str) -> str:
    return f"{TOMORROW.isoformat()}T{hhmm}:00"


def day_at(day: str, hhmm: str) -> str:
    target = {"amanhã": TOMORROW, "ontem": YESTERDAY}[day]
    return f"{target.isoformat()}T{hhmm}:00"
