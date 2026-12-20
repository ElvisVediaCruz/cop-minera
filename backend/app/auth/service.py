import math
from datetime import datetime, timedelta, timezone

from bson import ObjectId
from bson.errors import InvalidId
from flask import current_app
from flask_jwt_extended import create_access_token, create_refresh_token
from pymongo.errors import DuplicateKeyError

from .. import auditoria, configuracion
from ..db import get_db
from ..errors import ApiError
from ..permisos import ETIQUETAS_ROL, permisos_de
from ..utils.tiempo import ahora
from .passwords import comparar_con_senuelo, hash_password, verificar_password

_CREDENCIALES_INVALIDAS = ("CREDENCIALES_INVALIDAS", "Usuario o contraseña incorrectos.")


def _error_bloqueo(hasta):
    minutos = max(1, math.ceil((hasta - ahora()).total_seconds() / 60))
    return ApiError(
        401, "CUENTA_BLOQUEADA",
        f"Cuenta bloqueada por varios intentos fallidos. Intente de nuevo en {minutos} minuto(s).",
    )


def buscar_usuario_por_id(identidad):
    try:
        return get_db().usuarios.find_one({"_id": ObjectId(identidad)})
    except (InvalidId, TypeError):
        return None


def autenticar(nombre_usuario, password):
    db = get_db()
    usuario = db.usuarios.find_one({"nombre_usuario": nombre_usuario})
    if usuario is None:
        comparar_con_senuelo(password)
        raise ApiError(401, *_CREDENCIALES_INVALIDAS)

    momento = ahora()
    bloqueado_hasta = usuario.get("bloqueado_hasta")
    if bloqueado_hasta and bloqueado_hasta > momento:
        raise _error_bloqueo(bloqueado_hasta)

    if not verificar_password(password, usuario.get("password_hash")):
        intentos = usuario.get("intentos_fallidos", 0) + 1
        cambios = {"intentos_fallidos": intentos}
        if intentos >= configuracion.obtener("intentos_login_max"):
            hasta = momento + timedelta(minutes=current_app.config["BLOQUEO_MINUTOS"])
            cambios = {"intentos_fallidos": 0, "bloqueado_hasta": hasta}
            db.usuarios.update_one({"_id": usuario["_id"]}, {"$set": cambios})
            raise _error_bloqueo(hasta)
        db.usuarios.update_one({"_id": usuario["_id"]}, {"$set": cambios})
        raise ApiError(401, *_CREDENCIALES_INVALIDAS)

    if usuario.get("estado") != "activo":
        raise ApiError(401, "CUENTA_DESHABILITADA", "Su cuenta está deshabilitada. Consulte al presidente.")

    db.usuarios.update_one(
        {"_id": usuario["_id"]},
        {"$set": {"ultimo_acceso": momento, "intentos_fallidos": 0, "bloqueado_hasta": None}},
    )
    auditoria.registrar("iniciar_sesion", "auth", "usuarios", usuario["_id"], usuario)
    return usuario


def emitir_tokens(usuario):
    identidad = str(usuario["_id"])
    return {
        "access_token": create_access_token(identity=identidad, additional_claims={"rol": usuario["rol"]}),
        "refresh_token": create_refresh_token(identity=identidad),
    }


def nuevo_access_token(usuario):
    return create_access_token(identity=str(usuario["_id"]), additional_claims={"rol": usuario["rol"]})


def datos_publicos(usuario):
    persona = get_db().personas.find_one({"_id": usuario.get("persona_id")}) or {}
    nombre = " ".join(p for p in (persona.get("nombres"), persona.get("apellidos")) if p)
    return {
        "id": str(usuario["_id"]),
        "nombre_usuario": usuario["nombre_usuario"],
        "nombre": nombre or usuario["nombre_usuario"],
        "rol": usuario["rol"],
        "rol_etiqueta": ETIQUETAS_ROL.get(usuario["rol"], usuario["rol"]),
        "permisos": permisos_de(usuario["rol"]),
        "debe_cambiar_password": bool(usuario.get("debe_cambiar_password")),
    }


def revocar_token(payload_jwt):
    try:
        get_db().tokens_revocados.insert_one({
            "jti": payload_jwt["jti"],
            "usuario_id": payload_jwt.get("sub"),
            "expira_en": datetime.fromtimestamp(payload_jwt["exp"], tz=timezone.utc),
            "revocado_en": ahora(),
        })
    except DuplicateKeyError:
        pass  # ya estaba revocado


def token_revocado(jti):
    return get_db().tokens_revocados.find_one({"jti": jti}) is not None


def cambiar_password(usuario, actual, nueva):
    if not verificar_password(actual, usuario.get("password_hash")):
        raise ApiError(
            400, "VALIDACION", "Revise los datos enviados.",
            {"password_actual": "La contraseña actual no es correcta."},
        )
    get_db().usuarios.update_one(
        {"_id": usuario["_id"]},
        {"$set": {
            "password_hash": hash_password(nueva),
            "debe_cambiar_password": False,
            "actualizado_en": ahora(),
            "actualizado_por": usuario["_id"],
        }},
    )
    auditoria.registrar("modificar", "auth", "usuarios", usuario["_id"], usuario,
                        motivo="Cambio de contraseña")
