"""Gastos (registro único de egresos) y créditos AJAM."""

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, periodo_de, sello
from ..db import get_db, transaccion
from ..errors import ApiError
from ..utils.dinero import d128, dec, sumar, texto
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.paginacion import paginar
from ..utils.serial import a_json

_FECHAS = ("fecha", "fecha_credito", "fecha_vencimiento", "fecha_pago")
ORIGENES = ("manual", "compra", "salario", "ajam")


# --- Gastos ---------------------------------------------------------------------------

def registrar_gasto(origen, referencia_id, concepto, categoria, monto, fecha, usuario, session,
                    metodo_pago=None, comprobante=None, descripcion=None):
    """Único punto donde se crea un egreso. Un mismo origen no genera dos gastos."""
    db = get_db()
    if origen != "manual" and db.gastos.find_one(no_anulados({"origen": origen, "referencia_id": referencia_id}),
                                                 session=session):
        raise ApiError(409, "GASTO_DUPLICADO", "Este egreso ya está registrado como gasto.")
    gasto = {
        "concepto": concepto,
        "categoria": categoria,
        "descripcion": descripcion,
        "monto": d128(monto),
        "fecha": fecha_a_dt(fecha),
        "periodo": periodo_de(fecha),
        "origen": origen,
        "referencia_id": referencia_id,
        "metodo_pago": metodo_pago,
        "comprobante": comprobante,
        "anulado": False,
        **sello(usuario),
    }
    gasto["_id"] = db.gastos.insert_one(gasto, session=session).inserted_id
    auditoria.registrar("crear", "gastos", "gastos", gasto["_id"], usuario, valor_nuevo=a_json(gasto, _FECHAS), session=session)
    return gasto


