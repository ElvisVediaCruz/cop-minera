API = "/api/v1"


def _multa(client, cabeceras, socio_id, tipo="reunion", fecha="2026-11-20"):
    """Crea una reunión, marca la falta del socio y cierra la lista: devuelve la multa creada."""
    r = client.post(f"{API}/reuniones", json={"tipo_actividad": tipo, "titulo": "Reunión ordinaria", "fecha": fecha,
                                              "hora_inicio": "08:00"}, headers=cabeceras("secretario_actas"))
    assert r.status_code == 201, r.get_json()
    client.post(f"{API}/reuniones/{r.get_json()['id']}/cerrar", headers=cabeceras("secretario_actas"))
    multas = client.get(f"{API}/multas?socio_id={socio_id}&estado=", headers=cabeceras("cajero")).get_json()["datos"]
    return next(m for m in multas if m["fecha_reunion"] == fecha)


def _pago(client, cabeceras, multa_id, monto="100", **extra):
    datos = {"monto": monto, "fecha_pago": "2026-11-21", "metodo_pago": "efectivo", **extra}
    return client.post(f"{API}/multas/{multa_id}/pagos", json=datos, headers=cabeceras("cajero"))


def test_la_falta_genera_una_multa_con_la_fecha_de_la_reunion(client, cabeceras, socio_db):
    socio = socio_db()
    multa = _multa(client, cabeceras, socio)
    assert multa["monto_inicial"] == "150.00"
    assert multa["saldo_pendiente"] == "150.00"
    assert multa["estado"] == "pendiente"
    assert multa["tipo_actividad"] == "reunion"
    assert multa["fecha_registro"]
    assert multa["concepto"] == "Falta · reunión del 20/11/2026"


def test_pagos_parciales_actualizan_la_multa(client, cabeceras, socio_db):
    socio = socio_db()
    multa = _multa(client, cabeceras, socio)
    assert _pago(client, cabeceras, multa["id"], "100").status_code == 201

    detalle = client.get(f"{API}/multas/{multa['id']}", headers=cabeceras("cajero")).get_json()
    assert detalle["estado"] == "parcial"
    assert detalle["saldo_pendiente"] == "50.00"
    assert len(detalle["pagos"]) == 1

    excede = _pago(client, cabeceras, multa["id"], "60")
    assert excede.status_code == 422
    assert "monto" in excede.get_json()["error"]["detalles"]
    assert _pago(client, cabeceras, multa["id"], "50").status_code == 201
    assert client.get(f"{API}/multas/{multa['id']}", headers=cabeceras("cajero")).get_json()["estado"] == "pagada"
    assert _pago(client, cabeceras, multa["id"], "1").status_code == 409


def test_anular_pago_devuelve_el_saldo(client, cabeceras, socio_db):
    socio = socio_db()
    multa = _multa(client, cabeceras, socio)
    pago = _pago(client, cabeceras, multa["id"], "150").get_json()
    client.post(f"{API}/multas/pagos/{pago['id']}/anular", json={"motivo": "Registrado dos veces"}, headers=cabeceras("cajero"))
    detalle = client.get(f"{API}/multas/{multa['id']}", headers=cabeceras("cajero")).get_json()
    assert detalle["estado"] == "pendiente"
    assert detalle["saldo_pendiente"] == "150.00"

    pagos = client.get(f"{API}/multas/pagos", headers=cabeceras("cajero")).get_json()
    assert pagos["total"] == 0


def test_comisiones_a_favor_del_socio(client, cabeceras, socio_db):
    socio = socio_db()
    datos = {"socio_id": str(socio), "concepto": "Trámite en la ciudad", "monto": "200", "fecha": "2026-11-15"}
    comision = client.post(f"{API}/comisiones", json=datos, headers=cabeceras("cajero")).get_json()
    assert comision["estado"] == "pendiente"
    assert "direccion" not in comision
    con_direccion = client.post(f"{API}/comisiones", json={**datos, "direccion": "a_cargo_socio"}, headers=cabeceras("cajero"))
    assert con_direccion.status_code == 400

    lista = client.get(f"{API}/comisiones", headers=cabeceras("consejo_vigilancia")).get_json()
    assert lista["total_pendiente"] == "200.00"
    cuenta = client.get(f"{API}/socios/{socio}/estado-cuenta", headers=cabeceras("cajero")).get_json()
    assert cuenta["comisiones_pendientes"] == "200.00"

    sin_fecha = client.post(f"{API}/comisiones/{comision['id']}/marcar-pagada", json={}, headers=cabeceras("cajero"))
    assert sin_fecha.status_code == 400
    pagada = client.post(f"{API}/comisiones/{comision['id']}/marcar-pagada",
                         json={"fecha_pago": "2026-11-16", "metodo_pago": "efectivo", "comprobante": "R-15"},
                         headers=cabeceras("cajero"))
    assert pagada.status_code == 200
    fila = client.get(f"{API}/comisiones", headers=cabeceras("cajero")).get_json()["datos"][0]
    assert fila["estado"] == "pagada" and fila["comprobante"] == "R-15" and fila["fecha_pago"] == "2026-11-16"
    anular = client.post(f"{API}/comisiones/{comision['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert anular.status_code == 409


def test_estado_de_cuenta_muestra_multas(client, cabeceras, socio_db):
    socio = socio_db()
    multa = _multa(client, cabeceras, socio)
    _pago(client, cabeceras, multa["id"], "40")
    cuenta = client.get(f"{API}/socios/{socio}/estado-cuenta", headers=cabeceras("cajero")).get_json()
    assert cuenta["multas_pendientes"] == "110.00"
    assert cuenta["multas"][0]["fecha_reunion"] == "2026-11-20"
    assert {m["tipo"] for m in cuenta["movimientos"]} == {"Multa", "Pago de multa"}
    assert "descuentos_pendientes" not in cuenta and "mensualidad_mes_actual" not in cuenta


def test_rutas_antiguas_ya_no_existen(client, cabeceras):
    for ruta in ("/mensualidades", "/descuentos", "/deudas", "/pagos-socios"):
        assert client.get(f"{API}{ruta}", headers=cabeceras("presidente")).status_code == 404


def test_consejo_y_secretario_no_registran_pagos(client, cabeceras, socio_db):
    socio = socio_db()
    multa = _multa(client, cabeceras, socio)
    datos = {"monto": "10", "fecha_pago": "2026-11-21", "metodo_pago": "efectivo"}
    assert client.post(f"{API}/multas/{multa['id']}/pagos", json=datos,
                       headers=cabeceras("consejo_vigilancia")).status_code == 403
    assert client.get(f"{API}/multas", headers=cabeceras("secretario_actas")).status_code == 403
