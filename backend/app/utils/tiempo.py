from datetime import datetime, timezone


def ahora():
    """Fecha y hora actual en UTC. La conversión a America/La_Paz se hace al mostrarla."""
    return datetime.now(timezone.utc)
