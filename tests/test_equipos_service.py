import pytest

from mtdataonemine.services import equipos_service as eq


def test_leer_listado_inexistente(app_dir):
    assert eq.leer_listado_actual() == ("", set())


def test_escribir_y_leer_listado(app_dir):
    eq.escribir_listado_actual(["CE002", " CE001 ", "", "  "])
    fecha, equipos = eq.leer_listado_actual()
    assert fecha.startswith("Ejecutado: ")
    assert equipos == {"CE001", "CE002"}
    contenido = (app_dir / "listado_actual.txt").read_text(encoding="utf-8")
    assert "--" not in contenido
    assert contenido.splitlines()[1] == "CE001-CE002"


def test_escritura_atomica_no_deja_temporales(app_dir):
    eq.escribir_listado_actual(["CE001"])
    eq.escribir_listado_actual(["CE002"])
    assert [p.name for p in app_dir.iterdir()] == ["listado_actual.txt"]


def test_agregar_equipo_conserva_existentes(app_dir):
    eq.escribir_listado_actual(["CE001"])
    assert eq.agregar_equipo("CE005") == {"CE001", "CE005"}
    assert eq.agregar_equipo("   ") == {"CE001", "CE005"}


def test_leer_completados_toma_ultima_linea(app_dir):
    (app_dir / "equipos_completados.txt").write_text(
        "CE001-CE002\nCE003--CE004\n\n", encoding="utf-8")
    assert eq.leer_completados() == {"CE003", "CE004"}


def test_listado_con_una_sola_linea(app_dir):
    (app_dir / "listado_actual.txt").write_text("Ejecutado: x", encoding="utf-8")
    assert eq.leer_listado_actual() == ("Ejecutado: x", set())


def test_calcular_faltantes():
    assert eq.calcular_faltantes(["CE001", " CE003"], ["CE001", "CE002", "CE003"]) == ["CE002"]
    assert eq.calcular_faltantes(["CE001"], []) == []


@pytest.mark.parametrize("valor,esperado", [
    ("", 900), ("abc", 900), ("10", 30), ("120", 120),
])
def test_timeout_nightshift(monkeypatch, valor, esperado):
    monkeypatch.setenv("NIGHTSHIFT_TIMEOUT", valor)
    assert eq._timeout() == esperado


def test_exe_inexistente_da_error_claro(app_dir, monkeypatch):
    monkeypatch.setenv("NIGHTSHIFT_EXE", str(app_dir / "no_existe.exe"))
    with pytest.raises(eq.EquiposError, match="NIGHTSHIFT_EXE"):
        eq.ejecutar_actualizacion_equipos()


@pytest.mark.xfail(strict=True, reason="BUG: el listado usa '-' como separador; un equipo "
                                       "con guion en el nombre (p. ej. 'LHD-01') se parte en dos")
def test_equipo_con_guion_sobrevive_ida_y_vuelta(app_dir):
    eq.escribir_listado_actual(["LHD-01", "CE002"])
    _, equipos = eq.leer_listado_actual()
    assert equipos == {"LHD-01", "CE002"}
