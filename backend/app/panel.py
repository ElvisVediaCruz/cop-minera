"""GET /panel: lo que cada rol tiene pendiente hoy."""

from datetime import timedelta

from flask import Blueprint, jsonify
from flask_jwt_extended import current_user

from .admin.service import listar_auditoria
from .comun import no_anulados, periodo_de
from .db import get_db
from .finanzas.service import filtro_multas
from .inventario.service import listar_alertas
from .oro.service import resumen_oro
from .permisos import requiere_sesion, tiene_permiso
from .utils.dinero import sumar, texto
from .utils.fechas import fecha_a_dt, hoy_bolivia
from .utils.serial import a_json

bp = Blueprint("panel", __name__, url_prefix="/api/v1")


def _economico(usuario):
    db = get_db()
    datos = {}
    if tiene_permiso(usuario, "oro.ver"):
        oro = resumen_oro()
        sin_distribuir = list(db.ventas.find(no_anulados({"distribucion_id": None})))
        datos["oro"] = {"gramos_pendientes": oro["gramos_pendientes"], "semanas_pendientes": oro["semanas_pendientes"],
                        "semana_abierta": oro["semana_abierta"], "ventas_sin_distribuir": len(sin_distribuir),
                        "monto_sin_distribuir": texto(sumar(v["total_bs"] for v in sin_distribuir))}
    if tiene_permiso(usuario, "finanzas.ver"):
        multas = list(db.deudas_socios.find(filtro_multas({"estado": {"$in": ["pendiente", "parcial"]}})))
        datos["multas"] = {"total": texto(sumar(m["saldo_pendiente"] for m in multas)),
                           "socios": len({m["socio_id"] for m in multas})}
        comisiones = list(db.comisiones.find(no_anulados({"estado": "pendiente"})))
        datos["comisiones"] = {"total": texto(sumar(c["monto"] for c in comisiones)),
                               "socios": len({c["socio_id"] for c in comisiones})}
    if tiene_permiso(usuario, "dividendos.ver"):
        borrador = db.distribuciones.find_one({"estado": "borrador"})
        datos["distribucion_borrador"] = str(borrador["_id"]) if borrador else None
        datos["entregas_sin_cobrar"] = db.entregas_dividendos.count_documents({"estado_cobro": "pendiente"})
    if tiene_permiso(usuario, "empleados.ver"):
        from .empleados.service import salarios_del_mes
        datos["salarios_pendientes"] = salarios_del_mes(periodo_de(hoy_bolivia()))["pendiente"]
    if tiene_permiso(usuario, "auditoria.ver"):
        datos["ultimos_cambios"] = listar_auditoria({}, 1, 5)["datos"]
    return datos


def _secretario():
    db = get_db()
    hoy = fecha_a_dt(hoy_bolivia())
    abiertas = []
    for r in db.reuniones.find({"estado": "abierta"}).sort("fecha", 1):
        fila = a_json(r, ("fecha",))
        fila["total"] = db.asistencias.count_documents({"reunion_id": r["_id"]})
        fila["sin_registro"] = db.asistencias.count_documents({"reunion_id": r["_id"], "estado_asistencia": "sin_registro"})
        abiertas.append(fila)
    hace_un_mes = hoy - timedelta(days=30)
    reuniones_mes = [r["_id"] for r in db.reuniones.find({"fecha": {"$gte": hace_un_mes}})]
    return {
        "listas_abiertas": abiertas,
        "proxima": a_json(db.reuniones.find_one({"fecha": {"$gte": hoy}, "estado": "abierta"}, sort=[("fecha", 1)]), ("fecha",)),
        "faltas_ultimo_mes": db.asistencias.count_documents({"reunion_id": {"$in": reuniones_mes}, "estado_asistencia": "falta"}),
        "justificadas_ultimo_mes": db.asistencias.count_documents(
            {"reunion_id": {"$in": reuniones_mes}, "estado_asistencia": "falta", "justificada": True}),
    }


def _operativo():
    db = get_db()
    combustibles = list(db.productos_inventario.find({"categoria": "combustible", "estado": "activo"}))
    fallas = [a_json(f, ("fecha_reporte",)) for f in db.fallas_operativas.find(
        no_anulados({"estado": {"$in": ["reportada", "en_reparacion"]}})).sort("fecha_reporte", -1)]
    return {
        "alertas": listar_alertas("pendiente")[:8],
        "combustible_disponible": texto(sumar(p["stock_actual"] for p in combustibles)),
        "fallas_abiertas": fallas,
    }


@bp.get("/panel")
@requiere_sesion
def panel():
    usuario = current_user
    datos = {"rol": usuario["rol"]}
    if usuario["rol"] in ("presidente", "cajero", "consejo_vigilancia"):
        datos.update(_economico(usuario))
        if tiene_permiso(usuario, "inventario.ver"):
            datos["alertas"] = listar_alertas("pendiente")[:5]
    if tiene_permiso(usuario, "asistencia.gestionar"):
        datos.update(_secretario())
    if usuario["rol"] == "capataz":
        datos.update(_operativo())
    return jsonify(datos)
