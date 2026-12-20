"""Proveedores y compras. Una compra suma su mercadería al inventario y crea un solo gasto."""

from collections import defaultdict

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..gastos.service import anular_gasto_de, registrar_gasto
from ..inventario.service import aplicar_movimiento, revertir_movimiento
from ..utils.dinero import CENTAVO, d128, dec, texto
from ..utils.fechas import fecha_a_dt
from ..utils.ids import a_object_id
from ..utils.paginacion import paginar
from ..utils.serial import a_json
from ..utils.texto import normalizar

_FECHAS = ("fecha_compra",)


# --- Proveedores ----------------------------------------------------------------------

def listar_proveedores(*, buscar_texto=None, tipo=None, estado=None):
    filtro = {}
    if tipo:
        filtro["tipo_proveedor"] = tipo
    if estado:
        filtro["estado"] = estado
    termino = normalizar(buscar_texto)
    return [a_json(p) for p in get_db().proveedores.find(filtro).sort("nombre_razon_social", 1)
            if not termino or termino in normalizar(f"{p['nombre_razon_social']} {p.get('nit_ci') or ''}")]


def _nit_libre(nit, excluir=None):
    if nit:
        filtro = {"nit_ci": nit}
        if excluir:
            filtro["_id"] = {"$ne": excluir}
        if get_db().proveedores.find_one(filtro):
            raise error_campos({"nit_ci": "Ya existe un proveedor con este NIT/CI."}, status=409, codigo="NIT_DUPLICADO")


def crear_proveedor(datos, usuario):
    _nit_libre(datos.nit_ci)
    proveedor = {**datos.model_dump(), **sello(usuario)}
    with transaccion() as s:
        proveedor["_id"] = get_db().proveedores.insert_one(proveedor, session=s).inserted_id
        auditoria.registrar("crear", "compras", "proveedores", proveedor["_id"], usuario, valor_nuevo=a_json(proveedor), session=s)
    return a_json(proveedor)


