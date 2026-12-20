"""Personas: una sola ficha por individuo, compartida por socios, empleados y usuarios."""

from .. import auditoria
from ..comun import sello
from ..db import get_db
from ..errors import ApiError
from ..utils.fechas import dt_a_fecha, fecha_a_dt
from ..utils.ids import a_object_id, a_texto
from ..utils.texto import normalizar


def nombre_completo(persona):
    return " ".join(p for p in (persona.get("nombres"), persona.get("apellidos")) if p)


def resumen(persona):
    return {"id": a_texto(persona["_id"]), "nombre": nombre_completo(persona), "ci": persona.get("ci")}


def detalle(persona):
    return {
        **resumen(persona),
        "nombres": persona.get("nombres"),
        "apellidos": persona.get("apellidos"),
        "fecha_nacimiento": dt_a_fecha(persona.get("fecha_nacimiento")),
        "telefono": persona.get("telefono"),
    }


def mapa(ids):
    """{persona_id: persona} para varios ids a la vez."""
    ids = [i for i in set(ids) if i]
    return {p["_id"]: p for p in get_db().personas.find({"_id": {"$in": ids}})}


def obtener(persona_id, session=None):
    persona = get_db().personas.find_one({"_id": a_object_id(persona_id)}, session=session)
    if persona is None:
        raise ApiError(404, "PERSONA_NO_ENCONTRADA", "La persona indicada no existe.")
    return persona


def crear_o_usar(persona_id, datos_persona, usuario, session, modulo):
    """Devuelve la persona indicada por id, o crea una nueva con `datos_persona` (PersonaIn).

    Si el CI ya existe responde 409 con los datos de esa persona para que la interfaz ofrezca usarla.
    """
    db = get_db()
    if persona_id:
        return obtener(persona_id, session)
    existente = db.personas.find_one({"ci": datos_persona.ci}, session=session)
    if existente:
        raise ApiError(409, "CI_REGISTRADO", "Ya existe una persona con este CI.", {
            "persona.ci": "Ya existe una persona con este CI.",
            "persona_existente": {"id": a_texto(existente["_id"]), "nombre": nombre_completo(existente), "es_socio": False},
        })
    persona = datos_persona.model_dump()
    persona["fecha_nacimiento"] = fecha_a_dt(persona.get("fecha_nacimiento"))
    persona.update(sello(usuario))
    persona["_id"] = db.personas.insert_one(persona, session=session).inserted_id
    auditoria.registrar("crear", modulo, "personas", persona["_id"], usuario, valor_nuevo=detalle(persona), session=session)
    return persona


def buscar(termino, limite=20):
    termino = normalizar(termino)
    resultados = []
    for persona in get_db().personas.find({}):
        if not termino or termino in normalizar(f"{nombre_completo(persona)} {persona.get('ci', '')}"):
            resultados.append(persona)
    resultados.sort(key=lambda p: normalizar(nombre_completo(p)))
    return resultados[:limite]
