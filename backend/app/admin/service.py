from decimal import Decimal

from pymongo.errors import DuplicateKeyError

from .. import auditoria, configuracion
from ..auth.passwords import hash_password
from ..comun import buscar, error_campos, sello, sello_cambio
from ..db import get_db, transaccion
from ..errors import ApiError
from ..permisos import ETIQUETAS_ROL
from ..personas import service as personas
from ..utils.dinero import d128
from ..utils.fechas import fecha_a_dt
from ..utils.ids import a_object_id, a_texto
from ..utils.serial import a_json
from ..utils.tiempo import ahora

_NO_ENCONTRADO = ("USUARIO_NO_ENCONTRADO", "La cuenta no existe.")


# --- Usuarios -------------------------------------------------------------------------

def _serializar_usuario(usuario, persona):
    bloqueado = usuario.get("bloqueado_hasta")
    return {
        "id": a_texto(usuario["_id"]),
        "nombre_usuario": usuario["nombre_usuario"],
        "rol": usuario["rol"],
        "rol_etiqueta": ETIQUETAS_ROL.get(usuario["rol"], usuario["rol"]),
        "estado": usuario.get("estado"),
        "debe_cambiar_password": bool(usuario.get("debe_cambiar_password")),
        "bloqueado": bool(bloqueado and bloqueado > ahora()),
        "ultimo_acceso": a_json(usuario.get("ultimo_acceso")),
        "persona": personas.resumen(persona) if persona else None,
    }


def listar_usuarios():
    usuarios = list(get_db().usuarios.find({}))
    mapa = personas.mapa(u.get("persona_id") for u in usuarios)
    filas = [_serializar_usuario(u, mapa.get(u.get("persona_id"))) for u in usuarios]
    orden = {rol: i for i, rol in enumerate(ETIQUETAS_ROL)}
    filas.sort(key=lambda f: (orden.get(f["rol"], 99), f["nombre_usuario"]))
    return filas


def crear_usuario(datos, usuario):
    db = get_db()
    persona = personas.obtener(datos.persona_id)
    if db.usuarios.find_one({"persona_id": persona["_id"]}):
        raise error_campos({"persona_id": "Esta persona ya tiene una cuenta."}, status=409, codigo="YA_TIENE_CUENTA")
    nombre = datos.nombre_usuario.lower()
    if db.usuarios.find_one({"nombre_usuario": nombre}):
        raise error_campos({"nombre_usuario": "Ese nombre de usuario ya existe."}, status=409, codigo="USUARIO_DUPLICADO")
    nuevo = {
        "persona_id": persona["_id"],
        "nombre_usuario": nombre,
        "password_hash": hash_password(datos.password_temporal),
        "rol": datos.rol,
        "estado": "activo",
        "debe_cambiar_password": True,
        "intentos_fallidos": 0,
        "bloqueado_hasta": None,
        "ultimo_acceso": None,
        **sello(usuario),
    }
    try:
        with transaccion() as s:
            nuevo["_id"] = db.usuarios.insert_one(nuevo, session=s).inserted_id
            auditoria.registrar("crear", "usuarios", "usuarios", nuevo["_id"], usuario,
                                valor_nuevo={"nombre_usuario": nombre, "rol": datos.rol}, session=s)
    except DuplicateKeyError:
        raise ApiError(409, "USUARIO_DUPLICADO", "Ya existe una cuenta con esos datos.")
    return _serializar_usuario(nuevo, persona)


def _presidentes_activos(excluir_id):
    return get_db().usuarios.count_documents({"rol": "presidente", "estado": "activo", "_id": {"$ne": excluir_id}})


def modificar_usuario(usuario_id, datos, usuario):
    db = get_db()
    objetivo = buscar("usuarios", usuario_id, *_NO_ENCONTRADO)
    cambios = {k: v for k, v in datos.model_dump(exclude_unset=True).items() if v is not None and v != objetivo.get(k)}
    if not cambios:
        raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
    if objetivo["_id"] == usuario["_id"] and cambios.get("estado") == "deshabilitado":
        raise ApiError(422, "CUENTA_PROPIA", "No puede deshabilitar su propia cuenta.")
    deja_de_ser_presidente = objetivo["rol"] == "presidente" and objetivo.get("estado") == "activo" and (
        cambios.get("rol", "presidente") != "presidente" or cambios.get("estado") == "deshabilitado")
    if deja_de_ser_presidente and _presidentes_activos(objetivo["_id"]) == 0:
        raise ApiError(422, "ULTIMO_PRESIDENTE", "Siempre debe quedar al menos un presidente activo.")

    with transaccion() as s:
        db.usuarios.update_one({"_id": objetivo["_id"]}, {"$set": {**cambios, **sello_cambio(usuario)}}, session=s)
        accion = "cambiar_rol" if "rol" in cambios else "modificar"
        auditoria.registrar(accion, "usuarios", "usuarios", objetivo["_id"], usuario,
                            valor_anterior={k: objetivo.get(k) for k in cambios}, valor_nuevo=cambios, session=s)
    actualizado = db.usuarios.find_one({"_id": objetivo["_id"]})
    return _serializar_usuario(actualizado, db.personas.find_one({"_id": actualizado.get("persona_id")}))


