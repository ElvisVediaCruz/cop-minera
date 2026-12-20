"""Inventario: el stock solo cambia mediante movimientos. Incluye la estimación de agotamiento."""

import math
from datetime import timedelta

from .. import auditoria, configuracion
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..personas.service import mapa as mapa_personas
from ..personas.service import nombre_completo
from ..utils.dinero import d128, dec, sumar, texto
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.ids import a_object_id
from ..utils.serial import a_json
from ..utils.texto import normalizar
from ..utils.tiempo import ahora

MODULO = "inventario"
_FECHAS = ("fecha",)


def _producto(producto_id, session=None):
    return buscar("productos_inventario", producto_id, "PRODUCTO_NO_ENCONTRADO", "El producto no existe.", session)


# --- Estimación de agotamiento --------------------------------------------------------

def estimar(producto, session=None):
    """Días aproximados hasta agotarse, según el consumo de los últimos N días."""
    db = get_db()
    ventana = int(configuracion.obtener("dias_ventana_consumo"))
    minimos = int(configuracion.obtener("dias_minimos_historial"))
    dias_alerta = int(configuracion.obtener("dias_alerta_inventario"))
    hoy = hoy_bolivia()
    stock, minimo = dec(producto.get("stock_actual")), dec(producto.get("stock_minimo"))

    primera = db.movimientos_inventario.find_one(
        no_anulados({"producto_id": producto["_id"], "tipo_movimiento": "salida"}), sort=[("fecha", 1)], session=session)
    dias_historial = (hoy - primera["fecha"].date()).days + 1 if primera else 0

    consumo, dias_restantes, metodo = None, None, "stock_minimo"
    if dias_historial >= minimos:
        metodo = "consumo"
        dias_periodo = min(ventana, dias_historial)
        desde = fecha_a_dt(hoy - timedelta(days=dias_periodo - 1))
        salidas = db.movimientos_inventario.find(no_anulados(
            {"producto_id": producto["_id"], "tipo_movimiento": "salida", "fecha": {"$gte": desde}}), session=session)
        consumo = sumar(m["cantidad"] for m in salidas) / dias_periodo
        if consumo > 0:
            dias_restantes = math.floor(stock / consumo)

    if stock <= minimo:
        nivel = "critica"
    elif dias_restantes is not None and dias_restantes <= dias_alerta:
        nivel = "preventiva"
    else:
        nivel = None
    return {
        "metodo": metodo,
        "consumo_promedio_diario": texto(consumo) if consumo is not None else None,
        "dias_estimados_restantes": dias_restantes,
        "fecha_agotamiento_estimada": (hoy + timedelta(days=dias_restantes)).isoformat() if dias_restantes is not None else None,
        "nivel_alerta": nivel,
    }


def recalcular_alerta(producto_id, session=None):
    """Una sola alerta pendiente por producto: se crea, se actualiza o se resuelve."""
    db = get_db()
    producto = db.productos_inventario.find_one({"_id": producto_id}, session=session)
    est = estimar(producto, session)
    pendiente = db.alertas_inventario.find_one({"producto_id": producto_id, "estado": "pendiente"}, session=session)
    if est["nivel_alerta"] and producto.get("estado") == "activo":
        datos = {
            "stock_actual": producto["stock_actual"],
            "consumo_promedio_diario": d128(est["consumo_promedio_diario"]) if est["consumo_promedio_diario"] else None,
            "dias_estimados_restantes": est["dias_estimados_restantes"],
            "fecha_agotamiento_estimada": est["fecha_agotamiento_estimada"],
            "metodo": est["metodo"],
            "nivel_alerta": est["nivel_alerta"],
            "actualizado_en": ahora(),
        }
        if pendiente:
            db.alertas_inventario.update_one({"_id": pendiente["_id"]}, {"$set": datos}, session=session)
        else:
            db.alertas_inventario.insert_one({"producto_id": producto_id, "estado": "pendiente", "fecha_alerta": ahora(),
                                              **datos}, session=session)
    elif pendiente:
        db.alertas_inventario.update_one({"_id": pendiente["_id"]},
                                         {"$set": {"estado": "resuelta", "fecha_resolucion": ahora()}}, session=session)


