from datetime import date

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..utils.dinero import NoNegativo
from ..utils.validacion import opcional, texto


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GastoIn(_Base):
    tipo: texto(2, 80)
    monto: NoNegativo


def _ventas_sin_repetir(valor):
    if valor is not None and len(set(valor)) != len(valor):
        raise ValueError("Hay ventas repetidas.")
    return valor


class DistribucionIn(_Base):
    ventas_ids: list[texto(24, 24)] = Field(min_length=1, max_length=200)
    gastos: list[GastoIn] = Field(default_factory=list, max_length=50)

    @field_validator("ventas_ids")
    @classmethod
    def sin_repetidos(cls, valor):
        return _ventas_sin_repetir(valor)


class DistribucionPatch(_Base):
    ventas_ids: list[texto(24, 24)] | None = Field(default=None, min_length=1, max_length=200)
    gastos: list[GastoIn] | None = Field(default=None, max_length=50)

    @field_validator("ventas_ids")
    @classmethod
    def sin_repetidos(cls, valor):
        return _ventas_sin_repetir(valor)


class CobrarIn(_Base):
    fecha_entrega: opcional(date) = None


class AnularIn(_Base):
    motivo: texto(3, 300)
