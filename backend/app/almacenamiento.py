"""Servicio de archivos intercambiable.

El resto del sistema solo guarda la *clave* del archivo. Hay dos implementaciones con los
mismos métodos (guardar / abrir):

- ``local``: una carpeta en disco (volumen de Docker). Para desarrollo.
- ``r2``: un bucket de Cloudflare R2 (API compatible con S3). Para producción, porque el
  disco de Render se borra en cada despliegue.
"""

import io
from pathlib import Path
from uuid import uuid4

from flask import current_app

VARIABLES_R2 = ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET")


def _clave_nueva(carpeta, extension):
    return f"{carpeta}/{uuid4().hex}{extension}"


class AlmacenamientoLocal:
    def __init__(self, carpeta_base):
        self.base = Path(carpeta_base).resolve()

    def _ruta(self, clave):
        ruta = (self.base / clave).resolve()
        if self.base not in ruta.parents:
            raise ValueError("Clave de archivo inválida.")
        return ruta

    def guardar(self, contenido: bytes, carpeta: str, extension: str) -> str:
        clave = _clave_nueva(carpeta, extension)
        ruta = self._ruta(clave)
        ruta.parent.mkdir(parents=True, exist_ok=True)
        ruta.write_bytes(contenido)
        return clave

    def abrir(self, clave):
        """Devuelve el archivo abierto en modo binario, o None si no existe."""
        ruta = self._ruta(clave)
        return ruta.open("rb") if ruta.is_file() else None


class AlmacenamientoR2:
    """Bucket privado de Cloudflare R2. Los archivos se sirven a través del backend
    (con permisos), nunca con un enlace público."""

    def __init__(self, account_id, access_key_id, secret_access_key, bucket):
        import boto3
        from botocore.config import Config as BotoConfig

        self.bucket = bucket
        self.cliente = boto3.client(
            "s3",
            endpoint_url=f"https://{account_id}.r2.cloudflarestorage.com",
            aws_access_key_id=access_key_id,
            aws_secret_access_key=secret_access_key,
            region_name="auto",
            config=BotoConfig(signature_version="s3v4", retries={"max_attempts": 3, "mode": "standard"}),
        )

    def guardar(self, contenido: bytes, carpeta: str, extension: str) -> str:
        clave = _clave_nueva(carpeta, extension)
        self.cliente.put_object(Bucket=self.bucket, Key=clave, Body=contenido)
        return clave

    def abrir(self, clave):
        """Devuelve el contenido como archivo en memoria, o None si no existe."""
        from botocore.exceptions import ClientError

        try:
            respuesta = self.cliente.get_object(Bucket=self.bucket, Key=clave)
        except ClientError as error:
            if error.response.get("Error", {}).get("Code") in ("NoSuchKey", "404", "NotFound"):
                return None
            raise
        return io.BytesIO(respuesta["Body"].read())


def validar_configuracion(config):
    """Falla al arrancar (y no en la primera subida) si falta algún dato del almacenamiento."""
    tipo = config["ALMACENAMIENTO"]
    if tipo == "local":
        return
    if tipo == "r2":
        faltan = [v for v in VARIABLES_R2 if not config.get(v)]
        if faltan:
            raise RuntimeError(f"ALMACENAMIENTO=r2 pero faltan variables: {', '.join(faltan)}")
        return
    raise RuntimeError(f"Almacenamiento no soportado: {tipo} (use 'local' o 'r2').")


def obtener_almacenamiento():
    app = current_app
    tipo = app.config["ALMACENAMIENTO"]
    if tipo == "local":
        return AlmacenamientoLocal(app.config["ARCHIVOS_DIR"])
    if tipo == "r2":
        # El cliente de R2 se crea una sola vez por proceso.
        if "almacenamiento_r2" not in app.extensions:
            app.extensions["almacenamiento_r2"] = AlmacenamientoR2(*(app.config[v] for v in VARIABLES_R2))
        return app.extensions["almacenamiento_r2"]
    raise RuntimeError(f"Almacenamiento no soportado: {tipo}")
