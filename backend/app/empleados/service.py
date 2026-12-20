"""Empleados y pagos de salario (anticipos y complementarios). Cada pago es un gasto."""

import calendar

from pymongo.errors import DuplicateKeyError

from .. import auditoria
from ..comun import buscar, datos_anulacion, error_campos, exigir_no_anulado, no_anulados, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..gastos.service import anular_gasto_de, registrar_gasto
from ..personas import service as personas
from ..utils.dinero import d128, dec, sumar, texto
from ..utils.fechas import fecha_a_dt, hoy_bolivia
from ..utils.serial import a_json

MODULO = "empleados"
_FECHAS = ("fecha_ingreso", "fecha_pago")


def _empleado(empleado_id, session=None):
    return buscar("empleados", empleado_id, "EMPLEADO_NO_ENCONTRADO", "El empleado no existe.", session)


def _serializar(empleado, persona):
    datos = a_json(empleado, _FECHAS)
    datos["persona"] = personas.detalle(persona) if persona else None
    datos["nombre"] = personas.nombre_completo(persona or {})
    datos["es_socio"] = get_db().socios.find_one({"persona_id": empleado["persona_id"]}) is not None
    return datos


def listar(estado="activo"):
    empleados = list(get_db().empleados.find({"estado": estado} if estado else {}).sort("cargo", 1))
    mapa = personas.mapa(e["persona_id"] for e in empleados)
    return [_serializar(e, mapa.get(e["persona_id"])) for e in empleados]


def obtener(empleado_id):
    empleado = _empleado(empleado_id)
    return _serializar(empleado, get_db().personas.find_one({"_id": empleado["persona_id"]}))


def crear(datos, usuario):
    db = get_db()
    try:
        with transaccion() as s:
            persona = personas.crear_o_usar(datos.persona_id, datos.persona, usuario, s, MODULO)
            if db.empleados.find_one({"persona_id": persona["_id"]}, session=s):
                raise ApiError(409, "YA_ES_EMPLEADO", "Esta persona ya está registrada como empleado.")
            empleado = {
                "persona_id": persona["_id"],
                "cargo": datos.cargo,
                "salario_mensual": d128(datos.salario_mensual),
                "dia_pago": datos.dia_pago,
                "fecha_ingreso": fecha_a_dt(datos.fecha_ingreso),
                "estado": "activo",
                **sello(usuario),
            }
            empleado["_id"] = db.empleados.insert_one(empleado, session=s).inserted_id
            auditoria.registrar("crear", MODULO, "empleados", empleado["_id"], usuario,
                                valor_nuevo=a_json(empleado, _FECHAS), session=s)
    except DuplicateKeyError:
        raise ApiError(409, "DUPLICADO", "Ya existe un registro con esos datos.")
    return _serializar(empleado, persona)


