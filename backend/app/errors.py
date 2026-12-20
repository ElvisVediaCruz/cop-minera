from flask import jsonify
from pydantic import ValidationError
from werkzeug.exceptions import HTTPException


class ApiError(Exception):
    """Error de negocio que se devuelve al cliente con el formato estándar."""

    def __init__(self, status, codigo, mensaje, detalles=None):
        super().__init__(mensaje)
        self.status = status
        self.codigo = codigo
        self.mensaje = mensaje
        self.detalles = detalles or {}


def respuesta_error(status, codigo, mensaje, detalles=None):
    cuerpo = {"error": {"codigo": codigo, "mensaje": mensaje, "detalles": detalles or {}}}
    return jsonify(cuerpo), status


_MENSAJES_PYDANTIC = {
    "missing": "Este campo es obligatorio.",
    "string_too_short": "Debe tener al menos {min_length} caracteres.",
    "string_too_long": "Debe tener como máximo {max_length} caracteres.",
    "string_type": "Debe ser un texto.",
    "string_pattern_mismatch": "El formato no es válido.",
    "extra_forbidden": "Este campo no está permitido.",
    "literal_error": "Valor no permitido.",
    "date_from_datetime_parsing": "Fecha inválida (use AAAA-MM-DD).",
    "date_parsing": "Fecha inválida (use AAAA-MM-DD).",
    "date_type": "Fecha inválida (use AAAA-MM-DD).",
    "bool_type": "Debe ser verdadero o falso.",
    "bool_parsing": "Debe ser verdadero o falso.",
}


def _traducir(error):
    plantilla = _MENSAJES_PYDANTIC.get(error["type"])
    if plantilla:
        try:
            return plantilla.format(**(error.get("ctx") or {}))
        except (KeyError, IndexError):
            return plantilla
    # Errores de validadores propios: Pydantic antepone "Value error, ".
    return str(error.get("msg", "Valor inválido.")).removeprefix("Value error, ")


def detalles_de_validacion(exc):
    detalles = {}
    for error in exc.errors():
        campo = ".".join(str(p) for p in error["loc"]) or "cuerpo"
        detalles.setdefault(campo, _traducir(error))
    return detalles


def registrar_manejadores(app):
    @app.errorhandler(ApiError)
    def _api_error(exc):
        return respuesta_error(exc.status, exc.codigo, exc.mensaje, exc.detalles)

    @app.errorhandler(ValidationError)
    def _validacion(exc):
        return respuesta_error(
            400, "VALIDACION", "Revise los datos enviados.", detalles_de_validacion(exc)
        )

    @app.errorhandler(HTTPException)
    def _http(exc):
        mensajes = {
            404: ("NO_ENCONTRADO", "El recurso solicitado no existe."),
            405: ("METODO_NO_PERMITIDO", "Método no permitido para esta ruta."),
            413: ("ARCHIVO_MUY_GRANDE", "El archivo supera el tamaño máximo de 10 MB."),
        }
        codigo, mensaje = mensajes.get(exc.code, ("ERROR_HTTP", exc.description))
        return respuesta_error(exc.code, codigo, mensaje)

    @app.errorhandler(Exception)
    def _inesperado(exc):
        app.logger.exception("Error no controlado")
        return respuesta_error(500, "ERROR_INTERNO", "Ocurrió un error inesperado en el servidor.")
