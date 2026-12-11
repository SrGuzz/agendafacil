"""Configuração do banco de dados (SQLite via SQLAlchemy)."""
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Opção de execução usada para pedir uma transação de escrita "reservada".
WRITE_TRANSACTION = {"sqlite_begin": "IMMEDIATE"}

DEFAULT_DATABASE_URL = "sqlite:///./agendafacil.db"


def get_database_url() -> str:
    return os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)


def get_lock_timeout() -> float:
    """Tempo máximo (s) que uma conexão espera por um lock de escrita do SQLite."""
    return float(os.getenv("DB_LOCK_TIMEOUT", "15"))


class Base(DeclarativeBase):
    pass


def build_session_factory(database_url: str):
    """Cria engine e fábrica de sessões para a URL informada.

    Cada instância da aplicação recebe sua própria fábrica, o que permite que
    os testes usem um banco isolado (arquivo temporário) por cenário.
    """
    connect_args = {}
    if database_url.startswith("sqlite"):
        # check_same_thread=False: o FastAPI atende requisições síncronas em
        # um pool de threads; timeout: espera por locks de escrita do SQLite.
        connect_args = {"check_same_thread": False, "timeout": get_lock_timeout()}
    engine = create_engine(database_url, connect_args=connect_args)
    if database_url.startswith("sqlite"):
        _enable_explicit_sqlite_transactions(engine)
    return engine, sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def _enable_explicit_sqlite_transactions(engine) -> None:
    """Correção do defeito encontrado no FI-07 (condição de corrida).

    Por padrão o driver do SQLite só inicia a transação no primeiro INSERT,
    então a verificação de conflito (SELECT) e a gravação (INSERT) não ficam
    protegidas: duas requisições simultâneas podiam verificar o mesmo horário
    como livre e ambas gravarem (violação da RN04).

    Aqui a aplicação passa a controlar o BEGIN. Operações de escrita pedem
    "BEGIN IMMEDIATE", que reserva o lock de escrita ANTES da verificação;
    uma segunda requisição concorrente aguarda a primeira terminar e então
    enxerga o agendamento já gravado. Leituras continuam com BEGIN DEFERRED.
    (Receita documentada pelo SQLAlchemy para o driver pysqlite.)
    """

    @event.listens_for(engine, "connect")
    def _disable_driver_transactions(dbapi_connection, _record):
        dbapi_connection.isolation_level = None

    @event.listens_for(engine, "begin")
    def _emit_begin(connection):
        mode = connection.get_execution_options().get("sqlite_begin", "DEFERRED")
        connection.exec_driver_sql(f"BEGIN {mode}")
