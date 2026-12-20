from flask import Blueprint, jsonify, request, send_file
from flask_jwt_extended import current_user

from ..comun import leer
from ..permisos import requiere_permiso
from . import service
from .schemas import CobroIn, JustificacionIn, MarcarIn, MotivoIn, ReunionIn, ReunionPatch

bp = Blueprint("asistencia", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "asistencia.ver", "asistencia.gestionar"


@bp.get("/reuniones")
@requiere_permiso(VER)
def listar():
    return jsonify({"datos": service.listar(request.args.get("tipo_actividad"), request.args.get("estado"))})


@bp.post("/reuniones")
@requiere_permiso(GESTIONAR)
def crear():
    return jsonify(service.crear(leer(ReunionIn), current_user)), 201


@bp.get("/reuniones/<reunion_id>")
@requiere_permiso(VER)
def obtener(reunion_id):
    return jsonify(service.obtener(reunion_id))


@bp.patch("/reuniones/<reunion_id>")
@requiere_permiso(GESTIONAR)
def modificar(reunion_id):
    return jsonify(service.modificar(reunion_id, leer(ReunionPatch), current_user))


@bp.patch("/reuniones/<reunion_id>/asistencias/<socio_id>")
@requiere_permiso(GESTIONAR)
def marcar(reunion_id, socio_id):
    return jsonify(service.marcar(reunion_id, socio_id, leer(MarcarIn), current_user))


@bp.post("/reuniones/<reunion_id>/cerrar")
@requiere_permiso(GESTIONAR)
def cerrar(reunion_id):
    return jsonify(service.cerrar(reunion_id, current_user))


@bp.post("/reuniones/<reunion_id>/reabrir")
@requiere_permiso(GESTIONAR)
def reabrir(reunion_id):
    return jsonify(service.reabrir(reunion_id, leer(MotivoIn).motivo, current_user))


@bp.patch("/asistencias/<asistencia_id>/cobro")
@requiere_permiso(GESTIONAR)
def cobro(asistencia_id):
    return jsonify(service.cambiar_cobro(asistencia_id, leer(CobroIn), current_user))


@bp.post("/asistencias/<asistencia_id>/justificacion")
@requiere_permiso(GESTIONAR)
def justificacion(asistencia_id):
    datos = JustificacionIn.model_validate(request.form.to_dict())
    return jsonify(service.justificar(asistencia_id, datos, request.files.get("archivo"), current_user))


@bp.get("/justificaciones/<justificacion_id>/archivo")
@requiere_permiso(VER)
def archivo_justificacion(justificacion_id):
    doc, archivo = service.archivo_justificacion(justificacion_id)
    return send_file(archivo, download_name=f"certificado-{justificacion_id}", mimetype=doc.get("tipo_mime"))


@bp.get("/socios/<socio_id>/asistencias")
@requiere_permiso(VER, "socios.detalle")
def historial_socio(socio_id):
    return jsonify(service.historial_socio(socio_id))
