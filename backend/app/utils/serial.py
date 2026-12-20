from datetime import datetime

from bson import ObjectId
from bson.decimal128 import Decimal128

from .dinero import texto
from .fechas import dt_a_fecha


def a_json(valor, fechas=(), _clave=None):
    """Convierte un documento de Mongo a algo serializable en JSON.

    - `_id` pasa a llamarse `id`; ObjectId → texto; Decimal128 → "150.00".
    - Las claves en `fechas` son fechas sin hora → "AAAA-MM-DD"; el resto de fechas → ISO con hora.
    """
    if isinstance(valor, dict):
        return {("id" if k == "_id" else k): a_json(v, fechas, k) for k, v in valor.items()}
    if isinstance(valor, list):
        return [a_json(v, fechas, _clave) for v in valor]
    if isinstance(valor, ObjectId):
        return str(valor)
    if isinstance(valor, Decimal128):
        return texto(valor)
    if isinstance(valor, datetime):
        return dt_a_fecha(valor) if _clave in fechas else valor.isoformat()
    return valor
