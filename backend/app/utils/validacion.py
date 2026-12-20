"""Tipos reutilizables para los esquemas de Pydantic."""

from typing import Annotated

from pydantic import BeforeValidator, StringConstraints


def _vacio_a_none(valor):
    if isinstance(valor, str) and not valor.strip():
        return None
    return valor


def texto(min_len=1, max_len=200, patron=None):
    """Texto obligatorio, sin espacios al inicio ni al final."""
    return Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=min_len, max_length=max_len, pattern=patron),
    ]


def texto_opcional(max_len=200, patron=None):
    """Texto opcional: una cadena vacía se guarda como None."""
    return Annotated[texto(1, max_len, patron) | None, BeforeValidator(_vacio_a_none)]


def opcional(tipo):
    """Cualquier tipo opcional donde "" equivale a None (útil en formularios)."""
    return Annotated[tipo | None, BeforeValidator(_vacio_a_none)]
