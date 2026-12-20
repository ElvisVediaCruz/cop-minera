from tests.conftest import PASSWORD

API = "/api/v1"


# --- Usuarios, configuración y auditoría ----------------------------------------------

def test_crear_cuenta_con_clave_temporal(client, cabeceras, db, app, login):
    with app.app_context():
        persona = db.personas.insert_one({"nombres": "Rosa", "apellidos": "Mamani", "ci": "123456"}).inserted_id
    r = client.post(f"{API}/usuarios", json={"persona_id": str(persona), "nombre_usuario": "rosa", "rol": "cajero",
                                             "password_temporal": "Temporal-123"}, headers=cabeceras("presidente"))
    assert r.status_code == 201
    datos = login(nombre_usuario="rosa", password="Temporal-123").get_json()
    assert datos["usuario"]["debe_cambiar_password"] is True

    repetida = client.post(f"{API}/usuarios", json={"persona_id": str(persona), "nombre_usuario": "otra", "rol": "cajero",
                                                    "password_temporal": "Temporal-123"}, headers=cabeceras("presidente"))
    assert repetida.status_code == 409
    assert client.get(f"{API}/usuarios", headers=cabeceras("cajero")).status_code == 403


def test_siempre_queda_un_presidente(client, cabeceras, db):
    cabeceras("presidente")
    presidente = db.usuarios.find_one({"rol": "presidente"})
    cabeceras("cajero")
    cajero = db.usuarios.find_one({"rol": "cajero"})
    propia = client.patch(f"{API}/usuarios/{presidente['_id']}", json={"estado": "deshabilitado"}, headers=cabeceras("presidente"))
    assert propia.get_json()["error"]["codigo"] == "CUENTA_PROPIA"
    ultimo = client.patch(f"{API}/usuarios/{presidente['_id']}", json={"rol": "cajero"}, headers=cabeceras("presidente"))
    assert ultimo.get_json()["error"]["codigo"] == "ULTIMO_PRESIDENTE"
    ok = client.patch(f"{API}/usuarios/{cajero['_id']}", json={"estado": "deshabilitado"}, headers=cabeceras("presidente"))
    assert ok.get_json()["estado"] == "deshabilitado"


def test_configuracion_y_auditoria(client, cabeceras):
    r = client.patch(f"{API}/configuracion", json={"descuento_falta_reunion": "175", "tolerancia_minutos": 10},
                     headers=cabeceras("presidente"))
    assert r.get_json()["descuento_falta_reunion"] == "175.00"
    assert client.patch(f"{API}/configuracion", json={"monto_mensualidad": "50"},
                        headers=cabeceras("presidente")).status_code == 400
    assert client.patch(f"{API}/configuracion", json={"tolerancia_minutos": 5}, headers=cabeceras("cajero")).status_code == 403
    assert client.get(f"{API}/configuracion", headers=cabeceras("secretario_actas")).status_code == 200

    auditoria = client.get(f"{API}/auditoria?coleccion=configuracion", headers=cabeceras("consejo_vigilancia")).get_json()
    assert auditoria["total"] == 1
    assert auditoria["datos"][0]["valor_nuevo"]["tolerancia_minutos"] == 10


# --- Empleados y salarios -------------------------------------------------------------

def _empleado(client, cabeceras, cargo="Operador de molino 1", salario="4500"):
    r = client.post(f"{API}/empleados", json={"cargo": cargo, "salario_mensual": salario, "dia_pago": 5, "fecha_ingreso": "2024-01-10",
                                              "persona": {"nombres": "Juan", "apellidos": cargo, "ci": f"E{len(cargo)}{salario}"}},
                    headers=cabeceras("cajero"))
    assert r.status_code == 201, r.get_json()
    return r.get_json()


