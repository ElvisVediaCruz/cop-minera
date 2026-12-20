from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_bool, arg_fecha, leer
from ..permisos import requiere_permiso
from ..utils.paginacion import leer_paginacion
from . import service
from .schemas import AnularIn, ComisionIn, PagoComisionIn, PagoMultaIn

bp = Blueprint("finanzas", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "finanzas.ver", "finanzas.gestionar"


def _pag():
    pagina, por_pagina = leer_paginacion(request.args)
    return {"pagina": pagina, "por_pagina": por_pagina, "incluir_anulados": bool(arg_bool("incluir_anulados"))}


# Multas de reuniones
@bp.get("/multas")
@requiere_permiso(VER)
def listar_multas():
    a = request.args
    return jsonify(service.listar_multas(socio_id=a.get("socio_id"), estado=a.get("estado"),
                                         desde=arg_fecha("desde"), hasta=arg_fecha("hasta"), **_pag()))


@bp.get("/multas/pagos")
@requiere_permiso(VER)
def listar_pagos():
    a = request.args
    return jsonify(service.listar_pagos(socio_id=a.get("socio_id"), metodo=a.get("metodo_pago"),
                                        desde=arg_fecha("desde"), hasta=arg_fecha("hasta"), **_pag()))


@bp.post("/multas/pagos/<pago_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_pago(pago_id):
    return jsonify(service.anular_pago(pago_id, leer(AnularIn).motivo, current_user))


@bp.get("/multas/<multa_id>")
@requiere_permiso(VER)
def obtener_multa(multa_id):
    return jsonify(service.obtener_multa(multa_id))


@bp.post("/multas/<multa_id>/pagos")
@requiere_permiso(GESTIONAR)
def registrar_pago(multa_id):
    return jsonify(service.registrar_pago(multa_id, leer(PagoMultaIn), current_user)), 201


# Comisiones
@bp.get("/comisiones")
@requiere_permiso(VER)
def listar_comisiones():
    a = request.args
    return jsonify(service.listar_comisiones(socio_id=a.get("socio_id"), estado=a.get("estado"), **_pag()))


@bp.post("/comisiones")
@requiere_permiso(GESTIONAR)
def crear_comision():
    return jsonify(service.crear_comision(leer(ComisionIn), current_user)), 201


@bp.post("/comisiones/<comision_id>/marcar-pagada")
@requiere_permiso(GESTIONAR)
def marcar_pagada(comision_id):
    return jsonify(service.marcar_comision_pagada(comision_id, leer(PagoComisionIn), current_user))


@bp.post("/comisiones/<comision_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_comision(comision_id):
    return jsonify(service.anular_comision(comision_id, leer(AnularIn).motivo, current_user))


# Estado de cuenta
@bp.get("/socios/<socio_id>/estado-cuenta")
@requiere_permiso(VER)
def estado_cuenta(socio_id):
    return jsonify(service.estado_de_cuenta(socio_id))
