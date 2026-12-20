from datetime import timedelta

from app.utils.fechas import fecha_a_dt, hoy_bolivia

API = "/api/v1"


def _producto(client, cabeceras, codigo="DIE-01", categoria="combustible", minimo="300", unidad="L"):
    r = client.post(f"{API}/productos", json={"codigo": codigo, "nombre": codigo, "categoria": categoria,
                                              "unidad_medida": unidad, "stock_minimo": minimo}, headers=cabeceras("cajero"))
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def _proveedor(client, cabeceras):
    return client.post(f"{API}/proveedores", json={"nombre_razon_social": "Surtidor", "tipo_proveedor": "combustible"},
                       headers=cabeceras("cajero")).get_json()


def _compra(client, cabeceras, proveedor, producto, cantidad="1000", precio="3.74"):
    return client.post(f"{API}/compras", json={
        "proveedor_id": proveedor["id"], "fecha_compra": hoy_bolivia().isoformat(), "tipo_compra": "combustible",
        "numero_comprobante": "F-1", "lineas": [{"producto_id": producto["id"], "cantidad": cantidad, "precio_unitario": precio}],
    }, headers=cabeceras("cajero"))


def _salida(client, cabeceras, producto, cantidad, rol="capataz", **extra):
    return client.post(f"{API}/movimientos/salidas", json={"producto_id": producto["id"], "cantidad": cantidad,
                                                           "motivo": "Operación", **extra}, headers=cabeceras(rol))


def test_compra_suma_stock_y_crea_un_solo_gasto(client, cabeceras, db):
    producto, proveedor = _producto(client, cabeceras), _proveedor(client, cabeceras)
    compra = _compra(client, cabeceras, proveedor, producto)
    assert compra.status_code == 201
    assert compra.get_json()["total"] == "3740.00"

    detalle = client.get(f"{API}/productos/{producto['id']}", headers=cabeceras("cajero")).get_json()
    assert detalle["stock_actual"] == "1000.00"
    gastos = list(db.gastos.find({"origen": "compra"}))
    assert len(gastos) == 1 and str(gastos[0]["monto"]) == "3740.00"


def test_salidas_del_capataz(client, cabeceras):
    producto, proveedor = _producto(client, cabeceras), _proveedor(client, cabeceras)
    _compra(client, cabeceras, proveedor, producto, cantidad="100")

    sin_equipo = _salida(client, cabeceras, producto, "20")
    assert "equipo" in sin_equipo.get_json()["error"]["detalles"]
    assert _salida(client, cabeceras, producto, "20", equipo="Retroexcavadora").status_code == 201
    excede = _salida(client, cabeceras, producto, "500", equipo="Volqueta")
    assert excede.status_code == 422
    assert excede.get_json()["error"]["codigo"] == "STOCK_INSUFICIENTE"

    assert _compra(client, cabeceras, proveedor, producto).status_code == 201
    assert client.post(f"{API}/compras", json={}, headers=cabeceras("capataz")).status_code == 403
    assert client.post(f"{API}/movimientos/ajustes", json={}, headers=cabeceras("capataz")).status_code == 403


def test_anular_compra_revierte_stock_y_gasto(client, cabeceras, db):
    producto, proveedor = _producto(client, cabeceras), _proveedor(client, cabeceras)
    compra = _compra(client, cabeceras, proveedor, producto, cantidad="100").get_json()
    _salida(client, cabeceras, producto, "80", equipo="Volqueta")

    bloqueada = client.post(f"{API}/compras/{compra['id']}/anular", json={"motivo": "Error"}, headers=cabeceras("cajero"))
    assert bloqueada.status_code == 422

    otra = _compra(client, cabeceras, proveedor, producto, cantidad="50").get_json()
    r = client.post(f"{API}/compras/{otra['id']}/anular", json={"motivo": "Factura duplicada"}, headers=cabeceras("cajero"))
    assert r.get_json()["anulado"] is True
    stock = client.get(f"{API}/productos/{producto['id']}", headers=cabeceras("cajero")).get_json()["stock_actual"]
    assert stock == "20.00"
    assert db.gastos.count_documents({"origen": "compra", "anulado": False}) == 1


def test_alerta_por_stock_minimo_y_se_resuelve_con_compra(client, cabeceras):
    producto, proveedor = _producto(client, cabeceras, minimo="300"), _proveedor(client, cabeceras)
    _compra(client, cabeceras, proveedor, producto, cantidad="310")
    _salida(client, cabeceras, producto, "20", equipo="Volqueta")
    alertas = client.get(f"{API}/alertas-inventario", headers=cabeceras("capataz")).get_json()["datos"]
    assert len(alertas) == 1 and alertas[0]["nivel_alerta"] == "critica"

    _compra(client, cabeceras, proveedor, producto, cantidad="2000")
    assert client.get(f"{API}/alertas-inventario", headers=cabeceras("capataz")).get_json()["datos"] == []


def test_estimacion_por_consumo(client, cabeceras, db, app):
    producto, proveedor = _producto(client, cabeceras, codigo="ACE", categoria="insumo", minimo="1"), _proveedor(client, cabeceras)
    _compra(client, cabeceras, proveedor, producto, cantidad="100")
    _salida(client, cabeceras, producto, "30")
    # 30 unidades consumidas en los últimos 10 días → 3 por día; quedan 70 → unos 23 días.
    with app.app_context():
        db.movimientos_inventario.update_many({"tipo_movimiento": "salida"},
                                              {"$set": {"fecha": fecha_a_dt(hoy_bolivia() - timedelta(days=9))}})
    estimacion = client.get(f"{API}/productos/{producto['id']}", headers=cabeceras("cajero")).get_json()["estimacion"]
    assert estimacion["metodo"] == "consumo"
    assert estimacion["consumo_promedio_diario"] == "3.00"
    assert estimacion["dias_estimados_restantes"] == 23
    assert estimacion["nivel_alerta"] is None


def test_gastos_manuales_y_ajam(client, cabeceras, db):
    r = client.post(f"{API}/gastos", json={"concepto": "Licencia", "categoria": "administrativo", "monto": "850",
                                           "fecha": "2026-11-08"}, headers=cabeceras("cajero"))
    assert r.status_code == 201
    credito = client.post(f"{API}/creditos-ajam", json={"concepto": "Regalías", "monto_credito": "40000",
                                                        "fecha_credito": "2026-01-01", "fecha_vencimiento": "2099-12-31"},
                          headers=cabeceras("cajero")).get_json()
    pagado = client.post(f"{API}/creditos-ajam/{credito['id']}/pagos", json={"monto": "5000", "fecha_pago": "2026-11-10"},
                         headers=cabeceras("cajero")).get_json()
    assert pagado["saldo_pendiente"] == "35000.00" and pagado["estado"] == "parcial"
    assert db.gastos.count_documents({"origen": "ajam"}) == 1

    gasto_compra = db.gastos.find_one({"origen": "ajam"})
    r = client.post(f"{API}/gastos/{gasto_compra['_id']}/anular", json={"motivo": "x" * 5}, headers=cabeceras("cajero"))
    assert r.get_json()["error"]["codigo"] == "GASTO_AUTOMATICO"
