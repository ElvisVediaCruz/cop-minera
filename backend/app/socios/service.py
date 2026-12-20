from pymongo.errors import DuplicateKeyError

from .. import auditoria
from ..db import get_db, transaccion
from ..errors import ApiError
from ..utils.fechas import dt_a_fecha, dt_a_iso, fecha_a_dt
from ..utils.ids import a_object_id, a_texto
from ..utils.paginacion import paginar
from ..utils.texto import normalizar, orden_natural
from ..utils.tiempo import ahora

_NO_ENCONTRADO = ("SOCIO_NO_ENCONTRADO", "El socio no existe.")
_CAMPOS_FECHA_PERSONA = {"fecha_nacimiento"}
_CAMPOS_FECHA_SOCIO = {"fecha_ingreso"}


def _error_validacion(detalles, codigo="VALIDACION", status=400, mensaje="Revise los datos enviados."):
    return ApiError(status, codigo, mensaje, detalles)


def _duplicado(exc):
    """Traduce un error de índice único a un mensaje por campo."""
    clave = next(iter((exc.details or {}).get("keyPattern", {})), "")
    if clave == "ci":
        return _error_validacion({"persona.ci": "Ya existe una persona con este CI."}, "CI_DUPLICADO", 409,
                                 "Ya existe una persona con este CI.")
    if clave == "numero_socio":
        return _error_validacion({"numero_socio": "Ya existe un socio con este número."}, "NUMERO_DUPLICADO", 409,
                                 "Ya existe un socio con este número.")
    if clave == "persona_id":
        return ApiError(409, "YA_ES_SOCIO", "Esta persona ya está registrada como socio.")
    return ApiError(409, "DUPLICADO", "Ya existe un registro con esos datos.")


def _comunes(usuario, momento):
    return {"creado_en": momento, "creado_por": usuario["_id"], "actualizado_en": momento, "actualizado_por": usuario["_id"]}


def _a_mongo(datos, campos_fecha):
    return {k: (fecha_a_dt(v) if k in campos_fecha else v) for k, v in datos.items()}


def nombre_completo(persona):
    return " ".join(p for p in (persona.get("nombres"), persona.get("apellidos")) if p)


def serializar_persona(persona):
    return {
        "id": a_texto(persona["_id"]),
        "nombres": persona.get("nombres"),
        "apellidos": persona.get("apellidos"),
        "ci": persona.get("ci"),
        "fecha_nacimiento": dt_a_fecha(persona.get("fecha_nacimiento")),
        "telefono": persona.get("telefono"),
    }


def serializar(socio, persona, completo):
    """`completo=False` es la vista del secretario: solo lo necesario para las listas."""
    datos = {
        "id": a_texto(socio["_id"]),
        "numero_socio": socio["numero_socio"],
        "nombre": nombre_completo(persona),
        "estado": socio["estado"],
    }
    if completo:
        datos.update({
            "ci": persona.get("ci"),
            "habilitado": socio.get("habilitado", False),
            "motivo_habilitacion": socio.get("motivo_habilitacion"),
            "fecha_ingreso": dt_a_fecha(socio.get("fecha_ingreso")),
            "observaciones": socio.get("observaciones"),
            "persona": serializar_persona(persona),
            "creado_en": dt_a_iso(socio.get("creado_en")),
            "actualizado_en": dt_a_iso(socio.get("actualizado_en")),
        })
    return datos


def _buscar_socio(socio_id, session=None):
    socio = get_db().socios.find_one({"_id": a_object_id(socio_id, *_NO_ENCONTRADO)}, session=session)
    if socio is None:
        raise ApiError(404, *_NO_ENCONTRADO)
    return socio


def _persona_de(socio, session=None):
    return get_db().personas.find_one({"_id": socio["persona_id"]}, session=session) or {}


def obtener(socio_id, completo):
    socio = _buscar_socio(socio_id)
    return serializar(socio, _persona_de(socio), completo)


def listar(*, buscar=None, estado=None, habilitado=None, pagina=1, por_pagina=20, completo=True):
    db = get_db()
    filtro = {}
    if estado:
        filtro["estado"] = estado
    if habilitado is not None:
        filtro["habilitado"] = habilitado
    socios = list(db.socios.find(filtro))
    personas = {p["_id"]: p for p in db.personas.find({"_id": {"$in": [s["persona_id"] for s in socios]}})}

    termino = normalizar(buscar)
    filas = []
    for socio in socios:
        persona = personas.get(socio["persona_id"], {})
        if termino:
            texto = normalizar(f'{socio["numero_socio"]} {nombre_completo(persona)} {persona.get("ci", "")}')
            if termino not in texto:
                continue
        filas.append(serializar(socio, persona, completo))

    filas.sort(key=lambda f: orden_natural(f["numero_socio"]))
    return paginar(filas, pagina, por_pagina)


def siguiente_numero():
    numeros = [int(s["numero_socio"]) for s in get_db().socios.find({}, {"numero_socio": 1})
               if str(s.get("numero_socio", "")).isdigit()]
    return str(max(numeros, default=0) + 1).zfill(3)


