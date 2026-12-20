"""Semanas de producción (las abre y cierra el cajero), periodos de 4 semanas y ventas de oro.

Una semana se abre con su fecha de inicio y se cierra cuando el cajero decide: ahí se registran los
gramos, quién entregó el oro y qué socios trabajaron. Una semana cerrada ya se puede vender.
Cada 4 semanas cerradas se forma un periodo, que solo sirve para agruparlas.
"""

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..personas.service import nombre_completo
from ..utils.dinero import d128, sumar, texto
from ..utils.fechas import fecha_a_dt
from ..utils.ids import a_object_id
from ..utils.serial import a_json
from ..utils.texto import orden_natural
from ..utils.tiempo import ahora

MODULO = "oro"
_FECHAS = ("fecha_inicio", "fecha_fin", "fecha_venta")
SEMANAS_POR_PERIODO = 4
_CERRADAS = ("disponible", "vendida")


def _semana(semana_id, session=None):
    return buscar("produccion", semana_id, "SEMANA_NO_ENCONTRADA", "La semana no existe.", session)


def etiqueta_semana(semana, periodo_numero=None):
    return f"P{periodo_numero} · S{semana['numero']}" if periodo_numero else f"S{semana['numero']}"


def nombres_socios(socio_ids, session=None):
    """{socio_id: "001 · Nombre Apellido"}."""
    db = get_db()
    socios = list(db.socios.find({"_id": {"$in": list(set(socio_ids))}}, session=session))
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in socios]}}, session=session)}
    return {s["_id"]: f"{s['numero_socio']} · {nombre_completo(personas.get(s['persona_id'], {}))}" for s in socios}


def _serializar_semanas(semanas):
    db = get_db()
    nombres = nombres_socios([sid for s in semanas for sid in s.get("socios_ids", [])])
    periodos = {p["_id"]: p["numero"] for p in db.periodos.find({"_id": {"$in": [s.get("periodo_id") for s in semanas]}})}
    filas = []
    for s in semanas:
        fila = a_json(s, _FECHAS)
        fila["periodo_numero"] = periodos.get(s.get("periodo_id"))
        fila["etiqueta"] = etiqueta_semana(s, fila["periodo_numero"])
        socios = [{"id": str(sid), "nombre": nombres.get(sid, "")} for sid in s.get("socios_ids", [])]
        fila["socios"] = sorted(socios, key=lambda x: orden_natural(x["nombre"]))
        filas.append(fila)
    return filas


# --- Semanas --------------------------------------------------------------------------

def listar_semanas(estado=None, periodo_id=None, incluir_anulados=False):
    filtro = no_anulados({}, incluir_anulados)
    if estado:
        filtro["estado"] = estado
    if periodo_id:
        filtro["periodo_id"] = a_object_id(periodo_id)
    return _serializar_semanas(list(get_db().produccion.find(filtro).sort("numero", -1)))


def obtener_semana(semana_id):
    return _serializar_semanas([_semana(semana_id)])[0]


def _ultima(session=None):
    return get_db().produccion.find_one(no_anulados({}), sort=[("numero", -1)], session=session)


def abrir_semana(datos, usuario):
    db = get_db()
    with transaccion() as s:
        ultima = _ultima(s)
        if ultima and ultima["estado"] == "abierta":
            raise ApiError(422, "SEMANA_ABIERTA", f"Cierre primero la semana {ultima['numero']}.")
        if ultima and datos.fecha_inicio <= ultima["fecha_fin"].date():
            raise error_campos({"fecha_inicio": "Debe ser posterior al cierre de la semana anterior "
                                                f"({ultima['fecha_fin'].date().strftime('%d/%m/%Y')})."},
                               status=422, codigo="FECHA_INVALIDA")
        semana = {
            "numero": (ultima["numero"] + 1) if ultima else 1,
            "fecha_inicio": fecha_a_dt(datos.fecha_inicio),
            "fecha_fin": None,
            "estado": "abierta",
            "gramos": None,
            "entregado_por": None,
            "socios_ids": [],
            "periodo_id": None,
            "venta_id": None,
            "observaciones": datos.observaciones,
            "anulado": False,
            **sello(usuario),
        }
        semana["_id"] = db.produccion.insert_one(semana, session=s).inserted_id
        auditoria.registrar("crear", MODULO, "produccion", semana["_id"], usuario, valor_nuevo=a_json(semana, _FECHAS), session=s)
    return obtener_semana(str(semana["_id"]))


