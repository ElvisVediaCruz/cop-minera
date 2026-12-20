"""Finanzas de socios: multas de reuniones (con sus pagos), comisiones a favor y estado de cuenta.

Una multa es un documento de `deudas_socios` con `origen: "asistencia"`: nace al cerrar una lista con una falta
no justificada. Se paga en efectivo con el cajero o se descuenta del dividendo (pago con método `dividendo`).
Las comisiones son siempre a favor del socio: se pagan en efectivo o se suman al próximo dividendo.
"""

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, periodo_de, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..personas.service import nombre_completo
from ..utils.dinero import d128, dec, sumar, texto
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.ids import a_object_id
from ..utils.paginacion import paginar
from ..utils.serial import a_json

_FECHAS = ("fecha", "fecha_pago", "fecha_registro", "fecha_reunion")
MODULO = "finanzas"
ORIGEN_MULTA = "asistencia"
METODO_DIVIDENDO = "dividendo"
ABIERTAS = ("pendiente", "parcial")


def filtro_multas(filtro=None, incluir_anulados=False):
    """Filtro base de las multas (descarta deudas antiguas de otros orígenes)."""
    return no_anulados({**(filtro or {}), "origen": ORIGEN_MULTA}, incluir_anulados)


# --- Socios (consultas auxiliares) ----------------------------------------------------

def _socio(socio_id, session=None):
    return buscar("socios", socio_id, "SOCIO_NO_ENCONTRADO", "El socio no existe.", session)


def _nombres_socios(socio_ids):
    db = get_db()
    socios = {s["_id"]: s for s in db.socios.find({"_id": {"$in": list(set(socio_ids))}})}
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in socios.values()]}})}
    return {sid: {"numero_socio": s["numero_socio"], "nombre": nombre_completo(personas.get(s["persona_id"], {}))}
            for sid, s in socios.items()}


def _con_socio(registros, fechas=_FECHAS):
    nombres = _nombres_socios([r["socio_id"] for r in registros])
    filas = []
    for r in registros:
        fila = a_json(r, fechas)
        fila["socio"] = nombres.get(r["socio_id"], {"numero_socio": "?", "nombre": "?"})
        filas.append(fila)
    return filas


def _filtro_socio(filtro, socio_id):
    if socio_id:
        filtro["socio_id"] = a_object_id(socio_id)
    return filtro


def _rango(desde, hasta):
    rango = {}
    if desde:
        rango["$gte"] = fecha_a_dt(desde)
    if hasta:
        rango["$lte"] = fecha_a_dt(hasta)
    return rango


# --- Multas ---------------------------------------------------------------------------

def _estado_multa(inicial, pagado):
    saldo = dec(inicial) - dec(pagado)
    if saldo <= 0:
        return "pagada"
    return "parcial" if dec(pagado) > 0 else "pendiente"


def crear_multa(socio_id, concepto, monto, reunion, asistencia_id, usuario, session):
    """La crea el cierre de la lista de asistencia."""
    doc = {
        "socio_id": socio_id,
        "concepto": concepto,
        "origen": ORIGEN_MULTA,
        "referencia_id": asistencia_id,
        "reunion_id": reunion["_id"],
        "tipo_actividad": reunion["tipo_actividad"],
        "titulo_reunion": reunion["titulo"],
        "fecha_reunion": reunion["fecha"],
        "monto_inicial": d128(monto),
        "monto_pagado": d128(0),
        "saldo_pendiente": d128(monto),
        "fecha_registro": fecha_a_dt(hoy_bolivia()),
        "estado": "pendiente",
        "anulado": False,
        **sello(usuario),
    }
    doc["_id"] = get_db().deudas_socios.insert_one(doc, session=session).inserted_id
    auditoria.registrar("crear", MODULO, "deudas_socios", doc["_id"], usuario, valor_nuevo=a_json(doc, _FECHAS), session=session)
    return doc


