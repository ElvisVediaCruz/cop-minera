import bcrypt
from flask import current_app


def _rondas():
    return current_app.config.get("BCRYPT_ROUNDS", 12)


def hash_password(password):
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt(rounds=_rondas())).decode("utf-8")


def verificar_password(password, password_hash):
    if not password_hash:
        return False
    return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))


_hash_senuelo = None


def comparar_con_senuelo(password):
    """Compara contra un hash cualquiera cuando el usuario no existe.

    Así la respuesta tarda lo mismo y no revela qué nombres de usuario existen.
    """
    global _hash_senuelo
    if _hash_senuelo is None:
        _hash_senuelo = bcrypt.hashpw(b"senuelo-sin-uso", bcrypt.gensalt(rounds=_rondas()))
    bcrypt.checkpw(password.encode("utf-8"), _hash_senuelo)
