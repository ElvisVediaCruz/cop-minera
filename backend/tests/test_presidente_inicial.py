import mongomock

from app import create_app
from app.config import TestConfig


class ConfigConPresidente(TestConfig):
    PRESIDENTE_USUARIO = "Presidente"
    PRESIDENTE_PASSWORD = "Clave-Inicial-1"
    PRESIDENTE_NOMBRES = "Ana"
    PRESIDENTE_APELLIDOS = "Quispe"
    PRESIDENTE_CI = "1234567"


def _app(config, cliente):
    return create_app(config, mongo_client=cliente)


def test_crea_presidente_al_arrancar_y_puede_ingresar():
    cliente = mongomock.MongoClient(tz_aware=True)
    app = _app(ConfigConPresidente, cliente)
    db = app.extensions["mongo_db"]
    usuario = db.usuarios.find_one({"rol": "presidente"})
    assert usuario["nombre_usuario"] == "presidente"

    r = app.test_client().post("/api/v1/auth/login",
                               json={"nombre_usuario": "presidente", "password": "Clave-Inicial-1"})
    assert r.status_code == 200


def test_no_toca_un_presidente_existente():
    cliente = mongomock.MongoClient(tz_aware=True)
    _app(ConfigConPresidente, cliente)

    class OtraClave(ConfigConPresidente):
        PRESIDENTE_PASSWORD = "Otra-Clave-99"

    app = _app(OtraClave, cliente)
    db = app.extensions["mongo_db"]
    assert db.usuarios.count_documents({"rol": "presidente"}) == 1
    r = app.test_client().post("/api/v1/auth/login",
                               json={"nombre_usuario": "presidente", "password": "Otra-Clave-99"})
    assert r.status_code == 401


def test_faltan_variables_no_crea_ni_detiene_el_arranque():
    class Incompleta(TestConfig):
        PRESIDENTE_USUARIO = "presidente"
        PRESIDENTE_PASSWORD = "Clave-Inicial-1"

    app = _app(Incompleta, mongomock.MongoClient(tz_aware=True))
    assert app.extensions["mongo_db"].usuarios.count_documents({}) == 0


def test_clave_corta_no_crea():
    class Corta(ConfigConPresidente):
        PRESIDENTE_PASSWORD = "corta"

    app = _app(Corta, mongomock.MongoClient(tz_aware=True))
    assert app.extensions["mongo_db"].usuarios.count_documents({}) == 0
