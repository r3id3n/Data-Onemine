import pytest

from mtdataonemine.db import connections as cn


@pytest.mark.parametrize("entrada,esperado", [
    (None, ""),
    ("", ""),
    ("simple", "simple"),
    ("con;punto", "{con;punto}"),
    ("lla}ve", "{lla}}ve}"),
])
def test_escape_odbc_value(entrada, esperado):
    assert cn._escape_odbc_value(entrada) == esperado


def test_build_odbc_quita_espacios_y_escapa_pwd():
    s = cn._build_odbc(" 10.0.0.5 ", 1433, "DB", "sa", "a;b")
    assert "SERVER=10.0.0.5,1433;" in s
    assert "PWD={a;b};" in s


def test_odbc_local_falla_si_faltan_variables(monkeypatch):
    for k in ("SQL_SERVER", "SQL_DATABASE", "SQL_USER"):
        monkeypatch.setenv(k, "")
    with pytest.raises(RuntimeError, match="LOCAL"):
        cn.get_raw_odbc_local()


def test_odbc_remoto_usa_ip_explicita(monkeypatch):
    monkeypatch.setenv("REMOTE_SQL_SERVER", "1.1.1.1")
    monkeypatch.setenv("REMOTE_SQL_DATABASE", "MTOnemineClient")
    monkeypatch.setenv("REMOTE_SQL_USER", "sa")
    monkeypatch.setenv("REMOTE_SQL_PASSWORD", "x")
    assert "SERVER=10.9.8.7,1433;" in cn.get_raw_odbc_remote("10.9.8.7")


@pytest.mark.xfail(strict=True, reason="MEJORA: SQL_PORT no numerico lanza un ValueError "
                                       "crudo (int()) sin decir que variable falla")
def test_sql_port_invalido_da_mensaje_claro(monkeypatch):
    monkeypatch.setenv("SQL_SERVER", "srv")
    monkeypatch.setenv("SQL_DATABASE", "db")
    monkeypatch.setenv("SQL_USER", "u")
    monkeypatch.setenv("SQL_PORT", "14 33x")
    with pytest.raises(RuntimeError, match="SQL_PORT"):
        cn.get_raw_odbc_local()
