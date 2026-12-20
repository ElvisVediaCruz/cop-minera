from bson import ObjectId
from bson.errors import InvalidId

from ..errors import ApiError


def a_object_id(valor, codigo="NO_ENCONTRADO", mensaje="El registro solicitado no existe."):
    """Convierte un id de la URL; si no es válido responde 404 (igual que si no existiera)."""
    try:
        return ObjectId(valor)
    except (InvalidId, TypeError):
        raise ApiError(404, codigo, mensaje)


def a_texto(valor):
    return str(valor) if valor is not None else None
