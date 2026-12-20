API = "/api/v1"


def _reunion(client, cabeceras, tipo="reunion"):
    r = client.post(f"{API}/reuniones", json={"tipo_actividad": tipo, "titulo": "Reunión ordinaria",
                                              "fecha": "2026-11-20", "hora_inicio": "08:00"},
                    headers=cabeceras("secretario_actas"))
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _marcar(client, cabeceras, reunion_id, socio_id, estado, hora=None, motivo=None):
    datos = {"estado": estado, "hora_llegada": hora}
    if motivo:
        datos["motivo"] = motivo
    return client.patch(f"{API}/reuniones/{reunion_id}/asistencias/{socio_id}", json=datos,
                        headers=cabeceras("secretario_actas"))


def _fila(reunion, socio_id):
    return next(a for a in reunion["asistencias"] if a["socio_id"] == str(socio_id))


def test_la_lista_incluye_solo_socios_activos(client, cabeceras, socio_db):
    socio_db(), socio_db(), socio_db(estado="retirado")
    reunion = _reunion(client, cabeceras)
    assert reunion["conteo"]["sin_registro"] == 2
    assert reunion["monto_falta"] == "150.00"


def test_tolerancia_de_15_minutos(client, cabeceras, socio_db):
    a, b = socio_db(), socio_db()
    reunion = _reunion(client, cabeceras)
    r = _marcar(client, cabeceras, reunion["id"], a, "presente", "08:15").get_json()
    assert _fila(r, a)["estado_asistencia"] == "presente"
    r = _marcar(client, cabeceras, reunion["id"], b, "presente", "08:16").get_json()
    assert _fila(r, b)["estado_asistencia"] == "atraso"
    assert _fila(r, b)["minutos_atraso"] == 16


def _multas(db):
    return {str(m["socio_id"]): str(m["monto_inicial"]) for m in db.deudas_socios.find({"anulado": False})}


def test_cierre_genera_multas_solo_por_faltas(client, cabeceras, socio_db, db):
    presente, tarde, ausente, justificado, perdonado = (socio_db() for _ in range(5))
    reunion = _reunion(client, cabeceras, "congreso")
    rid = reunion["id"]
    _marcar(client, cabeceras, rid, presente, "presente", "08:00")
    _marcar(client, cabeceras, rid, tarde, "presente", "08:31")
    _marcar(client, cabeceras, rid, justificado, "falta")
    _marcar(client, cabeceras, rid, perdonado, "falta")
    detalle = client.get(f"{API}/reuniones/{rid}", headers=cabeceras("secretario_actas")).get_json()

    asis_j = _fila(detalle, justificado)["id"]
    client.post(f"{API}/asistencias/{asis_j}/justificacion",
                data={"estado": "aceptada", "fecha_presentacion": "2026-11-21"},
                headers=cabeceras("secretario_actas"), content_type="multipart/form-data")
    asis_p = _fila(detalle, perdonado)["id"]
    client.patch(f"{API}/asistencias/{asis_p}/cobro", json={"cobrar_multa": False, "motivo_no_cobro": "Comisión de la coop."},
                 headers=cabeceras("secretario_actas"))

    cierre = client.post(f"{API}/reuniones/{rid}/cerrar", headers=cabeceras("secretario_actas")).get_json()
    assert cierre["resultado_cierre"]["creadas"] == 1
    assert _fila(cierre, ausente)["estado_asistencia"] == "falta"
    assert _fila(cierre, ausente)["multa"] == "500.00"
    assert _fila(cierre, tarde)["multa"] is None  # el atraso se registra pero no se multa
    assert _multas(db) == {str(ausente): "500.00"}
    multa = db.deudas_socios.find_one({"socio_id": ausente})
    assert multa["origen"] == "asistencia" and multa["fecha_reunion"].date().isoformat() == "2026-11-20"


def test_lista_cerrada_se_reabre_y_corrige(client, cabeceras, socio_db, db):
    socio = socio_db()
    rid = _reunion(client, cabeceras)["id"]
    client.post(f"{API}/reuniones/{rid}/cerrar", headers=cabeceras("secretario_actas"))
    assert db.deudas_socios.count_documents({"anulado": False}) == 1

    assert _marcar(client, cabeceras, rid, socio, "presente", "08:00").status_code == 409
    client.post(f"{API}/reuniones/{rid}/reabrir", json={"motivo": "Error en el llamado"}, headers=cabeceras("secretario_actas"))
    sin_motivo = _marcar(client, cabeceras, rid, socio, "presente", "08:00")
    assert "motivo" in sin_motivo.get_json()["error"]["detalles"]
    assert _marcar(client, cabeceras, rid, socio, "presente", "08:00", motivo="Llegó y no se marcó").status_code == 200

    cierre = client.post(f"{API}/reuniones/{rid}/cerrar", headers=cabeceras("secretario_actas")).get_json()
    assert cierre["resultado_cierre"]["anuladas"] == 1
    assert cierre["resultado_cierre"]["devoluciones"] == 0
    assert db.deudas_socios.count_documents({"anulado": False}) == 0
    assert db.comisiones.count_documents({}) == 0
    assert db.auditoria.find_one({"accion": "reabrir"})["motivo"] == "Error en el llamado"


def test_multa_ya_pagada_que_se_corrige_vuelve_como_comision(client, cabeceras, socio_db, db):
    socio = socio_db()
    rid = _reunion(client, cabeceras)["id"]
    client.post(f"{API}/reuniones/{rid}/cerrar", headers=cabeceras("secretario_actas"))
    multa = db.deudas_socios.find_one({"socio_id": socio})
    client.post(f"{API}/multas/{multa['_id']}/pagos",
                json={"monto": "100", "fecha_pago": "2026-11-21", "metodo_pago": "efectivo"}, headers=cabeceras("cajero"))

    client.post(f"{API}/reuniones/{rid}/reabrir", json={"motivo": "Certificado tardío"}, headers=cabeceras("secretario_actas"))
    _marcar(client, cabeceras, rid, socio, "presente", "08:00", motivo="Certificado tardío")
    cierre = client.post(f"{API}/reuniones/{rid}/cerrar", headers=cabeceras("secretario_actas")).get_json()
    assert cierre["resultado_cierre"] == {"creadas": 0, "anuladas": 1, "devoluciones": 1}

    devolucion = db.comisiones.find_one({"socio_id": socio})
    assert devolucion["monto"].to_decimal() == 100
    assert devolucion["estado"] == "pendiente" and devolucion["origen"] == "devolucion_multa"
    pago = db.pagos_socios.find_one({"deuda_id": multa["_id"]})
    anular = client.post(f"{API}/multas/pagos/{pago['_id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert anular.status_code == 422


def test_solo_el_secretario_gestiona_listas(client, cabeceras, socio_db):
    socio = socio_db()
    rid = _reunion(client, cabeceras)["id"]
    r = client.patch(f"{API}/reuniones/{rid}/asistencias/{socio}", json={"estado": "falta"}, headers=cabeceras("presidente"))
    assert r.status_code == 403
    assert client.get(f"{API}/reuniones/{rid}", headers=cabeceras("presidente")).status_code == 200
    assert client.get(f"{API}/reuniones", headers=cabeceras("cajero")).status_code == 403