def _entregador(datos, session):
    db = get_db()
    if datos.tipo == "socio":
        doc = db.socios.find_one({"_id": a_object_id(datos.id), "estado": "activo"}, session=session)
    else:
        doc = db.empleados.find_one({"_id": a_object_id(datos.id), "estado": "activo"}, session=session)
    if doc is None:
        raise error_campos({"entregado_por": f"El {datos.tipo} elegido no existe o no está activo."}, status=422,
                           codigo="ENTREGADOR_INVALIDO")
    persona = db.personas.find_one({"_id": doc["persona_id"]}, session=session) or {}
    nombre = nombre_completo(persona)
    if datos.tipo == "socio":
        nombre = f"{doc['numero_socio']} · {nombre}"
    else:
        nombre = f"{nombre} ({doc['cargo']})"
    return {"tipo": datos.tipo, "id": doc["_id"], "nombre": nombre}


def _formar_periodo(usuario, session):
    """Si ya hay 4 semanas cerradas sin periodo, forma el siguiente periodo con ellas."""
    db = get_db()
    sueltas = list(db.produccion.find(no_anulados({"periodo_id": None, "estado": {"$in": list(_CERRADAS)}}),
                                      session=session).sort("numero", 1))
    if len(sueltas) < SEMANAS_POR_PERIODO:
        return None
    grupo = sueltas[:SEMANAS_POR_PERIODO]
    ultimo = db.periodos.find_one({}, sort=[("numero", -1)], session=session)
    periodo = {
        "numero": (ultimo["numero"] + 1) if ultimo else 1,
        "fecha_inicio": grupo[0]["fecha_inicio"],
        "fecha_fin": grupo[-1]["fecha_fin"],
        "semanas_ids": [x["_id"] for x in grupo],
        **sello(usuario),
    }
    periodo["_id"] = db.periodos.insert_one(periodo, session=session).inserted_id
    db.produccion.update_many({"_id": {"$in": periodo["semanas_ids"]}}, {"$set": {"periodo_id": periodo["_id"]}},
                              session=session)
    auditoria.registrar("crear", MODULO, "periodos", periodo["_id"], usuario, valor_nuevo=a_json(periodo, _FECHAS),
                        session=session)
    return periodo


