API = "/api/v1"


def _abrir(client, cabeceras, fecha):
    return client.post(f"{API}/semanas", json={"fecha_inicio": fecha}, headers=cabeceras("cajero"))


def _cerrar(client, cabeceras, semana_id, fecha, gramos, socios, entregador):
    return client.post(f"{API}/semanas/{semana_id}/cerrar", json={
        "fecha_fin": fecha, "gramos": gramos, "socios_ids": [str(s) for s in socios],
        "entregado_por": {"tipo": "socio", "id": str(entregador)}}, headers=cabeceras("cajero"))


def _semana(client, cabeceras, inicio, fin, gramos, socios):
    r = _abrir(client, cabeceras, inicio)
    assert r.status_code == 201, r.get_json()
    r = _cerrar(client, cabeceras, r.get_json()["id"], fin, gramos, socios, socios[0])
    assert r.status_code == 200, r.get_json()
    return r.get_json()


def _vender(client, cabeceras, ids, total="68300", fecha="2026-10-20"):
    return client.post(f"{API}/ventas", json={"produccion_ids": ids, "precio_por_gramo": "310.45", "total_bs": total,
                                              "fecha_venta": fecha, "comprador": "Comprador"}, headers=cabeceras("cajero"))


def test_semana_se_abre_y_cierra_con_fechas_del_cajero(client, cabeceras, socio_db):
    socios = [socio_db() for _ in range(3)]
    abierta = _abrir(client, cabeceras, "2026-09-01").get_json()
    assert abierta["numero"] == 1 and abierta["estado"] == "abierta" and abierta["fecha_fin"] is None
    assert _abrir(client, cabeceras, "2026-09-03").get_json()["error"]["codigo"] == "SEMANA_ABIERTA"
    # No se vende una semana abierta.
    assert _vender(client, cabeceras, [abierta["id"]]).get_json()["error"]["codigo"] == "SEMANA_ABIERTA"

    antes = _cerrar(client, cabeceras, abierta["id"], "2026-08-30", "10", socios, socios[0])
    assert antes.get_json()["error"]["codigo"] == "FECHA_INVALIDA"
    cerrada = _cerrar(client, cabeceras, abierta["id"], "2026-09-10", "150.5", socios[:2], socios[2]).get_json()
    assert cerrada["estado"] == "disponible" and cerrada["gramos"] == "150.50"
    assert cerrada["entregado_por"]["nombre"].startswith(f"{3:03d}")
    assert len(cerrada["socios"]) == 2 and cerrada["periodo_numero"] is None

    # La siguiente semana debe empezar después del cierre de la anterior.
    assert _abrir(client, cabeceras, "2026-09-10").get_json()["error"]["codigo"] == "FECHA_INVALIDA"


def test_solo_el_cajero_registra_el_oro(client, cabeceras, socio_db):
    socio = socio_db()
    r = client.post(f"{API}/semanas", json={"fecha_inicio": "2026-09-01"}, headers=cabeceras("presidente"))
    assert r.status_code == 403
    semana = _abrir(client, cabeceras, "2026-09-01").get_json()
    r = client.post(f"{API}/semanas/{semana['id']}/cerrar", json={
        "fecha_fin": "2026-09-07", "gramos": "10", "socios_ids": [str(socio)],
        "entregado_por": {"tipo": "socio", "id": str(socio)}}, headers=cabeceras("presidente"))
    assert r.status_code == 403
    assert client.get(f"{API}/semanas", headers=cabeceras("presidente")).status_code == 200


