"""Contenido de cada reporte: título, resumen y tablas. La plantilla HTML es la misma para todos."""

from datetime import date

from ..comun import no_anulados
from ..db import get_db
from ..finanzas.service import filtro_multas
from ..personas.service import nombre_completo
from ..utils.dinero import dec, sumar
from ..utils.fechas import fecha_a_dt
from ..utils.texto import orden_natural


# --- Formatos -------------------------------------------------------------------------

def num(valor, decimales=2):
    texto = f"{dec(valor):,.{decimales}f}"
    return texto.replace(",", "X").replace(".", ",").replace("X", ".")


def bs(valor):
    return f"Bs {num(valor)}"


def fecha(valor):
    if valor is None:
        return "—"
    return valor.strftime("%d/%m/%Y")


def _rango(desde, hasta):
    return {"$gte": fecha_a_dt(desde), "$lte": fecha_a_dt(hasta)}


def _socios_por_id(ids):
    db = get_db()
    socios = {s["_id"]: s for s in db.socios.find({"_id": {"$in": list(set(ids))}})}
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in socios.values()]}})}
    return {sid: f"{s['numero_socio']} · {nombre_completo(personas.get(s['persona_id'], {}))}" for sid, s in socios.items()}


def _seccion(titulo, columnas, filas, totales=None, nota=None, alinear_derecha=()):
    return {"titulo": titulo, "columnas": columnas, "filas": filas, "totales": totales, "nota": nota,
            "derecha": list(alinear_derecha)}


# --- Reportes -------------------------------------------------------------------------

def socios(desde: date, hasta: date, usuario):
    db = get_db()
    lista = list(db.socios.find({}))
    lista.sort(key=lambda s: orden_natural(s["numero_socio"]))
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in lista]}})}
    multas, comisiones = {}, {}
    for m in db.deudas_socios.find(filtro_multas({"estado": {"$in": ["pendiente", "parcial"]}})):
        multas[m["socio_id"]] = multas.get(m["socio_id"], dec(0)) + dec(m["saldo_pendiente"])
    for c in db.comisiones.find(no_anulados({"estado": "pendiente"})):
        comisiones[c["socio_id"]] = comisiones.get(c["socio_id"], dec(0)) + dec(c["monto"])
    filas = [[s["numero_socio"], nombre_completo(personas.get(s["persona_id"], {})),
              personas.get(s["persona_id"], {}).get("ci", ""), s["estado"].capitalize(),
              "Sí" if s.get("habilitado") else "No", num(multas.get(s["_id"], 0)), num(comisiones.get(s["_id"], 0))]
             for s in lista]
    pagos = list(db.pagos_socios.find(no_anulados({"concepto": "multa", "fecha_pago": _rango(desde, hasta)}))
                 .sort("fecha_pago", 1))
    nombres = _socios_por_id([p["socio_id"] for p in pagos])
    conceptos = {m["_id"]: m["concepto"] for m in db.deudas_socios.find({"_id": {"$in": [p["deuda_id"] for p in pagos]}})}
    filas_pagos = [[fecha(p["fecha_pago"]), nombres.get(p["socio_id"], ""), conceptos.get(p["deuda_id"], ""),
                    "Dividendo" if p["metodo_pago"] == "dividendo" else p["metodo_pago"].capitalize(), num(p["monto"])]
                   for p in pagos]
    return {
        "titulo": "Reporte de socios",
        "resumen": [("Socios registrados", len(lista)), ("Activos", sum(1 for s in lista if s["estado"] == "activo")),
                    ("Habilitados", sum(1 for s in lista if s.get("habilitado"))),
                    ("Multas por cobrar", bs(sum(multas.values(), dec(0)))),
                    ("Comisiones por pagar", bs(sum(comisiones.values(), dec(0))))],
        "secciones": [
            _seccion("Socios", ["N.º", "Nombre", "CI", "Estado", "Habilitado", "Multas (Bs)", "Comisiones (Bs)"], filas,
                     alinear_derecha=(5, 6)),
            _seccion("Pagos de multas del rango", ["Fecha", "Socio", "Multa", "Método", "Monto (Bs)"], filas_pagos,
                     totales=["", "", "", "Total", num(sumar(p["monto"] for p in pagos))], alinear_derecha=(4,)),
        ],
    }


