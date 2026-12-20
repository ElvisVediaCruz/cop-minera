from app.permisos import PERMISOS_POR_ROL, ROLES


def test_todos_los_roles_tienen_permisos():
    assert set(PERMISOS_POR_ROL) == set(ROLES)


def test_solo_el_presidente_gestiona_usuarios():
    con_permiso = {rol for rol, permisos in PERMISOS_POR_ROL.items() if "usuarios.gestionar" in permisos}
    assert con_permiso == {"presidente"}


def test_el_consejo_solo_consulta_y_no_ve_salarios():
    permisos = PERMISOS_POR_ROL["consejo_vigilancia"]
    assert all(p.endswith((".ver", ".detalle")) for p in permisos)
    assert "empleados.ver" not in permisos


def test_solo_el_secretario_gestiona_asistencia():
    con_permiso = {rol for rol, permisos in PERMISOS_POR_ROL.items() if "asistencia.gestionar" in permisos}
    assert con_permiso == {"secretario_actas"}


def test_el_capataz_registra_salidas_pero_no_gestiona_inventario():
    permisos = PERMISOS_POR_ROL["capataz"]
    assert {"inventario.salida", "combustible.salida"} <= permisos
    assert "inventario.gestionar" not in permisos
