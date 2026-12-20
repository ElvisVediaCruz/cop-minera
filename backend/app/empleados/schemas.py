from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..comun import PATRON_PERIODO
from ..finanzas.schemas import METODOS_PAGO
from ..socios.schemas import PersonaIn
from ..utils.dinero import Positivo
from ..utils.validacion import texto, texto_opcional


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EmpleadoIn(_Base):
    persona_id: texto_opcional(24) = None
    persona: PersonaIn | None = None
    cargo: texto(2, 80)
    salario_mensual: Positivo
    dia_pago: int = Field(ge=1, le=31)
    fecha_ingreso: date

    @model_validator(mode="after")
    def persona_o_id(self):
        if bool(self.persona_id) == bool(self.persona):
            raise ValueError("Indique los datos de la persona o una persona ya registrada, no ambos.")
        return self


class EmpleadoPatch(_Base):
    cargo: texto(2, 80) | None = None
    salario_mensual: Positivo | None = None
    dia_pago: int | None = Field(default=None, ge=1, le=31)
    estado: Literal["activo", "retirado"] | None = None


class PagoSalarioIn(_Base):
    periodo: texto(7, 7, PATRON_PERIODO)
    tipo_pago: Literal["anticipo", "complementario"]
    monto: Positivo
    fecha_pago: date
    metodo_pago: Literal[METODOS_PAGO] = "efectivo"
    comprobante: texto_opcional(50) = None
    observaciones: texto_opcional(300) = None


class AnularIn(_Base):
    motivo: texto(3, 300)
