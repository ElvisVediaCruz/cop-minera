"""Valores configurables del sistema (colección `configuracion`, un solo documento)."""

from .db import get_db

ID_CONFIGURACION = "general"

VALORES_POR_DEFECTO = {
    "descuento_falta_reunion": 150,
    "descuento_falta_congreso": 500,
    "descuento_falta_ampliado": 300,
    "tolerancia_minutos": 15,
    "dias_alerta_inventario": 7,
    "dias_ventana_consumo": 30,
    "dias_minimos_historial": 7,
    "intentos_login_max": 5,
}


def asegurar_configuracion(db):
    """Crea el documento con los valores por defecto si no existe; no pisa valores ya cambiados."""
    db.configuracion.update_one(
        {"_id": ID_CONFIGURACION},
        {"$setOnInsert": VALORES_POR_DEFECTO},
        upsert=True,
    )


def obtener(clave):
    doc = get_db().configuracion.find_one({"_id": ID_CONFIGURACION}) or {}
    valor = doc.get(clave)
    return VALORES_POR_DEFECTO.get(clave) if valor is None else valor
