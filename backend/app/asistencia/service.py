"""Reuniones, congresos y ampliados: llamado de lista, justificaciones y multas por falta."""

from datetime import datetime, timezone

from .. import auditoria, configuracion
from ..almacenamiento import obtener_almacenamiento
from ..comun import buscar, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..finanzas.service import anular_multa_interna, crear_multa
from ..personas.service import nombre_completo
from ..utils.dinero import d128, dec, texto
from ..utils.fechas import ZONA_BOLIVIA, fecha_a_dt
from ..utils.ids import a_object_id
from ..utils.serial import a_json
from ..utils.texto import orden_natural
from ..utils.tiempo import ahora

MODULO = "asistencia"
_FECHAS = ("fecha", "fecha_presentacion")
_ETIQUETA = {"reunion": "reunión", "congreso": "congreso", "ampliado": "ampliado"}
_CLAVE_MULTA = {"reunion": "descuento_falta_reunion", "congreso": "descuento_falta_congreso",
                "ampliado": "descuento_falta_ampliado"}


def _minutos(hora):
    h, m = hora.split(":")
    return int(h) * 60 + int(m)


def _momento_local(fecha, hora):
    h, m = hora.split(":")
    local = datetime(fecha.year, fecha.month, fecha.day, int(h), int(m), tzinfo=ZONA_BOLIVIA)
    return local.astimezone(timezone.utc)


def _hora_actual():
    return datetime.now(ZONA_BOLIVIA).strftime("%H:%M")


def _reunion(reunion_id, session=None):
    return buscar("reuniones", reunion_id, "REUNION_NO_ENCONTRADA", "La actividad no existe.", session)


# --- Consultas ------------------------------------------------------------------------

def _resumen_reunion(r, conteo=None):
    datos = a_json({k: v for k, v in r.items() if k not in ("cierre_automatico",)}, _FECHAS)
    datos["tipo_etiqueta"] = _ETIQUETA[r["tipo_actividad"]].capitalize()
    if conteo is not None:
        datos["conteo"] = conteo
    return datos


def _conteo(asistencias):
    conteo = {"presente": 0, "atraso": 0, "falta": 0, "sin_registro": 0, "justificadas": 0}
    for a in asistencias:
        conteo[a["estado_asistencia"]] += 1
        if a.get("justificada"):
            conteo["justificadas"] += 1
    return conteo


def listar(tipo=None, estado=None):
    db = get_db()
    filtro = {}
    if tipo:
        filtro["tipo_actividad"] = tipo
    if estado:
        filtro["estado"] = estado
    reuniones = list(db.reuniones.find(filtro).sort([("fecha", -1), ("hora_inicio", -1)]))
    asistencias = {}
    for a in db.asistencias.find({"reunion_id": {"$in": [r["_id"] for r in reuniones]}}):
        asistencias.setdefault(a["reunion_id"], []).append(a)
    return [_resumen_reunion(r, _conteo(asistencias.get(r["_id"], []))) for r in reuniones]


def obtener(reunion_id):
    db = get_db()
    reunion = _reunion(reunion_id)
    asistencias = list(db.asistencias.find({"reunion_id": reunion["_id"]}))
    socios = {s["_id"]: s for s in db.socios.find({"_id": {"$in": [a["socio_id"] for a in asistencias]}})}
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in socios.values()]}})}
    multas = {m["_id"]: m for m in db.deudas_socios.find({"_id": {"$in": [a.get("deuda_id") for a in asistencias]}})}
    filas = []
    for a in asistencias:
        socio = socios.get(a["socio_id"], {})
        fila = a_json(a, _FECHAS)
        fila["numero_socio"] = socio.get("numero_socio")
        fila["nombre"] = nombre_completo(personas.get(socio.get("persona_id"), {}))
        multa = multas.get(a.get("deuda_id"))
        fila["multa"] = texto(multa["monto_inicial"]) if multa and not multa.get("anulado") else None
        filas.append(fila)
    filas.sort(key=lambda f: orden_natural(f["numero_socio"] or ""))
    datos = _resumen_reunion(reunion, _conteo(asistencias))
    datos["asistencias"] = filas
    datos["monto_falta"] = texto(reunion["monto_falta"])
    return datos


