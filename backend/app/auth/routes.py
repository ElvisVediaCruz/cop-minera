from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user, get_jwt, jwt_required

from ..errors import ApiError
from ..permisos import requiere_sesion
from . import service
from .schemas import CambiarPasswordIn, LoginIn

bp = Blueprint("auth", __name__, url_prefix="/api/v1/auth")


def _json():
    return request.get_json(silent=True) or {}


@bp.post("/login")
def login():
    datos = LoginIn.model_validate(_json())
    usuario = service.autenticar(datos.nombre_usuario, datos.password)
    return jsonify({**service.emitir_tokens(usuario), "usuario": service.datos_publicos(usuario)})


@bp.post("/refresh")
@jwt_required(refresh=True)
def refresh():
    usuario = current_user
    if usuario.get("estado") != "activo":
        raise ApiError(401, "CUENTA_DESHABILITADA", "Su cuenta está deshabilitada. Consulte al presidente.")
    return jsonify({"access_token": service.nuevo_access_token(usuario)})


@bp.post("/logout")
@jwt_required(refresh=True)
def logout():
    service.revocar_token(get_jwt())
    return jsonify({"mensaje": "Sesión cerrada."})


@bp.get("/yo")
@requiere_sesion
def yo():
    return jsonify(service.datos_publicos(current_user))


@bp.post("/cambiar-password")
@requiere_sesion
def cambiar_password():
    datos = CambiarPasswordIn.model_validate(_json())
    service.cambiar_password(current_user, datos.password_actual, datos.password_nueva)
    return jsonify({"mensaje": "Contraseña actualizada."})
