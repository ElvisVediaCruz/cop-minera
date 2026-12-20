"""Configuración de gunicorn para producción (Render)."""

import os

# Render indica el puerto en la variable PORT.
bind = f"0.0.0.0:{os.getenv('PORT', '5000')}"

# UN solo proceso: el planificador de tareas (APScheduler) vive dentro de él y no debe
# repetirse. Los hilos permiten atender varias peticiones a la vez.
workers = 1
threads = int(os.getenv("GUNICORN_THREADS", "4"))
worker_class = "gthread"

# Los reportes PDF pueden tardar varios segundos.
timeout = 120
graceful_timeout = 30

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("LOG_LEVEL", "info")


def post_worker_init(worker):
    from app.tareas import arrancar
    arrancar(worker.wsgi)