def historial_socio(socio_id):
    db = get_db()
    socio = buscar("socios", socio_id, "SOCIO_NO_ENCONTRADO", "El socio no existe.")
    asistencias = list(db.asistencias.find({"socio_id": socio["_id"]}))
    reuniones = {r["_id"]: r for r in db.reuniones.find({"_id": {"$in": [a["reunion_id"] for a in asistencias]}})}
    filas = []
    for a in asistencias:
        r = reuniones.get(a["reunion_id"])
        if r:
            filas.append({**a_json(a, _FECHAS), "reunion": _resumen_reunion(r)})
    filas.sort(key=lambda f: (f["reunion"]["fecha"], f["reunion"]["hora_inicio"]), reverse=True)
    return {"datos": filas, "conteo": _conteo(asistencias)}


# --- Crear y editar actividad ---------------------------------------------------------

def crear(datos, usuario):
    db = get_db()
    momento = ahora()
    reunion = {
        "tipo_actividad": datos.tipo_actividad,
        "titulo": datos.titulo,
        "descripcion": datos.descripcion,
        "fecha": fecha_a_dt(datos.fecha),
        "hora_inicio": datos.hora_inicio,
        "hora_cierre_automatico": datos.hora_cierre_automatico,
        "cierre_automatico": _momento_local(datos.fecha, datos.hora_cierre_automatico) if datos.hora_cierre_automatico else None,
        # Montos y tolerancia vigentes al crear: un cambio posterior en la configuración no la afecta.
        "monto_falta": d128(configuracion.obtener(_CLAVE_MULTA[datos.tipo_actividad])),
        "tolerancia_minutos": int(configuracion.obtener("tolerancia_minutos")),
        "estado": "abierta",
        "veces_reabierta": 0,
        "fecha_cierre": None,
        "cerrada_por": None,
        **sello(usuario, momento),
    }
    socios = list(db.socios.find({"estado": "activo"}, {"_id": 1}))
    with transaccion() as s:
        reunion["_id"] = db.reuniones.insert_one(reunion, session=s).inserted_id
        if socios:
            db.asistencias.insert_many([{
                "reunion_id": reunion["_id"], "socio_id": socio["_id"], "estado_asistencia": "sin_registro",
                "hora_llegada": None, "minutos_atraso": 0, "justificada": False, "justificacion_id": None,
                "cobrar_multa": True, "motivo_no_cobro": None, "deuda_id": None, **sello(usuario, momento),
            } for socio in socios], session=s)
        auditoria.registrar("crear", MODULO, "reuniones", reunion["_id"], usuario,
                            valor_nuevo={"titulo": datos.titulo, "socios_en_lista": len(socios)}, session=s)
    return obtener(str(reunion["_id"]))


