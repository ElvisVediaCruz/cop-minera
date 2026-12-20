from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from ..utils.dinero import Positivo
from ..utils.validacion import texto, texto_opcional

# El método «dividendo» lo pone solo el sistema al descontar multas del dividendo.
METODOS_PAGO = ("efectivo", "transferencia", "qr")


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AnularIn(_Base):
    motivo: texto(3, 300)


class PagoMultaIn(_Base):
    monto: Positivo
    fecha_pago: date
    metodo_pago: Literal[METODOS_PAGO]
    comprobante: texto_opcional(50) = None
    observaciones: texto_opcional(300) = None


class ComisionIn(_Base):
    socio_id: texto(24, 24)
    concepto: texto(3, 150)
    descripcion: texto_opcional(300) = None
    monto: Positivo
    fecha: date


class PagoComisionIn(_Base):
    fecha_pago: date
    metodo_pago: Literal[METODOS_PAGO]
    comprobante: texto_opcional(50) = None