def asistencia(desde, hasta, usuario):
    db = get_db()
    reuniones = list(db.reuniones.find({"fecha": _rango(desde, hasta)}).sort("fecha", 1))
    ids = [r["_id"] for r in reuniones]
    asistencias = list(db.asistencias.find({"reunion_id": {"$in": ids}}))
    filas = []
    for r in reuniones:
        propias = [a for a in asistencias if a["reunion_id"] == r["_id"]]
        cuenta = lambda e: sum(1 for a in propias if a["estado_asistencia"] == e)  # noqa: E731
        filas.append([fecha(r["fecha"]), r["titulo"], r["tipo_actividad"].capitalize(), r["estado"].capitalize(),
                      cuenta("presente"), cuenta("atraso"), cuenta("falta"),
                      sum(1 for a in propias if a.get("justificada"))])
    nombres = _socios_por_id([a["socio_id"] for a in asistencias])
    por_socio = {}
    for a in asistencias:
        if a["estado_asistencia"] in ("falta", "atraso"):
            fila = por_socio.setdefault(a["socio_id"], [0, 0, 0])
            fila[0 if a["estado_asistencia"] == "falta" else 1] += 1
            if a.get("justificada"):
                fila[2] += 1
    filas_socio = sorted(([nombres.get(sid, ""), *v] for sid, v in por_socio.items()), key=lambda f: (-f[1], f[0]))
    multas = list(db.deudas_socios.find(filtro_multas({"fecha_reunion": _rango(desde, hasta)})))
    return {
        "titulo": "Reporte de asistencia",
        "resumen": [("Actividades", len(reuniones)),
                    ("Faltas", sum(1 for a in asistencias if a["estado_asistencia"] == "falta")),
                    ("Atrasos", sum(1 for a in asistencias if a["estado_asistencia"] == "atraso")),
                    ("Multas generadas", bs(sumar(m["monto_inicial"] for m in multas)))],
        "secciones": [
            _seccion("Actividades", ["Fecha", "Título", "Tipo", "Lista", "Presentes", "Atrasos", "Faltas", "Justif."], filas,
                     alinear_derecha=(4, 5, 6, 7)),
            _seccion("Faltas y atrasos por socio", ["Socio", "Faltas", "Atrasos", "Justificadas"], filas_socio,
                     alinear_derecha=(1, 2, 3)),
        ],
    }


def produccion(desde, hasta, usuario):
    db = get_db()
    semanas = list(db.produccion.find(no_anulados({"estado": {"$in": ["disponible", "vendida"]},
                                                   "fecha_fin": _rango(desde, hasta)})).sort("numero", 1))
    periodos = {p["_id"]: p["numero"] for p in db.periodos.find({"_id": {"$in": [s.get("periodo_id") for s in semanas]}})}
    filas, total = [], dec(0)
    for prod in semanas:
        total += dec(prod["gramos"])
        numero_periodo = periodos.get(prod.get("periodo_id"))
        filas.append([f"Semana {prod['numero']}", f"Periodo {numero_periodo}" if numero_periodo else "—",
                      f"{fecha(prod['fecha_inicio'])} – {fecha(prod['fecha_fin'])}",
                      (prod.get("entregado_por") or {}).get("nombre", "—"), len(prod.get("socios_ids", [])),
                      num(prod["gramos"]), "Vendida" if prod["estado"] == "vendida" else "Pendiente de venta"])
    return {
        "titulo": "Reporte de producción de oro",
        "resumen": [("Semanas", len(semanas)), ("Gramos producidos", f"{num(total)} g")],
        "secciones": [_seccion("Producción semanal", ["Semana", "Periodo", "Fechas", "Entregó", "Socios", "Gramos", "Estado"],
                               filas, totales=["", "", "", "", "Total", num(total), ""], alinear_derecha=(4, 5))],
    }


def ventas(desde, hasta, usuario):
    db = get_db()
    lista = list(db.ventas.find(no_anulados({"fecha_venta": _rango(desde, hasta)})).sort("fecha_venta", 1))
    filas = [[fecha(v["fecha_venta"]), ", ".join(f"S{d['semana_numero']}" for d in v["detalle_semanas"]),
              "Individual" if len(v["detalle_semanas"]) == 1 else "Acumulada", v["comprador"], num(v["gramos_total"]),
              num(v["precio_por_gramo"]), num(v["total_bs"])] for v in lista]
    gramos, total = sumar(v["gramos_total"] for v in lista), sumar(v["total_bs"] for v in lista)
    return {
        "titulo": "Reporte de ventas de oro",
        "resumen": [("Ventas", len(lista)), ("Gramos vendidos", f"{num(gramos)} g"), ("Total recibido", bs(total))],
        "secciones": [_seccion("Ventas", ["Fecha", "Semanas", "Modalidad", "Comprador", "Gramos", "Bs/g", "Total (Bs)"],
                               filas, totales=["", "", "", "Total", num(gramos), "", num(total)],
                               alinear_derecha=(4, 5, 6))],
    }