def modificar(reunion_id, datos, usuario):
    db = get_db()
    reunion = _reunion(reunion_id)
    if reunion["estado"] != "abierta":
        raise ApiError(409, "LISTA_CERRADA", "La lista está cerrada. Reábrala para hacer cambios.")
    cambios = datos.model_dump(exclude_unset=True)
    if "hora_inicio" in cambios and db.asistencias.count_documents(
            {"reunion_id": reunion["_id"], "estado_asistencia": {"$ne": "sin_registro"}}):
        raise ApiError(422, "LISTA_INICIADA", "Ya se registró asistencia: la hora de inicio ya no se puede cambiar.")
    fecha = reunion["fecha"].date()
    if "hora_cierre_automatico" in cambios:
        hora = cambios["hora_cierre_automatico"]
        cambios["cierre_automatico"] = _momento_local(fecha, hora) if hora else None
    with transaccion() as s:
        db.reuniones.update_one({"_id": reunion["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "reuniones", reunion["_id"], usuario,
                            valor_anterior=a_json({k: reunion.get(k) for k in cambios}), valor_nuevo=a_json(cambios), session=s)
    return obtener(reunion_id)


# --- Llamado de lista -----------------------------------------------------------------

def _lista_editable(reunion, motivo):
    if reunion["estado"] != "abierta":
        raise ApiError(409, "LISTA_CERRADA", "La lista está cerrada. Reábrala para hacer cambios.")
    if reunion.get("veces_reabierta", 0) > 0 and not motivo:
        raise ApiError(400, "VALIDACION", "Revise los datos enviados.",
                       {"motivo": "Esta lista ya fue cerrada antes: indique el motivo del cambio."})


def _actualizar_asistencia(asistencia, cambios, usuario, motivo, session):
    anterior = {k: asistencia.get(k) for k in cambios}
    get_db().asistencias.update_one({"_id": asistencia["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}},
                                    session=session)
    auditoria.registrar("modificar", MODULO, "asistencias", asistencia["_id"], usuario,
                        valor_anterior=a_json(anterior), valor_nuevo=a_json(cambios), motivo=motivo, session=session)


def marcar(reunion_id, socio_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        reunion = _reunion(reunion_id, s)
        _lista_editable(reunion, datos.motivo)
        asistencia = db.asistencias.find_one({"reunion_id": reunion["_id"], "socio_id": a_object_id(socio_id)}, session=s)
        if asistencia is None:
            raise ApiError(404, "NO_ESTA_EN_LISTA", "El socio no está en esta lista.")

        if datos.estado == "presente":
            llegada = datos.hora_llegada or _hora_actual()
            minutos = max(0, _minutos(llegada) - _minutos(reunion["hora_inicio"]))
            # Llegar exactamente en el límite de tolerancia no es atraso.
            estado = "atraso" if minutos > reunion["tolerancia_minutos"] else "presente"
            cambios = {"estado_asistencia": estado, "hora_llegada": llegada, "minutos_atraso": minutos}
        else:
            cambios = {"estado_asistencia": datos.estado, "hora_llegada": None, "minutos_atraso": 0}
        if cambios["estado_asistencia"] != "falta":
            cambios.update({"justificada": False, "justificacion_id": None})
        _actualizar_asistencia(asistencia, cambios, usuario, datos.motivo, s)
    return obtener(reunion_id)


def cambiar_cobro(asistencia_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        asistencia = buscar("asistencias", asistencia_id, "ASISTENCIA_NO_ENCONTRADA", "El registro no existe.", s)
        reunion = db.reuniones.find_one({"_id": asistencia["reunion_id"]}, session=s)
        _lista_editable(reunion, datos.motivo)
        cambios = {"cobrar_multa": datos.cobrar_multa,
                   "motivo_no_cobro": None if datos.cobrar_multa else datos.motivo_no_cobro}
        _actualizar_asistencia(asistencia, cambios, usuario, datos.motivo or datos.motivo_no_cobro, s)
    return obtener(str(reunion["_id"]))


def justificar(asistencia_id, datos, archivo, usuario):
    db = get_db()
    with transaccion() as s:
        asistencia = buscar("asistencias", asistencia_id, "ASISTENCIA_NO_ENCONTRADA", "El registro no existe.", s)
        reunion = db.reuniones.find_one({"_id": asistencia["reunion_id"]}, session=s)
        _lista_editable(reunion, datos.motivo)
        if asistencia["estado_asistencia"] != "falta":
            raise ApiError(422, "NO_ES_FALTA", "Solo se justifica una falta.")
        clave, mime = None, None
        if archivo is not None and archivo.filename:
            from ..socios.documentos import _detectar_tipo
            contenido = archivo.read(10 * 1024 * 1024 + 1)
            mime, extension = _detectar_tipo(contenido)
            if mime is None or len(contenido) > 10 * 1024 * 1024:
                raise ApiError(400, "VALIDACION", "Revise los datos enviados.",
                               {"archivo": "Solo PDF, JPG o PNG de hasta 10 MB."})
            clave = obtener_almacenamiento().guardar(contenido, f"justificaciones/{asistencia['_id']}", extension)
        justificacion = {
            "asistencia_id": asistencia["_id"],
            "socio_id": asistencia["socio_id"],
            "reunion_id": asistencia["reunion_id"],
            "tipo_documento": "certificado_medico",
            "clave_archivo": clave,
            "tipo_mime": mime,
            "fecha_presentacion": fecha_a_dt(datos.fecha_presentacion),
            "estado": datos.estado,
            "observaciones": datos.observaciones,
            **sello(usuario),
        }
        justificacion["_id"] = db.justificaciones.insert_one(justificacion, session=s).inserted_id
        _actualizar_asistencia(asistencia, {"justificada": datos.estado == "aceptada",
                                            "justificacion_id": justificacion["_id"]}, usuario, datos.motivo, s)
    return obtener(str(reunion["_id"]))


def archivo_justificacion(justificacion_id):
    doc = buscar("justificaciones", justificacion_id, "JUSTIFICACION_NO_ENCONTRADA", "La justificación no existe.")
    archivo = obtener_almacenamiento().abrir(doc["clave_archivo"]) if doc.get("clave_archivo") else None
    if archivo is None:
        raise ApiError(404, "ARCHIVO_NO_DISPONIBLE", "Esta justificación no tiene archivo.")
    return doc, archivo


# --- Cierre y reapertura --------------------------------------------------------------

def _multa_requerida(reunion, a):
    """Monto de la multa que corresponde a esta asistencia, o None. Solo se multan las faltas sin justificar."""
    if not a.get("cobrar_multa", True):
        return None
    if a["estado_asistencia"] == "falta" and not a.get("justificada"):
        return dec(reunion["monto_falta"])
    return None


def cerrar(reunion_id, usuario):
    """Cierra la lista: sin registro → falta, y concilia las multas con el estado final de cada socio."""
    db = get_db()
    with transaccion() as s:
        reunion = _reunion(reunion_id, s)
        if reunion["estado"] != "abierta":
            raise ApiError(409, "LISTA_CERRADA", "La lista ya está cerrada.")
        db.asistencias.update_many({"reunion_id": reunion["_id"], "estado_asistencia": "sin_registro"},
                                   {"$set": {"estado_asistencia": "falta", **sello_cambio(usuario)}}, session=s)
        fecha = reunion["fecha"]
        concepto = f"Falta · {_ETIQUETA[reunion['tipo_actividad']]} del {fecha.strftime('%d/%m/%Y')}"
        resumen = {"creadas": 0, "anuladas": 0, "devoluciones": 0}

        for a in db.asistencias.find({"reunion_id": reunion["_id"]}, session=s):
            monto = _multa_requerida(reunion, a)
            actual = db.deudas_socios.find_one({"_id": a.get("deuda_id")}, session=s) if a.get("deuda_id") else None
            if actual and actual.get("anulado"):
                actual = None
            vigente = None
            if actual:
                if monto is not None and dec(actual["monto_inicial"]) == monto:
                    vigente = actual
                else:
                    # Lo ya pagado vuelve al socio como comisión de devolución.
                    if anular_multa_interna(actual, "Corrección de la lista de asistencia", usuario, s) > 0:
                        resumen["devoluciones"] += 1
                    resumen["anuladas"] += 1
            if monto is not None and vigente is None:
                vigente = crear_multa(a["socio_id"], concepto, monto, reunion, a["_id"], usuario, s)
                resumen["creadas"] += 1
            db.asistencias.update_one({"_id": a["_id"]}, {"$set": {"deuda_id": vigente["_id"] if vigente else None}},
                                      session=s)

        db.reuniones.update_one({"_id": reunion["_id"]}, {"$set": {
            "estado": "cerrada", "fecha_cierre": ahora(), "cerrada_por": usuario["_id"] if usuario else None,
            **sello_cambio(usuario),
        }}, session=s)
        auditoria.registrar("cerrar", MODULO, "reuniones", reunion["_id"], usuario, valor_nuevo=resumen, session=s)
    return {**obtener(reunion_id), "resultado_cierre": resumen}


def reabrir(reunion_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        reunion = _reunion(reunion_id, s)
        if reunion["estado"] != "cerrada":
            raise ApiError(409, "LISTA_ABIERTA", "La lista ya está abierta.")
        db.reuniones.update_one({"_id": reunion["_id"]}, {
            "$set": {"estado": "abierta", **sello_cambio(usuario)}, "$inc": {"veces_reabierta": 1}}, session=s)
        auditoria.registrar("reabrir", MODULO, "reuniones", reunion["_id"], usuario,
                            valor_anterior={"estado": "cerrada"}, valor_nuevo={"estado": "abierta"}, motivo=motivo, session=s)
    return obtener(reunion_id)


def cerrar_vencidas():
    """Tarea programada: cierra las listas cuya hora de cierre automático ya pasó."""
    cerradas = 0
    for reunion in get_db().reuniones.find({"estado": "abierta", "cierre_automatico": {"$ne": None, "$lte": ahora()}}):
        cerrar(str(reunion["_id"]), None)
        cerradas += 1
    return cerradas
