from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_bool, arg_fecha, leer
from ..permisos import PERMISOS_POR_ROL, requiere_permiso
from . import service
from .schemas import AjusteIn, AnularIn, ProductoIn, ProductoPatch, SalidaIn

bp = Blueprint("inventario", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "inventario.ver", "inventario.gestionar"


@bp.get("/productos")
@requiere_permiso(VER, "combustible.ver")
def listar_productos():
    a = request.args
    estado = a.get("estado", "activo")
    return jsonify({"datos": service.listar_productos(buscar_texto=a.get("buscar"), categoria=a.get("categoria"),
                                                      estado=estado or None, bajo_minimo=bool(arg_bool("bajo_minimo")))})


@bp.post("/productos")
@requiere_permiso(GESTIONAR)
def crear_producto():
    return jsonify(service.crear_producto(leer(ProductoIn), current_user)), 201


@bp.get("/productos/<producto_id>")
@requiere_permiso(VER, "combustible.ver")
def obtener_producto(producto_id):
    return jsonify(service.obtener_producto(producto_id))


@bp.patch("/productos/<producto_id>")
@requiere_permiso(GESTIONAR)
def modificar_producto(producto_id):
    return jsonify(service.modificar_producto(producto_id, leer(ProductoPatch), current_user))


@bp.get("/movimientos")
@requiere_permiso(VER, "combustible.ver")
def listar_movimientos():
    a = request.args
    return jsonify({"datos": service.listar_movimientos(
        producto_id=a.get("producto_id"), tipo=a.get("tipo_movimiento"), categoria=a.get("categoria"),
        desde=arg_fecha("desde"), hasta=arg_fecha("hasta"), incluir_anulados=bool(arg_bool("incluir_anulados")))})


@bp.post("/movimientos/salidas")
@requiere_permiso("inventario.salida", GESTIONAR, "combustible.salida", "combustible.gestionar")
def registrar_salida():
    permisos = PERMISOS_POR_ROL.get(current_user["rol"], set())
    return jsonify(service.registrar_salida(leer(SalidaIn), current_user, permisos)), 201


@bp.post("/movimientos/ajustes")
@requiere_permiso(GESTIONAR)
def registrar_ajuste():
    return jsonify(service.registrar_ajuste(leer(AjusteIn), current_user)), 201


@bp.post("/movimientos/<movimiento_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_movimiento(movimiento_id):
    return jsonify(service.anular_movimiento(movimiento_id, leer(AnularIn).motivo, current_user))


@bp.get("/alertas-inventario")
@requiere_permiso(VER, "combustible.ver")
def alertas():
    return jsonify({"datos": service.listar_alertas(request.args.get("estado", "pendiente") or None)})


@bp.get("/combustible/resumen")
@requiere_permiso("combustible.ver")
def resumen_combustible():
    return jsonify(service.resumen_combustible(arg_fecha("desde"), arg_fecha("hasta")))
