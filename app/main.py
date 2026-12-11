"""Ponto de entrada da API AgendaFácil.

Execução:  uvicorn app.main:create_app --factory --port 8000
Swagger:   http://localhost:8000/docs
"""
import logging
from collections.abc import Callable
from datetime import date, datetime
from typing import Literal

from fastapi import Depends, FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.database import Base, build_session_factory, get_database_url
from app.errors import AppError
from app.schemas import (AppointmentCreate, AppointmentOut, AvailabilityOut, ErrorOut,
                         ServiceOut, Slot)
from app.seed import seed_services
from app.services import CLOSING_TIME, OPENING_TIME, AgendaService

logger = logging.getLogger("agendafacil")

ERROR_RESPONSES = {
    404: {"model": ErrorOut}, 409: {"model": ErrorOut},
    422: {"model": ErrorOut}, 503: {"model": ErrorOut},
}


def create_app(database_url: str | None = None,
               now: Callable[[], datetime] = datetime.now) -> FastAPI:
    engine, session_factory = build_session_factory(database_url or get_database_url())
    Base.metadata.create_all(engine)
    with session_factory() as session:
        seed_services(session)

    app = FastAPI(
        title="AgendaFácil API",
        version="1.0.0",
        description="API REST para agendamento de serviços - Trabalho Final de Teste de Software.",
    )
    app.state.engine = engine
    app.state.session_factory = session_factory
    app.state.now = now

    # ------------------------------------------------------------------ deps
    def get_session(request: Request):
        session: Session = request.app.state.session_factory()
        try:
            yield session
        finally:
            session.close()

    def get_agenda(request: Request, session: Session = Depends(get_session)) -> AgendaService:
        return AgendaService(session, now=request.app.state.now)

    # -------------------------------------------------------- error handlers
    @app.exception_handler(AppError)
    async def handle_app_error(_: Request, exc: AppError):
        if exc.status_code >= 500:
            logger.error("Falha de infraestrutura: %s", exc.__cause__ or exc)
        return JSONResponse(status_code=exc.status_code,
                            content={"erro": exc.code, "mensagem": exc.message})

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError):
        details = [{"campo": ".".join(str(p) for p in e["loc"][1:]), "problema": e["msg"]}
                   for e in exc.errors()]
        return JSONResponse(status_code=422, content={
            "erro": "DADOS_INVALIDOS",
            "mensagem": "A requisição possui campos ausentes ou inválidos.",
            "detalhes": details,
        })

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception):
        # Nunca expor stack trace ao cliente.
        logger.exception("Erro inesperado: %s", exc)
        return JSONResponse(status_code=500, content={
            "erro": "ERRO_INTERNO",
            "mensagem": "Ocorreu um erro inesperado. Nenhuma alteração foi gravada.",
        })

    # ---------------------------------------------------------------- routes
    @app.get("/health", tags=["infra"])
    def health():
        return {"status": "ok"}

    @app.get("/services", response_model=list[ServiceOut], tags=["RF01 - Serviços"],
             responses=ERROR_RESPONSES)
    def list_services(agenda: AgendaService = Depends(get_agenda)):
        """RF01 - Consulta os serviços disponíveis."""
        return agenda.list_services()

    @app.post("/appointments", response_model=AppointmentOut, status_code=201,
              tags=["RF02 - Agendar"], responses=ERROR_RESPONSES)
    def create_appointment(payload: AppointmentCreate,
                           agenda: AgendaService = Depends(get_agenda)):
        """RF02 - Realiza um agendamento (aplica RN01, RN02, RN03, RN04, RN07 e RN08)."""
        return agenda.create_appointment(payload.client_name, payload.client_contact,
                                         payload.service_id, payload.start_at)

    @app.get("/appointments", response_model=list[AppointmentOut],
             tags=["RF03 - Consultar agendamentos"], responses=ERROR_RESPONSES)
    def list_appointments(status: Literal["ATIVO", "CANCELADO"] | None = None,
                          date_: date | None = Query(None, alias="date"),
                          agenda: AgendaService = Depends(get_agenda)):
        """RF03 - Lista agendamentos, com filtros opcionais por status e data."""
        return agenda.list_appointments(status=status, on_date=date_)

    # Declarada ANTES de /appointments/{appointment_id} para que "availability"
    # não seja interpretado como um id.
    @app.get("/appointments/availability", response_model=AvailabilityOut,
             tags=["RF05 - Disponibilidade"], responses=ERROR_RESPONSES)
    def availability(service_id: int, date_: date = Query(..., alias="date"),
                     agenda: AgendaService = Depends(get_agenda)):
        """RF05 - Lista os horários livres de um dia para o serviço informado."""
        service, slots = agenda.availability(service_id, date_)
        return AvailabilityOut(
            service_id=service.id, date=date_, duration_minutes=service.duration_minutes,
            business_hours=f"{OPENING_TIME:%H:%M}-{CLOSING_TIME:%H:%M}",
            available_slots=[Slot(start_at=s, end_at=e) for s, e in slots],
        )

    @app.get("/appointments/{appointment_id}", response_model=AppointmentOut,
             tags=["RF03 - Consultar agendamentos"], responses=ERROR_RESPONSES)
    def get_appointment(appointment_id: int, agenda: AgendaService = Depends(get_agenda)):
        """RF03 - Consulta um agendamento específico."""
        return agenda.get_appointment(appointment_id)

    @app.patch("/appointments/{appointment_id}/cancel", response_model=AppointmentOut,
               tags=["RF04 - Cancelar"], responses=ERROR_RESPONSES)
    def cancel_appointment(appointment_id: int, agenda: AgendaService = Depends(get_agenda)):
        """RF04 - Cancela um agendamento ativo e libera o horário (RN05, RN06)."""
        return agenda.cancel_appointment(appointment_id)

    return app