def crear(datos, usuario):
    db = get_db()
    momento = ahora()
    try:
        with transaccion() as s:
            if datos.persona_id:
                persona = db.personas.find_one({"_id": a_object_id(datos.persona_id)}, session=s)
                if persona is None:
                    raise ApiError(404, "PERSONA_NO_ENCONTRADA", "La persona indicada no existe.")
                if db.socios.find_one({"persona_id": persona["_id"]}, session=s):
                    raise ApiError(409, "YA_ES_SOCIO", "Esta persona ya está registrada como socio.")
            else:
                existente = db.personas.find_one({"ci": datos.persona.ci}, session=s)
                if existente:
                    es_socio = db.socios.find_one({"persona_id": existente["_id"]}, session=s) is not None
                    raise ApiError(409, "CI_REGISTRADO", "Ya existe una persona con este CI.", {
                        "persona.ci": "Ya existe una persona con este CI.",
                        "persona_existente": {
                            "id": a_texto(existente["_id"]),
                            "nombre": nombre_completo(existente),
                            "es_socio": es_socio,
                        },
                    })
                persona = {
                    **_a_mongo(datos.persona.model_dump(), _CAMPOS_FECHA_PERSONA),
                    **_comunes(usuario, momento),
                }
                persona["_id"] = db.personas.insert_one(persona, session=s).inserted_id
                auditoria.registrar("crear", "socios", "personas", persona["_id"], usuario,
                                    valor_nuevo=serializar_persona(persona), session=s)

            if db.socios.find_one({"numero_socio": datos.numero_socio}, session=s):
                raise _duplicado(DuplicateKeyError("", details={"keyPattern": {"numero_socio": 1}}))

            socio = {
                "persona_id": persona["_id"],
                "numero_socio": datos.numero_socio,
                "fecha_ingreso": fecha_a_dt(datos.fecha_ingreso),
                "estado": datos.estado,
                "habilitado": datos.habilitado,
                "motivo_habilitacion": "Alta de socio" if datos.habilitado else None,
                "observaciones": datos.observaciones,
                **_comunes(usuario, momento),
            }
            socio["_id"] = db.socios.insert_one(socio, session=s).inserted_id
            auditoria.registrar("crear", "socios", "socios", socio["_id"], usuario,
                                valor_nuevo=serializar(socio, persona, True), session=s)
    except DuplicateKeyError as exc:
        raise _duplicado(exc)
    return serializar(socio, persona, True)


def _diferencias(actual, cambios):
    anterior = {k: actual.get(k) for k, v in cambios.items() if actual.get(k) != v}
    nuevo = {k: cambios[k] for k in anterior}
    return anterior, nuevo


def actualizar(socio_id, datos, usuario):
    db = get_db()
    momento = ahora()
    entrada = datos.model_dump(exclude_unset=True)
    cambios_persona = _a_mongo(entrada.pop("persona", None) or {}, _CAMPOS_FECHA_PERSONA)
    cambios_socio = _a_mongo(entrada, _CAMPOS_FECHA_SOCIO)

    try:
        with transaccion() as s:
            socio = _buscar_socio(socio_id, s)
            persona = _persona_de(socio, s)

            ant_persona, nuevo_persona = _diferencias(persona, cambios_persona)
            if "ci" in nuevo_persona and db.personas.find_one(
                    {"ci": nuevo_persona["ci"], "_id": {"$ne": persona["_id"]}}, session=s):
                raise _duplicado(DuplicateKeyError("", details={"keyPattern": {"ci": 1}}))

            nuevo_estado = cambios_socio.get("estado", socio["estado"])
            if nuevo_estado != "activo" and socio.get("habilitado"):
                cambios_socio["habilitado"] = False
                cambios_socio["motivo_habilitacion"] = f"Cambio de estado a {nuevo_estado}"
            ant_socio, nuevo_socio = _diferencias(socio, cambios_socio)
            if "numero_socio" in nuevo_socio and db.socios.find_one(
                    {"numero_socio": nuevo_socio["numero_socio"], "_id": {"$ne": socio["_id"]}}, session=s):
                raise _duplicado(DuplicateKeyError("", details={"keyPattern": {"numero_socio": 1}}))

            sello = {"actualizado_en": momento, "actualizado_por": usuario["_id"]}
            if nuevo_persona:
                db.personas.update_one({"_id": persona["_id"]}, {"$set": {**nuevo_persona, **sello}}, session=s)
                auditoria.registrar("modificar", "socios", "personas", persona["_id"], usuario,
                                    valor_anterior=ant_persona, valor_nuevo=nuevo_persona, session=s)
            if nuevo_socio:
                db.socios.update_one({"_id": socio["_id"]}, {"$set": {**nuevo_socio, **sello}}, session=s)
                auditoria.registrar("modificar", "socios", "socios", socio["_id"], usuario,
                                    valor_anterior=ant_socio, valor_nuevo=nuevo_socio, session=s)
    except DuplicateKeyError as exc:
        raise _duplicado(exc)
    return obtener(socio_id, completo=True)


def cambiar_habilitacion(socio_id, datos, usuario):
    db = get_db()
    with transaccion() as s:
        socio = _buscar_socio(socio_id, s)
        if datos.habilitado and socio["estado"] != "activo":
            raise ApiError(422, "SOCIO_NO_ACTIVO", "Solo un socio activo puede estar habilitado para dividendos.")
        if socio.get("habilitado") == datos.habilitado:
            raise ApiError(409, "SIN_CAMBIOS", "El socio ya tiene ese estado de habilitación.")
        cambios = {"habilitado": datos.habilitado, "motivo_habilitacion": datos.motivo}
        db.socios.update_one(
            {"_id": socio["_id"]},
            {"$set": {**cambios, "actualizado_en": ahora(), "actualizado_por": usuario["_id"]}},
            session=s,
        )
        auditoria.registrar("modificar", "socios", "socios", socio["_id"], usuario,
                            valor_anterior={"habilitado": socio.get("habilitado")},
                            valor_nuevo={"habilitado": datos.habilitado}, motivo=datos.motivo, session=s)
    return obtener(socio_id, completo=True)


def socio_existente(socio_id):
    return _buscar_socio(socio_id)
