from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

ZONA_BOLIVIA = ZoneInfo("America/La_Paz")


def hoy_bolivia():
    return datetime.now(ZONA_BOLIVIA).date()


def fecha_a_dt(valor: date | None):
    """Mongo no tiene tipo "fecha sin hora": se guarda como medianoche UTC."""
    if valor is None:
        return None
    return datetime(valor.year, valor.month, valor.day, tzinfo=timezone.utc)


def dt_a_fecha(valor: datetime | None):
    """Fecha guardada con fecha_a_dt → texto "AAAA-MM-DD"."""
    return valor.date().isoformat() if valor else None


def dt_a_iso(valor: datetime | None):
    return valor.isoformat() if valor else None
