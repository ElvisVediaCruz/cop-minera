"""Distribución de dividendos: el cajero elige qué ventas reparte y qué gastos descuenta.

El dinero de cada semana vendida se reparte solo entre los socios que trabajaron esa semana.
Flujo: borrador (reserva las ventas) → cierre definitivo (crea las entregas) → cobro de cada socio.
"""

from collections import defaultdict
from decimal import Decimal

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..finanzas.service import METODO_DIVIDENDO, aplicar_pago, comisiones_pendientes, multas_abiertas
from ..oro.service import nombres_socios, serializar_venta
from ..utils.dinero import d128, dec, entero_hacia_abajo, sumar, texto
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.ids import a_object_id
from ..utils.serial import a_json
from ..utils.texto import orden_natural
from ..utils.tiempo import ahora

MODULO = "dividendos"
_FECHAS = ("fecha_distribucion", "fecha_entrega", "fecha_venta")


def calcular(ventas, gastos):
    """Saldo = ventas − gastos. Cada semana aporta su parte del saldo (según sus gramos dentro de su venta)
    y esa parte se divide en partes iguales entre los socios que trabajaron esa semana.
    El bruto de cada socio se redondea a Bs enteros hacia abajo; lo que sobra queda en la cooperativa."""
    total_ventas = sumar(v["total_bs"] for v in ventas)
    total_gastos = sumar(g["monto"] for g in gastos)
    saldo = total_ventas - total_gastos
    partes = defaultdict(Decimal)
    semanas = defaultdict(int)
    for venta in ventas:
        gramos_venta = dec(venta["gramos_total"])
        for detalle in venta["detalle_semanas"]:
            socios = detalle.get("socios_ids") or []
            for sid in socios:
                semanas[sid] += 1
            if saldo <= 0 or not socios or gramos_venta <= 0:
                continue
            valor = dec(venta["total_bs"]) * dec(detalle["gramos"]) / gramos_venta * saldo / total_ventas
            for sid in socios:
                partes[sid] += valor / len(socios)
    brutos = {sid: entero_hacia_abajo(p) for sid, p in partes.items()}
    distribuido = sum(brutos.values())
    return {
        "total_ventas": total_ventas,
        "total_gastos": total_gastos,
        "saldo_disponible": saldo,
        "cantidad_socios": sum(1 for b in brutos.values() if b > 0),
        "total_distribuido": Decimal(distribuido),
        "saldo_remanente": saldo - distribuido if saldo > 0 else Decimal(0),
        "brutos": brutos,
        "semanas": dict(semanas),
    }


def _problemas(calculo, ventas):
    problemas = []
    if not ventas:
        problemas.append("Elija al menos una venta.")
    if calculo["saldo_disponible"] < 0:
        problemas.append("El saldo disponible es negativo: los gastos superan las ventas.")
    elif ventas and calculo["cantidad_socios"] == 0:
        problemas.append("Ningún socio recibe dividendo (revise los socios que trabajaron en cada semana).")
    return problemas


def _liquidar(dividendo, comisiones, multas):
    """Bruto + comisiones pendientes − multas abiertas (de la más antigua), sin bajar de cero.

    Devuelve los totales y, por cada multa, cuánto se descuenta de este dividendo (puede ser parcial).
    """
    total_comisiones = sumar(c["monto"] for c in comisiones)
    disponible = Decimal(dividendo) + total_comisiones
    cobros = []
    for multa in multas:
        if disponible <= 0:
            break
        monto = min(dec(multa["saldo_pendiente"]), disponible)
        cobros.append((multa, monto))
        disponible -= monto
    total_multas = sumar(m for _, m in cobros)
    saldo_multas = sumar(m["saldo_pendiente"] for m in multas) - total_multas
    return {"total_comisiones": total_comisiones, "total_multas": total_multas, "neto": disponible,
            "multas_pendientes": saldo_multas, "cobros": cobros}


