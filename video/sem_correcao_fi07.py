"""Plugin de pytest usado SOMENTE no vídeo, para reproduzir o defeito do FI-07.

Desliga, durante o teste, a correção da condição de corrida (o controle de
transação com BEGIN IMMEDIATE em app/database.py). O SQLite volta ao
comportamento padrão do driver, o mesmo de antes da correção. Nenhum arquivo da
aplicação é alterado: a troca vale apenas dentro da execução do pytest.

Uso:
    python -m pytest tests/fault_injection -k fi07 -p video.sem_correcao_fi07
"""
import pytest

import app.database as database


@pytest.fixture(autouse=True)
def _desliga_correcao_do_fi07(monkeypatch):
    monkeypatch.setattr(database, "_enable_explicit_sqlite_transactions", lambda engine: None)
