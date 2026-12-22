"""Creación de la cuenta inicial del presidente.

Dos formas:
- Comando: flask --app run crear-presidente
- Al arrancar (servidores sin consola, como Render gratuito): variables PRESIDENTE_USUARIO,
  PRESIDENTE_PASSWORD, PRESIDENTE_NOMBRES, PRESIDENTE_APELLIDOS y PRESIDENTE_CI. Solo crea la
  cuenta si todavía no existe ningún presidente; si ya existe, no cambia nada.
"""

import click
from flask import current_app
from pymongo.errors import DuplicateKeyError

from .auth.passwords import hash_password
from .db import get_db
from .utils.tiempo import ahora


class PresidenteError(Exception):
    pass


def _existe_presidente(db):
    return db.usuarios.find_one({"rol": "presidente"}) is not None


def _crear_presidente(db, usuario, nombres, apellidos, ci, password):
    """Inserta la persona y el usuario del presidente. Requiere contexto de aplicación."""
    if _existe_presidente(db):
        raise PresidenteError("Ya existe un presidente. Las demás cuentas se crean desde el sistema.")
    if len(password) < 8:
        raise PresidenteError("La contraseña debe tener al menos 8 caracteres.")

    momento = ahora()
    comunes = {"creado_en": momento, "creado_por": None, "actualizado_en": momento, "actualizado_por": None}
    try:
        persona_id = db.personas.insert_one({
            "nombres": nombres.strip(),
            "apellidos": apellidos.strip(),
            "ci": ci.strip(),
            **comunes,
        }).inserted_id
        db.usuarios.insert_one({
            "persona_id": persona_id,
            "nombre_usuario": usuario.strip().lower(),
            "password_hash": hash_password(password),
            "rol": "presidente",
            "estado": "activo",
            "debe_cambiar_password": False,
            "intentos_fallidos": 0,
            "bloqueado_hasta": None,
            "ultimo_acceso": None,
            **comunes,
        })
    except DuplicateKeyError as exc:
        raise PresidenteError(f"Ya existe un registro con esos datos (CI o usuario): {exc.details}")


@click.command("crear-presidente")
@click.option("--usuario", default="presidente", show_default=True, help="Nombre de usuario de la cuenta.")
@click.option("--nombres", prompt="Nombres del presidente")
@click.option("--apellidos", prompt="Apellidos del presidente")
@click.option("--ci", prompt="CI del presidente")
@click.option("--password", prompt="Contraseña", hide_input=True, confirmation_prompt="Repita la contraseña")
def crear_presidente(usuario, nombres, apellidos, ci, password):
    """Crea la cuenta inicial del presidente. Solo funciona si todavía no existe ninguna."""
    try:
        _crear_presidente(get_db(), usuario, nombres, apellidos, ci, password)
    except PresidenteError as exc:
        raise click.ClickException(str(exc))
    click.echo(f"Presidente creado. Ya puede ingresar con el usuario «{usuario}» en {current_app.config['CORS_ORIGINS'][0]}.")


VARIABLES_PRESIDENTE = ("PRESIDENTE_USUARIO", "PRESIDENTE_PASSWORD", "PRESIDENTE_NOMBRES",
                        "PRESIDENTE_APELLIDOS", "PRESIDENTE_CI")


def crear_presidente_desde_entorno(app):
    """Al arrancar: crea el presidente con las variables PRESIDENTE_* si faltaba. Nunca detiene el arranque."""
    config = app.config
    if not config.get("PRESIDENTE_USUARIO") and not config.get("PRESIDENTE_PASSWORD"):
        return
    faltan = [v for v in VARIABLES_PRESIDENTE if not config.get(v)]
    if faltan:
        app.logger.warning("PRESIDENTE: no se creó la cuenta; faltan variables: %s", ", ".join(faltan))
        return
    with app.app_context():
        db = get_db()
        if _existe_presidente(db):
            app.logger.warning("PRESIDENTE: ya existe un presidente; no se cambió nada. "
                               "Puede borrar las variables PRESIDENTE_* de Render.")
            return
        try:
            _crear_presidente(db, config["PRESIDENTE_USUARIO"], config["PRESIDENTE_NOMBRES"],
                              config["PRESIDENTE_APELLIDOS"], config["PRESIDENTE_CI"],
                              config["PRESIDENTE_PASSWORD"])
        except PresidenteError as exc:
            app.logger.warning("PRESIDENTE: no se creó la cuenta: %s", exc)
            return
    app.logger.warning("PRESIDENTE: cuenta «%s» creada. Borre ya las variables PRESIDENTE_* de Render.",
                       config["PRESIDENTE_USUARIO"].strip().lower())


def registrar_comandos(app):
    app.cli.add_command(crear_presidente)
