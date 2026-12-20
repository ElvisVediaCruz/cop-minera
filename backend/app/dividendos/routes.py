from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import leer
from ..permisos import requiere_permiso
from . import service
from .schemas import AnularIn, CobrarIn, DistribucionIn, DistribucionPatch

bp = Blueprint("dividendos", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "dividendos.ver", "dividendos.gestionar"


@bp.get("/distribuciones")
@requiere_permiso(VER)
def listar():
    return jsonify({"datos": service.listar(request.args.get("estado"))})


@bp.post("/distribuciones")
@requiere_permiso(GESTIONAR)
def crear():
    return jsonify(service.crear_borrador(leer(DistribucionIn), current_user)), 201


@bp.get("/distribuciones/<distribucion_id>")
@requiere_permiso(VER)
def obtener(distribucion_id):
    return jsonify(service.obtener(distribucion_id))


@bp.patch("/distribuciones/<distribucion_id>")
@requiere_permiso(GESTIONAR)
def modificar(distribucion_id):
    return jsonify(service.modificar_borrador(distribucion_id, leer(DistribucionPatch), current_user))


@bp.post("/distribuciones/<distribucion_id>/cerrar")
@requiere_permiso(GESTIONAR)
def cerrar(distribucion_id):
    return jsonify(service.cerrar(distribucion_id, current_user))


@bp.post("/distribuciones/<distribucion_id>/anular")
@requiere_permiso(GESTIONAR)
def anular(distribucion_id):
    return jsonify(service.anular_borrador(distribucion_id, leer(AnularIn).motivo, current_user))


@bp.get("/distribuciones/<distribucion_id>/entregas")
@requiere_permiso(VER)
def entregas(distribucion_id):
    return jsonify({"datos": service.listar_entregas(distribucion_id, request.args.get("estado_cobro"))})


@bp.post("/entregas-dividendos/<entrega_id>/cobrar")
@requiere_permiso(GESTIONAR)
def cobrar(entrega_id):
    return jsonify(service.marcar_cobrado(entrega_id, leer(CobrarIn).fecha_entrega, current_user))


@bp.get("/socios/<socio_id>/dividendos")
@requiere_permiso(VER)
def historial_socio(socio_id):
    return jsonify({"datos": service.historial_socio(socio_id)})
