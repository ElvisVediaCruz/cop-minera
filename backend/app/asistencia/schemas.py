from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from ..utils.validacion import texto, texto_opcional

TIPOS_ACTIVIDAD = ("reunion", "congreso", "ampliado")
_PATRON_HORA = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReunionIn(_Base):
    tipo_actividad: Literal[TIPOS_ACTIVIDAD]
    titulo: texto(3, 120)
    descripcion: texto_opcional(500) = None
    fecha: date
    hora_inicio: texto(5, 5, _PATRON_HORA)
    hora_cierre_automatico: texto_opcional(5, _PATRON_HORA) = None

    @model_validator(mode="after")
    def cierre_posterior(self):
        if self.hora_cierre_automatico and self.hora_cierre_automatico <= self.hora_inicio:
            raise ValueError("La hora de cierre automático debe ser posterior a la hora de inicio.")
        return self


class ReunionPatch(_Base):
    titulo: texto(3, 120) | None = None
    descripcion: texto_opcional(500) = None
    hora_inicio: texto(5, 5, _PATRON_HORA) | None = None
    hora_cierre_automatico: texto_opcional(5, _PATRON_HORA) = None


class MarcarIn(_Base):
    estado: Literal["presente", "falta", "sin_registro"]
    hora_llegada: texto_opcional(5, _PATRON_HORA) = None
    motivo: texto_opcional(300) = None


class CobroIn(_Base):
    cobrar_multa: bool
    motivo_no_cobro: texto_opcional(300) = None
    motivo: texto_opcional(300) = None

    @model_validator(mode="after")
    def motivo_si_no_cobra(self):
        if not self.cobrar_multa and not self.motivo_no_cobro:
            raise ValueError("Indique por qué no se cobra la multa.")
        return self


class JustificacionIn(_Base):
    estado: Literal["aceptada", "rechazada"]
    fecha_presentacion: date
    observaciones: texto_opcional(300) = None
    motivo: texto_opcional(300) = None


class MotivoIn(_Base):
    motivo: texto(3, 300)
