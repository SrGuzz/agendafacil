"""Regras de negócio do AgendaFácil."""
from collections.abc import Callable
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app import errors
from app.models import STATUS_ATIVO, STATUS_CANCELADO, Appointment, Service
from app.repositories import AppointmentRepository, ServiceRepository

# RN08 (regra complementar, criada neste trabalho): horário de funcionamento.
OPENING_TIME = time(8, 0)
CLOSING_TIME = time(18, 0)
SLOT_STEP_MINUTES = 30


class AgendaService:
    def __init__(self, session: Session, now: Callable[[], datetime] = datetime.now):
        self.session = session
        self.services = ServiceRepository(session)
        self.appointments = AppointmentRepository(session)
        self.now = now

    @contextmanager
    def _unit_of_work(self):
        """Executa o bloco como uma transação atômica.

        Qualquer falha do banco (SQLAlchemyError) desfaz a transação e vira
        FalhaDePersistencia (HTTP 503). Erros de negócio também desfazem a
        transação antes de serem propagados, garantindo que nada fique
        gravado pela metade.
        """
        try:
            yield
        except SQLAlchemyError as exc:
            self._safe_rollback()
            raise errors.FalhaDePersistencia(
                "Não foi possível acessar os dados no momento. Tente novamente em instantes."
            ) from exc
        except Exception:
            self._safe_rollback()
            raise

    def _safe_rollback(self):
        try:
            self.appointments.rollback()
        except SQLAlchemyError:
            pass

    # RF01 ------------------------------------------------------------------
    def list_services(self) -> list[Service]:
        with self._unit_of_work():
            return self.services.list_all()

    # RF02 ------------------------------------------------------------------
    def create_appointment(self, client_name: str, client_contact: str,
                           service_id: int, start_at: datetime) -> Appointment:
        client_name = (client_name or "").strip()
        client_contact = (client_contact or "").strip()

        # RN01
        if not client_name or not client_contact:
            raise errors.DadosClienteObrigatorios(
                "Nome e contato do cliente são obrigatórios.")

        # RN03
        if start_at <= self.now():
            raise errors.DataPassada("Não é permitido agendar para uma data ou horário passado.")

        with self._unit_of_work():
            # Reserva o lock de escrita antes de verificar conflitos (FI-07).
            self.appointments.begin_write()

            # RN02
            service = self.services.get(service_id)
            if service is None:
                raise errors.ServicoNaoEncontrado(
                    f"O serviço {service_id} não está cadastrado.")

            end_at = start_at + timedelta(minutes=service.duration_minutes)

            # RN08
            if not self._within_business_hours(start_at, end_at):
                raise errors.ForaDoHorarioDeFuncionamento(
                    f"O agendamento deve começar e terminar entre "
                    f"{OPENING_TIME:%H:%M} e {CLOSING_TIME:%H:%M} do mesmo dia.")

            # RN04
            if self.appointments.find_active_overlapping(start_at, end_at):
                raise errors.HorarioIndisponivel(
                    "O horário solicitado não está disponível para agendamento.")

            appointment = Appointment(
                client_name=client_name,
                client_contact=client_contact,
                service_id=service.id,
                start_at=start_at,
                end_at=end_at,
                status=STATUS_ATIVO,
                created_at=self.now(),
            )
            self.appointments.add(appointment)
            # RN07: o agendamento só é confirmado (commit) após todas as validações.
            self.appointments.commit()
            appointment.service = service
            return appointment

    # RF03 ------------------------------------------------------------------
    def list_appointments(self, status: str | None = None,
                          on_date: date | None = None) -> list[Appointment]:
        date_from = date_to = None
        if on_date:
            date_from = datetime.combine(on_date, time.min)
            date_to = date_from + timedelta(days=1)
        with self._unit_of_work():
            return self.appointments.search(status=status, date_from=date_from, date_to=date_to)

    def get_appointment(self, appointment_id: int) -> Appointment:
        with self._unit_of_work():
            appointment = self.appointments.get(appointment_id)
        if appointment is None:
            raise errors.AgendamentoNaoEncontrado(
                f"Agendamento {appointment_id} não encontrado.")
        return appointment

    # RF04 ------------------------------------------------------------------
    def cancel_appointment(self, appointment_id: int) -> Appointment:
        with self._unit_of_work():
            self.appointments.begin_write()
            appointment = self.appointments.get(appointment_id)
            # RN05
            if appointment is None:
                raise errors.AgendamentoNaoEncontrado(
                    f"Agendamento {appointment_id} não encontrado.")
            if appointment.status == STATUS_CANCELADO:
                raise errors.AgendamentoJaCancelado(
                    f"Agendamento {appointment_id} já está cancelado.")
            appointment.status = STATUS_CANCELADO
            appointment.cancelled_at = self.now()
            # RN06: como a verificação de conflito só considera agendamentos
            # ATIVOS, gravar o status CANCELADO libera o horário.
            self.appointments.commit()
            return appointment

    # RF05 ------------------------------------------------------------------
    def availability(self, service_id: int, on_date: date) -> tuple[Service, list[tuple[datetime, datetime]]]:
        with self._unit_of_work():
            service = self.services.get(service_id)
            if service is None:
                raise errors.ServicoNaoEncontrado(
                    f"O serviço {service_id} não está cadastrado.")
            day_open = datetime.combine(on_date, OPENING_TIME)
            day_close = datetime.combine(on_date, CLOSING_TIME)
            busy = self.appointments.find_active_overlapping(day_open, day_close)

        duration = timedelta(minutes=service.duration_minutes)
        now = self.now()
        slots = []
        start = day_open
        while start + duration <= day_close:
            end = start + duration
            overlaps = any(a.start_at < end and a.end_at > start for a in busy)
            if start > now and not overlaps:
                slots.append((start, end))
            start += timedelta(minutes=SLOT_STEP_MINUTES)
        return service, slots

    @staticmethod
    def _within_business_hours(start_at: datetime, end_at: datetime) -> bool:
        return (start_at.date() == end_at.date()
                and start_at.time() >= OPENING_TIME
                and end_at.time() <= CLOSING_TIME)