# --- Productos ------------------------------------------------------------------------

def _serializar_producto(producto, con_estimacion=True):
    datos = a_json(producto, _FECHAS)
    if con_estimacion:
        datos["estimacion"] = estimar(producto)
    return datos


def listar_productos(*, buscar_texto=None, categoria=None, estado="activo", bajo_minimo=False):
    filtro = {}
    if categoria:
        filtro["categoria"] = categoria
    if estado:
        filtro["estado"] = estado
    termino = normalizar(buscar_texto)
    filas = []
    for p in get_db().productos_inventario.find(filtro).sort("nombre", 1):
        if termino and termino not in normalizar(f"{p['codigo']} {p['nombre']}"):
            continue
        fila = _serializar_producto(p)
        if bajo_minimo and not fila["estimacion"]["nivel_alerta"]:
            continue
        filas.append(fila)
    return filas


def obtener_producto(producto_id):
    return _serializar_producto(_producto(producto_id))


def crear_producto(datos, usuario):
    db = get_db()
    if db.productos_inventario.find_one({"codigo": datos.codigo}):
        raise error_campos({"codigo": "Ya existe un producto con este código."}, status=409, codigo="CODIGO_DUPLICADO")
    producto = {**datos.model_dump(), "stock_minimo": d128(datos.stock_minimo), "stock_actual": d128(0), **sello(usuario)}
    with transaccion() as s:
        producto["_id"] = db.productos_inventario.insert_one(producto, session=s).inserted_id
        auditoria.registrar("crear", MODULO, "productos_inventario", producto["_id"], usuario,
                            valor_nuevo=a_json(producto), session=s)
    return _serializar_producto(producto)