def test_cuatro_semanas_forman_un_periodo(client, cabeceras, socio_db):
    socios = [socio_db() for _ in range(2)]
    fechas = [("2026-08-01", "2026-08-07"), ("2026-08-08", "2026-08-16"), ("2026-08-17", "2026-08-22"),
              ("2026-08-24", "2026-08-30")]
    semanas = [_semana(client, cabeceras, i, f, "100", socios) for i, f in fechas]
    assert [s["periodo_formado"] for s in semanas] == [None, None, None, 1]
    periodos = client.get(f"{API}/periodos", headers=cabeceras("cajero")).get_json()["datos"]
    assert len(periodos) == 1
    assert (periodos[0]["fecha_inicio"], periodos[0]["fecha_fin"]) == ("2026-08-01", "2026-08-30")
    assert periodos[0]["resumen"]["gramos_producidos"] == "400.00"
    # Una semana que ya forma parte de un periodo no se anula.
    r = client.post(f"{API}/semanas/{semanas[3]['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert r.get_json()["error"]["codigo"] == "SEMANA_EN_PERIODO"


def test_venta_sin_esperar_el_periodo(client, cabeceras, socio_db):
    socios = [socio_db() for _ in range(2)]
    s1 = _semana(client, cabeceras, "2026-09-01", "2026-09-07", "100", socios)
    s2 = _semana(client, cabeceras, "2026-09-08", "2026-09-14", "120", socios)
    s3 = _semana(client, cabeceras, "2026-09-15", "2026-09-21", "90", socios)

    venta = _vender(client, cabeceras, [s1["id"], s2["id"]]).get_json()
    assert venta["gramos_total"] == "220.00"
    assert venta["modalidad"] == "Acumulada" and venta["semanas_texto"] == "S1, S2"

    otra = _vender(client, cabeceras, [s1["id"], s3["id"]])
    assert otra.status_code == 409 and otra.get_json()["error"]["codigo"] == "SEMANA_YA_VENDIDA"

    resumen = client.get(f"{API}/oro/resumen", headers=cabeceras("consejo_vigilancia")).get_json()
    assert resumen["gramos_pendientes"] == "90.00"

    client.post(f"{API}/ventas/{venta['id']}/anular", json={"motivo": "Precio mal cargado"}, headers=cabeceras("cajero"))
    assert client.get(f"{API}/oro/resumen", headers=cabeceras("cajero")).get_json()["gramos_pendientes"] == "310.00"

    # Solo la última semana se puede anular.
    r = client.post(f"{API}/semanas/{s1['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert r.get_json()["error"]["codigo"] == "NO_ES_LA_ULTIMA"
    r = client.post(f"{API}/semanas/{s3['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert r.status_code == 200


def test_dividendo_solo_para_quienes_trabajaron_cada_semana(client, cabeceras, socio_db):
    a, b, c, d, e = (socio_db() for _ in range(5))
    s1 = _semana(client, cabeceras, "2026-09-01", "2026-09-07", "100", [a, b])
    s2 = _semana(client, cabeceras, "2026-09-08", "2026-09-14", "300", [b, c, d])
    venta = _vender(client, cabeceras, [s1["id"], s2["id"]], total="4000").get_json()

    dist = client.post(f"{API}/distribuciones", json={"ventas_ids": [venta["id"]], "gastos": [
        {"tipo": "Alimentación", "monto": "400"}, {"tipo": "Aporte AJAM", "monto": "0"}]},
        headers=cabeceras("cajero")).get_json()
    assert dist["numero"] == 1
    assert dist["gastos"] == [{"tipo": "Alimentación", "monto": "400.00"}]  # los montos en 0 no se guardan
    assert dist["saldo_disponible"] == "3600.00" and dist["saldo_remanente"] == "0.00"
    brutos = {f["socio_id"]: f["monto_bruto"] for f in dist["vista_previa"]}
    assert brutos == {str(a): 450, str(b): 1350, str(c): 900, str(d): 900}
    assert str(e) not in brutos
    semanas = {f["socio_id"]: f["semanas_trabajadas"] for f in dist["vista_previa"]}
    assert semanas[str(b)] == 2

    # La venta ya está en una distribución: no entra en otra ni se anula.
    otra = client.post(f"{API}/distribuciones", json={"ventas_ids": [venta["id"]]}, headers=cabeceras("cajero"))
    assert otra.get_json()["error"]["codigo"] == "VENTA_NO_DISPONIBLE"
    r = client.post(f"{API}/ventas/{venta['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert r.get_json()["error"]["codigo"] == "VENTA_EN_DISTRIBUCION"

    # Descartar el borrador libera la venta.
    client.post(f"{API}/distribuciones/{dist['id']}/anular", json={"motivo": "Prueba"}, headers=cabeceras("cajero"))
    pendientes = client.get(f"{API}/ventas?sin_distribuir=true", headers=cabeceras("cajero")).get_json()["datos"]
    assert [v["id"] for v in pendientes] == [venta["id"]]


def test_distribucion_suma_comisiones_y_descuenta_multas(client, cabeceras, socio_db, db, app):
    from app.utils.dinero import d128
    from app.utils.tiempo import ahora

    socios = [socio_db() for _ in range(42)]
    no_trabajo = socio_db()
    s1 = _semana(client, cabeceras, "2026-09-01", "2026-09-07", "220", socios)
    venta = _vender(client, cabeceras, [s1["id"]], total="68300").get_json()

    def multa(socio, monto, dia):
        fecha = ahora().replace(day=dia)
        return db.deudas_socios.insert_one({
            "socio_id": socio, "concepto": f"Falta del {dia}", "origen": "asistencia", "fecha_reunion": fecha,
            "monto_inicial": d128(monto), "monto_pagado": d128(0), "saldo_pendiente": d128(monto), "estado": "pendiente",
            "anulado": False, "creado_en": fecha}).inserted_id

    with app.app_context():
        m_vieja, m_nueva = multa(socios[0], 1000, 1), multa(socios[0], 500, 2)  # 1500 > dividendo de 1316
        multa(socios[1], 150, 1)
        multa(no_trabajo, 150, 1)  # no trabajó: no recibe dividendo ni se le descuenta
    client.post(f"{API}/comisiones", json={"socio_id": str(socios[1]), "concepto": "Viaje", "monto": "200",
                                           "fecha": "2026-11-10"}, headers=cabeceras("cajero"))

    dist = client.post(f"{API}/distribuciones", json={"ventas_ids": [venta["id"]], "gastos": [
        {"tipo": "Reserva de combustible", "monto": "8000"}, {"tipo": "Aporte AJAM", "monto": "5000"}]},
        headers=cabeceras("presidente")).get_json()
    assert dist["saldo_disponible"] == "55300.00"
    assert dist["total_distribuido"] == "55272.00"
    assert dist["saldo_remanente"] == "28.00"
    assert dist["problemas"] == []
    previa = {f["socio_id"]: f for f in dist["vista_previa"]}
    assert previa[str(socios[0])]["monto_bruto"] == 1316
    assert previa[str(socios[0])]["monto_neto"] == "0.00"
    assert previa[str(socios[0])]["multas_pendientes"] == "184.00"
    assert previa[str(socios[1])]["monto_neto"] == "1366.00"

    # Cambiar los gastos recalcula el borrador.
    cambio = client.patch(f"{API}/distribuciones/{dist['id']}", json={"gastos": [
        {"tipo": "Reserva de combustible", "monto": "8000"}, {"tipo": "Aporte AJAM", "monto": "5000"},
        {"tipo": "Repuestos", "monto": "70000"}]}, headers=cabeceras("presidente")).get_json()
    assert any("negativo" in p for p in cambio["problemas"])
    assert client.post(f"{API}/distribuciones/{dist['id']}/cerrar", headers=cabeceras("presidente")).status_code == 422
    client.patch(f"{API}/distribuciones/{dist['id']}", json={"gastos": [
        {"tipo": "Reserva de combustible", "monto": "8000"}, {"tipo": "Aporte AJAM", "monto": "5000"}]},
        headers=cabeceras("presidente"))

    cierre = client.post(f"{API}/distribuciones/{dist['id']}/cerrar", headers=cabeceras("presidente")).get_json()
    assert cierre["resultado_cierre"] == {"entregas": 42, "comisiones_sumadas": 1, "multas_descontadas": 3}

    entregas = {e["socio_id"]: e for e in db.entregas_dividendos.find()}
    assert no_trabajo not in entregas
    assert str(entregas[socios[0]]["monto_neto"]) == "0.00"
    assert entregas[socios[0]]["estado_cobro"] == "sin_monto"
    assert str(entregas[socios[1]]["monto_neto"]) == "1366.00"
    assert str(entregas[socios[1]]["total_comisiones"]) == "200.00"
    assert str(entregas[socios[1]]["total_multas"]) == "150.00"
    # La multa más antigua se cubre entera; la otra queda con saldo.
    assert db.deudas_socios.find_one({"_id": m_vieja})["estado"] == "pagada"
    nueva = db.deudas_socios.find_one({"_id": m_nueva})
    assert nueva["estado"] == "parcial" and str(nueva["saldo_pendiente"]) == "184.00"
    assert db.pagos_socios.count_documents({"metodo_pago": "dividendo"}) == 3
    assert db.comisiones.find_one()["estado"] == "aplicada"
    pago = db.pagos_socios.find_one({"metodo_pago": "dividendo"})
    anular = client.post(f"{API}/multas/pagos/{pago['_id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert anular.status_code == 422

    entrega = client.get(f"{API}/distribuciones/{dist['id']}/entregas?estado_cobro=pendiente",
                         headers=cabeceras("consejo_vigilancia")).get_json()["datos"][0]
    r = client.post(f"{API}/entregas-dividendos/{entrega['id']}/cobrar", json={}, headers=cabeceras("cajero"))
    assert r.get_json()["estado_cobro"] == "cobrado"

    historial = client.get(f"{API}/socios/{socios[1]}/dividendos", headers=cabeceras("cajero")).get_json()["datos"]
    assert historial[0]["distribucion_numero"] == 1

    bloqueada = client.post(f"{API}/ventas/{venta['id']}/anular", json={"motivo": "Tarde"}, headers=cabeceras("cajero"))
    assert bloqueada.status_code == 422
