from datetime import datetime

import pandas as pd
import pytest

from mtdataonemine.services import cartir_service as cs


class _Reloj(datetime):
    hora = 0

    @classmethod
    def now(cls, tz=None):
        return datetime(2026, 1, 10, cls.hora, 0, tzinfo=tz)


@pytest.mark.parametrize("hora,turno,shift", [
    (0, "B", 23), (7, "B", 23), (8, "A", 22), (19, "A", 22), (20, "B", 23), (23, "B", 23),
])
def test_turno_y_shift_en_los_limites(monkeypatch, hora, turno, shift):
    _Reloj.hora = hora
    monkeypatch.setattr(cs, "datetime", _Reloj)
    assert cs.get_turno_actual() == turno
    assert cs.get_shift_id() == shift


@pytest.mark.xfail(strict=True, reason="BUG: _remote_conn_string no escapa la contrasena; "
                                       "un ';' en REMOTE_SQL_PASSWORD rompe la cadena ODBC "
                                       "(connections._escape_odbc_value si lo hace)")
def test_conn_string_remota_escapa_password(monkeypatch):
    monkeypatch.setenv("REMOTE_SQL_DATABASE", "MTOnemineClient")
    monkeypatch.setenv("REMOTE_SQL_USER", "sa")
    monkeypatch.setenv("REMOTE_SQL_PASSWORD", "ab;c")
    assert "PWD={ab;c};" in cs._remote_conn_string("10.0.0.1")


@pytest.mark.xfail(strict=True, reason="BUG: si faltan REMOTE_SQL_* la cadena queda con "
                                       "'DATABASE=None;UID=None' en vez de avisar")
def test_conn_string_remota_sin_variables(monkeypatch):
    for k in ("REMOTE_SQL_DATABASE", "REMOTE_SQL_USER", "REMOTE_SQL_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    assert "None" not in cs._remote_conn_string("10.0.0.1")


def test_validar_cartirs_df_vacio_no_conecta(monkeypatch):
    def _no_debe_llamarse(*a, **k):
        raise AssertionError("no deberia conectarse con un DataFrame vacio")

    monkeypatch.setattr(cs.pyodbc, "connect", _no_debe_llamarse)
    assert cs.validar_cartirs_remoto("10.0.0.1", pd.DataFrame()).empty


def test_sincronizar_no_inserta_si_falla_el_borrado(monkeypatch):
    llamadas = []
    monkeypatch.setattr(cs, "eliminar_tasks_remoto", lambda ip: False)
    monkeypatch.setattr(cs, "insertar_tasks_remoto", lambda ip: llamadas.append(ip) or True)
    assert cs.sincronizar_tasks("10.0.0.1") is False
    assert llamadas == []


@pytest.mark.xfail(strict=True, reason="BUG: si validar_cartirs_remoto no logra conectar "
                                       "devuelve un DataFrame vacio, que insertar_cartirs_remoto "
                                       "interpreta como 'nada nuevo' y reporta EXITO")
def test_insertar_cartirs_reporta_fallo_si_no_hay_conexion(monkeypatch):
    def _sin_red(*a, **k):
        raise ConnectionError("equipo apagado")

    monkeypatch.setattr(cs.pyodbc, "connect", _sin_red)
    df = pd.DataFrame({"CartirsId": [1], "Name": ["x"], "CartirDate": [None],
                       "CreatedAt": [None], "UpdatedAt": [None]})
    assert cs.insertar_cartirs_remoto("10.0.0.1", df) is False
