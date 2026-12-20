"""Montos, gramos y litros con dos decimales exactos (nunca float)."""

from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal
from typing import Annotated

from bson.decimal128 import Decimal128
from pydantic import Field

CENTAVO = Decimal("0.01")

# Tipos para los esquemas: aceptan "150.50" o 150.5 y rechazan más de 2 decimales.
Positivo = Annotated[Decimal, Field(gt=0, max_digits=14, decimal_places=2)]
NoNegativo = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]
ConSigno = Annotated[Decimal, Field(max_digits=14, decimal_places=2)]


def dec(valor):
    """Cualquier valor numérico guardado → Decimal. None → 0."""
    if valor is None:
        return Decimal("0")
    if isinstance(valor, Decimal128):
        return valor.to_decimal()
    if isinstance(valor, Decimal):
        return valor
    return Decimal(str(valor))


def d128(valor):
    return Decimal128(dec(valor).quantize(CENTAVO, ROUND_HALF_UP))


def texto(valor):
    return None if valor is None else str(dec(valor).quantize(CENTAVO, ROUND_HALF_UP))


def sumar(valores):
    return sum((dec(v) for v in valores), Decimal("0"))


def entero_hacia_abajo(valor):
    """Bs enteros sin redondear hacia arriba: 1316.66 → 1316."""
    return int(dec(valor).to_integral_value(rounding=ROUND_DOWN))
