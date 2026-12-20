from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_bool, arg_fecha, leer
from ..permisos import requiere_permiso, tiene_permiso
from ..utils.paginacion import leer_paginacion
from . import service
from .schemas import AnularIn, CreditoAjamIn, GastoIn, PagoAjamIn

bp = Blueprint("gastos", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "compras.ver", "compras.gestionar"


@bp.get("/gastos")
@requiere_permiso(VER)
def listar_gastos():
    pagina, por_pagina = leer_paginacion(request.args)
    a = request.args
    return jsonify(service.listar_gastos(
        origen=a.get("origen"), categoria=a.get("categoria"), periodo=a.get("periodo"),
        desde=arg_fecha("desde"), hasta=arg_fecha("hasta"),
        # Quien no ve salarios (consejo de vigilancia) tampoco ve sus gastos.
        ocultar_salarios=not tiene_permiso(current_user, "empleados.ver"),
        incluir_anulados=bool(arg_bool("incluir_anulados")), pagina=pagina, por_pagina=por_pagina,
    ))


@bp.post("/gastos")
@requiere_permiso(GESTIONAR)
def crear_gasto():
    return jsonify(service.crear_gasto_manual(leer(GastoIn), current_user)), 201


@bp.post("/gastos/<gasto_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_gasto(gasto_id):
    return jsonify(service.anular_gasto_manual(gasto_id, leer(AnularIn).motivo, current_user))


@bp.get("/creditos-ajam")
@requiere_permiso(VER)
def listar_creditos():
    return jsonify({"datos": service.listar_creditos(request.args.get("estado"))})


@bp.post("/creditos-ajam")
@requiere_permiso(GESTIONAR)
def crear_credito():
    return jsonify(service.crear_credito(leer(CreditoAjamIn), current_user)), 201


@bp.get("/creditos-ajam/<credito_id>")
@requiere_permiso(VER)
def obtener_credito(credito_id):
    return jsonify(service.obtener_credito(credito_id))


@bp.post("/creditos-ajam/<credito_id>/pagos")
@requiere_permiso(GESTIONAR)
def pagar_credito(credito_id):
    return jsonify(service.registrar_pago_ajam(credito_id, leer(PagoAjamIn), current_user)), 201


@bp.post("/pagos-ajam/<pago_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_pago_ajam(pago_id):
    return jsonify(service.anular_pago_ajam(pago_id, leer(AnularIn).motivo, current_user))