def test_anticipos_y_saldo_del_mes(client, cabeceras, db):
    empleado = _empleado(client, cabeceras)
    url = f"{API}/empleados/{empleado['id']}/pagos"
    for monto in ("1000", "1500", "1000"):
        r = client.post(url, json={"periodo": "2026-11", "tipo_pago": "anticipo", "monto": monto, "fecha_pago": "2026-11-15"},
                        headers=cabeceras("cajero"))
        assert r.status_code == 201
    fila = r.get_json()["datos"][0]
    assert (fila["pagado"], fila["saldo"], fila["estado"]) == ("3500.00", "1000.00", "parcial")
    excede = client.post(url, json={"periodo": "2026-11", "tipo_pago": "complementario", "monto": "1500",
                                    "fecha_pago": "2026-11-30"}, headers=cabeceras("cajero"))
    assert excede.status_code == 422
    assert db.gastos.count_documents({"origen": "salario"}) == 3


def test_el_consejo_no_ve_salarios(client, cabeceras):
    empleado = _empleado(client, cabeceras)
    client.post(f"{API}/empleados/{empleado['id']}/pagos", json={"periodo": "2026-11", "tipo_pago": "anticipo",
                                                                 "monto": "100", "fecha_pago": "2026-11-15"},
                headers=cabeceras("cajero"))
    assert client.get(f"{API}/salarios", headers=cabeceras("consejo_vigilancia")).status_code == 403
    gastos = client.get(f"{API}/gastos", headers=cabeceras("consejo_vigilancia")).get_json()
    assert gastos["datos"] == [] and "salario" not in gastos["totales"]
    assert len(client.get(f"{API}/gastos", headers=cabeceras("cajero")).get_json()["datos"]) == 1


# --- Fallas, panel y reportes ---------------------------------------------------------

def test_fallas_del_capataz(client, cabeceras):
    r = client.post(f"{API}/fallas", json={"tipo_equipo": "molino", "nombre_equipo": "Molino", "prioridad": "alta",
                                           "descripcion_falla": "Rodamiento con ruido"}, headers=cabeceras("capataz"))
    falla = r.get_json()
    sin_solucion = client.patch(f"{API}/fallas/{falla['id']}/estado", json={"estado": "solucionada"}, headers=cabeceras("capataz"))
    assert sin_solucion.status_code == 400
    ok = client.patch(f"{API}/fallas/{falla['id']}/estado", json={"estado": "solucionada", "solucion_aplicada": "Cambio"},
                      headers=cabeceras("capataz"))
    assert ok.get_json()["estado"] == "solucionada"
    assert client.post(f"{API}/fallas", json={}, headers=cabeceras("presidente")).status_code == 403


def test_panel_segun_el_rol(client, cabeceras):
    panel = client.get(f"{API}/panel", headers=cabeceras("presidente")).get_json()
    assert "multas" in panel and "comisiones" in panel
    assert "fallas_abiertas" in client.get(f"{API}/panel", headers=cabeceras("capataz")).get_json()
    assert "listas_abiertas" in client.get(f"{API}/panel", headers=cabeceras("secretario_actas")).get_json()
    consejo = client.get(f"{API}/panel", headers=cabeceras("consejo_vigilancia")).get_json()
    assert "salarios_pendientes" not in consejo


def test_reportes_pdf_y_permisos(client, cabeceras, socio_db):
    socio_db()
    catalogo = client.get(f"{API}/reportes", headers=cabeceras("capataz")).get_json()["datos"]
    assert {r["tipo"] for r in catalogo} == {"inventario", "combustible", "maquinaria"}

    pdf = client.get(f"{API}/reportes/socios?desde=2026-01-01&hasta=2026-12-31", headers=cabeceras("presidente"))
    assert pdf.status_code == 200
    assert pdf.mimetype == "application/pdf" and pdf.data.startswith(b"%PDF")
    assert client.get(f"{API}/reportes/salarios", headers=cabeceras("consejo_vigilancia")).status_code == 403


def test_contrasena_de_pruebas_sigue_valida(login, crear_usuario):
    crear_usuario()
    assert login(password=PASSWORD).status_code == 200
