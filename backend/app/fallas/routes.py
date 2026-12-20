"""Fallas de maquinaria y del molino (las registra y actualiza el capataz)."""

from datetime import date
from typing import Literal

from flask import Blueprint, jsonify, request
from flask_jwt_extended import current_user
from pydantic import BaseModel, ConfigDict, model_validator

from .. import auditoria
from ..comun import buscar, datos_anulacion, exigir_no_anulado, leer, no_anulados, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..permisos import requiere_permiso
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.serial import a_json
from ..utils.validacion import opcional, texto, texto_opcional

bp = Blueprint("fallas", __name__, url_prefix="/api/v1")

VER, GESTIONAR = "fallas.ver", "fallas.gestionar"
_FECHAS = ("fecha_reporte", "fecha_solucion")
_ORDEN_PRIORIDAD = {"critica": 0, "alta": 1, "media": 2, "baja": 3}


class FallaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tipo_equipo: Literal["maquinaria", "molino", "vehiculo", "otro"]
    nombre_equipo: texto(2, 100)
    descripcion_falla: texto(3, 500)
    prioridad: Literal["baja", "media", "alta", "critica"]
    fecha_reporte: opcional(date) = None


class EstadoFallaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    estado: Literal["reportada", "en_reparacion", "solucionada"]
    solucion_aplicada: texto_opcional(500) = None
    fecha_solucion: opcional(date) = None

    @model_validator(mode="after")
    def solucion_completa(self):
        if self.estado == "solucionada" and not self.solucion_aplicada:
            raise ValueError("Describa la solución aplicada.")
        return self


class AnularIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    motivo: texto(3, 300)


def _falla(falla_id, session=None):
    return buscar("fallas_operativas", falla_id, "FALLA_NO_ENCONTRADA", "La falla no existe.", session)


@bp.get("/fallas")
@requiere_permiso(VER)
def listar():
    filtro = no_anulados({})
    estado = request.args.get("estado")
    if estado == "abiertas":
        filtro["estado"] = {"$in": ["reportada", "en_reparacion"]}
    elif estado:
        filtro["estado"] = estado
    for campo in ("prioridad", "tipo_equipo"):
        if request.args.get(campo):
            filtro[campo] = request.args[campo]
    fallas = [a_json(f, _FECHAS) for f in get_db().fallas_operativas.find(filtro).sort("fecha_reporte", -1)]
    fallas.sort(key=lambda f: (f["estado"] == "solucionada", _ORDEN_PRIORIDAD.get(f["prioridad"], 9)))
    return jsonify({"datos": fallas})


@bp.post("/fallas")
@requiere_permiso(GESTIONAR)
def crear():
    datos = leer(FallaIn)
    falla = {**datos.model_dump(), "fecha_reporte": fecha_a_dt(datos.fecha_reporte or hoy_bolivia()),
             "estado": "reportada", "fecha_solucion": None, "solucion_aplicada": None, "anulado": False,
             **sello(current_user)}
    with transaccion() as s:
        falla["_id"] = get_db().fallas_operativas.insert_one(falla, session=s).inserted_id
        auditoria.registrar("crear", "fallas", "fallas_operativas", falla["_id"], current_user,
                            valor_nuevo=a_json(falla, _FECHAS), session=s)
    return jsonify(a_json(falla, _FECHAS)), 201


@bp.get("/fallas/<falla_id>")
@requiere_permiso(VER)
def obtener(falla_id):
    return jsonify(a_json(_falla(falla_id), _FECHAS))


@bp.patch("/fallas/<falla_id>/estado")
@requiere_permiso(GESTIONAR)
def cambiar_estado(falla_id):
    datos = leer(EstadoFallaIn)
    with transaccion() as s:
        falla = _falla(falla_id, s)
        exigir_no_anulado(falla)
        cambios = {"estado": datos.estado}
        if datos.estado == "solucionada":
            cambios.update({"solucion_aplicada": datos.solucion_aplicada,
                            "fecha_solucion": fecha_a_dt(datos.fecha_solucion or hoy_bolivia())})
        elif datos.solucion_aplicada:
            cambios["solucion_aplicada"] = datos.solucion_aplicada
        if all(falla.get(k) == v for k, v in cambios.items()):
            raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
        get_db().fallas_operativas.update_one({"_id": falla["_id"]}, {"$set": {**cambios, **sello_cambio(current_user)}},
                                              session=s)
        auditoria.registrar("modificar", "fallas", "fallas_operativas", falla["_id"], current_user,
                            valor_anterior=a_json({k: falla.get(k) for k in cambios}), valor_nuevo=a_json(cambios), session=s)
    return jsonify(a_json(_falla(falla_id), _FECHAS))


@bp.post("/fallas/<falla_id>/anular")
@requiere_permiso(GESTIONAR)
def anular(falla_id):
    motivo = leer(AnularIn).motivo
    with transaccion() as s:
        falla = _falla(falla_id, s)
        exigir_no_anulado(falla)
        get_db().fallas_operativas.update_one({"_id": falla["_id"]}, {"$set": datos_anulacion(current_user, motivo)}, session=s)
        auditoria.registrar("anular", "fallas", "fallas_operativas", falla["_id"], current_user, motivo=motivo, session=s)
    return jsonify({"mensaje": "Reporte anulado."})
