"""Camada de acesso a dados.

Esta camada é a "costura" (seam) usada no Desafio 2: os testes de Fault
Injection substituem métodos destes repositórios (ou o commit da sessão) para
provocar falhas na fronteira com o banco de dados, enquanto a requisição
continua entrando pela API HTTP.
"""
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import WRITE_TRANSACTION
from app.models import STATUS_ATIVO, Appointment, Service


class ServiceRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_all(self) -> list[Service]:
        return list(self.session.scalars(select(Service).order_by(Service.id)))

    def get(self, service_id: int) -> Service | None:
        return self.session.get(Service, service_id)


class AppointmentRepository:
    def __init__(self, session: Session):
        self.session = session

    def search(self, status: str | None = None, date_from: datetime | None = None,
               date_to: datetime | None = None) -> list[Appointment]:
        stmt = select(Appointment).order_by(Appointment.start_at)
        if status:
            stmt = stmt.where(Appointment.status == status)
        if date_from:
            stmt = stmt.where(Appointment.start_at >= date_from)
        if date_to:
            stmt = stmt.where(Appointment.start_at < date_to)
        return list(self.session.scalars(stmt))

    def get(self, appointment_id: int) -> Appointment | None:
        return self.session.get(Appointment, appointment_id)

    def find_active_overlapping(self, start_at: datetime, end_at: datetime) -> list[Appointment]:
        """RN04: retorna agendamentos ATIVOS cujo intervalo se sobrepõe a [start_at, end_at).

        Dois intervalos se sobrepõem quando inicio_a < fim_b e fim_a > inicio_b.
        Horários adjacentes (um termina às 10:00 e outro começa às 10:00) não conflitam.
        """
        stmt = select(Appointment).where(
            Appointment.status == STATUS_ATIVO,
            Appointment.start_at < end_at,
            Appointment.end_at > start_at,
        )
        return list(self.session.scalars(stmt))

    def begin_write(self) -> None:
        """Inicia a transação já reservando o lock de escrita (BEGIN IMMEDIATE).

        Deve ser chamado antes de qualquer leitura da operação, para que
        "verificar conflito" e "gravar" sejam atômicos (correção do FI-07).
        """
        if not self.session.in_transaction():
            self.session.connection(execution_options=WRITE_TRANSACTION)

    def add(self, appointment: Appointment) -> Appointment:
        self.session.add(appointment)
        self.session.flush()  # obtém o id ainda dentro da transação
        return appointment

    def commit(self) -> None:
        self.session.commit()

    def rollback(self) -> None:
        self.session.rollback()
