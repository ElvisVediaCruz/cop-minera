import mongomock
import pytest

from app import create_app
from app.auth.passwords import hash_password
from app.config import TestConfig
from app.utils.tiempo import ahora

PASSWORD = "Clave-Segura-1"


@pytest.fixture
def app(tmp_path):
    cliente_mongo = mongomock.MongoClient(tz_aware=True)
    aplicacion = create_app(TestConfig, mongo_client=cliente_mongo)
    aplicacion.config["ARCHIVOS_DIR"] = str(tmp_path / "archivos")
    return aplicacion


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def db(app):
    return app.extensions["mongo_db"]


@pytest.fixture
def crear_usuario(app, db):
    def _crear(nombre_usuario="presidente", rol="presidente", estado="activo", **extra):
        with app.app_context():
            persona_id = db.personas.insert_one({
                "nombres": "Juan", "apellidos": "Pérez", "ci": f"ci-{nombre_usuario}",
            }).inserted_id
            doc = {
                "persona_id": persona_id,
                "nombre_usuario": nombre_usuario,
                "password_hash": hash_password(PASSWORD),
                "rol": rol,
                "estado": estado,
                "intentos_fallidos": 0,
                "bloqueado_hasta": None,
                "debe_cambiar_password": False,
                "creado_en": ahora(),
                **extra,
            }
            doc["_id"] = db.usuarios.insert_one(doc).inserted_id
            return doc

    return _crear


@pytest.fixture
def login(client):
    def _login(nombre_usuario="presidente", password=PASSWORD):
        return client.post("/api/v1/auth/login", json={"nombre_usuario": nombre_usuario, "password": password})

    return _login


@pytest.fixture
def socio_db(app, db):
    """Crea un socio directamente en la base (más rápido que por la API)."""
    contador = {"n": 0}

    def _crear(numero=None, estado="activo", habilitado=True, nombres="Socio"):
        contador["n"] += 1
        numero = numero or f"{contador['n']:03d}"
        with app.app_context():
            persona_id = db.personas.insert_one({"nombres": nombres, "apellidos": numero, "ci": f"S{numero}"}).inserted_id
            return db.socios.insert_one({"persona_id": persona_id, "numero_socio": numero, "estado": estado,
                                         "habilitado": habilitado, "fecha_ingreso": ahora()}).inserted_id

    return _crear


@pytest.fixture
def cabeceras(crear_usuario, login):
    """Cabeceras de autorización para un rol. Crea el usuario la primera vez."""
    creados = {}

    def _cabeceras(rol="presidente"):
        if rol not in creados:
            crear_usuario(nombre_usuario=rol, rol=rol)
            creados[rol] = login(nombre_usuario=rol).get_json()["access_token"]
        return {"Authorization": f"Bearer {creados[rol]}"}

    return _cabeceras
