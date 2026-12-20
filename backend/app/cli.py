"""Comandos de instalación. Uso: flask --app run crear-presidente"""

import click
from flask import current_app
from pymongo.errors import DuplicateKeyError

from .auth.passwords import hash_password
from .db import get_db
from .utils.tiempo import ahora


@click.command("crear-presidente")
@click.option("--usuario", default="presidente", show_default=True, help="Nombre de usuario de la cuenta.")
@click.option("--nombres", prompt="Nombres del presidente")
@click.option("--apellidos", prompt="Apellidos del presidente")
@click.option("--ci", prompt="CI del presidente")
@click.option("--password", prompt="Contraseña", hide_input=True, confirmation_prompt="Repita la contraseña")
def crear_presidente(usuario, nombres, apellidos, ci, password):
    """Crea la cuenta inicial del presidente. Solo funciona si todavía no existe ninguna."""
    db = get_db()
    if db.usuarios.find_one({"rol": "presidente"}):
        raise click.ClickException(
            "Ya existe un presidente. Las demás cuentas se crean desde el sistema."
        )
    if len(password) < 8:
        raise click.ClickException("La contraseña debe tener al menos 8 caracteres.")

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
        raise click.ClickException(f"Ya existe un registro con esos datos (CI o usuario): {exc.details}")

    click.echo(f"Presidente creado. Ya puede ingresar con el usuario «{usuario}» en {current_app.config['CORS_ORIGINS'][0]}.")


def registrar_comandos(app):
    app.cli.add_command(crear_presidente)
