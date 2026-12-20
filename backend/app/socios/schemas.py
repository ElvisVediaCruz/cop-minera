from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from ..utils.fechas import hoy_bolivia
from ..utils.validacion import opcional, texto, texto_opcional

ESTADOS_SOCIO = ("activo", "inactivo", "retirado")
TIPOS_DOCUMENTO = ("cedula_identidad", "contrato", "certificado", "otro")

# CI boliviano: números, con complemento opcional (ej. 4567123 o 4567123-1A).
_PATRON_CI = r"^[0-9A-Za-z\-]+$"
_PATRON_TELEFONO = r"^[0-9+\- ]*$"
_PATRON_NUMERO_SOCIO = r"^[0-9]+$"


def _no_futura(valor, campo):
    if valor and valor > hoy_bolivia():
        raise ValueError(f"La {campo} no puede ser futura.")
    return valor


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class PersonaIn(_Base):
    nombres: texto(1, 80)
    apellidos: texto(1, 80)
    ci: texto(4, 20, _PATRON_CI)
    fecha_nacimiento: opcional(date) = None
    telefono: texto_opcional(20, _PATRON_TELEFONO) = None

    @field_validator("ci")
    @classmethod
    def ci_mayusculas(cls, valor):
        return valor.upper()

    @field_validator("fecha_nacimiento")
    @classmethod
    def nacimiento_valido(cls, valor):
        return _no_futura(valor, "fecha de nacimiento")


class PersonaPatch(_Base):
    nombres: texto(1, 80) | None = None
    apellidos: texto(1, 80) | None = None
    ci: texto(4, 20, _PATRON_CI) | None = None
    fecha_nacimiento: opcional(date) = None
    telefono: texto_opcional(20, _PATRON_TELEFONO) = None

    @field_validator("ci")
    @classmethod
    def ci_mayusculas(cls, valor):
        return valor.upper() if valor else valor

    @field_validator("fecha_nacimiento")
    @classmethod
    def nacimiento_valido(cls, valor):
        return _no_futura(valor, "fecha de nacimiento")


class SocioCrearIn(_Base):
    persona_id: texto_opcional(24) = None
    persona: PersonaIn | None = None
    numero_socio: texto(1, 10, _PATRON_NUMERO_SOCIO)
    fecha_ingreso: date
    estado: Literal[ESTADOS_SOCIO] = "activo"
    habilitado: bool = True
    observaciones: texto_opcional(500) = None

    @field_validator("fecha_ingreso")
    @classmethod
    def ingreso_valido(cls, valor):
        return _no_futura(valor, "fecha de ingreso")

    @model_validator(mode="after")
    def persona_o_id(self):
        if bool(self.persona_id) == bool(self.persona):
            raise ValueError("Indique los datos de la persona o una persona ya registrada, no ambos.")
        if self.estado != "activo":
            self.habilitado = False
        return self


class SocioPatchIn(_Base):
    numero_socio: texto(1, 10, _PATRON_NUMERO_SOCIO) | None = None
    fecha_ingreso: date | None = None
    estado: Literal[ESTADOS_SOCIO] | None = None
    observaciones: texto_opcional(500) = None
    persona: PersonaPatch | None = None

    @field_validator("fecha_ingreso")
    @classmethod
    def ingreso_valido(cls, valor):
        return _no_futura(valor, "fecha de ingreso")


class HabilitacionIn(_Base):
    habilitado: bool
    motivo: texto(3, 300)


class AnularIn(_Base):
    motivo: texto(3, 300)


class DocumentoIn(_Base):
    tipo_documento: Literal[TIPOS_DOCUMENTO]
    fecha_emision: opcional(date) = None
    observaciones: texto_opcional(300) = None

    @field_validator("fecha_emision")
    @classmethod
    def emision_valida(cls, valor):
        return _no_futura(valor, "fecha de emisión")
