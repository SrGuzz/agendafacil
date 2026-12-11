"""Contratos de entrada e saída da API (Pydantic)."""
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(description="Nome do serviço")
    description: str = Field(description="Descrição do serviço")
    price: float = Field(description="Preço em reais")
    duration_minutes: int = Field(description="Duração em minutos")


class ServiceSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    duration_minutes: int


class AppointmentCreate(BaseModel):
    client_name: str = Field(description="Nome do cliente (RN01)", examples=["Maria Silva"])
    client_contact: str = Field(description="Telefone ou e-mail do cliente (RN01)",
                                examples=["(11) 99999-0000"])
    service_id: int = Field(description="Identificador de um serviço cadastrado (RN02)", examples=[1])
    start_at: datetime = Field(description="Data e hora de início, horário local (RN03)",
                               examples=["2030-01-15T10:00:00"])

    @field_validator("start_at")
    @classmethod
    def to_local_naive(cls, value: datetime) -> datetime:
        # A aplicação trabalha com horário local "ingênuo" (sem fuso).
        if value.tzinfo is not None:
            value = value.astimezone().replace(tzinfo=None)
        return value.replace(second=0, microsecond=0)


class AppointmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    client_name: str
    client_contact: str
    service: ServiceSummary
    start_at: datetime
    end_at: datetime
    status: str
    created_at: datetime
    cancelled_at: datetime | None = None


class Slot(BaseModel):
    start_at: datetime
    end_at: datetime


class AvailabilityOut(BaseModel):
    service_id: int
    date: date
    duration_minutes: int
    business_hours: str
    available_slots: list[Slot]


class ErrorOut(BaseModel):
    erro: str = Field(description="Código do erro")
    mensagem: str = Field(description="Mensagem para o usuário")
