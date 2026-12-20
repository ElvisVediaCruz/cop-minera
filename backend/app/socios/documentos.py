import os

from flask import current_app

from .. import auditoria
from ..almacenamiento import obtener_almacenamiento
from ..db import get_db, transaccion
from ..errors import ApiError
from ..utils.fechas import dt_a_fecha, dt_a_iso, fecha_a_dt
from ..utils.ids import a_object_id, a_texto
from ..utils.tiempo import ahora
from .service import socio_existente

_NO_ENCONTRADO = ("DOCUMENTO_NO_ENCONTRADO", "El documento no existe.")

# Se reconoce el tipo por el contenido, no por el nombre ni por lo que diga el navegador.
_FIRMAS = (
    (b"%PDF-", "application/pdf", ".pdf"),
    (b"\xff\xd8\xff", "image/jpeg", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", "image/png", ".png"),
)


def _detectar_tipo(contenido):
    for firma, mime, extension in _FIRMAS:
        if contenido.startswith(firma):
            return mime, extension
    return None, None


def _nombre_seguro(nombre):
    nombre = os.path.basename((nombre or "").replace("\\", "/")).strip()
    return nombre[:150] or "documento"


def serializar(doc):
    return {
        "id": a_texto(doc["_id"]),
        "socio_id": a_texto(doc["socio_id"]),
        "tipo_documento": doc["tipo_documento"],
        "nombre_archivo": doc["nombre_archivo"],
        "tipo_mime": doc["tipo_mime"],
        "tamano_bytes": doc["tamano_bytes"],
        "fecha_emision": dt_a_fecha(doc.get("fecha_emision")),
        "observaciones": doc.get("observaciones"),
        "anulado": doc.get("anulado", False),
        "motivo_anulacion": doc.get("motivo_anulacion"),
        "creado_en": dt_a_iso(doc.get("creado_en")),
    }


def listar(socio_id, incluir_anulados=False):
    socio = socio_existente(socio_id)
    filtro = {"socio_id": socio["_id"]}
    if not incluir_anulados:
        filtro["anulado"] = False
    return [serializar(d) for d in get_db().documentos_socios.find(filtro).sort("creado_en", -1)]


def subir(socio_id, archivo, datos, usuario):
    socio = socio_existente(socio_id)
    if archivo is None or not archivo.filename:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {"archivo": "Seleccione un archivo."})

    maximo = current_app.config["MAX_ARCHIVO_BYTES"]
    contenido = archivo.read(maximo + 1)
    if len(contenido) > maximo:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.",
                       {"archivo": "El archivo supera el tamaño máximo de 10 MB."})
    if not contenido:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.", {"archivo": "El archivo está vacío."})
    mime, extension = _detectar_tipo(contenido)
    if mime is None:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.",
                       {"archivo": "Solo se permiten archivos PDF, JPG o PNG."})

    clave = obtener_almacenamiento().guardar(contenido, f"socios/{socio['_id']}", extension)
    momento = ahora()
    doc = {
        "socio_id": socio["_id"],
        "tipo_documento": datos.tipo_documento,
        "nombre_archivo": _nombre_seguro(archivo.filename),
        "clave_archivo": clave,
        "tipo_mime": mime,
        "tamano_bytes": len(contenido),
        "fecha_emision": fecha_a_dt(datos.fecha_emision),
        "observaciones": datos.observaciones,
        "anulado": False,
        "creado_en": momento,
        "creado_por": usuario["_id"],
        "actualizado_en": momento,
        "actualizado_por": usuario["_id"],
    }
    with transaccion() as s:
        doc["_id"] = get_db().documentos_socios.insert_one(doc, session=s).inserted_id
        auditoria.registrar("crear", "socios", "documentos_socios", doc["_id"], usuario,
                            valor_nuevo=serializar(doc), session=s)
    return serializar(doc)


def _buscar(documento_id, session=None):
    doc = get_db().documentos_socios.find_one({"_id": a_object_id(documento_id, *_NO_ENCONTRADO)}, session=session)
    if doc is None:
        raise ApiError(404, *_NO_ENCONTRADO)
    return doc


def abrir(documento_id):
    """Devuelve (documento, archivo abierto). Un documento anulado se puede seguir consultando."""
    doc = _buscar(documento_id)
    archivo = obtener_almacenamiento().abrir(doc["clave_archivo"])
    if archivo is None:
        raise ApiError(404, "ARCHIVO_NO_DISPONIBLE", "El archivo de este documento no está disponible.")
    return doc, archivo


def anular(documento_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        doc = _buscar(documento_id, s)
        if doc.get("anulado"):
            raise ApiError(409, "YA_ANULADO", "El documento ya está anulado.")
        momento = ahora()
        cambios = {
            "anulado": True,
            "anulado_por": usuario["_id"],
            "fecha_anulacion": momento,
            "motivo_anulacion": motivo,
            "actualizado_en": momento,
            "actualizado_por": usuario["_id"],
        }
        db.documentos_socios.update_one({"_id": doc["_id"]}, {"$set": cambios}, session=s)
        auditoria.registrar("anular", "socios", "documentos_socios", doc["_id"], usuario,
                            valor_anterior={"anulado": False}, valor_nuevo={"anulado": True},
                            motivo=motivo, session=s)
    return serializar({**doc, **cambios})
