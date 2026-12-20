from flask_cors import CORS
from flask_jwt_extended import JWTManager
from pymongo import MongoClient

jwt = JWTManager()
cors = CORS()


def init_mongo(app, client=None):
    """Guarda el cliente y la base de datos en app.extensions.

    En las pruebas se pasa un cliente simulado (mongomock).
    """
    if client is None:
        client = MongoClient(app.config["MONGO_URI"], tz_aware=True)
    app.extensions["mongo_client"] = client
    app.extensions["mongo_db"] = client[app.config["MONGO_DB"]]
