from datetime import datetime

from flask import Blueprint, Response, current_app, jsonify, render_template
from flask_jwt_extended import current_user

from ..comun import arg_fecha, error_campos
from ..errors import ApiError
from ..permisos import ETIQUETAS_ROL, requiere_permiso, tiene_permiso
from ..personas.service import nombre_completo
from ..db import get_db
from ..utils.fechas import ZONA_BOLIVIA, hoy_bolivia
from .datos import REPORTES

bp = Blueprint("reportes", __name__, url_prefix="/api/v1")


@bp.get("/reportes")
@requiere_permiso("reportes.ver")
def catalogo():
    return jsonify({"datos": [{"tipo": tipo, "titulo": t, "descripcion": d}
                              for tipo, (t, d, permiso, _) in REPORTES.items() if tiene_permiso(current_user, permiso)]})


@bp.get("/reportes/<tipo>")
@requiere_permiso("reportes.ver")
def generar(tipo):
    if tipo not in REPORTES:
        raise ApiError(404, "REPORTE_NO_ENCONTRADO", "Ese reporte no existe.")
    _, _, permiso, construir = REPORTES[tipo]
    if not tiene_permiso(current_user, permiso):
        raise ApiError(403, "SIN_PERMISO", "Su rol no puede generar este reporte.")
    hoy = hoy_bolivia()
    desde = arg_fecha("desde") or hoy.replace(day=1)
    hasta = arg_fecha("hasta") or hoy
    if desde > hasta:
        raise error_campos({"desde": "La fecha inicial es posterior a la final."})

    contenido = construir(desde, hasta, current_user)
    persona = get_db().personas.find_one({"_id": current_user.get("persona_id")}) or {}
    html = render_template(
        "reportes/reporte.html",
        reporte=contenido,
        desde=desde.strftime("%d/%m/%Y"),
        hasta=hasta.strftime("%d/%m/%Y"),
        generado_por=f"{nombre_completo(persona) or current_user['nombre_usuario']} ({ETIQUETAS_ROL[current_user['rol']]})",
        generado_en=datetime.now(ZONA_BOLIVIA).strftime("%d/%m/%Y %H:%M"),
    )
    try:
        from weasyprint import HTML  # importación diferida: carga librerías del sistema (Pango)
    except OSError as error:
        current_app.logger.error("WeasyPrint no encuentra las librerías del sistema: %s", error)
        raise ApiError(503, "PDF_NO_DISPONIBLE",
                       "El servidor no puede generar PDF: faltan librerías del sistema (Pango).") from error

    pdf = HTML(string=html).write_pdf()
    nombre = f"reporte-{tipo}-{desde.isoformat()}-a-{hasta.isoformat()}.pdf"
    return Response(pdf, mimetype="application/pdf", headers={"Content-Disposition": f'inline; filename="{nombre}"'})
