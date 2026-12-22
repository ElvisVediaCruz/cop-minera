import os
from datetime import timedelta


def _lista(valor):
    return [v.strip() for v in valor.split(",") if v.strip()]


class Config:
    # URI completa con usuario y contraseña (MongoDB Atlas: mongodb+srv://...).
    MONGO_URI = os.getenv("MONGO_URI", "mongodb://localhost:27017/?replicaSet=rs0")
    MONGO_DB = os.getenv("MONGO_DB", "cop_minera")

    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(minutes=int(os.getenv("JWT_ACCESS_MINUTOS", "30")))
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(hours=int(os.getenv("JWT_REFRESH_HORAS", "8")))

    CORS_ORIGINS = _lista(os.getenv("CORS_ORIGINS", "http://localhost:5173"))

    ZONA_HORARIA = "America/La_Paz"
    BCRYPT_ROUNDS = 12
    BLOQUEO_MINUTOS = 15

    # Mongo en replica set permite transacciones; mongomock (pruebas) no.
    USAR_TRANSACCIONES = True

    # Archivos subidos (documentos de socios, certificados).
    # "local" = carpeta en disco (desarrollo); "r2" = Cloudflare R2 (producción).
    ALMACENAMIENTO = os.getenv("ALMACENAMIENTO", "local")
    ARCHIVOS_DIR = os.getenv("ARCHIVOS_DIR", "archivos")
    R2_ACCOUNT_ID = os.getenv("R2_ACCOUNT_ID")
    R2_ACCESS_KEY_ID = os.getenv("R2_ACCESS_KEY_ID")
    R2_SECRET_ACCESS_KEY = os.getenv("R2_SECRET_ACCESS_KEY")
    R2_BUCKET = os.getenv("R2_BUCKET")
    MAX_ARCHIVO_BYTES = 10 * 1024 * 1024
    MAX_CONTENT_LENGTH = 11 * 1024 * 1024

    # Cuenta inicial del presidente, creada al arrancar si no existe (ver app/cli.py).
    # Se usan una sola vez y luego se borran del servidor.
    PRESIDENTE_USUARIO = os.getenv("PRESIDENTE_USUARIO")
    PRESIDENTE_PASSWORD = os.getenv("PRESIDENTE_PASSWORD")
    PRESIDENTE_NOMBRES = os.getenv("PRESIDENTE_NOMBRES")
    PRESIDENTE_APELLIDOS = os.getenv("PRESIDENTE_APELLIDOS")
    PRESIDENTE_CI = os.getenv("PRESIDENTE_CI")


class TestConfig(Config):
    TESTING = True
    MONGO_DB = "cop_minera_test"
    JWT_SECRET_KEY = "clave-solo-para-pruebas-automaticas-0123456789"
    BCRYPT_ROUNDS = 4
    USAR_TRANSACCIONES = False
    # Las pruebas nunca escriben en R2, aunque el .env lo tenga activado.
    ALMACENAMIENTO = "local"
    # Las pruebas crean sus propias cuentas.
    PRESIDENTE_USUARIO = None
    PRESIDENTE_PASSWORD = None