def _beneficiarios(calculo):
    """Socios con bruto > 0, en orden de número de socio."""
    ids = [sid for sid, b in calculo["brutos"].items() if b > 0]
    nombres = nombres_socios(ids)
    return sorted(ids, key=lambda sid: orden_natural(nombres.get(sid, ""))), nombres


def _vista_previa(calculo, session=None):
    ids, nombres = _beneficiarios(calculo)
    comisiones, multas = comisiones_pendientes(ids, session), multas_abiertas(ids, session)
    filas = []
    for sid in ids:
        bruto = calculo["brutos"][sid]
        liq = _liquidar(bruto, comisiones.get(sid, []), multas.get(sid, []))
        filas.append({
            "socio_id": str(sid),
            "nombre": nombres.get(sid, ""),
            "semanas_trabajadas": calculo["semanas"].get(sid, 0),
            "monto_bruto": bruto,
            "total_comisiones": texto(liq["total_comisiones"]),
            "total_multas": texto(liq["total_multas"]),
            "monto_neto": texto(liq["neto"]),
            "multas_pendientes": texto(liq["multas_pendientes"]) if liq["multas_pendientes"] > 0 else None,
        })
    return filas


def _guardable(calculo):
    return {k: (d128(v) if isinstance(v, Decimal) else v) for k, v in calculo.items() if k not in ("brutos", "semanas")}


def _serializar(dist):
    datos = a_json(dist, _FECHAS)
    datos["total_distribuido"] = texto(dist.get("total_distribuido"))
    return datos


def _ventas_de(dist, session=None):
    return list(get_db().ventas.find({"_id": {"$in": dist.get("ventas_ids", [])}}, session=session).sort("fecha_venta", 1))


def obtener(distribucion_id):
    db = get_db()
    dist = buscar("distribuciones", distribucion_id, "DISTRIBUCION_NO_ENCONTRADA", "La distribución no existe.")
    ventas = _ventas_de(dist)
    if dist["estado"] == "borrador":
        calculo = calcular(ventas, dist["gastos"])
        datos = _serializar({**dist, **_guardable(calculo)})
        datos["vista_previa"] = _vista_previa(calculo)
        datos["problemas"] = _problemas(calculo, ventas)
    else:
        datos = _serializar(dist)
        datos["problemas"] = []
        entregas = list(db.entregas_dividendos.find({"distribucion_id": dist["_id"]}))
        datos["avance"] = {"total": len(entregas), "cobradas": sum(1 for e in entregas if e["estado_cobro"] == "cobrado"),
                           "sin_monto": sum(1 for e in entregas if e["estado_cobro"] == "sin_monto")}
    datos["ventas"] = [serializar_venta(v) for v in ventas]
    return datos


def listar(estado=None):
    filtro = {"estado": estado} if estado else {"estado": {"$ne": "anulada"}}
    return [_serializar(d) for d in get_db().distribuciones.find(filtro).sort("numero", -1)]


def _reservar_ventas(dist_id, ids, session):
    """Marca las ventas como parte de la distribución; fallan si alguna ya está en otra o fue anulada."""
    db = get_db()
    resultado = db.ventas.update_many(
        {"_id": {"$in": ids}, "anulado": {"$ne": True}, "distribucion_id": None},
        {"$set": {"distribucion_id": dist_id}}, session=session)
    if resultado.modified_count != len(ids):
        raise error_campos({"ventas_ids": "Alguna venta no existe, fue anulada o ya está en otra distribución."},
                           status=409, codigo="VENTA_NO_DISPONIBLE")


def _gastos(lista):
    return [{"tipo": g.tipo, "monto": d128(g.monto)} for g in lista if g.monto > 0]


def crear_borrador(datos, usuario):
    db = get_db()
    ultimo = db.distribuciones.find_one({}, sort=[("numero", -1)])
    dist = {
        "numero": (ultimo.get("numero") or 0) + 1 if ultimo else 1,
        "ventas_ids": [a_object_id(v) for v in datos.ventas_ids],
        "gastos": _gastos(datos.gastos),
        "estado": "borrador",
        "fecha_distribucion": None,
        "calculado_por": usuario["_id"],
        **sello(usuario),
    }
    with transaccion() as s:
        dist["_id"] = db.distribuciones.insert_one(dist, session=s).inserted_id
        _reservar_ventas(dist["_id"], dist["ventas_ids"], s)
        auditoria.registrar("crear", MODULO, "distribuciones", dist["_id"], usuario, valor_nuevo=a_json(dist), session=s)
    return obtener(str(dist["_id"]))


