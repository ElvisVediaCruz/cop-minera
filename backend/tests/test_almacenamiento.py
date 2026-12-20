import pytest

from app.almacenamiento import AlmacenamientoLocal, validar_configuracion


def test_local_guarda_y_abre(tmp_path):
    almacen = AlmacenamientoLocal(tmp_path)
    clave = almacen.guardar(b"hola", "socios/abc", ".pdf")
    assert clave.startswith("socios/abc/") and clave.endswith(".pdf")
    with almacen.abrir(clave) as f:
        assert f.read() == b"hola"
    assert almacen.abrir("socios/abc/no-existe.pdf") is None


def test_local_rechaza_rutas_fuera_de_la_carpeta(tmp_path):
    with pytest.raises(ValueError):
        AlmacenamientoLocal(tmp_path).abrir("../fuera.txt")


def test_r2_exige_todas_las_variables():
    config = {"ALMACENAMIENTO": "r2", "R2_ACCOUNT_ID": "x", "R2_ACCESS_KEY_ID": "y",
              "R2_SECRET_ACCESS_KEY": None, "R2_BUCKET": "b"}
    with pytest.raises(RuntimeError, match="R2_SECRET_ACCESS_KEY"):
        validar_configuracion(config)
    config["R2_SECRET_ACCESS_KEY"] = "z"
    validar_configuracion(config)


def test_tipo_desconocido():
    with pytest.raises(RuntimeError):
        validar_configuracion({"ALMACENAMIENTO": "ftp"})
