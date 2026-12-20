from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user

from ..comun import arg_bool, arg_fecha, leer
from ..permisos import requiere_permiso
from ..utils.paginacion import leer_paginacion
from . import service
from .schemas import AnularIn, CompraIn, ProveedorIn, ProveedorPatch

bp = Blueprint("compras", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "compras.ver", "compras.gestionar"


@bp.get("/proveedores")
@requiere_permiso(VER)
def listar_proveedores():
    a = request.args
    return jsonify({"datos": service.listar_proveedores(buscar_texto=a.get("buscar"), tipo=a.get("tipo_proveedor"),
                                                        estado=a.get("estado"))})


@bp.post("/proveedores")
@requiere_permiso(GESTIONAR)
def crear_proveedor():
    return jsonify(service.crear_proveedor(leer(ProveedorIn), current_user)), 201


@bp.patch("/proveedores/<proveedor_id>")
@requiere_permiso(GESTIONAR)
def modificar_proveedor(proveedor_id):
    return jsonify(service.modificar_proveedor(proveedor_id, leer(ProveedorPatch), current_user))


@bp.get("/compras")
@requiere_permiso(VER)
def listar_compras():
    pagina, por_pagina = leer_paginacion(request.args)
    a = request.args
    return jsonify(service.listar_compras(proveedor_id=a.get("proveedor_id"), tipo=a.get("tipo_compra"),
                                          desde=arg_fecha("desde"), hasta=arg_fecha("hasta"),
                                          incluir_anulados=bool(arg_bool("incluir_anulados")),
                                          pagina=pagina, por_pagina=por_pagina))


@bp.post("/compras")
@requiere_permiso(GESTIONAR)
def crear_compra():
    return jsonify(service.crear_compra(leer(CompraIn), current_user)), 201


@bp.get("/compras/<compra_id>")
@requiere_permiso(VER)
def obtener_compra(compra_id):
    return jsonify(service.obtener_compra(compra_id))


@bp.post("/compras/<compra_id>/anular")
@requiere_permiso(GESTIONAR)
def anular_compra(compra_id):
    return jsonify(service.anular_compra(compra_id, leer(AnularIn).motivo, current_user))