def anular_multa_interna(multa, motivo, usuario, session):
    """Anula una multa que ya no corresponde. Lo ya pagado vuelve al socio como comisión de devolución."""
    get_db().deudas_socios.update_one({"_id": multa["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=session)
    auditoria.registrar("anular", MODULO, "deudas_socios", multa["_id"], usuario, motivo=motivo, session=session)
    pagado = dec(multa["monto_pagado"])
    if pagado > 0:
        crear_comision_interna(multa["socio_id"], f"Devolución de multa · {multa['concepto']}", pagado, hoy_bolivia(),
                               usuario, session, descripcion=motivo, origen="devolucion_multa", multa_id=multa["_id"])
    return pagado


def recalcular_multa(multa_id, session):
    db = get_db()
    multa = db.deudas_socios.find_one({"_id": multa_id}, session=session)
    pagado = sumar(p["monto"] for p in db.pagos_socios.find(no_anulados({"deuda_id": multa_id}), session=session))
    db.deudas_socios.update_one({"_id": multa_id}, {"$set": {
        "monto_pagado": d128(pagado),
        "saldo_pendiente": d128(dec(multa["monto_inicial"]) - pagado),
        "estado": _estado_multa(multa["monto_inicial"], pagado),
    }}, session=session)


def listar_multas(*, socio_id=None, estado=None, desde=None, hasta=None, incluir_anulados=False, pagina=1, por_pagina=20):
    filtro = _filtro_socio(filtro_multas({}, incluir_anulados), socio_id)
    if estado == "abiertas":
        filtro["estado"] = {"$in": list(ABIERTAS)}
    elif estado:
        filtro["estado"] = estado
    rango = _rango(desde, hasta)
    if rango:
        filtro["fecha_reunion"] = rango
    registros = list(get_db().deudas_socios.find(filtro).sort([("fecha_reunion", -1), ("creado_en", -1)]))
    resultado = paginar(_con_socio(registros), pagina, por_pagina)
    vigentes = [r for r in registros if not r.get("anulado")]
    resultado["saldo_total"] = texto(sumar(r["saldo_pendiente"] for r in vigentes))
    resultado["monto_total"] = texto(sumar(r["monto_inicial"] for r in vigentes))
    return resultado


def _buscar_multa(multa_id, session=None):
    multa = buscar("deudas_socios", multa_id, "MULTA_NO_ENCONTRADA", "La multa no existe.", session)
    if multa.get("origen") != ORIGEN_MULTA:
        raise ApiError(404, "MULTA_NO_ENCONTRADA", "La multa no existe.")
    return multa


def obtener_multa(multa_id):
    multa = _buscar_multa(multa_id)
    fila = _con_socio([multa])[0]
    pagos = get_db().pagos_socios.find({"deuda_id": multa["_id"]}).sort("fecha_pago", -1)
    fila["pagos"] = [a_json(p, _FECHAS) for p in pagos]
    return fila


def multas_abiertas(socio_ids, session=None):
    """{socio_id: [multas abiertas, de la más antigua a la más nueva]}."""
    por_socio = {}
    filtro = filtro_multas({"socio_id": {"$in": socio_ids}, "estado": {"$in": list(ABIERTAS)}})
    for m in get_db().deudas_socios.find(filtro, session=session).sort([("fecha_reunion", 1), ("creado_en", 1)]):
        por_socio.setdefault(m["socio_id"], []).append(m)
    return por_socio


# --- Pagos de multas ------------------------------------------------------------------

def aplicar_pago(multa, monto, fecha, metodo, usuario, session, comprobante=None, observaciones=None,
                 entrega_dividendo_id=None):
    """Registra un pago (parcial o total) de una multa y actualiza su saldo."""
    pago = {
        "socio_id": multa["socio_id"],
        "concepto": "multa",
        "deuda_id": multa["_id"],
        "monto": d128(monto),
        "fecha_pago": fecha_a_dt(fecha),
        "metodo_pago": metodo,
        "comprobante": comprobante,
        "observaciones": observaciones,
        "entrega_dividendo_id": entrega_dividendo_id,
        "anulado": False,
        **sello(usuario),
    }
    db = get_db()
    pago["_id"] = db.pagos_socios.insert_one(pago, session=session).inserted_id
    recalcular_multa(multa["_id"], session)
    auditoria.registrar("crear", MODULO, "pagos_socios", pago["_id"], usuario, valor_nuevo=a_json(pago, _FECHAS),
                        session=session)
    return pago


def registrar_pago(multa_id, datos, usuario):
    with transaccion() as s:
        multa = _buscar_multa(multa_id, s)
        exigir_no_anulado(multa, "La multa está anulada.")
        saldo = dec(multa["saldo_pendiente"])
        if saldo <= 0:
            raise ApiError(409, "MULTA_PAGADA", "Esta multa ya está pagada.")
        if datos.monto > saldo:
            raise error_campos({"monto": f"No puede superar el saldo de la multa (Bs {texto(saldo)})."},
                               status=422, codigo="MONTO_MAYOR_AL_SALDO")
        pago = aplicar_pago(multa, datos.monto, datos.fecha_pago, datos.metodo_pago, usuario, s,
                            comprobante=datos.comprobante, observaciones=datos.observaciones)
    return _con_socio([pago])[0]


def listar_pagos(*, socio_id=None, metodo=None, desde=None, hasta=None, incluir_anulados=False, pagina=1, por_pagina=20):
    filtro = _filtro_socio(no_anulados({"concepto": "multa"}, incluir_anulados), socio_id)
    if metodo:
        filtro["metodo_pago"] = metodo
    rango = _rango(desde, hasta)
    if rango:
        filtro["fecha_pago"] = rango
    db = get_db()
    registros = list(db.pagos_socios.find(filtro).sort([("fecha_pago", -1), ("creado_en", -1)]))
    resultado = paginar(_con_socio(registros), pagina, por_pagina)
    multas = {m["_id"]: m["concepto"] for m in db.deudas_socios.find(
        {"_id": {"$in": [a_object_id(f["deuda_id"]) for f in resultado["datos"] if f.get("deuda_id")]}})}
    for fila in resultado["datos"]:
        fila["multa"] = multas.get(a_object_id(fila["deuda_id"])) if fila.get("deuda_id") else None
    resultado["monto_total"] = texto(sumar(r["monto"] for r in registros if not r.get("anulado")))
    return resultado


def anular_pago(pago_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        pago = buscar("pagos_socios", pago_id, "PAGO_NO_ENCONTRADO", "El pago no existe.", s)
        exigir_no_anulado(pago)
        if pago["metodo_pago"] == METODO_DIVIDENDO:
            raise ApiError(422, "PAGO_DE_DIVIDENDO", "Este pago se descontó del dividendo y no se puede anular.")
        multa = db.deudas_socios.find_one({"_id": pago.get("deuda_id")}, session=s)
        if multa and multa.get("anulado"):
            raise ApiError(422, "MULTA_ANULADA",
                           "La multa de este pago fue anulada y lo pagado ya se devolvió como comisión.")
        db.pagos_socios.update_one({"_id": pago["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        if multa:
            recalcular_multa(multa["_id"], s)
        auditoria.registrar("anular", MODULO, "pagos_socios", pago["_id"], usuario, motivo=motivo, session=s)
    return {"mensaje": "Pago anulado."}


# --- Comisiones (siempre a favor del socio) -------------------------------------------

def crear_comision_interna(socio_id, concepto, monto, fecha, usuario, session, descripcion=None, origen="manual",
                           multa_id=None):
    doc = {
        "socio_id": socio_id,
        "concepto": concepto,
        "descripcion": descripcion,
        "origen": origen,
        "multa_id": multa_id,
        "monto": d128(monto),
        "fecha": fecha_a_dt(fecha),
        "periodo": periodo_de(fecha),
        "estado": "pendiente",
        "fecha_pago": None,
        "metodo_pago": None,
        "comprobante": None,
        "entrega_dividendo_id": None,
        "anulado": False,
        **sello(usuario),
    }
    doc["_id"] = get_db().comisiones.insert_one(doc, session=session).inserted_id
    auditoria.registrar("crear", MODULO, "comisiones", doc["_id"], usuario, valor_nuevo=a_json(doc, _FECHAS), session=session)
    return doc


def listar_comisiones(*, socio_id=None, estado=None, incluir_anulados=False, pagina=1, por_pagina=20):
    filtro = _filtro_socio(no_anulados({}, incluir_anulados), socio_id)
    if estado:
        filtro["estado"] = estado
    registros = list(get_db().comisiones.find(filtro).sort([("fecha", -1), ("creado_en", -1)]))
    resultado = paginar(_con_socio(registros), pagina, por_pagina)
    resultado["total_pendiente"] = texto(sumar(r["monto"] for r in registros
                                               if r["estado"] == "pendiente" and not r.get("anulado")))
    return resultado


def crear_comision(datos, usuario):
    socio = _socio(datos.socio_id)
    with transaccion() as s:
        doc = crear_comision_interna(socio["_id"], datos.concepto, datos.monto, datos.fecha, usuario, s,
                                     descripcion=datos.descripcion)
    return _con_socio([doc])[0]


def comisiones_pendientes(socio_ids, session=None):
    """{socio_id: [comisiones pendientes]}."""
    por_socio = {}
    for c in get_db().comisiones.find(no_anulados({"socio_id": {"$in": socio_ids}, "estado": "pendiente"}), session=session):
        por_socio.setdefault(c["socio_id"], []).append(c)
    return por_socio


def _comision_pendiente(comision_id, session):
    doc = buscar("comisiones", comision_id, "COMISION_NO_ENCONTRADA", "La comisión no existe.", session)
    exigir_no_anulado(doc)
    if doc["estado"] == "pagada":
        raise ApiError(409, "YA_PAGADA", "La comisión ya se pagó en efectivo.")
    if doc["estado"] == "aplicada":
        raise ApiError(409, "YA_APLICADA", "La comisión ya se sumó a un dividendo.")
    return doc


def marcar_comision_pagada(comision_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        doc = _comision_pendiente(comision_id, s)
        cambios = {"estado": "pagada", "fecha_pago": fecha_a_dt(datos.fecha_pago), "metodo_pago": datos.metodo_pago,
                   "comprobante": datos.comprobante}
        db.comisiones.update_one({"_id": doc["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "comisiones", doc["_id"], usuario,
                            valor_anterior={"estado": "pendiente"}, valor_nuevo=a_json(cambios, _FECHAS), session=s)
    return {"mensaje": "Comisión pagada."}


def anular_comision(comision_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        doc = _comision_pendiente(comision_id, s)
        db.comisiones.update_one({"_id": doc["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        auditoria.registrar("anular", MODULO, "comisiones", doc["_id"], usuario, motivo=motivo, session=s)
    return {"mensaje": "Comisión anulada."}


# --- Estado de cuenta -----------------------------------------------------------------

def estado_de_cuenta(socio_id):
    db = get_db()
    socio = _socio(socio_id)
    sid = socio["_id"]
    multas = list(db.deudas_socios.find(filtro_multas({"socio_id": sid, "estado": {"$in": list(ABIERTAS)}}))
                  .sort("fecha_reunion", -1))
    comisiones = list(db.comisiones.find(no_anulados({"socio_id": sid, "estado": "pendiente"})).sort("fecha", -1))
    ultima_entrega = db.entregas_dividendos.find_one({"socio_id": sid}, sort=[("creado_en", -1)])

    movimientos = []
    for m in db.deudas_socios.find(filtro_multas({"socio_id": sid})):
        movimientos.append({"fecha": m["fecha_reunion"], "tipo": "Multa", "detalle": m["concepto"],
                            "monto": m["monto_inicial"]})
    for p in db.pagos_socios.find(no_anulados({"socio_id": sid, "concepto": "multa"})):
        metodo = "descontado del dividendo" if p["metodo_pago"] == METODO_DIVIDENDO else p["metodo_pago"]
        movimientos.append({"fecha": p["fecha_pago"], "tipo": "Pago de multa", "detalle": metodo, "monto": p["monto"]})
    for c in db.comisiones.find(no_anulados({"socio_id": sid})):
        estado = {"pendiente": "por cobrar", "pagada": "pagada", "aplicada": "sumada al dividendo"}[c["estado"]]
        movimientos.append({"fecha": c["fecha"], "tipo": "Comisión", "detalle": f"{c['concepto']} ({estado})",
                            "monto": c["monto"]})
    for e in db.entregas_dividendos.find({"socio_id": sid}):
        movimientos.append({"fecha": e["creado_en"], "tipo": "Dividendo",
                            "detalle": f"Neto {'cobrado' if e['estado_cobro'] == 'cobrado' else 'por cobrar'}",
                            "monto": e["monto_neto"]})
    movimientos.sort(key=lambda m: m["fecha"], reverse=True)

    return {
        "multas_pendientes": texto(sumar(m["saldo_pendiente"] for m in multas)),
        "comisiones_pendientes": texto(sumar(c["monto"] for c in comisiones)),
        "ultimo_dividendo": texto(ultima_entrega["monto_neto"]) if ultima_entrega else None,
        "multas": [a_json(m, _FECHAS) for m in multas],
        "comisiones": [a_json(c, _FECHAS) for c in comisiones],
        "movimientos": [a_json(m, ("fecha",)) for m in movimientos[:30]],
    }