def dividendos(desde, hasta, usuario):
    db = get_db()
    distribuciones = list(db.distribuciones.find({"estado": "cerrada", "fecha_distribucion": _rango(desde, hasta)})
                          .sort("numero", 1))
    secciones = []
    for d in distribuciones:
        entregas = list(db.entregas_dividendos.find({"distribucion_id": d["_id"]}))
        nombres = _socios_por_id([e["socio_id"] for e in entregas])
        filas = sorted([[nombres.get(e["socio_id"], ""), e.get("semanas_trabajadas", ""), num(e["monto_bruto"], 0),
                         num(e.get("total_comisiones", 0)), num(e.get("total_multas", 0)), num(e["monto_neto"]),
                         {"cobrado": "Cobrado", "pendiente": "Sin cobrar", "sin_monto": "Sin monto"}[e["estado_cobro"]]]
                        for e in entregas], key=lambda f: orden_natural(f[0].split(" · ")[0]))
        gastos = " − ".join(f"{g['tipo']} {bs(g['monto'])}" for g in d.get("gastos", []))
        nota = (f"Ventas {bs(d['total_ventas'])}" + (f" − {gastos}" if gastos else "") +
                f" = saldo {bs(d['saldo_disponible'])}. Cada semana se reparte entre los socios que la trabajaron. "
                f"Distribuido: {bs(d['total_distribuido'])}. Remanente: {bs(d['saldo_remanente'])}.")
        secciones.append(_seccion(f"Distribución N° {d['numero']} · {fecha(d['fecha_distribucion'])}",
                                  ["Socio", "Semanas", "Bruto", "+ Comisiones", "− Multas", "Neto", "Cobro"],
                                  filas, nota=nota, alinear_derecha=(1, 2, 3, 4, 5)))
    return {"titulo": "Reporte de dividendos", "resumen": [("Distribuciones cerradas", len(distribuciones))],
            "secciones": secciones}


def inventario(desde, hasta, usuario):
    from ..inventario.service import estimar
    db = get_db()
    productos = list(db.productos_inventario.find({"estado": "activo"}).sort("nombre", 1))
    filas = []
    for p in productos:
        est = estimar(p)
        dias = est["dias_estimados_restantes"]
        filas.append([p["codigo"], p["nombre"], p["categoria"].capitalize(), f"{num(p['stock_actual'])} {p['unidad_medida']}",
                      num(p["stock_minimo"]), f"aprox. {dias} días" if dias is not None else "—",
                      {"critica": "Crítica", "preventiva": "Preventiva"}.get(est["nivel_alerta"], "")])
    movimientos = list(db.movimientos_inventario.find(no_anulados({"fecha": _rango(desde, hasta)})).sort("fecha", 1))
    nombres = {p["_id"]: p for p in productos}
    filas_mov = [[fecha(m["fecha"]), nombres.get(m["producto_id"], {}).get("nombre", ""), m["tipo_movimiento"].capitalize(),
                  num(m["cantidad"]), m.get("motivo") or "", m.get("equipo") or ""] for m in movimientos]
    return {
        "titulo": "Reporte de inventario",
        "resumen": [("Productos activos", len(productos)), ("Con alerta", sum(1 for f in filas if f[6])),
                    ("Movimientos en el rango", len(movimientos))],
        "secciones": [
            _seccion("Existencias", ["Código", "Producto", "Categoría", "Stock", "Mínimo", "Se agota en", "Alerta"], filas,
                     nota="Las fechas de agotamiento son aproximadas.", alinear_derecha=(3, 4)),
            _seccion("Entradas, salidas y ajustes", ["Fecha", "Producto", "Tipo", "Cantidad", "Motivo", "Equipo"], filas_mov,
                     alinear_derecha=(3,)),
        ],
    }


def combustible(desde, hasta, usuario):
    from ..inventario.service import resumen_combustible
    r = resumen_combustible(desde, hasta)
    return {
        "titulo": "Reporte de combustible",
        "resumen": [("Litros comprados", num(r["litros_comprados"])), ("Litros consumidos", num(r["litros_consumidos"])),
                    ("Gasto en combustible", bs(r["gasto_bs"]))],
        "secciones": [
            _seccion("Stock actual", ["Producto", "Stock (L)", "Mínimo (L)"],
                     [[p["nombre"], num(p["stock_actual"]), num(p["stock_minimo"])] for p in r["productos"]],
                     alinear_derecha=(1, 2)),
            _seccion("Consumo por equipo", ["Equipo", "Litros", "Salidas"],
                     [[f["equipo"], num(f["litros"]), f["salidas"]] for f in r["por_equipo"]], alinear_derecha=(1, 2)),
        ],
    }


