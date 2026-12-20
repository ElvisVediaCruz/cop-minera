"""Permisos por rol. Es la única fuente de verdad: el frontend solo los usa para el menú."""

from functools import wraps

from flask_jwt_extended import current_user, verify_jwt_in_request

from .errors import ApiError

ROLES = ("presidente", "cajero", "secretario_actas", "capataz", "consejo_vigilancia")

ETIQUETAS_ROL = {
    "presidente": "Presidente",
    "cajero": "Cajero",
    "secretario_actas": "Secretario de actas",
    "capataz": "Capataz",
    "consejo_vigilancia": "Consejo de vigilancia",
}


def _ver_y_gestionar(*modulos):
    return {f"{m}.{a}" for m in modulos for a in ("ver", "gestionar")}


def _ver(*modulos):
    return {f"{m}.ver" for m in modulos}


_ECONOMICOS = ("socios", "finanzas", "oro", "dividendos", "compras", "inventario", "combustible", "empleados")

# "socios.detalle": datos completos del socio y sus documentos. El secretario ve solo
# número, nombre y estado (lo necesario para las listas de asistencia).
PERMISOS_POR_ROL = {
    "presidente": (
        _ver_y_gestionar(*_ECONOMICOS, "usuarios", "configuracion")
        | _ver("asistencia", "fallas", "reportes", "auditoria")
        | {"socios.detalle"}
    ),
    "cajero": (
        _ver_y_gestionar(*_ECONOMICOS)
        | _ver("fallas", "reportes", "configuracion")
        | {"socios.detalle", "oro.produccion"}  # solo el cajero registra el oro de cada semana
    ),
    "secretario_actas": (
        _ver_y_gestionar("asistencia")
        | _ver("socios", "reportes", "configuracion")
    ),
    "capataz": (
        _ver("inventario", "combustible", "reportes")
        | _ver_y_gestionar("fallas")
        | {"inventario.salida", "combustible.salida"}
    ),
    "consejo_vigilancia": _ver(
        "socios", "finanzas", "asistencia", "oro", "dividendos", "compras",
        "inventario", "combustible", "fallas", "reportes", "auditoria",
    ) | {"socios.detalle"},
}


def permisos_de(rol):
    return sorted(PERMISOS_POR_ROL.get(rol, set()))


def tiene_permiso(usuario, permiso):
    return permiso in PERMISOS_POR_ROL.get(usuario.get("rol"), set())


def _usuario_activo():
    verify_jwt_in_request()
    usuario = current_user
    if usuario.get("estado") != "activo":
        raise ApiError(401, "CUENTA_DESHABILITADA", "Su cuenta está deshabilitada. Consulte al presidente.")
    return usuario


def requiere_sesion(fn):
    """La ruta exige una sesión válida de un usuario activo."""

    @wraps(fn)
    def envoltura(*args, **kwargs):
        _usuario_activo()
        return fn(*args, **kwargs)

    return envoltura


def requiere_permiso(*permisos):
    """La ruta exige al menos uno de los permisos indicados, por ejemplo "inventario.salida"."""

    def decorador(fn):
        @wraps(fn)
        def envoltura(*args, **kwargs):
            usuario = _usuario_activo()
            propios = PERMISOS_POR_ROL.get(usuario.get("rol"), set())
            if not any(p in propios for p in permisos):
                raise ApiError(403, "SIN_PERMISO", "Su rol no tiene permiso para esta acción.")
            return fn(*args, **kwargs)

        return envoltura

    return decorador
