"""Tareas automáticas: cierre de listas y recálculo de alertas."""

import logging
import os
import sys

log = logging.getLogger(__name__)


def _ejecutar(app, nombre, funcion):
    with app.app_context():
        try:
            resultado = funcion()
            if resultado:
                log.info("Tarea %s: %s", nombre, resultado)
        except Exception:  # una tarea fallida no debe detener las demás
            log.exception("Falló la tarea %s", nombre)


def cerrar_listas_vencidas():
    from .asistencia.service import cerrar_vencidas
    return cerrar_vencidas()


def recalcular_alertas():
    from .db import get_db
    from .inventario.service import recalcular_alerta
    productos = list(get_db().productos_inventario.find({"estado": "activo"}, {"_id": 1}))
    for p in productos:
        recalcular_alerta(p["_id"])
    return len(productos)


def _es_flask_run():
    """True con `flask --app run run ...`; False con otros comandos (crear-presidente) o gunicorn."""
    args = sys.argv[1:]
    if "--app" in args:
        i = args.index("--app")
        del args[i:i + 2]
    return bool(args) and args[0] == "run"


def iniciar(app):
    """Con `flask run` (desarrollo): arranca el planificador solo en el proceso del servidor,
    no en pruebas ni en comandos. En producción lo arranca gunicorn (ver gunicorn.conf.py)."""
    if app.config.get("TESTING") or os.getenv("INICIAR_TAREAS") != "1" or not _es_flask_run():
        return
    # Con recarga automática Flask levanta dos procesos: solo el hijo ejecuta las tareas.
    if app.debug and os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        return
    arrancar(app)


def arrancar(app):
    """Arranca el planificador. Debe ejecutarse en UN solo proceso, o las tareas se repiten."""
    if app.config.get("TESTING") or os.getenv("INICIAR_TAREAS") != "1" or "planificador" in app.extensions:
        return
    from apscheduler.schedulers.background import BackgroundScheduler

    planificador = BackgroundScheduler(timezone="America/La_Paz")
    planificador.add_job(lambda: _ejecutar(app, "cerrar listas", cerrar_listas_vencidas), "interval", minutes=1)
    planificador.add_job(lambda: _ejecutar(app, "alertas", recalcular_alertas), "cron", hour=0, minute=20)
    planificador.start()
    app.extensions["planificador"] = planificador