def modificar(empleado_id, datos, usuario):
    db = get_db()
    empleado = _empleado(empleado_id)
    cambios = datos.model_dump(exclude_unset=True)
    if "salario_mensual" in cambios:
        cambios["salario_mensual"] = d128(cambios["salario_mensual"])
    cambios = {k: v for k, v in cambios.items() if v is not None and empleado.get(k) != v}
    if not cambios:
        raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
    with transaccion() as s:
        db.empleados.update_one({"_id": empleado["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        auditoria.registrar("modificar", MODULO, "empleados", empleado["_id"], usuario,
                            valor_anterior=a_json({k: empleado.get(k) for k in cambios}), valor_nuevo=a_json(cambios),
                            session=s)
    return obtener(empleado_id)


# --- Salarios -------------------------------------------------------------------------

def _estado_mes(salario, pagado):
    if pagado <= 0:
        return "pendiente"
    return "pagado" if pagado >= salario else "parcial"


def _vence(periodo, dia_pago, saldo):
    """"vencido" si ya pasó el día de pago del mes y queda saldo; "hoy" si es el día de pago."""
    if not dia_pago or saldo <= 0:
        return None
    hoy = hoy_bolivia()
    actual = f"{hoy.year:04d}-{hoy.month:02d}"
    if periodo < actual:
        return "vencido"
    if periodo > actual:
        return None
    # Día 31 en un mes de 30 días (o febrero): se paga el último día del mes.
    dia_pago = min(dia_pago, calendar.monthrange(hoy.year, hoy.month)[1])
    if hoy.day == dia_pago:
        return "hoy"
    return "vencido" if hoy.day > dia_pago else None


def salarios_del_mes(periodo):
    db = get_db()
    empleados = list(db.empleados.find({"estado": "activo"}))
    mapa = personas.mapa(e["persona_id"] for e in empleados)
    pagos = {}
    for p in db.pagos_salarios.find(no_anulados({"periodo": periodo})):
        pagos.setdefault(p["empleado_id"], []).append(p)
    filas = []
    for e in empleados:
        propios = pagos.get(e["_id"], [])
        # El salario del mes es el vigente al primer pago (si ya hubo), para que un cambio posterior no lo altere.
        salario = dec(propios[0]["salario_del_mes"]) if propios else dec(e["salario_mensual"])
        pagado = sumar(p["monto"] for p in propios)
        filas.append({
            "empleado_id": str(e["_id"]),
            "cargo": e["cargo"],
            "nombre": personas.nombre_completo(mapa.get(e["persona_id"], {})),
            "salario": texto(salario),
            "dia_pago": e.get("dia_pago"),
            "vence": _vence(periodo, e.get("dia_pago"), salario - pagado),
            "pagado": texto(pagado),
            "saldo": texto(salario - pagado),
            "estado": _estado_mes(salario, pagado),
            "pagos": [a_json(p, _FECHAS) for p in sorted(propios, key=lambda p: p["fecha_pago"])],
        })
    filas.sort(key=lambda f: (f["dia_pago"] or 99, f["cargo"]))
    return {
        "periodo": periodo,
        "datos": filas,
        "planilla": texto(sumar(f["salario"] for f in filas)),
        "pagado": texto(sumar(f["pagado"] for f in filas)),
        "pendiente": texto(sumar(f["saldo"] for f in filas)),
    }


def registrar_pago(empleado_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        empleado = _empleado(empleado_id, s)
        if empleado["estado"] != "activo":
            raise ApiError(422, "EMPLEADO_RETIRADO", "El empleado está retirado.")
        previos = list(db.pagos_salarios.find(no_anulados({"empleado_id": empleado["_id"], "periodo": datos.periodo}),
                                              session=s))
        salario = dec(previos[0]["salario_del_mes"]) if previos else dec(empleado["salario_mensual"])
        saldo = salario - sumar(p["monto"] for p in previos)
        if datos.monto > saldo:
            raise error_campos({"monto": f"Supera el saldo del mes (Bs {texto(saldo)})."}, status=422,
                               codigo="MONTO_MAYOR_AL_SALDO")
        pago = {
            "empleado_id": empleado["_id"],
            "periodo": datos.periodo,
            "tipo_pago": datos.tipo_pago,
            "salario_del_mes": d128(salario),
            "monto": d128(datos.monto),
            "fecha_pago": fecha_a_dt(datos.fecha_pago),
            "metodo_pago": datos.metodo_pago,
            "comprobante": datos.comprobante,
            "observaciones": datos.observaciones,
            "anulado": False,
            **sello(usuario),
        }
        pago["_id"] = db.pagos_salarios.insert_one(pago, session=s).inserted_id
        persona = db.personas.find_one({"_id": empleado["persona_id"]}, session=s) or {}
        registrar_gasto("salario", pago["_id"], f"{datos.tipo_pago.capitalize()} {datos.periodo} · {empleado['cargo']}",
                        "operativo", datos.monto, datos.fecha_pago, usuario, s, datos.metodo_pago, datos.comprobante,
                        personas.nombre_completo(persona))
        auditoria.registrar("crear", MODULO, "pagos_salarios", pago["_id"], usuario, valor_nuevo=a_json(pago, _FECHAS), session=s)
    return salarios_del_mes(datos.periodo)


def anular_pago(pago_id, motivo, usuario):
    db = get_db()
    with transaccion() as s:
        pago = buscar("pagos_salarios", pago_id, "PAGO_NO_ENCONTRADO", "El pago no existe.", s)
        exigir_no_anulado(pago)
        db.pagos_salarios.update_one({"_id": pago["_id"]}, {"$set": datos_anulacion(usuario, motivo)}, session=s)
        anular_gasto_de("salario", pago["_id"], motivo, usuario, s)
        auditoria.registrar("anular", MODULO, "pagos_salarios", pago["_id"], usuario, motivo=motivo, session=s)
    return salarios_del_mes(pago["periodo"])