def modificar_producto(producto_id, datos, usuario):
    db = get_db()
    producto = _producto(producto_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "stock_minimo" in cambios:
        cambios["stock_minimo"] = d128(cambios["stock_minimo"])
    cambios = {k: v for k, v in cambios.items() if producto.get(k) != v}
    if not cambios:
        raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
    with transaccion() as s:
        db.productos_inventario.update_one({"_id": producto["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "productos_inventario", producto["_id"], usuario,
                            valor_anterior=a_json({k: producto.get(k) for k in cambios}), valor_nuevo=a_json(cambios),
                            session=s)
        recalcular_alerta(producto["_id"], s)
    return obtener_producto(producto_id)


# --- Movimientos ----------------------------------------------------------------------

def aplicar_movimiento(producto, tipo, delta, usuario, session, *, motivo=None, compra_id=None, equipo=None,
                       responsable_id=None, fecha=None):
    """Registra el movimiento y actualiza el stock. `delta` lleva signo (+ entra, − sale)."""
    db = get_db()
    actual = db.productos_inventario.find_one({"_id": producto["_id"]}, session=session)
    nuevo_stock = dec(actual["stock_actual"]) + dec(delta)
    if nuevo_stock < 0:
        raise error_campos(
            {"cantidad": f"Stock insuficiente: hay {texto(actual['stock_actual'])} {actual['unidad_medida']}."},
            status=422, codigo="STOCK_INSUFICIENTE")
    movimiento = {
        "producto_id": producto["_id"],
        "tipo_movimiento": tipo,
        "cantidad": d128(abs(dec(delta)) if tipo != "ajuste" else dec(delta)),
        "fecha": fecha_a_dt(fecha or hoy_bolivia()),
        "motivo": motivo,
        "compra_id": compra_id,
        "equipo": equipo,
        "responsable_id": responsable_id,
        "stock_resultante": d128(nuevo_stock),
        "anulado": False,
        **sello(usuario),
    }
    movimiento["_id"] = db.movimientos_inventario.insert_one(movimiento, session=session).inserted_id
    db.productos_inventario.update_one({"_id": producto["_id"]},
                                       {"$set": {"stock_actual": d128(nuevo_stock), **sello_cambio(usuario)}}, session=session)
    auditoria.registrar("crear", MODULO, "movimientos_inventario", movimiento["_id"], usuario,
                        valor_nuevo=a_json(movimiento, _FECHAS), session=session)
    recalcular_alerta(producto["_id"], session)
    return movimiento


def revertir_movimiento(movimiento, motivo, usuario, session):
    """Anula un movimiento y deshace su efecto en el stock."""
    db = get_db()
    actual = db.productos_inventario.find_one({"_id": movimiento["producto_id"]}, session=session)
    efecto = dec(movimiento["cantidad"])
    if movimiento["tipo_movimiento"] == "salida":
        efecto = -efecto
    nuevo_stock = dec(actual["stock_actual"]) - efecto
    if nuevo_stock < 0:
        raise ApiError(422, "STOCK_INSUFICIENTE",
                       f"No se puede anular: el stock de {actual['nombre']} quedaría negativo (ya se usó la mercadería).")
    db.movimientos_inventario.update_one({"_id": movimiento["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=session)
    db.productos_inventario.update_one({"_id": actual["_id"]},
                                       {"$set": {"stock_actual": d128(nuevo_stock), **sello_cambio(usuario)}}, session=session)
    auditoria.registrar("anular", MODULO, "movimientos_inventario", movimiento["_id"], usuario, motivo=motivo, session=session)
    recalcular_alerta(actual["_id"], session)


def _permiso_salida(producto, permisos):
    if producto["categoria"] == "combustible":
        if not ({"combustible.salida", "combustible.gestionar"} & permisos):
            raise ApiError(403, "SIN_PERMISO", "Su rol no puede registrar salidas de combustible.")
    elif not ({"inventario.salida", "inventario.gestionar"} & permisos):
        raise ApiError(403, "SIN_PERMISO", "Su rol no puede registrar salidas de inventario.")


def registrar_salida(datos, usuario, permisos):
    with transaccion() as s:
        producto = _producto(datos.producto_id, s)
        _permiso_salida(producto, permisos)
        if producto.get("estado") != "activo":
            raise ApiError(422, "PRODUCTO_INACTIVO", "El producto está inactivo.")
        if producto["categoria"] == "combustible" and not datos.equipo:
            raise error_campos({"equipo": "Indique la maquinaria o el equipo que usa el combustible."})
        responsable = a_object_id(datos.responsable_id) if datos.responsable_id else None
        movimiento = aplicar_movimiento(producto, "salida", -datos.cantidad, usuario, s, motivo=datos.motivo,
                                        equipo=datos.equipo, responsable_id=responsable, fecha=datos.fecha)
    return a_json(movimiento, _FECHAS)


def registrar_ajuste(datos, usuario):
    with transaccion() as s:
        producto = _producto(datos.producto_id, s)
        movimiento = aplicar_movimiento(producto, "ajuste", datos.cantidad, usuario, s, motivo=datos.motivo)
    return a_json(movimiento, _FECHAS)


def anular_movimiento(movimiento_id, motivo, usuario):
    with transaccion() as s:
        movimiento = buscar("movimientos_inventario", movimiento_id, "MOVIMIENTO_NO_ENCONTRADO", "El movimiento no existe.", s)
        exigir_no_anulado(movimiento)
        if movimiento["tipo_movimiento"] == "entrada":
            raise ApiError(422, "ENTRADA_DE_COMPRA", "Las entradas se anulan anulando su compra.")
        revertir_movimiento(movimiento, motivo, usuario, s)
    return {"mensaje": "Movimiento anulado."}


def listar_movimientos(*, producto_id=None, tipo=None, desde=None, hasta=None, categoria=None, incluir_anulados=False):
    db = get_db()
    filtro = no_anulados({}, incluir_anulados)
    if producto_id:
        filtro["producto_id"] = a_object_id(producto_id)
    if tipo:
        filtro["tipo_movimiento"] = tipo
    rango = {}
    if desde:
        rango["$gte"] = fecha_a_dt(desde)
    if hasta:
        rango["$lte"] = fecha_a_dt(hasta)
    if rango:
        filtro["fecha"] = rango
    movimientos = list(db.movimientos_inventario.find(filtro).sort([("fecha", -1), ("creado_en", -1)]))
    productos = {p["_id"]: p for p in db.productos_inventario.find(
        {"_id": {"$in": list({m["producto_id"] for m in movimientos})}})}
    if categoria:
        movimientos = [m for m in movimientos if productos.get(m["producto_id"], {}).get("categoria") == categoria]
    personas = mapa_personas(m.get("responsable_id") for m in movimientos)
    filas = []
    for m in movimientos:
        producto = productos.get(m["producto_id"], {})
        fila = a_json(m, _FECHAS)
        fila["producto"] = {"nombre": producto.get("nombre"), "unidad_medida": producto.get("unidad_medida"),
                            "categoria": producto.get("categoria")}
        fila["responsable"] = nombre_completo(personas[m["responsable_id"]]) if m.get("responsable_id") in personas else None
        filas.append(fila)
    return filas


def listar_alertas(estado="pendiente"):
    db = get_db()
    alertas = list(db.alertas_inventario.find({"estado": estado} if estado else {}).sort("fecha_alerta", -1))
    productos = {p["_id"]: p for p in db.productos_inventario.find({"_id": {"$in": [a["producto_id"] for a in alertas]}})}
    filas = []
    for alerta in alertas:
        producto = productos.get(alerta["producto_id"], {})
        fila = a_json(alerta)
        fila["producto"] = {"id": str(alerta["producto_id"]), "nombre": producto.get("nombre"), "codigo": producto.get("codigo"),
                            "unidad_medida": producto.get("unidad_medida"), "categoria": producto.get("categoria")}
        filas.append(fila)
    orden = {"critica": 0, "preventiva": 1}
    filas.sort(key=lambda f: (orden.get(f["nivel_alerta"], 2), f["dias_estimados_restantes"] or 0))
    return filas


# --- Combustible ----------------------------------------------------------------------

def resumen_combustible(desde=None, hasta=None, con_montos=True):
    db = get_db()
    hoy = hoy_bolivia()
    desde = desde or hoy.replace(day=1)
    hasta = hasta or hoy
    rango = {"$gte": fecha_a_dt(desde), "$lte": fecha_a_dt(hasta)}
    productos = list(db.productos_inventario.find({"categoria": "combustible"}))
    ids = [p["_id"] for p in productos]
    movimientos = list(db.movimientos_inventario.find(no_anulados({"producto_id": {"$in": ids}, "fecha": rango})))

    por_equipo = {}
    for m in movimientos:
        if m["tipo_movimiento"] == "salida":
            fila = por_equipo.setdefault(m.get("equipo") or "Sin equipo", {"litros": dec(0), "salidas": 0})
            fila["litros"] += dec(m["cantidad"])
            fila["salidas"] += 1

    gasto = dec(0)
    if con_montos:
        for compra in db.compras.find(no_anulados({"fecha_compra": rango})):
            gasto += sumar(linea["subtotal"] for linea in compra["detalle_productos"] if linea["producto_id"] in ids)

    return {
        "desde": desde.isoformat(),
        "hasta": hasta.isoformat(),
        "productos": [_serializar_producto(p) for p in productos],
        "litros_comprados": texto(sumar(m["cantidad"] for m in movimientos if m["tipo_movimiento"] == "entrada")),
        "litros_consumidos": texto(sumar(m["cantidad"] for m in movimientos if m["tipo_movimiento"] == "salida")),
        "gasto_bs": texto(gasto) if con_montos else None,
        "por_equipo": sorted(({"equipo": e, "litros": texto(v["litros"]), "salidas": v["salidas"]}
                              for e, v in por_equipo.items()), key=lambda f: -dec(f["litros"])),
    }
