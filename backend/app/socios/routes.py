from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import current_user

from ..errors import ApiError
from ..permisos import requiere_permiso, tiene_permiso
from ..utils.paginacion import leer_paginacion
from . import documentos, service
from .schemas import ESTADOS_SOCIO, AnularIn, DocumentoIn, HabilitacionIn, SocioCrearIn, SocioPatchIn

bp = Blueprint("socios", __name__, url_prefix="/api/v1")


def _json():
    return request.get_json(silent=True) or {}


def _completo():
    return tiene_permiso(current_user, "socios.detalle")


def _bool_param(nombre):
    valor = request.args.get(nombre)
    if valor in (None, ""):
        return None
    if valor in ("true", "1"):
        return True
    if valor in ("false", "0"):
        return False
    raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {nombre: "Use true o false."})


@bp.get("/socios")
@requiere_permiso("socios.ver")
def listar():
    estado = request.args.get("estado") or None
    if estado and estado not in ESTADOS_SOCIO:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {"estado": "Valor no permitido."})
    pagina, por_pagina = leer_paginacion(request.args)
    completo = _completo()
    return jsonify(service.listar(
        buscar=request.args.get("buscar"),
        estado=estado,
        habilitado=_bool_param("habilitado") if completo else None,
        pagina=pagina,
        por_pagina=por_pagina,
        completo=completo,
    ))


@bp.get("/socios/siguiente-numero")
@requiere_permiso("socios.gestionar")
def siguiente_numero():
    return jsonify({"numero_socio": service.siguiente_numero()})


@bp.post("/socios")
@requiere_permiso("socios.gestionar")
def crear():
    datos = SocioCrearIn.model_validate(_json())
    return jsonify(service.crear(datos, current_user)), 201


@bp.get("/socios/<socio_id>")
@requiere_permiso("socios.ver")
def obtener(socio_id):
    return jsonify(service.obtener(socio_id, completo=_completo()))


@bp.patch("/socios/<socio_id>")
@requiere_permiso("socios.gestionar")
def actualizar(socio_id):
    datos = SocioPatchIn.model_validate(_json())
    return jsonify(service.actualizar(socio_id, datos, current_user))


@bp.post("/socios/<socio_id>/habilitacion")
@requiere_permiso("socios.gestionar")
def habilitacion(socio_id):
    datos = HabilitacionIn.model_validate(_json())
    return jsonify(service.cambiar_habilitacion(socio_id, datos, current_user))


@bp.get("/socios/<socio_id>/documentos")
@requiere_permiso("socios.detalle")
def listar_documentos(socio_id):
    incluir = request.args.get("incluir_anulados") in ("true", "1")
    return jsonify({"datos": documentos.listar(socio_id, incluir)})


@bp.post("/socios/<socio_id>/documentos")
@requiere_permiso("socios.gestionar")
def subir_documento(socio_id):
    datos = DocumentoIn.model_validate(request.form.to_dict())
    return jsonify(documentos.subir(socio_id, request.files.get("archivo"), datos, current_user)), 201


@bp.get("/documentos/<documento_id>/archivo")
@requiere_permiso("socios.detalle")
def descargar_documento(documento_id):
    doc, archivo = documentos.abrir(documento_id)
    return send_file(
        archivo,
        mimetype=doc["tipo_mime"],
        download_name=doc["nombre_archivo"],
        as_attachment=request.args.get("descargar") in ("true", "1"),
    )


@bp.post("/documentos/<documento_id>/anular")
@requiere_permiso("socios.gestionar")
def anular_documento(documento_id):
    datos = AnularIn.model_validate(_json())
    return jsonify(documentos.anular(documento_id, datos.motivo, current_user))
