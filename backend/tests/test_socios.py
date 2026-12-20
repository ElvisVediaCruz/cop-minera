import io
from datetime import timedelta

import pytest

from app.utils.fechas import hoy_bolivia

URL = "/api/v1/socios"
PDF = b"%PDF-1.4\n%prueba\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 20


def _datos(numero="001", ci="4567123", **extra):
    datos = {
        "numero_socio": numero,
        "fecha_ingreso": "2015-03-15",
        "persona": {"nombres": "Ana", "apellidos": "Quispe Mamani", "ci": ci, "telefono": "71234567"},
    }
    datos.update(extra)
    return datos


@pytest.fixture
def crear_socio(client, cabeceras):
    def _crear(**kwargs):
        respuesta = client.post(URL, json=_datos(**kwargs), headers=cabeceras("presidente"))
        assert respuesta.status_code == 201, respuesta.get_json()
        return respuesta.get_json()

    return _crear


# --- Alta -----------------------------------------------------------------------------

def test_crear_socio_con_persona_nueva(crear_socio, db):
    socio = crear_socio()
    assert socio["numero_socio"] == "001"
    assert socio["nombre"] == "Ana Quispe Mamani"
    assert socio["habilitado"] is True
    assert socio["persona"]["ci"] == "4567123"
    assert db.auditoria.count_documents({"coleccion": "socios", "accion": "crear"}) == 1


def test_ci_repetido_ofrece_la_persona_existente(client, cabeceras, crear_socio):
    crear_socio()
    respuesta = client.post(URL, json=_datos(numero="002"), headers=cabeceras())
    assert respuesta.status_code == 409
    error = respuesta.get_json()["error"]
    assert error["codigo"] == "CI_REGISTRADO"
    assert error["detalles"]["persona_existente"]["es_socio"] is True


def test_crear_socio_con_persona_ya_registrada(client, cabeceras, db, app):
    with app.app_context():
        persona_id = db.personas.insert_one({"nombres": "Carlos", "apellidos": "Mendoza", "ci": "999"}).inserted_id
    datos = {"persona_id": str(persona_id), "numero_socio": "010", "fecha_ingreso": "2020-01-10"}
    respuesta = client.post(URL, json=datos, headers=cabeceras())
    assert respuesta.status_code == 201
    assert respuesta.get_json()["nombre"] == "Carlos Mendoza"


def test_numero_de_socio_repetido(client, cabeceras, crear_socio):
    crear_socio()
    respuesta = client.post(URL, json=_datos(ci="111111"), headers=cabeceras())
    assert respuesta.status_code == 409
    assert "numero_socio" in respuesta.get_json()["error"]["detalles"]


def test_validaciones_de_alta(client, cabeceras):
    manana = (hoy_bolivia() + timedelta(days=1)).isoformat()
    datos = _datos(numero="abc", fecha_ingreso=manana)
    datos["persona"]["ci"] = "12"
    detalles = client.post(URL, json=datos, headers=cabeceras()).get_json()["error"]["detalles"]
    assert {"numero_socio", "fecha_ingreso", "persona.ci"} <= set(detalles)


def test_socio_inactivo_no_queda_habilitado(crear_socio):
    assert crear_socio(estado="inactivo")["habilitado"] is False


def test_siguiente_numero(client, cabeceras, crear_socio):
    crear_socio(numero="009")
    respuesta = client.get(f"{URL}/siguiente-numero", headers=cabeceras())
    assert respuesta.get_json()["numero_socio"] == "010"


# --- Lista y búsqueda -----------------------------------------------------------------

def test_lista_ordenada_filtrada_y_paginada(client, cabeceras, crear_socio):
    crear_socio(numero="10", ci="100001")
    crear_socio(numero="2", ci="100002", persona={"nombres": "Rosa", "apellidos": "Peñaranda", "ci": "100002"})
    crear_socio(numero="3", ci="100003", estado="retirado")

    cuerpo = client.get(URL, headers=cabeceras()).get_json()
    assert [s["numero_socio"] for s in cuerpo["datos"]] == ["2", "3", "10"]
    assert cuerpo["total"] == 3

    activos = client.get(f"{URL}?estado=activo", headers=cabeceras()).get_json()
    assert activos["total"] == 2

    busqueda = client.get(f"{URL}?buscar=penaranda", headers=cabeceras()).get_json()
    assert [s["nombre"] for s in busqueda["datos"]] == ["Rosa Peñaranda"]

    pagina = client.get(f"{URL}?por_pagina=2&pagina=2", headers=cabeceras()).get_json()
    assert [s["numero_socio"] for s in pagina["datos"]] == ["10"]


# --- Permisos por rol -----------------------------------------------------------------

def test_secretario_ve_solo_datos_basicos(client, cabeceras, crear_socio):
    socio = crear_socio()
    lista = client.get(URL, headers=cabeceras("secretario_actas")).get_json()
    assert set(lista["datos"][0]) == {"id", "numero_socio", "nombre", "estado"}

    detalle = client.get(f"{URL}/{socio['id']}", headers=cabeceras("secretario_actas")).get_json()
    assert "persona" not in detalle

    assert client.post(URL, json=_datos(numero="002", ci="22222"), headers=cabeceras("secretario_actas")).status_code == 403
    assert client.get(f"{URL}/{socio['id']}/documentos", headers=cabeceras("secretario_actas")).status_code == 403


def test_consejo_consulta_pero_no_modifica(client, cabeceras, crear_socio):
    socio = crear_socio()
    assert client.get(f"{URL}/{socio['id']}", headers=cabeceras("consejo_vigilancia")).get_json()["persona"]
    respuesta = client.patch(f"{URL}/{socio['id']}", json={"observaciones": "x"}, headers=cabeceras("consejo_vigilancia"))
    assert respuesta.status_code == 403