def anular_gasto_de(origen, referencia_id, motivo, usuario, session):
    db = get_db()
    gasto = db.gastos.find_one(no_anulados({"origen": origen, "referencia_id": referencia_id}), session=session)
    if gasto:
        db.gastos.update_one({"_id": gasto["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=session)
        auditoria.registrar("anular", "gastos", "gastos", gasto["_id"], usuario, motivo=motivo, session=session)


def listar_gastos(*, origen=None, categoria=None, periodo=None, desde=None, hasta=None, ocultar_salarios=False,
                  incluir_anulados=False, pagina=1, por_pagina=20):
    filtro = no_anulados({}, incluir_anulados)
    if origen:
        filtro["origen"] = origen
    if ocultar_salarios:
        filtro["origen"] = {"$ne": "salario"} if not origen else (origen if origen != "salario" else "__ninguno__")
    if categoria:
        filtro["categoria"] = categoria
    if periodo:
        filtro["periodo"] = periodo
    rango = {}
    if desde:
        rango["$gte"] = fecha_a_dt(desde)
    if hasta:
        rango["$lte"] = fecha_a_dt(hasta)
    if rango:
        filtro["fecha"] = rango
    registros = list(get_db().gastos.find(filtro).sort([("fecha", -1), ("creado_en", -1)]))
    vigentes = [r for r in registros if not r.get("anulado")]
    resultado = paginar([a_json(r, _FECHAS) for r in registros], pagina, por_pagina)
    resultado["totales"] = {o: texto(sumar(r["monto"] for r in vigentes if r["origen"] == o)) for o in ORIGENES
                            if not (ocultar_salarios and o == "salario")}
    resultado["total"] = len(registros)
    resultado["monto_total"] = texto(sumar(r["monto"] for r in vigentes))
    return resultado


def crear_gasto_manual(datos, usuario):
    with transaccion() as s:
        gasto = registrar_gasto("manual", None, datos.concepto, datos.categoria, datos.monto, datos.fecha, usuario, s,
                                datos.metodo_pago, datos.comprobante, datos.descripcion)
    return a_json(gasto, _FECHAS)


def anular_gasto_manual(gasto_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        gasto = buscar("gastos", gasto_id, "GASTO_NO_ENCONTRADO", "El gasto no existe.", s)
        exigir_no_anulado(gasto)
        if gasto["origen"] != "manual":
            raise ApiError(422, "GASTO_AUTOMATICO",
                           "Este gasto lo creó el sistema: anúlelo desde su origen (compra, salario o pago AJAM).")
        db.gastos.update_one({"_id": gasto["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        auditoria.registrar("anular", "gastos", "gastos", gasto["_id"], usuario, motivo=motivo, session=s)
    return {"mensaje": "Gasto anulado."}


# --- Créditos AJAM --------------------------------------------------------------------

def _estado_credito(credito):
    saldo = dec(credito["saldo_pendiente"])
    if saldo <= 0:
        return "cancelado"
    if credito["fecha_vencimiento"].date() < hoy_bolivia():
        return "vencido"
    return "parcial" if dec(credito["total_pagado"]) > 0 else "vigente"


def _serializar_credito(credito):
    datos = a_json(credito, _FECHAS)
    datos["estado"] = _estado_credito(credito)
    return datos


def _recalcular_credito(credito_id, session):
    db = get_db()
    credito = db.creditos_ajam.find_one({"_id": credito_id}, session=session)
    pagado = sumar(p["monto"] for p in db.pagos_ajam.find(no_anulados({"credito_ajam_id": credito_id}), session=session))
    db.creditos_ajam.update_one({"_id": credito_id}, {"$set": {
        "total_pagado": d128(pagado), "saldo_pendiente": d128(dec(credito["monto_credito"]) - pagado)}}, session=session)


def listar_creditos(estado=None):
    creditos = [_serializar_credito(c) for c in get_db().creditos_ajam.find(no_anulados()).sort("fecha_vencimiento", 1)]
    if estado:
        creditos = [c for c in creditos if c["estado"] == estado]
    return creditos


def obtener_credito(credito_id):
    credito = buscar("creditos_ajam", credito_id, "CREDITO_NO_ENCONTRADO", "El crédito no existe.")
    datos = _serializar_credito(credito)
    datos["pagos"] = [a_json(p, _FECHAS) for p in get_db().pagos_ajam.find({"credito_ajam_id": credito["_id"]})
                      .sort("fecha_pago", -1)]
    return datos


def crear_credito(datos, usuario):
    credito = {
        "concepto": datos.concepto,
        "monto_credito": d128(datos.monto_credito),
        "fecha_credito": fecha_a_dt(datos.fecha_credito),
        "fecha_vencimiento": fecha_a_dt(datos.fecha_vencimiento),
        "total_pagado": d128(0),
        "saldo_pendiente": d128(datos.monto_credito),
        "observaciones": datos.observaciones,
        "anulado": False,
        **sello(usuario),
    }
    with transaccion() as s:
        credito["_id"] = get_db().creditos_ajam.insert_one(credito, session=s).inserted_id
        auditoria.registrar("crear", "gastos", "creditos_ajam", credito["_id"], usuario,
                            valor_nuevo=a_json(credito, _FECHAS), session=s)
    return _serializar_credito(credito)


def registrar_pago_ajam(credito_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        credito = buscar("creditos_ajam", credito_id, "CREDITO_NO_ENCONTRADO", "El crédito no existe.", s)
        exigir_no_anulado(credito)
        if datos.monto > dec(credito["saldo_pendiente"]):
            raise error_campos({"monto": f"No puede superar el saldo (Bs {texto(credito['saldo_pendiente'])})."},
                               status=422, codigo="MONTO_MAYOR_AL_SALDO")
        pago = {
            "credito_ajam_id": credito["_id"],
            "monto": d128(datos.monto),
            "fecha_pago": fecha_a_dt(datos.fecha_pago),
            "metodo_pago": datos.metodo_pago,
            "comprobante": datos.comprobante,
            "observaciones": datos.observaciones,
            "anulado": False,
            **sello(usuario),
        }
        pago["_id"] = db.pagos_ajam.insert_one(pago, session=s).inserted_id
        _recalcular_credito(credito["_id"], s)
        registrar_gasto("ajam", pago["_id"], f"Pago AJAM · {credito['concepto']}", "administrativo", datos.monto,
                        datos.fecha_pago, usuario, s, datos.metodo_pago, datos.comprobante)
        auditoria.registrar("crear", "gastos", "pagos_ajam", pago["_id"], usuario, valor_nuevo=a_json(pago, _FECHAS), session=s)
    return obtener_credito(credito_id)


def anular_pago_ajam(pago_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        pago = buscar("pagos_ajam", pago_id, "PAGO_NO_ENCONTRADO", "El pago no existe.", s)
        exigir_no_anulado(pago)
        db.pagos_ajam.update_one({"_id": pago["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        _recalcular_credito(pago["credito_ajam_id"], s)
        anular_gasto_de("ajam", pago["_id"], motivo, usuario, s)
        auditoria.registrar("anular", "gastos", "pagos_ajam", pago["_id"], usuario, motivo=motivo, session=s)
    return obtener_credito(str(pago["credito_ajam_id"]))
