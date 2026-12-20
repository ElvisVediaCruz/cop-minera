from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..finanzas.schemas import METODOS_PAGO
from ..utils.dinero import Positivo
from ..utils.fechas import hoy_bolivia
from ..utils.validacion import texto, texto_opcional

TIPOS_PROVEEDOR = ("materiales", "combustible", "repuestos", "servicios", "otro")
TIPOS_COMPRA = ("materiales", "herramientas", "insumos", "repuestos", "combustible")


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ProveedorIn(_Base):
    nombre_razon_social: texto(2, 150)
    nit_ci: texto_opcional(20, r"^[0-9A-Za-z\-]+$") = None
    telefono: texto_opcional(20, r"^[0-9+\- ]*$") = None
    direccion: texto_opcional(200) = None
    tipo_proveedor: Literal[TIPOS_PROVEEDOR]
    estado: Literal["activo", "inactivo"] = "activo"


class ProveedorPatch(_Base):
    nombre_razon_social: texto(2, 150) | None = None
    nit_ci: texto_opcional(20, r"^[0-9A-Za-z\-]+$") = None
    telefono: texto_opcional(20, r"^[0-9+\- ]*$") = None
    direccion: texto_opcional(200) = None
    tipo_proveedor: Literal[TIPOS_PROVEEDOR] | None = None
    estado: Literal["activo", "inactivo"] | None = None


class LineaIn(_Base):
    producto_id: texto(24, 24)
    cantidad: Positivo
    precio_unitario: Positivo


class CompraIn(_Base):
    proveedor_id: texto(24, 24)
    fecha_compra: date
    numero_comprobante: texto_opcional(50) = None
    tipo_compra: Literal[TIPOS_COMPRA]
    metodo_pago: Literal[METODOS_PAGO] = "efectivo"
    lineas: list[LineaIn] = Field(min_length=1, max_length=50)
    observaciones: texto_opcional(300) = None

    @field_validator("fecha_compra")
    @classmethod
    def no_futura(cls, valor):
        if valor > hoy_bolivia():
            raise ValueError("La fecha no puede ser futura.")
        return valor


class AnularIn(_Base):
    motivo: texto(3, 300)