def salarios(desde, hasta, usuario):
    from ..empleados.service import salarios_del_mes
    secciones, mes = [], date(desde.year, desde.month, 1)
    while mes <= hasta:
        periodo = f"{mes.year:04d}-{mes.month:02d}"
        datos = salarios_del_mes(periodo)
        filas = [[f["cargo"], f["nombre"], num(f["salario"]), num(f["pagado"]), num(f["saldo"]),
                  {"pagado": "Pagado", "parcial": "Parcial", "pendiente": "Pendiente"}[f["estado"]]] for f in datos["datos"]]
        secciones.append(_seccion(f"Salarios {periodo}", ["Cargo", "Nombre", "Salario", "Pagado", "Saldo", "Estado"], filas,
                                  totales=["", "Total", num(datos["planilla"]), num(datos["pagado"]), num(datos["pendiente"]), ""],
                                  alinear_derecha=(2, 3, 4)))
        mes = date(mes.year + (mes.month == 12), mes.month % 12 + 1, 1)
    return {"titulo": "Reporte de salarios", "resumen": [], "secciones": secciones}


def gastos(desde, hasta, usuario):
    from ..permisos import tiene_permiso
    db = get_db()
    filtro = no_anulados({"fecha": _rango(desde, hasta)})
    if not tiene_permiso(usuario, "empleados.ver"):
        filtro["origen"] = {"$ne": "salario"}
    lista = list(db.gastos.find(filtro).sort("fecha", 1))
    filas = [[fecha(g["fecha"]), g["concepto"], g["categoria"].capitalize(), g["origen"].capitalize(), num(g["monto"])]
             for g in lista]
    por_origen = {}
    for g in lista:
        por_origen[g["origen"]] = por_origen.get(g["origen"], dec(0)) + dec(g["monto"])
    total = sumar(g["monto"] for g in lista)
    return {
        "titulo": "Reporte de gastos",
        "resumen": [(o.capitalize(), bs(v)) for o, v in por_origen.items()] + [("Total", bs(total))],
        "secciones": [_seccion("Gastos", ["Fecha", "Concepto", "Categoría", "Origen", "Monto (Bs)"], filas,
                               totales=["", "", "", "Total", num(total)], alinear_derecha=(4,))],
    }


def maquinaria(desde, hasta, usuario):
    db = get_db()
    lista = list(db.fallas_operativas.find(no_anulados({"fecha_reporte": _rango(desde, hasta)})).sort("fecha_reporte", 1))
    estados = {"reportada": "Reportada", "en_reparacion": "En reparación", "solucionada": "Solucionada"}
    filas = [[fecha(f["fecha_reporte"]), f["nombre_equipo"], f["descripcion_falla"], f["prioridad"].capitalize(),
              estados[f["estado"]], fecha(f.get("fecha_solucion")), f.get("solucion_aplicada") or ""] for f in lista]
    return {
        "titulo": "Reporte de fallas de maquinaria",
        "resumen": [("Fallas reportadas", len(lista)), ("Solucionadas", sum(1 for f in lista if f["estado"] == "solucionada"))],
        "secciones": [_seccion("Fallas", ["Reporte", "Equipo", "Falla", "Prioridad", "Estado", "Solución", "Detalle"], filas)],
    }


REPORTES = {
    "socios": ("Socios", "Datos, multas, pagos y comisiones", "socios.detalle", socios),
    "asistencia": ("Asistencia", "Faltas, atrasos y justificaciones", "asistencia.ver", asistencia),
    "produccion": ("Producción", "Semanas, quién entregó y socios que trabajaron", "oro.ver", produccion),
    "ventas": ("Ventas", "Ventas individuales y acumuladas", "oro.ver", ventas),
    "dividendos": ("Dividendos", "Distribuciones, comisiones, multas y cobros", "dividendos.ver", dividendos),
    "inventario": ("Inventario", "Existencias, movimientos y alertas", "inventario.ver", inventario),
    "combustible": ("Combustible", "Compras y consumo por equipo", "combustible.ver", combustible),
    "salarios": ("Salarios", "Salarios, anticipos y pagos", "empleados.ver", salarios),
    "gastos": ("Gastos", "Compras y movimientos económicos", "compras.ver", gastos),
    "maquinaria": ("Maquinaria", "Fallas registradas y seguimiento", "fallas.ver", maquinaria),
}
