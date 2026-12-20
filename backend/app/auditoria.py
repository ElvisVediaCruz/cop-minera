"""Registro de auditoría: solo inserciones, nunca se modifica ni se borra."""

from flask import has_request_context, request

from .db import get_db
from .utils.tiempo import ahora

_CAMPOS_SENSIBLES = {"password_hash", "password"}


def _limpiar(valor):
    if isinstance(valor, dict):
        return {k: _limpiar(v) for k, v in valor.items() if k not in _CAMPOS_SENSIBLES}
    return valor


def registrar(accion, modulo, coleccion, documento_id, usuario, *,
              valor_anterior=None, valor_nuevo=None, motivo=None, session=None):
    doc = {
        "usuario_id": usuario["_id"] if usuario else None,
        "rol": usuario.get("rol") if usuario else None,
        "accion": accion,
        "modulo": modulo,
        "coleccion": coleccion,
        "documento_id": documento_id,
        "fecha_hora": ahora(),
        "valor_anterior": _limpiar(valor_anterior),
        "valor_nuevo": _limpiar(valor_nuevo),
        "motivo": motivo,
        "direccion_ip": request.remote_addr if has_request_context() else None,
    }
    get_db().auditoria.insert_one(doc, session=session)
