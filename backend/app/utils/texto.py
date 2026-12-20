import unicodedata


def normalizar(texto):
    """Minúsculas y sin tildes, para búsquedas: "Peñaranda" y "penaranda" coinciden."""
    if not texto:
        return ""
    descompuesto = unicodedata.normalize("NFKD", str(texto))
    return "".join(c for c in descompuesto if not unicodedata.combining(c)).casefold()


def orden_natural(numero):
    """Ordena "2" antes que "10" y deja al final los valores no numéricos."""
    return (0, int(numero), "") if str(numero).isdigit() else (1, 0, str(numero))
