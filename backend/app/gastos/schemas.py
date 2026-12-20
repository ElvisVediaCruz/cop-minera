from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

from ..finanzas.schemas import METODOS_PAGO
from ..utils.dinero import Positivo
from ..utils.validacion import texto, texto_opcional


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class GastoIn(_Base):
    concepto: texto(3, 150)
    categoria: Literal["administrativo", "operativo"]
    descripcion: texto_opcional(300) = None
    monto: Positivo
    fecha: date
    metodo_pago: Literal[METODOS_PAGO] = "efectivo"
    comprobante: texto_opcional(50) = None


class CreditoAjamIn(_Base):
    concepto: texto(3, 150)
    monto_credito: Positivo
    fecha_credito: date
    fecha_vencimiento: date
    observaciones: texto_opcional(300) = None

    @model_validator(mode="after")
    def vencimiento_posterior(self):
        if self.fecha_vencimiento < self.fecha_credito:
            raise ValueError("El vencimiento no puede ser anterior a la fecha del crédito.")
        return self


class PagoAjamIn(_Base):
    monto: Positivo
    fecha_pago: date
    metodo_pago: Literal[METODOS_PAGO] = "transferencia"
    comprobante: texto_opcional(50) = None
    observaciones: texto_opcional(300) = None


class AnularIn(_Base):
    motivo: texto(3, 300)
