from contextlib import contextmanager

from flask import current_app


def get_db():
    return current_app.extensions["mongo_db"]


def get_client():
    return current_app.extensions["mongo_client"]


@contextmanager
def transaccion():
    """Agrupa varias escrituras: se guardan todas o ninguna.

    Uso:
        with transaccion() as s:
            db.x.insert_one(..., session=s)
    """
    if not current_app.config.get("USAR_TRANSACCIONES", True):
        yield None
        return
    with get_client().start_session() as sesion:
        with sesion.start_transaction():
            yield sesion


def crear_indices(db):
    """Índices únicos y de consulta. create_index no hace nada si ya existe."""
    db.personas.create_index("ci", unique=True)
    db.usuarios.create_index("nombre_usuario", unique=True)
    db.usuarios.create_index("persona_id", unique=True)

    db.socios.create_index("numero_socio", unique=True)
    db.socios.create_index("persona_id", unique=True)
    db.documentos_socios.create_index([("socio_id", 1), ("creado_en", -1)])
    db.empleados.create_index("persona_id", unique=True)

    db.deudas_socios.create_index([("socio_id", 1), ("estado", 1)])
    db.deudas_socios.create_index([("origen", 1), ("fecha_reunion", -1)])
    db.pagos_socios.create_index([("socio_id", 1), ("fecha_pago", -1)])
    db.comisiones.create_index([("socio_id", 1), ("fecha", -1)])

    db.reuniones.create_index([("fecha", -1)])
    db.asistencias.create_index([("reunion_id", 1), ("socio_id", 1)], unique=True)

    db.productos_inventario.create_index("codigo", unique=True)
    db.movimientos_inventario.create_index([("producto_id", 1), ("fecha", -1)])
    db.alertas_inventario.create_index([("producto_id", 1), ("estado", 1)])
    db.gastos.create_index([("origen", 1), ("referencia_id", 1)])
    db.gastos.create_index([("fecha", -1)])

    # Antes cada distribución pertenecía a un periodo; ese índice único ya no aplica.
    for coleccion, indice in (("distribuciones", "periodo_id_1"), ("produccion", "periodo_id_1_semana_1"),
                              ("ventas", "periodo_id_1")):
        try:
            db[coleccion].drop_index(indice)
        except Exception:  # noqa: BLE001 - no existe todavía o ya se quitó
            pass
    db.periodos.create_index("numero", unique=True)
    db.produccion.create_index([("numero", -1)])
    db.produccion.create_index([("estado", 1)])
    db.produccion.create_index([("periodo_id", 1)])
    db.ventas.create_index([("distribucion_id", 1)])
    db.ventas.create_index([("fecha_venta", -1)])
    db.distribuciones.create_index([("numero", -1)])
    db.entregas_dividendos.create_index([("distribucion_id", 1), ("socio_id", 1)], unique=True)
    db.pagos_salarios.create_index([("empleado_id", 1), ("periodo", 1)])

    db.tokens_revocados.create_index("jti", unique=True)
    # Mongo borra el registro cuando el token ya venció (única excepción a "nunca borrar").
    db.tokens_revocados.create_index("expira_en", expireAfterSeconds=0)

    db.auditoria.create_index([("coleccion", 1), ("documento_id", 1)])
    db.auditoria.create_index([("usuario_id", 1), ("fecha_hora", -1)])
