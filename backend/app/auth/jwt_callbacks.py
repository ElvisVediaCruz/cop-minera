from ..errors import respuesta_error
from ..extensions import jwt
from .service import buscar_usuario_por_id, token_revocado


@jwt.user_lookup_loader
def _cargar_usuario(_header, payload):
    return buscar_usuario_por_id(payload["sub"])


@jwt.user_lookup_error_loader
def _usuario_inexistente(_header, _payload):
    return respuesta_error(401, "NO_AUTENTICADO", "La cuenta de esta sesión ya no existe.")


@jwt.token_in_blocklist_loader
def _esta_revocado(_header, payload):
    return token_revocado(payload["jti"])


@jwt.revoked_token_loader
def _revocado(_header, _payload):
    return respuesta_error(401, "SESION_CERRADA", "La sesión fue cerrada. Inicie sesión nuevamente.")


@jwt.expired_token_loader
def _vencido(_header, _payload):
    return respuesta_error(401, "SESION_VENCIDA", "La sesión venció. Inicie sesión nuevamente.")


@jwt.invalid_token_loader
def _invalido(_motivo):
    return respuesta_error(401, "TOKEN_INVALIDO", "La sesión no es válida. Inicie sesión nuevamente.")


@jwt.unauthorized_loader
def _sin_token(_motivo):
    return respuesta_error(401, "NO_AUTENTICADO", "Debe iniciar sesión.")
