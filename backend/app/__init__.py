from flask import Flask, jsonify

from .cli import crear_presidente_desde_entorno, registrar_comandos
from .config import Config
from .configuracion import asegurar_configuracion
from .db import crear_indices
from .errors import registrar_manejadores
from .extensions import cors, init_mongo, jwt


def create_app(config_class=Config, mongo_client=None):
    app = Flask(__name__)
    app.config.from_object(config_class)

    if not app.config.get("JWT_SECRET_KEY"):
        raise RuntimeError("Falta JWT_SECRET_KEY. Cópiela desde .env.example a .env y cámbiela.")
    from .almacenamiento import validar_configuracion
    validar_configuracion(app.config)

    init_mongo(app, mongo_client)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    from .auth import jwt_callbacks  # noqa: F401  (registra los callbacks de JWT)
    from .admin.routes import bp as admin_bp
    from .asistencia.routes import bp as asistencia_bp
    from .auth.routes import bp as auth_bp
    from .compras.routes import bp as compras_bp
    from .dividendos.routes import bp as dividendos_bp
    from .empleados.routes import bp as empleados_bp
    from .fallas.routes import bp as fallas_bp
    from .finanzas.routes import bp as finanzas_bp
    from .gastos.routes import bp as gastos_bp
    from .inventario.routes import bp as inventario_bp
    from .oro.routes import bp as oro_bp
    from .panel import bp as panel_bp
    from .personas.routes import bp as personas_bp
    from .reportes.routes import bp as reportes_bp
    from .socios.routes import bp as socios_bp

    for blueprint in (auth_bp, admin_bp, personas_bp, socios_bp, finanzas_bp, asistencia_bp, compras_bp, gastos_bp,
                      inventario_bp, oro_bp, dividendos_bp, empleados_bp, fallas_bp, panel_bp, reportes_bp):
        app.register_blueprint(blueprint)
    registrar_manejadores(app)
    registrar_comandos(app)

    @app.get("/api/v1/salud")
    def salud():
        return jsonify({"estado": "ok"})

    db = app.extensions["mongo_db"]
    crear_indices(db)
    asegurar_configuracion(db)
    crear_presidente_desde_entorno(app)

    from .tareas import iniciar
    iniciar(app)

    return app
