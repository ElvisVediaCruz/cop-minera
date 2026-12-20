from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from ..permisos import ROLES
from ..utils.dinero import Positivo
from ..utils.validacion import texto

_PATRON_USUARIO = r"^[a-z0-9._-]+$"


class _Base(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UsuarioCrearIn(_Base):
    persona_id: texto(24, 24)
    nombre_usuario: texto(3, 30, _PATRON_USUARIO)
    rol: Literal[ROLES]
    password_temporal: str = Field(min_length=8, max_length=72)


class UsuarioPatchIn(_Base):
    rol: Literal[ROLES] | None = None
    estado: Literal["activo", "deshabilitado"] | None = None


class RestablecerIn(_Base):
    password_temporal: str = Field(min_length=8, max_length=72)


class ConfiguracionPatchIn(_Base):
    descuento_falta_reunion: Positivo | None = None
    descuento_falta_congreso: Positivo | None = None
    descuento_falta_ampliado: Positivo | None = None
    tolerancia_minutos: int | None = Field(default=None, ge=0, le=120)
    dias_alerta_inventario: int | None = Field(default=None, ge=1, le=90)
    dias_ventana_consumo: int | None = Field(default=None, ge=7, le=365)
    dias_minimos_historial: int | None = Field(default=None, ge=1, le=90)
    intentos_login_max: int | None = Field(default=None, ge=3, le=20)
