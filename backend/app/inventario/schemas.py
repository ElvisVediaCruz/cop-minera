from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, field_validator

from ..utils.dinero import ConSigno, NoNegativo, Positivo
from ..utils.fechas import hoy_bolivia
from ..utils.validacion import opcional, texto, texto_opcional

CATEGORIAS = ("material", "herramienta", "insumo", "repuesto", "combustible")


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProductoIn(_Base):
    codigo: texto(1, 20, r"^[A-Za-z0-9\-]+$")
    nombre: texto(2, 120)
    categoria: Literal[CATEGORIAS]
    descripcion: texto_opcional(300) = None
    unidad_medida: texto(1, 20)
    stock_minimo: NoNegativo = 0
    ubicacion: texto_opcional(100) = None
    estado: Literal["activo", "inactivo"] = "activo"

    @field_validator("codigo")
    @classmethod
    def mayusculas(cls, valor):
        return valor.upper()


class ProductoPatch(_Base):
    nombre: texto(2, 120) | None = None
    categoria: Literal[CATEGORIAS] | None = None
    descripcion: texto_opcional(300) = None
    unidad_medida: texto(1, 20) | None = None
    stock_minimo: NoNegativo | None = None
    ubicacion: texto_opcional(100) = None
    estado: Literal["activo", "inactivo"] | None = None


class SalidaIn(_Base):
    producto_id: texto(24, 24)
    cantidad: Positivo
    motivo: texto(3, 200)
    responsable_id: texto_opcional(24) = None
    equipo: texto_opcional(100) = None
    fecha: opcional(date) = None

    @field_validator("fecha")
    @classmethod
    def no_futura(cls, valor):
        if valor and valor > hoy_bolivia():
            raise ValueError("La fecha no puede ser futura.")
        return valor


class AjusteIn(_Base):
    producto_id: texto(24, 24)
    cantidad: ConSigno
    motivo: texto(3, 200)

    @field_validator("cantidad")
    @classmethod
    def distinta_de_cero(cls, valor):
        if valor == 0:
            raise ValueError("La cantidad del ajuste no puede ser cero.")
        return valor


class AnularIn(_Base):
    motivo: texto(3, 300)
