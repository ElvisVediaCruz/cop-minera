from flask import Blueprint, jsonify, request

from ..db import get_db
from ..permisos import requiere_permiso
from . import service

bp = Blueprint("personas", __name__, url_prefix="/api/v1")

# Quien registra socios, empleados, usuarios o salidas necesita elegir personas.
_PUEDEN_BUSCAR = ("socios.gestionar", "empleados.gestionar", "usuarios.gestionar",
                  "inventario.salida", "combustible.salida", "inventario.gestionar")


@bp.get("/personas")
@requiere_permiso(*_PUEDEN_BUSCAR)
def buscar():
    db = get_db()
    personas = service.buscar(request.args.get("buscar"), limite=30)
    ids = [p["_id"] for p in personas]
    socios = {s["persona_id"] for s in db.socios.find({"persona_id": {"$in": ids}}, {"persona_id": 1})}
    empleados = {e["persona_id"] for e in db.empleados.find({"persona_id": {"$in": ids}}, {"persona_id": 1})}
    usuarios = {u["persona_id"] for u in db.usuarios.find({"persona_id": {"$in": ids}}, {"persona_id": 1})}
    return jsonify({"datos": [
        {**service.resumen(p), "es_socio": p["_id"] in socios, "es_empleado": p["_id"] in empleados,
         "tiene_usuario": p["_id"] in usuarios}
        for p in personas
    ]})
