"""Piezas compartidas por todos los módulos."""

from datetime import date

from flask import request

from .db import get_db
from .errors import ApiError
from .utils.ids import a_object_id
from .utils.tiempo import ahora

PATRON_PERIODO = r"^\d{4}-(0[1-9]|1[0-2])$"


def leer(modelo):
    """Valida el cuerpo JSON de la petición con un modelo de Pydantic."""
    return modelo.model_validate(request.get_json(silent=True) or {})


def arg_bool(nombre):
    valor = request.args.get(nombre)
    if valor in (None, ""):
        return None
    if valor in ("true", "1"):
        return True
    if valor in ("false", "0"):
        return False
    raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {nombre: "Use true o false."})


def arg_fecha(nombre):
    valor = request.args.get(nombre)
    if not valor:
        return None
    try:
        return date.fromisoformat(valor)
    except ValueError:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {nombre: "Fecha inválida (use AAAA-MM-DD)."})


def error_campos(detalles, mensaje="Revise los datos enviados.", status=400, codigo="VALIDACION"):
    return ApiError(status, codigo, mensaje, detalles)


def sello(usuario, momento=None):
    """Campos comunes de un registro nuevo."""
    momento = momento or ahora()
    uid = usuario["_id"] if usuario else None
    return {"creado_en": momento, "creado_por": uid, "actualizado_en": momento, "actualizado_por": uid}


def sello_cambio(usuario, momento=None):
    return {"actualizado_en": momento or ahora(), "actualizado_por": usuario["_id"] if usuario else None}


def datos_anulacion(usuario, motivo, momento=None):
    momento = momento or ahora()
    return {
        "anulado": True,
        "anulado_por": usuario["_id"] if usuario else None,
        "fecha_anulacion": momento,
        "motivo_anulacion": motivo,
        **sello_cambio(usuario, momento),
    }


def buscar(coleccion, id_texto, codigo, mensaje, session=None):
    """Busca por id o responde 404."""
    doc = get_db()[coleccion].find_one({"_id": a_object_id(id_texto, codigo, mensaje)}, session=session)
    if doc is None:
        raise ApiError(404, codigo, mensaje)
    return doc


def exigir_no_anulado(doc, mensaje="El registro ya está anulado."):
    if doc.get("anulado"):
        raise ApiError(409, "YA_ANULADO", mensaje)


def periodo_de(valor: date):
    return f"{valor.year:04d}-{valor.month:02d}"


def no_anulados(filtro=None, incluir_anulados=False):
    filtro = dict(filtro or {})
    if not incluir_anulados:
        filtro["anulado"] = {"$ne": True}
    return filtro