def modificar_proveedor(proveedor_id, datos, usuario):
    db = get_db()
    proveedor = buscar("proveedores", proveedor_id, "PROVEEDOR_NO_ENCONTRADO", "El proveedor no existe.")
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True).items() if proveedor.get(k) != v}
    if not cambios:
        raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
    _nit_libre(cambios.get("nit_ci"), proveedor["_id"])
    with transaccion() as s:
        db.proveedores.update_one({"_id": proveedor["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", "compras", "proveedores", proveedor["_id"], usuario,
                            valor_anterior={k: proveedor.get(k) for k in cambios}, valor_nuevo=cambios, session=s)
    return a_json(db.proveedores.find_one({"_id": proveedor["_id"]}))


# --- Compras --------------------------------------------------------------------------

def _serializar(compra, proveedores=None, productos=None):
    db = get_db()
    proveedores = proveedores or {p["_id"]: p for p in db.proveedores.find({"_id": compra["proveedor_id"]})}
    if productos is None:
        ids = [linea["producto_id"] for linea in compra["detalle_productos"]]
        productos = {p["_id"]: p for p in db.productos_inventario.find({"_id": {"$in": ids}})}
    datos = a_json(compra, _FECHAS)
    datos["proveedor"] = proveedores.get(compra["proveedor_id"], {}).get("nombre_razon_social")
    for linea, original in zip(datos["detalle_productos"], compra["detalle_productos"]):
        producto = productos.get(original["producto_id"], {})
        linea["unidad_medida"] = producto.get("unidad_medida")
        linea["codigo"] = producto.get("codigo")
    return datos


def listar_compras(*, proveedor_id=None, tipo=None, desde=None, hasta=None, incluir_anulados=False, pagina=1, por_pagina=20):
    db = get_db()
    filtro = no_anulados({}, incluir_anulados)
    if proveedor_id:
        filtro["proveedor_id"] = a_object_id(proveedor_id)
    if tipo:
        filtro["tipo_compra"] = tipo
    rango = {}
    if desde:
        rango["$gte"] = fecha_a_dt(desde)
    if hasta:
        rango["$lte"] = fecha_a_dt(hasta)
    if rango:
        filtro["fecha_compra"] = rango
    compras = list(db.compras.find(filtro).sort([("fecha_compra", -1), ("creado_en", -1)]))
    proveedores = {p["_id"]: p for p in db.proveedores.find({"_id": {"$in": [c["proveedor_id"] for c in compras]}})}
    productos = {p["_id"]: p for p in db.productos_inventario.find(
        {"_id": {"$in": [linea["producto_id"] for c in compras for linea in c["detalle_productos"]]}})}
    filas = [_serializar(c, proveedores, productos) for c in compras]
    resultado = paginar(filas, pagina, por_pagina)
    resultado["monto_total"] = texto(sum((dec(c["total"]) for c in compras if not c.get("anulado")), dec(0)))
    return resultado


def obtener_compra(compra_id):
    return _serializar(buscar("compras", compra_id, "COMPRA_NO_ENCONTRADA", "La compra no existe."))


def crear_compra(datos, usuario):
    db = get_db()
    with transaccion() as s:
        proveedor = buscar("proveedores", datos.proveedor_id, "PROVEEDOR_NO_ENCONTRADO", "El proveedor no existe.", s)
        if proveedor.get("estado") != "activo":
            raise error_campos({"proveedor_id": "El proveedor está inactivo."}, status=422, codigo="PROVEEDOR_INACTIVO")
        productos, lineas, total = {}, [], dec(0)
        for i, linea in enumerate(datos.lineas):
            producto = db.productos_inventario.find_one({"_id": a_object_id(linea.producto_id)}, session=s)
            if producto is None or producto.get("estado") != "activo":
                raise error_campos({f"lineas.{i}.producto_id": "El producto no existe o está inactivo."})
            subtotal = (linea.cantidad * linea.precio_unitario).quantize(CENTAVO)
            total += subtotal
            productos[i] = producto
            lineas.append({"producto_id": producto["_id"], "descripcion": producto["nombre"],
                           "cantidad": d128(linea.cantidad), "precio_unitario": d128(linea.precio_unitario),
                           "subtotal": d128(subtotal)})
        compra = {
            "proveedor_id": proveedor["_id"],
            "fecha_compra": fecha_a_dt(datos.fecha_compra),
            "numero_comprobante": datos.numero_comprobante,
            "tipo_compra": datos.tipo_compra,
            "metodo_pago": datos.metodo_pago,
            "detalle_productos": lineas,
            "total": d128(total),
            "observaciones": datos.observaciones,
            "anulado": False,
            **sello(usuario),
        }
        compra["_id"] = db.compras.insert_one(compra, session=s).inserted_id
        for i, linea in enumerate(datos.lineas):
            aplicar_movimiento(productos[i], "entrada", linea.cantidad, usuario, s, compra_id=compra["_id"],
                               motivo=f"Compra {datos.numero_comprobante or ''}".strip(), fecha=datos.fecha_compra)
        concepto = f"Compra {datos.numero_comprobante or 's/n'} · {proveedor['nombre_razon_social']}"
        registrar_gasto("compra", compra["_id"], concepto, "operativo", total, datos.fecha_compra, usuario, s,
                        datos.metodo_pago, datos.numero_comprobante)
        auditoria.registrar("crear", "compras", "compras", compra["_id"], usuario, valor_nuevo=a_json(compra, _FECHAS), session=s)
    return obtener_compra(str(compra["_id"]))


def anular_compra(compra_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        compra = buscar("compras", compra_id, "COMPRA_NO_ENCONTRADA", "La compra no existe.", s)
        exigir_no_anulado(compra)
        por_producto = defaultdict(lambda: dec(0))
        for movimiento in db.movimientos_inventario.find(no_anulados({"compra_id": compra["_id"]}), session=s):
            revertir_movimiento(movimiento, f"Anulación de compra: {motivo}", usuario, s)
            por_producto[movimiento["producto_id"]] += dec(movimiento["cantidad"])
        db.compras.update_one({"_id": compra["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        anular_gasto_de("compra", compra["_id"], motivo, usuario, s)
        auditoria.registrar("anular", "compras", "compras", compra["_id"], usuario, motivo=motivo, session=s)
    return obtener_compra(compra_id)
