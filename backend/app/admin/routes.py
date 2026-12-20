from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_fecha, leer
from ..permisos import requiere_permiso
from ..utils.paginacion import leer_paginacion
from . import service
from .schemas import ConfiguracionPatchIn, RestablecerIn, UsuarioCrearIn, UsuarioPatchIn

bp = Blueprint("admin", __name__, url_prefix="/api/v1")


@bp.get("/usuarios")
@requiere_permiso("usuarios.ver")
def listar_usuarios():
    return jsonify({"datos": service.listar_usuarios()})


@bp.post("/usuarios")
@requiere_permiso("usuarios.gestionar")
def crear_usuario():
    return jsonify(service.crear_usuario(leer(UsuarioCrearIn), current_user)), 201


@bp.patch("/usuarios/<usuario_id>")
@requiere_permiso("usuarios.gestionar")
def modificar_usuario(usuario_id):
    return jsonify(service.modificar_usuario(usuario_id, leer(UsuarioPatchIn), current_user))


@bp.post("/usuarios/<usuario_id>/restablecer-password")
@requiere_permiso("usuarios.gestionar")
def restablecer(usuario_id):
    service.restablecer_password(usuario_id, leer(RestablecerIn).password_temporal, current_user)
    return jsonify({"mensaje": "Contraseña restablecida. La persona deberá cambiarla al ingresar."})


@bp.get("/configuracion")
@requiere_permiso("configuracion.ver")
def obtener_configuracion():
    return jsonify(service.obtener_configuracion())


@bp.patch("/configuracion")
@requiere_permiso("configuracion.gestionar")
def modificar_configuracion():
    return jsonify(service.modificar_configuracion(leer(ConfiguracionPatchIn), current_user))


@bp.get("/auditoria")
@requiere_permiso("auditoria.ver")
def auditoria():
    pagina, por_pagina = leer_paginacion(request.args)
    filtros = {k: request.args.get(k) for k in ("accion", "modulo", "coleccion", "usuario_id", "documento_id")}
    filtros["desde"] = arg_fecha("desde")
    filtros["hasta"] = arg_fecha("hasta")
    return jsonify(service.listar_auditoria(filtros, pagina, por_pagina))