def cerrar_semana(semana_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        semana = _semana(semana_id, s)
        exigir_no_anulado(semana)
        if semana["estado"] != "abierta":
            raise ApiError(409, "SEMANA_CERRADA", "La semana ya está cerrada.")
        if datos.fecha_fin < semana["fecha_inicio"].date():
            raise error_campos({"fecha_fin": "No puede ser anterior al inicio de la semana."}, status=422,
                               codigo="FECHA_INVALIDA")
        ids = [a_object_id(x) for x in datos.socios_ids]
        # Un socio deshabilitado no trabaja ni recibe dividendo mientras siga así.
        validos = db.socios.count_documents({"_id": {"$in": ids}, "estado": "activo", "habilitado": True}, session=s)
        if validos != len(ids):
            raise error_campos({"socios_ids": "Algún socio elegido no existe, no está activo o está deshabilitado."},
                               status=422, codigo="SOCIO_INVALIDO")
        cambios = {
            "fecha_fin": fecha_a_dt(datos.fecha_fin),
            "estado": "disponible",
            "gramos": d128(datos.gramos),
            "entregado_por": _entregador(datos.entregado_por, s),
            "socios_ids": ids,
            "fecha_cierre": ahora(),
        }
        if datos.observaciones:
            cambios["observaciones"] = datos.observaciones
        db.produccion.update_one({"_id": semana["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("cerrar", MODULO, "produccion", semana["_id"], usuario, valor_nuevo=a_json(cambios, _FECHAS),
                            session=s)
        periodo = _formar_periodo(usuario, s)
    datos_semana = obtener_semana(semana_id)
    datos_semana["periodo_formado"] = periodo["numero"] if periodo else None
    return datos_semana


def anular_semana(semana_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        semana = _semana(semana_id, s)
        exigir_no_anulado(semana)
        if semana["estado"] == "vendida":
            raise ApiError(422, "SEMANA_VENDIDA", "La semana ya se vendió: anule primero la venta.")
        if semana.get("periodo_id"):
            raise ApiError(422, "SEMANA_EN_PERIODO", "La semana ya forma parte de un periodo y no se puede anular.")
        ultima = _ultima(s)
        if ultima["_id"] != semana["_id"]:
            raise ApiError(422, "NO_ES_LA_ULTIMA", f"Solo se puede anular la última semana (semana {ultima['numero']}).")
        db.produccion.update_one({"_id": semana["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        auditoria.registrar("anular", MODULO, "produccion", semana["_id"], usuario, motivo=motivo, session=s)
    return _serializar_semanas([db.produccion.find_one({"_id": semana["_id"]})])[0]


def entregadores():
    """Socios y empleados activos que pueden entregar el oro."""
    db = get_db()
    socios = list(db.socios.find({"estado": "activo"}))
    empleados = list(db.empleados.find({"estado": "activo"}))
    personas = {p["_id"]: p for p in db.personas.find(
        {"_id": {"$in": [x["persona_id"] for x in socios + empleados]}})}
    filas_socios = sorted(({"tipo": "socio", "id": str(x["_id"]), "numero_socio": x["numero_socio"],
                            "habilitado": bool(x.get("habilitado", True)),
                            "nombre": f"{x['numero_socio']} · {nombre_completo(personas.get(x['persona_id'], {}))}"}
                           for x in socios), key=lambda f: orden_natural(f["numero_socio"]))
    filas_empleados = sorted(({"tipo": "empleado", "id": str(x["_id"]),
                               "nombre": f"{nombre_completo(personas.get(x['persona_id'], {}))} ({x['cargo']})"}
                              for x in empleados), key=lambda f: f["nombre"])
    return {"socios": filas_socios, "empleados": filas_empleados}


# --- Periodos (solo agrupan 4 semanas) ------------------------------------------------

def _resumen_semanas(semanas):
    ventas_ids = {s["venta_id"] for s in semanas if s.get("venta_id")}
    ventas = list(get_db().ventas.find(no_anulados({"_id": {"$in": list(ventas_ids)}})))
    return {
        "gramos_producidos": texto(sumar(s["gramos"] for s in semanas)),
        "gramos_vendidos": texto(sumar(s["gramos"] for s in semanas if s["estado"] == "vendida")),
        "gramos_pendientes": texto(sumar(s["gramos"] for s in semanas if s["estado"] == "disponible")),
        "ventas": len(ventas),
    }


def listar_periodos():
    db = get_db()
    periodos = list(db.periodos.find({}).sort("numero", -1))
    semanas = {}
    for s in db.produccion.find(no_anulados({"periodo_id": {"$in": [p["_id"] for p in periodos]}})):
        semanas.setdefault(s["periodo_id"], []).append(s)
    filas = []
    for p in periodos:
        fila = a_json({k: v for k, v in p.items() if k != "semanas_ids"}, _FECHAS)
        fila["resumen"] = _resumen_semanas(semanas.get(p["_id"], []))
        filas.append(fila)
    return filas


def obtener_periodo(periodo_id):
    periodo = buscar("periodos", periodo_id, "PERIODO_NO_ENCONTRADO", "El periodo no existe.")
    semanas = list(get_db().produccion.find(no_anulados({"periodo_id": periodo["_id"]})).sort("numero", 1))
    datos = a_json({k: v for k, v in periodo.items() if k != "semanas_ids"}, _FECHAS)
    datos["resumen"] = _resumen_semanas(semanas)
    datos["semanas"] = _serializar_semanas(semanas)
    return datos


# --- Ventas ---------------------------------------------------------------------------

def registrar_venta(datos, usuario):
    db = get_db()
    with transaccion() as s:
        semanas = []
        for pid in datos.produccion_ids:
            prod = db.produccion.find_one({"_id": a_object_id(pid)}, session=s)
            if prod is None or prod.get("anulado"):
                raise ApiError(409, "SEMANA_ANULADA", "Una de las semanas elegidas no existe o fue anulada.")
            if prod["estado"] == "abierta":
                raise ApiError(409, "SEMANA_ABIERTA", f"La semana {prod['numero']} todavía no se cerró.")
            if prod["estado"] != "disponible":
                raise ApiError(409, "SEMANA_YA_VENDIDA", f"La semana {prod['numero']} ya fue vendida.")
            semanas.append(prod)
        semanas.sort(key=lambda p: p["numero"])
        venta = {
            "produccion_ids": [p["_id"] for p in semanas],
            "detalle_semanas": [{"produccion_id": p["_id"], "semana_numero": p["numero"], "gramos": p["gramos"],
                                 "socios_ids": p["socios_ids"]} for p in semanas],
            "gramos_total": d128(sumar(p["gramos"] for p in semanas)),
            "precio_por_gramo": d128(datos.precio_por_gramo),
            "total_bs": d128(datos.total_bs),
            "fecha_venta": fecha_a_dt(datos.fecha_venta),
            "comprador": datos.comprador,
            "comprobante": datos.comprobante,
            "distribucion_id": None,
            "anulado": False,
            **sello(usuario),
        }
        venta["_id"] = db.ventas.insert_one(venta, session=s).inserted_id
        for prod in semanas:
            # El filtro por estado evita vender dos veces la misma semana si dos personas venden a la vez.
            resultado = db.produccion.update_one({"_id": prod["_id"], "estado": "disponible"},
                                                 {"$set": {"estado": "vendida", "venta_id": venta["_id"]}}, session=s)
            if resultado.modified_count != 1:
                raise ApiError(409, "SEMANA_YA_VENDIDA", "Otra persona vendió una de estas semanas. Actualice la pantalla.")
        auditoria.registrar("crear", MODULO, "ventas", venta["_id"], usuario, valor_nuevo=a_json(venta, _FECHAS), session=s)
    return obtener_venta(str(venta["_id"]))


def texto_semanas(venta):
    return ", ".join(f"S{d['semana_numero']}" for d in venta["detalle_semanas"])


def serializar_venta(venta):
    datos = a_json(venta, _FECHAS)
    datos["semanas_texto"] = texto_semanas(venta)
    datos["modalidad"] = "Individual" if len(venta["detalle_semanas"]) == 1 else "Acumulada"
    return datos


def listar_ventas(desde=None, hasta=None, incluir_anulados=False, sin_distribuir=False):
    filtro = no_anulados({}, incluir_anulados)
    rango = {}
    if desde:
        rango["$gte"] = fecha_a_dt(desde)
    if hasta:
        rango["$lte"] = fecha_a_dt(hasta)
    if rango:
        filtro["fecha_venta"] = rango
    if sin_distribuir:
        filtro["distribucion_id"] = None
    ventas = list(get_db().ventas.find(filtro).sort("fecha_venta", -1))
    vigentes = [v for v in ventas if not v.get("anulado")]
    return {
        "datos": [serializar_venta(v) for v in ventas],
        "gramos_total": texto(sumar(v["gramos_total"] for v in vigentes)),
        "total_bs": texto(sumar(v["total_bs"] for v in vigentes)),
    }


def obtener_venta(venta_id):
    return serializar_venta(buscar("ventas", venta_id, "VENTA_NO_ENCONTRADA", "La venta no existe."))


def anular_venta(venta_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        venta = buscar("ventas", venta_id, "VENTA_NO_ENCONTRADA", "La venta no existe.", s)
        exigir_no_anulado(venta)
        if venta.get("distribucion_id"):
            raise ApiError(422, "VENTA_EN_DISTRIBUCION",
                           "La venta está incluida en una distribución de dividendos: quítela primero de esa distribución.")
        db.ventas.update_one({"_id": venta["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        db.produccion.update_many({"_id": {"$in": venta["produccion_ids"]}},
                                  {"$set": {"estado": "disponible", "venta_id": None}}, session=s)
        auditoria.registrar("anular", MODULO, "ventas", venta["_id"], usuario, motivo=motivo, session=s)
    return obtener_venta(venta_id)


def resumen_oro():
    db = get_db()
    semanas = list(db.produccion.find(no_anulados({"estado": {"$in": list(_CERRADAS)}})))
    ventas = list(db.ventas.find(no_anulados({})))
    pendientes = [p for p in semanas if p["estado"] == "disponible"]
    abierta = db.produccion.find_one(no_anulados({"estado": "abierta"}))
    return {
        "gramos_producidos": texto(sumar(p["gramos"] for p in semanas)),
        "gramos_vendidos": texto(sumar(p["gramos"] for p in semanas if p["estado"] == "vendida")),
        "gramos_pendientes": texto(sumar(p["gramos"] for p in pendientes)),
        "semanas_pendientes": len(pendientes),
        "total_ventas_bs": texto(sumar(v["total_bs"] for v in ventas)),
        "ventas_sin_distribuir": sum(1 for v in ventas if not v.get("distribucion_id")),
        "semana_abierta": a_json(abierta, _FECHAS),
    }
