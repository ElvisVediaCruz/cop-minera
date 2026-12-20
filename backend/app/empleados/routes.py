from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import leer, periodo_de
from ..permisos import requiere_permiso
from ..utils.fechas import hoy_bolivia
from . import service
from .schemas import AnularIn, EmpleadoIn, EmpleadoPatch, PagoSalarioIn

bp = Blueprint("empleados", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "empleados.ver", "empleados.gestionar"


@bp.get("/empleados")
@requiere_permiso(VER)
def listar():
    return jsonify({"datos": service.listar(request.args.get("estado", "activo") or None)})


@bp.post("/empleados")
@requiere_permiso(GESTIONAR)
def crear():
    return jsonify(service.crear(leer(EmpleadoIn), current_user)), 201


@bp.get("/empleados/<empleado_id>")
@requiere_permiso(VER)
def obtener(empleado_id):
    return jsonify(service.obtener(empleado_id))


@bp.patch("/empleados/<empleado_id>")
@requiere_permiso(GESTIONAR)
def modificar(empleado_id):
    return jsonify(service.modificar(empleado_id, leer(EmpleadoPatch), current_user))


@bp.get("/salarios")
@requiere_permiso(VER)
def salarios():
    return jsonify(service.salarios_del_mes(request.args.get("periodo") or periodo_de(hoy_bolivia())))


@bp.post("/empleados/<empleado_id>/pagos")
@requiere_permiso(GESTIONAR)
def registrar_pago(empleado_id):
    return jsonify(service.registrar_pago(empleado_id, leer(PagoSalarioIn), current_user)), 201


@bp.post("/pagos-salarios/<pago_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_pago(pago_id):
    return jsonify(service.anular_pago(pago_id, leer(AnularIn).motivo, current_user))