def _borrador(distribucion_id, session=None):
    dist = buscar("distribuciones", distribucion_id, "DISTRIBUCION_NO_ENCONTRADA", "La distribución no existe.", session)
    if dist["estado"] != "borrador":
        raise ApiError(409, "DISTRIBUCION_CERRADA", "La distribución ya no es un borrador.")
    return dist


def modificar_borrador(distribucion_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        dist = _borrador(distribucion_id, s)
        cambios = {}
        if datos.ventas_ids is not None:
            nuevas = [a_object_id(v) for v in datos.ventas_ids]
            quitar = [v for v in dist["ventas_ids"] if v not in nuevas]
            agregar = [v for v in nuevas if v not in dist["ventas_ids"]]
            if quitar:
                db.ventas.update_many({"_id": {"$in": quitar}, "distribucion_id": dist["_id"]},
                                      {"$set": {"distribucion_id": None}}, session=s)
            if agregar:
                _reservar_ventas(dist["_id"], agregar, s)
            cambios["ventas_ids"] = nuevas
        if datos.gastos is not None:
            cambios["gastos"] = _gastos(datos.gastos)
        if not cambios:
            raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
        db.distribuciones.update_one({"_id": dist["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "distribuciones", dist["_id"], usuario,
                            valor_anterior=a_json({k: dist.get(k) for k in cambios}), valor_nuevo=a_json(cambios), session=s)
    return obtener(distribucion_id)


def anular_borrador(distribucion_id, motivo, usuario):
    """Descarta un borrador y libera sus ventas. Una distribución cerrada no se anula."""
    db = get_db()
    with transaccion() as s:
        dist = _borrador(distribucion_id, s)
        db.ventas.update_many({"distribucion_id": dist["_id"]}, {"$set": {"distribucion_id": None}}, session=s)
        db.distribuciones.update_one({"_id": dist["_id"]}, {"$set": {**datos_anulacion(usuario, motivo), "estado": "anulada"}},
                                     session=s)
        auditoria.registrar("anular", MODULO, "distribuciones", dist["_id"], usuario, motivo=motivo, session=s)
    return obtener(distribucion_id)


def cerrar(distribucion_id, usuario):
    """Definitivo: crea las entregas, suma las comisiones pendientes y descuenta las multas abiertas."""
    db = get_db()
    with transaccion() as s:
        dist = _borrador(distribucion_id, s)
        ventas = _ventas_de(dist, s)
        calculo = calcular(ventas, dist["gastos"])
        problemas = _problemas(calculo, ventas)
        if problemas:
            raise ApiError(422, "NO_SE_PUEDE_CERRAR", " ".join(problemas))

        ids, _ = _beneficiarios(calculo)
        comisiones, multas = comisiones_pendientes(ids, s), multas_abiertas(ids, s)
        hoy = hoy_bolivia()
        resumen = {"entregas": 0, "comisiones_sumadas": 0, "multas_descontadas": 0}
        for sid in ids:
            bruto = calculo["brutos"][sid]
            propias = comisiones.get(sid, [])
            liq = _liquidar(bruto, propias, multas.get(sid, []))
            entrega = {
                "distribucion_id": dist["_id"],
                "socio_id": sid,
                "semanas_trabajadas": calculo["semanas"].get(sid, 0),
                "monto_bruto": bruto,
                "comisiones_ids": [c["_id"] for c in propias],
                "total_comisiones": d128(liq["total_comisiones"]),
                "pagos_multas_ids": [],
                "total_multas": d128(liq["total_multas"]),
                "monto_neto": d128(liq["neto"]),
                "estado_cobro": "pendiente" if liq["neto"] > 0 else "sin_monto",
                "fecha_entrega": None,
                "observaciones": None,
                **sello(usuario),
            }
            entrega["_id"] = db.entregas_dividendos.insert_one(entrega, session=s).inserted_id
            pagos = [aplicar_pago(multa, monto, hoy, METODO_DIVIDENDO, usuario, s,
                                  observaciones=f"Descontado del dividendo N° {dist['numero']}",
                                  entrega_dividendo_id=entrega["_id"])["_id"]
                     for multa, monto in liq["cobros"]]
            if pagos:
                db.entregas_dividendos.update_one({"_id": entrega["_id"]}, {"$set": {"pagos_multas_ids": pagos}}, session=s)
                resumen["multas_descontadas"] += len(pagos)
            if propias:
                db.comisiones.update_many({"_id": {"$in": [c["_id"] for c in propias]}},
                                          {"$set": {"estado": "aplicada", "entrega_dividendo_id": entrega["_id"]}}, session=s)
                resumen["comisiones_sumadas"] += len(propias)
            resumen["entregas"] += 1

        db.distribuciones.update_one({"_id": dist["_id"]}, {"$set": {
            **_guardable(calculo), "estado": "cerrada", "fecha_distribucion": fecha_a_dt(hoy),
            "cerrada_por": usuario["_id"], "fecha_cierre": ahora(), **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("cerrar", MODULO, "distribuciones", dist["_id"], usuario,
                            valor_nuevo={**a_json(_guardable(calculo)), **resumen}, session=s)
    return {**obtener(distribucion_id), "resultado_cierre": resumen}


def listar_entregas(distribucion_id, estado_cobro=None):
    db = get_db()
    dist = buscar("distribuciones", distribucion_id, "DISTRIBUCION_NO_ENCONTRADA", "La distribución no existe.")
    filtro = {"distribucion_id": dist["_id"]}
    if estado_cobro:
        filtro["estado_cobro"] = estado_cobro
    return _con_socios(list(db.entregas_dividendos.find(filtro)))


def _con_socios(entregas):
    nombres = nombres_socios([e["socio_id"] for e in entregas])
    filas = []
    for e in entregas:
        fila = a_json(e, _FECHAS)
        fila["nombre"] = nombres.get(e["socio_id"], "")
        filas.append(fila)
    filas.sort(key=lambda f: orden_natural(f["nombre"]))
    return filas


def marcar_cobrado(entrega_id, fecha, usuario):
    db = get_db()
    with transaccion() as s:
        entrega = buscar("entregas_dividendos", entrega_id, "ENTREGA_NO_ENCONTRADA", "La entrega no existe.", s)
        if entrega["estado_cobro"] != "pendiente":
            raise ApiError(409, "SIN_COBRO_PENDIENTE", "Esta entrega no tiene un cobro pendiente.")
        cambios = {"estado_cobro": "cobrado", "fecha_entrega": fecha_a_dt(fecha or hoy_bolivia())}
        db.entregas_dividendos.update_one({"_id": entrega["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "entregas_dividendos", entrega["_id"], usuario,
                            valor_anterior={"estado_cobro": "pendiente"}, valor_nuevo=a_json(cambios), session=s)
    return _con_socios([db.entregas_dividendos.find_one({"_id": entrega["_id"]})])[0]


def historial_socio(socio_id):
    db = get_db()
    socio = buscar("socios", socio_id, "SOCIO_NO_ENCONTRADO", "El socio no existe.")
    entregas = list(db.entregas_dividendos.find({"socio_id": socio["_id"]}).sort("creado_en", -1))
    distribuciones = {d["_id"]: d for d in db.distribuciones.find({"_id": {"$in": [e["distribucion_id"] for e in entregas]}})}
    filas = []
    for e in entregas:
        dist = distribuciones.get(e["distribucion_id"], {})
        fila = a_json(e, _FECHAS)
        fila["distribucion_numero"] = dist.get("numero")
        fila["fecha_distribucion"] = a_json(dist.get("fecha_distribucion"), _FECHAS, "fecha_distribucion")
        filas.append(fila)
    return filas
