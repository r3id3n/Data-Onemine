import pytest

from mtdataonemine.services import vnc


@pytest.mark.parametrize("entrada,esperado", [
    ("10.0.0.5", "10.0.0.5"),
    (" 10.0.0.5 ", "10.0.0.5"),
    ("equipo-01", "equipo-01"),
])
def test_validar_host_ok(entrada, esperado):
    assert vnc.validar_host(entrada) == esperado


@pytest.mark.parametrize("malo", [None, "", "192.168.1.999", "10.0.0", "-equipo", "a;b", "x" * 300])
def test_validar_host_rechaza(malo):
    with pytest.raises(vnc.VncError):
        vnc.validar_host(malo)


@pytest.mark.parametrize("valor,ok", [("5900", True), ("0", False), ("70000", False), ("abc", False)])
def test_puerto(monkeypatch, valor, ok):
    monkeypatch.setenv("VNC_PORT", valor)
    if ok:
        assert vnc._puerto() == int(valor)
    else:
        with pytest.raises(vnc.VncError):
            vnc._puerto()


def test_argumentos_por_defecto(monkeypatch):
    monkeypatch.delenv("VNC_ARGS", raising=False)
    assert vnc.construir_argumentos("10.0.0.1", 5900, "clave") == [
        "-host=10.0.0.1", "-port=5900", "-password=clave"]


def test_vnc_args_campo_desconocido(monkeypatch):
    monkeypatch.setenv("VNC_ARGS", "-host={host} -user={usuario}")
    with pytest.raises(vnc.VncError, match="campo desconocido"):
        vnc.construir_argumentos("10.0.0.1", 5900, "x")


def test_enmascarar_oculta_password():
    assert "s3cret" not in vnc._enmascarar(["viewer", "-password=s3cret"], "s3cret")


def test_vnc_exe_configurado_inexistente(monkeypatch, tmp_path):
    monkeypatch.setenv("VNC_EXE", str(tmp_path / "nada.exe"))
    with pytest.raises(vnc.VncError, match="ruta configurada"):
        vnc.resolver_visor()


def test_conectar_no_lanza_visor_si_no_hay_ping(monkeypatch, tmp_path):
    exe = tmp_path / "tvnviewer.exe"
    exe.write_text("")
    monkeypatch.setenv("VNC_EXE", str(exe))
    from mtdataonemine.services import network
    monkeypatch.setattr(network, "ping_once", lambda *a, **k: (False, None))
    monkeypatch.setattr(vnc.subprocess, "Popen",
                        lambda *a, **k: pytest.fail("no deberia lanzar el visor"))
    with pytest.raises(vnc.VncError, match="no responde"):
        vnc.conectar_vnc("10.0.0.1")


@pytest.mark.xfail(strict=True, reason="BUG: una contrasena VNC con espacios se parte en "
                                       "varios argumentos por el .split()")
def test_password_con_espacio(monkeypatch):
    monkeypatch.delenv("VNC_ARGS", raising=False)
    assert "-password=mi clave" in vnc.construir_argumentos("10.0.0.1", 5900, "mi clave")


@pytest.mark.xfail(strict=True, reason="MEJORA: VNC_ARGS con '{}' posicional lanza IndexError "
                                       "sin capturar en vez de VncError")
def test_vnc_args_posicional(monkeypatch):
    monkeypatch.setenv("VNC_ARGS", "-host={}")
    with pytest.raises(vnc.VncError):
        vnc.construir_argumentos("10.0.0.1", 5900, "x")
