import json

import pytest

from mtdataonemine.services import equipos_manuales as em


@pytest.fixture(autouse=True)
def _sin_cache(monkeypatch):
    monkeypatch.setattr(em, "_cache", None)
    monkeypatch.delenv("EQUIPOS_MANUALES", raising=False)


def test_normalizar_descarta_invalidos():
    datos = em._normalizar({"1": "CE001", "x": "CE999", "2": "nombre;malo", "3": "", "01": "OTRO"})
    assert datos == {1: "CE001"}


def test_sin_archivo_usa_lista_incorporada(app_dir):
    assert em.cargar() == em.POR_DEFECTO


def test_json_corrupto_usa_lista_incorporada(app_dir):
    (app_dir / em.NOMBRE_ARCHIVO).write_text("{no es json", encoding="utf-8")
    assert em.cargar() == em.POR_DEFECTO


def test_json_que_no_es_objeto_usa_lista_incorporada(app_dir):
    (app_dir / em.NOMBRE_ARCHIVO).write_text("[1, 2, 3]", encoding="utf-8")
    assert em.cargar() == em.POR_DEFECTO


def test_archivo_valido_y_cache(app_dir):
    ruta = app_dir / em.NOMBRE_ARCHIVO
    ruta.write_text(json.dumps({"9001": "CE901"}), encoding="utf-8")
    assert em.cargar() == {9001: "CE901"}
    ruta.write_text(json.dumps({"9002": "CE902"}), encoding="utf-8")
    assert em.cargar() == {9001: "CE901"}        # cacheado
    assert em.recargar() == {9002: "CE902"}      # forzado


def test_crear_plantilla_es_recargable(tmp_path):
    ruta = em.crear_plantilla(str(tmp_path / "sub" / "eq.json"))
    with open(ruta, encoding="utf-8") as f:
        assert em._normalizar(json.load(f)) == em.POR_DEFECTO
