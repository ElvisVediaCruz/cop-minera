from datetime import timedelta

from app.utils.tiempo import ahora
from tests.conftest import PASSWORD


def _auth(token):
    return {"Authorization": f"Bearer {token}"}


def test_login_correcto_devuelve_tokens_y_permisos(crear_usuario, login, db):
    crear_usuario()
    respuesta = login()

    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["access_token"] and cuerpo["refresh_token"]
    assert cuerpo["usuario"]["rol"] == "presidente"
    assert cuerpo["usuario"]["nombre"] == "Juan Pérez"
    assert "usuarios.gestionar" in cuerpo["usuario"]["permisos"]
    assert db.auditoria.count_documents({"accion": "iniciar_sesion"}) == 1


def test_el_usuario_no_distingue_mayusculas_ni_espacios(crear_usuario, login):
    crear_usuario()
    assert login(nombre_usuario="  Presidente ").status_code == 200


def test_password_incorrecta_y_usuario_inexistente_dan_el_mismo_mensaje(crear_usuario, login):
    crear_usuario()
    mal_password = login(password="otra-cosa").get_json()["error"]
    no_existe = login(nombre_usuario="nadie").get_json()["error"]

    assert mal_password["codigo"] == no_existe["codigo"] == "CREDENCIALES_INVALIDAS"
    assert mal_password["mensaje"] == no_existe["mensaje"]


def test_se_bloquea_tras_cinco_intentos_fallidos(crear_usuario, login):
    crear_usuario()
    for _ in range(4):
        assert login(password="mala").get_json()["error"]["codigo"] == "CREDENCIALES_INVALIDAS"

    quinto = login(password="mala")
    assert quinto.status_code == 401
    assert quinto.get_json()["error"]["codigo"] == "CUENTA_BLOQUEADA"

    # Bloqueada incluso con la contraseña correcta.
    assert login().get_json()["error"]["codigo"] == "CUENTA_BLOQUEADA"


def test_el_bloqueo_vence(crear_usuario, login):
    crear_usuario(bloqueado_hasta=ahora() - timedelta(minutes=1))
    assert login().status_code == 200


def test_login_correcto_reinicia_los_intentos(crear_usuario, login, db):
    usuario = crear_usuario()
    login(password="mala")
    login()
    assert db.usuarios.find_one({"_id": usuario["_id"]})["intentos_fallidos"] == 0


def test_cuenta_deshabilitada_no_ingresa(crear_usuario, login):
    crear_usuario(estado="deshabilitado")
    respuesta = login()
    assert respuesta.status_code == 401
    assert respuesta.get_json()["error"]["codigo"] == "CUENTA_DESHABILITADA"


def test_login_sin_datos_devuelve_errores_por_campo(client):
    respuesta = client.post("/api/v1/auth/login", json={})
    assert respuesta.status_code == 400
    detalles = respuesta.get_json()["error"]["detalles"]
    assert set(detalles) == {"nombre_usuario", "password"}


def test_yo_exige_sesion(client):
    respuesta = client.get("/api/v1/auth/yo")
    assert respuesta.status_code == 401
    assert respuesta.get_json()["error"]["codigo"] == "NO_AUTENTICADO"


def test_yo_devuelve_el_usuario(crear_usuario, login, client):
    crear_usuario(nombre_usuario="capataz", rol="capataz")
    token = login(nombre_usuario="capataz").get_json()["access_token"]

    cuerpo = client.get("/api/v1/auth/yo", headers=_auth(token)).get_json()
    assert cuerpo["rol_etiqueta"] == "Capataz"
    assert "inventario.salida" in cuerpo["permisos"]
    assert "usuarios.gestionar" not in cuerpo["permisos"]


def test_yo_rechaza_si_la_cuenta_se_deshabilito_despues(crear_usuario, login, client, db):
    usuario = crear_usuario()
    token = login().get_json()["access_token"]
    db.usuarios.update_one({"_id": usuario["_id"]}, {"$set": {"estado": "deshabilitado"}})

    respuesta = client.get("/api/v1/auth/yo", headers=_auth(token))
    assert respuesta.get_json()["error"]["codigo"] == "CUENTA_DESHABILITADA"


def test_refresh_entrega_nuevo_access_token(crear_usuario, login, client):
    crear_usuario()
    refresh = login().get_json()["refresh_token"]

    respuesta = client.post("/api/v1/auth/refresh", headers=_auth(refresh))
    assert respuesta.status_code == 200
    nuevo = respuesta.get_json()["access_token"]
    assert client.get("/api/v1/auth/yo", headers=_auth(nuevo)).status_code == 200


def test_access_token_no_sirve_para_refresh(crear_usuario, login, client):
    crear_usuario()
    access = login().get_json()["access_token"]
    assert client.post("/api/v1/auth/refresh", headers=_auth(access)).status_code == 401


def test_logout_invalida_el_refresh_token(crear_usuario, login, client):
    crear_usuario()
    refresh = login().get_json()["refresh_token"]

    assert client.post("/api/v1/auth/logout", headers=_auth(refresh)).status_code == 200
    respuesta = client.post("/api/v1/auth/refresh", headers=_auth(refresh))
    assert respuesta.status_code == 401
    assert respuesta.get_json()["error"]["codigo"] == "SESION_CERRADA"


def test_cambiar_password(crear_usuario, login, client, db):
    usuario = crear_usuario(debe_cambiar_password=True)
    token = login().get_json()["access_token"]

    respuesta = client.post(
        "/api/v1/auth/cambiar-password",
        json={"password_actual": PASSWORD, "password_nueva": "Nueva-Clave-2"},
        headers=_auth(token),
    )
    assert respuesta.status_code == 200
    assert db.usuarios.find_one({"_id": usuario["_id"]})["debe_cambiar_password"] is False
    assert login(password="Nueva-Clave-2").status_code == 200
    assert login().status_code == 401


def test_cambiar_password_valida_la_actual_y_el_largo(crear_usuario, login, client):
    crear_usuario()
    token = login().get_json()["access_token"]

    mal_actual = client.post(
        "/api/v1/auth/cambiar-password",
        json={"password_actual": "no-es", "password_nueva": "Nueva-Clave-2"},
        headers=_auth(token),
    )
    assert mal_actual.get_json()["error"]["detalles"] == {"password_actual": "La contraseña actual no es correcta."}

    corta = client.post(
        "/api/v1/auth/cambiar-password",
        json={"password_actual": PASSWORD, "password_nueva": "corta"},
        headers=_auth(token),
    )
    assert "password_nueva" in corta.get_json()["error"]["detalles"]


def test_la_auditoria_no_guarda_contrasenas(crear_usuario, login, db):
    crear_usuario()
    login()
    for registro in db.auditoria.find():
        assert "password_hash" not in str(registro)
