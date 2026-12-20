from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_bool, arg_fecha, leer
from ..permisos import requiere_permiso
from . import service
from .schemas import AbrirSemanaIn, AnularIn, CerrarSemanaIn, VentaIn

bp = Blueprint("oro", __name__, url_prefix="/api/v1")

# Abrir, cerrar y anular semanas (registrar el oro) es exclusivo del cajero.
VER, GESTIONAR, PRODUCCION = "oro.ver", "oro.gestionar", "oro.produccion"


@bp.get("/semanas")
@requiere_permiso(VER)
def listar_semanas():
    return jsonify({"datos": service.listar_semanas(request.args.get("estado"), request.args.get("periodo_id"))})


@bp.post("/semanas")
@requiere_permiso(PRODUCCION)
def abrir_semana():
    return jsonify(service.abrir_semana(leer(AbrirSemanaIn), current_user)), 201


@bp.get("/semanas/<semana_id>")
@requiere_permiso(VER)
def obtener_semana(semana_id):
    return jsonify(service.obtener_semana(semana_id))


@bp.post("/semanas/<semana_id>/cerrar")
@requiere_permiso(PRODUCCION)
def cerrar_semana(semana_id):
    return jsonify(service.cerrar_semana(semana_id, leer(CerrarSemanaIn), current_user))


@bp.post("/semanas/<semana_id>/anular")
@requiere_permiso(PRODUCCION)
def anular_semana(semana_id):
    return jsonify(service.anular_semana(semana_id, leer(AnularIn).motivo, current_user))


@bp.get("/oro/entregadores")
@requiere_permiso(PRODUCCION)
def entregadores():
    return jsonify(service.entregadores())


@bp.get("/periodos")
@requiere_permiso(VER)
def listar_periodos():
    return jsonify({"datos": service.listar_periodos()})


@bp.get("/periodos/<periodo_id>")
@requiere_permiso(VER)
def obtener_periodo(periodo_id):
    return jsonify(service.obtener_periodo(periodo_id))


@bp.get("/ventas")
@requiere_permiso(VER, "dividendos.ver")
def listar_ventas():
    return jsonify(service.listar_ventas(arg_fecha("desde"), arg_fecha("hasta"), bool(arg_bool("incluir_anulados")),
                                         bool(arg_bool("sin_distribuir"))))


@bp.post("/ventas")
@requiere_permiso(GESTIONAR)
def registrar_venta():
    return jsonify(service.registrar_venta(leer(VentaIn), current_user)), 201


@bp.get("/ventas/<venta_id>")
@requiere_permiso(VER)
def obtener_venta(venta_id):
    return jsonify(service.obtener_venta(venta_id))


@bp.post("/ventas/<venta_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_venta(venta_id):
    return jsonify(service.anular_venta(venta_id, leer(AnularIn).motivo, current_user))


@bp.get("/oro/resumen")
@requiere_permiso(VER)
def resumen():
    return jsonify(service.resumen_oro())