def restablecer_password(usuario_id, password_temporal, usuario):
    db = get_db()
    objetivo = buscar("usuarios", usuario_id, *_NO_ENCONTRADO)
    with transaccion() as s:
        db.usuarios.update_one({"_id": objetivo["_id"]}, {"$set": {
            "password_hash": hash_password(password_temporal),
            "debe_cambiar_password": True,
            "intentos_fallidos": 0,
            "bloqueado_hasta": None,
            **sello_cambio(usuario),
        }}, session=s)
        auditoria.registrar("modificar", "usuarios", "usuarios", objetivo["_id"], usuario,
                            motivo="Restablecimiento de contraseña", session=s)


# --- Configuración --------------------------------------------------------------------

def obtener_configuracion():
    doc = get_db().configuracion.find_one({"_id": configuracion.ID_CONFIGURACION}) or {}
    valores = {**configuracion.VALORES_POR_DEFECTO, **{k: v for k, v in doc.items() if k != "_id"}}
    valores.pop("fecha_inicio_primer_periodo", None)  # ya no se usa: el cajero abre cada semana
    return a_json(valores)


def modificar_configuracion(datos, usuario):
    db = get_db()
    cambios = datos.model_dump(exclude_unset=True)
    cambios = {k: v for k, v in cambios.items() if v is not None}
    para_guardar = {}
    for clave, valor in cambios.items():
        if isinstance(valor, Decimal):
            para_guardar[clave] = d128(valor)
        else:
            para_guardar[clave] = valor
    if not para_guardar:
        raise ApiError(409, "SIN_CAMBIOS", "No hay cambios para guardar.")
    actual = db.configuracion.find_one({"_id": configuracion.ID_CONFIGURACION}) or {}
    with transaccion() as s:
        db.configuracion.update_one({"_id": configuracion.ID_CONFIGURACION}, {"$set": para_guardar}, upsert=True, session=s)
        auditoria.registrar("modificar", "configuracion", "configuracion", configuracion.ID_CONFIGURACION, usuario,
                            valor_anterior=a_json({k: actual.get(k) for k in para_guardar}),
                            valor_nuevo=a_json(para_guardar), session=s)
    return obtener_configuracion()


# --- Auditoría ------------------------------------------------------------------------

def listar_auditoria(filtros, pagina, por_pagina):
    db = get_db()
    consulta = {}
    for campo in ("accion", "modulo", "coleccion"):
        if filtros.get(campo):
            consulta[campo] = filtros[campo]
    if filtros.get("usuario_id"):
        consulta["usuario_id"] = a_object_id(filtros["usuario_id"])
    if filtros.get("documento_id"):
        try:
            consulta["documento_id"] = a_object_id(filtros["documento_id"])
        except ApiError:
            consulta["documento_id"] = filtros["documento_id"]
    rango = {}
    if filtros.get("desde"):
        rango["$gte"] = fecha_a_dt(filtros["desde"])
    if filtros.get("hasta"):
        from datetime import timedelta
        rango["$lt"] = fecha_a_dt(filtros["hasta"]) + timedelta(days=1)
    if rango:
        consulta["fecha_hora"] = rango

    total = db.auditoria.count_documents(consulta)
    registros = list(db.auditoria.find(consulta).sort("fecha_hora", -1).skip((pagina - 1) * por_pagina).limit(por_pagina))
    usuarios = {u["_id"]: u for u in db.usuarios.find({"_id": {"$in": [r.get("usuario_id") for r in registros]}})}
    mapa = personas.mapa(u.get("persona_id") for u in usuarios.values())
    datos = []
    for r in registros:
        autor = usuarios.get(r.get("usuario_id"))
        fila = a_json(r)
        fila["usuario"] = (personas.nombre_completo(mapa.get(autor.get("persona_id"), {})) or autor["nombre_usuario"]) if autor else "Sistema"
        fila["rol_etiqueta"] = ETIQUETAS_ROL.get(r.get("rol"), "Sistema")
        datos.append(fila)
    return {"datos": datos, "pagina": pagina, "por_pagina": por_pagina, "total": total}