def test_capataz_no_ve_socios(client, cabeceras):
    assert client.get(URL, headers=cabeceras("capataz")).status_code == 403


def test_socio_inexistente(client, cabeceras):
    assert client.get(f"{URL}/no-es-un-id", headers=cabeceras()).status_code == 404
    assert client.get(f"{URL}/65a1b2c3d4e5f6a7b8c9d0e1", headers=cabeceras()).status_code == 404


# --- Edición --------------------------------------------------------------------------

def test_editar_socio_y_persona_queda_auditado(client, cabeceras, crear_socio, db):
    socio = crear_socio()
    respuesta = client.patch(
        f"{URL}/{socio['id']}",
        json={"observaciones": "Delegado de sección", "persona": {"telefono": "70000000"}},
        headers=cabeceras(),
    )
    assert respuesta.status_code == 200
    cuerpo = respuesta.get_json()
    assert cuerpo["observaciones"] == "Delegado de sección"
    assert cuerpo["persona"]["telefono"] == "70000000"

    registro = db.auditoria.find_one({"coleccion": "personas", "accion": "modificar"})
    assert registro["valor_anterior"] == {"telefono": "71234567"}
    assert registro["valor_nuevo"] == {"telefono": "70000000"}


def test_editar_con_ci_de_otra_persona(client, cabeceras, crear_socio):
    crear_socio()
    otro = crear_socio(numero="002", ci="7777777")
    respuesta = client.patch(f"{URL}/{otro['id']}", json={"persona": {"ci": "4567123"}}, headers=cabeceras())
    assert respuesta.status_code == 409
    assert "persona.ci" in respuesta.get_json()["error"]["detalles"]


def test_retirar_socio_lo_deshabilita(client, cabeceras, crear_socio):
    socio = crear_socio()
    cuerpo = client.patch(f"{URL}/{socio['id']}", json={"estado": "retirado"}, headers=cabeceras()).get_json()
    assert cuerpo["habilitado"] is False
    assert cuerpo["motivo_habilitacion"] == "Cambio de estado a retirado"


# --- Habilitación ---------------------------------------------------------------------

def test_habilitacion_exige_motivo_y_queda_auditada(client, cabeceras, crear_socio, db):
    socio = crear_socio()
    url = f"{URL}/{socio['id']}/habilitacion"
    sin_motivo = client.post(url, json={"habilitado": False, "motivo": ""}, headers=cabeceras())
    assert "motivo" in sin_motivo.get_json()["error"]["detalles"]

    respuesta = client.post(url, json={"habilitado": False, "motivo": "Suspensión por asamblea"}, headers=cabeceras())
    assert respuesta.get_json()["habilitado"] is False
    assert db.auditoria.find_one({"motivo": "Suspensión por asamblea"})["valor_nuevo"] == {"habilitado": False}


def test_no_se_habilita_un_socio_inactivo(client, cabeceras, crear_socio):
    socio = crear_socio(estado="inactivo")
    respuesta = client.post(f"{URL}/{socio['id']}/habilitacion",
                            json={"habilitado": True, "motivo": "Reincorporación"}, headers=cabeceras())
    assert respuesta.status_code == 422


# --- Documentos -----------------------------------------------------------------------

def _subir(client, cabeceras, socio_id, contenido=PDF, nombre="cedula.pdf", tipo="cedula_identidad"):
    return client.post(
        f"{URL}/{socio_id}/documentos",
        data={"archivo": (io.BytesIO(contenido), nombre), "tipo_documento": tipo, "fecha_emision": ""},
        headers=cabeceras(),
        content_type="multipart/form-data",
    )


def test_subir_descargar_y_anular_documento(client, cabeceras, crear_socio):
    socio = crear_socio()
    respuesta = _subir(client, cabeceras, socio["id"])
    assert respuesta.status_code == 201
    documento = respuesta.get_json()
    assert documento["tipo_mime"] == "application/pdf"

    archivo = client.get(f"/api/v1/documentos/{documento['id']}/archivo", headers=cabeceras("consejo_vigilancia"))
    assert archivo.status_code == 200
    assert archivo.data == PDF

    anulado = client.post(f"/api/v1/documentos/{documento['id']}/anular",
                          json={"motivo": "Se subió el de otro socio"}, headers=cabeceras())
    assert anulado.get_json()["anulado"] is True

    url_lista = f"{URL}/{socio['id']}/documentos"
    assert client.get(url_lista, headers=cabeceras()).get_json()["datos"] == []
    assert len(client.get(f"{url_lista}?incluir_anulados=true", headers=cabeceras()).get_json()["datos"]) == 1


def test_se_reconoce_el_tipo_por_el_contenido(client, cabeceras, crear_socio):
    socio = crear_socio()
    assert _subir(client, cabeceras, socio["id"], PNG, "foto.png").get_json()["tipo_mime"] == "image/png"

    falso = _subir(client, cabeceras, socio["id"], b"MZ ejecutable", "contrato.pdf")
    assert falso.status_code == 400
    assert "archivo" in falso.get_json()["error"]["detalles"]


def test_documento_requiere_tipo_valido(client, cabeceras, crear_socio):
    socio = crear_socio()
    respuesta = _subir(client, cabeceras, socio["id"], tipo="foto")
    assert "tipo_documento" in respuesta.get_json()["error"]["detalles"]


def test_el_socio_ya_no_tiene_direccion(client, cabeceras, crear_socio):
    socio = crear_socio()
    assert "direccion" not in socio["persona"]
    r = client.patch(f"{URL}/{socio['id']}", json={"persona": {"direccion": "Calle 1"}}, headers=cabeceras())
    assert r.status_code == 400
