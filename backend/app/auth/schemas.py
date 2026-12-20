from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

# bcrypt solo usa los primeros 72 bytes de la contraseña.
_MAX_PASSWORD = 72


class LoginIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    nombre_usuario: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=_MAX_PASSWORD)

    @field_validator("nombre_usuario")
    @classmethod
    def normalizar_usuario(cls, valor):
        valor = valor.strip().lower()
        if not valor:
            raise ValueError("Este campo es obligatorio.")
        return valor


class CambiarPasswordIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    password_actual: str = Field(min_length=1, max_length=_MAX_PASSWORD)
    password_nueva: str = Field(min_length=8, max_length=_MAX_PASSWORD)

    @model_validator(mode="after")
    def distinta_de_la_actual(self):
        if self.password_nueva == self.password_actual:
            raise ValueError("La contraseña nueva debe ser distinta de la actual.")
        return self
