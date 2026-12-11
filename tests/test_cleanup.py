from datetime import datetime

import pytest

from mtdataonemine.utils import cleanup


class _Reloj(datetime):
    actual = None

    @classmethod
    def now(cls, tz=None):
        return cls.actual


def _fijar(monkeypatch, y, mo, d, h, mi=0):
    _Reloj.actual = datetime(y, mo, d, h, mi, tzinfo=cleanup._CL_TZ)
    monkeypatch.setattr(cleanup, "datetime", _Reloj)


def test_rutas_respetan_app_data_dir(app_dir):
    assert cleanup.listado_actual_path() == str(app_dir / "listado_actual.txt")
    assert cleanup.equipos_completados_path() == str(app_dir / "equipos_completados.txt")


def test_safe_remove(tmp_path):
    f = tmp_path / "a.txt"
    f.write_text("x")
    cleanup._safe_remove(str(f))
    assert not f.exists()
    cleanup._safe_remove(str(f))  # inexistente: no debe lanzar


def test_next_run_time_hoy_o_manana(monkeypatch):
    _fijar(monkeypatch, 2026, 1, 10, 10)
    assert cleanup._next_run_time(20).day == 10
    assert cleanup._next_run_time(8).day == 11


class _Fin(Exception):
    pass


def _primer_objetivo(monkeypatch):
    """Ejecuta el bucle y devuelve la primera hora de limpieza programada."""
    vistos = []

    def dormir(dt):
        vistos.append(dt)
        raise _Fin

    monkeypatch.setattr(cleanup, "_sleep_until", dormir)
    monkeypatch.setattr(cleanup, "_safe_remove", lambda p: None)
    with pytest.raises(_Fin):
        cleanup._run_cleanup_loop(["x"])
    return vistos[0]


def test_bucle_arrancando_de_madrugada(monkeypatch):
    _fijar(monkeypatch, 2026, 1, 10, 3)
    primero = _primer_objetivo(monkeypatch)
    assert (primero.day, primero.hour) == (10, 8)


@pytest.mark.xfail(strict=True, reason="BUG: si la app arranca entre 08:00 y 20:00 la primera "
                                       "limpieza programada es las 08:00 del dia siguiente; "
                                       "se salta la de las 20:00 de hoy (cambio a turno B)")
def test_bucle_arrancando_a_media_manana(monkeypatch):
    _fijar(monkeypatch, 2026, 1, 10, 10)
    primero = _primer_objetivo(monkeypatch)
    assert (primero.day, primero.hour) == (10, 20)
