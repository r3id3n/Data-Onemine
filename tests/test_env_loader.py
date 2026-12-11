from mtdataonemine.config import env_loader as env


def test_get_env_quita_espacios(monkeypatch):
    monkeypatch.setenv("X_TEST", "  valor  ")
    assert env.get_env("X_TEST") == "valor"


def test_get_env_sin_strip(monkeypatch):
    monkeypatch.setenv("X_TEST", "  valor  ")
    assert env.get_env("X_TEST", strip_space=False) == "  valor  "


def test_get_env_default(monkeypatch):
    monkeypatch.delenv("X_NO_EXISTE", raising=False)
    assert env.get_env("X_NO_EXISTE", "def") == "def"


def test_faltantes_detecta_vacios_y_espacios(monkeypatch):
    monkeypatch.setenv("A_OK", "x")
    monkeypatch.setenv("B_ESPACIOS", "   ")
    monkeypatch.delenv("C_NO", raising=False)
    assert env.faltantes(["A_OK", "B_ESPACIOS", "C_NO"]) == ["B_ESPACIOS", "C_NO"]


def test_debug_dump_nunca_muestra_secretos(monkeypatch):
    monkeypatch.setenv("SQL_PASSWORD", "superSecreta123")
    monkeypatch.setenv("VNC_PASSWORD", "otraClave")
    monkeypatch.setenv("SQL_SERVER", "10.0.0.1")
    out = env.debug_dump(["SQL_PASSWORD", "VNC_PASSWORD", "SQL_SERVER"])
    assert "superSecreta123" not in out
    assert "otraClave" not in out
    assert "SQL_PASSWORD=<SET>" in out
    assert "10.0.0.1" in out


def test_cargar_env_en_cp1252(tmp_path, monkeypatch):
    """Un .env guardado con el Bloc de notas (cp1252) debe cargarse igual."""
    monkeypatch.delenv("X_ACENTO", raising=False)
    archivo = tmp_path / ".env"
    archivo.write_bytes("X_ACENTO=Peñalolén\n".encode("cp1252"))
    assert env._cargar(archivo) is True
    assert env.get_env("X_ACENTO") == "Peñalolén"
