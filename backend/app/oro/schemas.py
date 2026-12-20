from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..utils.dinero import Positivo
from ..utils.fechas import hoy_bolivia
from ..utils.validacion import texto, texto_opcional


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _no_futura(valor):
    if valor > hoy_bolivia():
        raise ValueError("La fecha no puede ser futura.")
    return valor


def _sin_repetidos(valor, mensaje):
    if len(set(valor)) != len(valor):
        raise ValueError(mensaje)
    return valor


class AbrirSemanaIn(_Base):
    fecha_inicio: date
    observaciones: texto_opcional(300) = None

    @field_validator("fecha_inicio")
    @classmethod
    def no_futura(cls, valor):
        return _no_futura(valor)


class EntregadoPorIn(_Base):
    tipo: Literal["socio", "empleado"]
    id: texto(24, 24)


class CerrarSemanaIn(_Base):
    fecha_fin: date
    gramos: Positivo
    entregado_por: EntregadoPorIn
    socios_ids: list[texto(24, 24)] = Field(min_length=1, max_length=500)
    observaciones: texto_opcional(300) = None

    @field_validator("fecha_fin")
    @classmethod
    def no_futura(cls, valor):
        return _no_futura(valor)

    @field_validator("socios_ids")
    @classmethod
    def socios_sin_repetir(cls, valor):
        return _sin_repetidos(valor, "Hay socios repetidos.")


class VentaIn(_Base):
    produccion_ids: list[texto(24, 24)] = Field(min_length=1, max_length=20)
    precio_por_gramo: Positivo
    total_bs: Positivo
    fecha_venta: date
    comprador: texto(2, 150)
    comprobante: texto_opcional(50) = None

    @field_validator("fecha_venta")
    @classmethod
    def no_futura(cls, valor):
        return _no_futura(valor)

    @field_validator("produccion_ids")
    @classmethod
    def sin_repetidos(cls, valor):
        return _sin_repetidos(valor, "Hay semanas repetidas.")


class AnularIn(_Base):
    motivo: texto(3, 300)
