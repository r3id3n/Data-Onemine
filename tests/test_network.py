import subprocess

import pytest

from mtdataonemine.services import network


def _fake_run(stdout, rc=0):
    def run(*a, **k):
        return subprocess.CompletedProcess(a, rc, stdout=stdout, stderr="")
    return run


def test_ping_once_ingles(monkeypatch):
    monkeypatch.setattr(network.subprocess, "run",
                        _fake_run("Reply from 10.0.0.1: bytes=32 time=12ms TTL=128"))
    assert network.ping_once("10.0.0.1") == (True, 12.0)


def test_ping_once_falla(monkeypatch):
    monkeypatch.setattr(network.subprocess, "run", _fake_run("", rc=1))
    assert network.ping_once("10.0.0.1") == (False, None)


def test_ping_once_timeout(monkeypatch):
    def run(*a, **k):
        raise subprocess.TimeoutExpired("ping", 1)
    monkeypatch.setattr(network.subprocess, "run", run)
    assert network.ping_once("10.0.0.1") == (False, None)


@pytest.mark.xfail(strict=True, reason="BUG: la regex no reconoce 'tiempo=' del Windows en "
                                       "espanol; la latencia sale siempre None")
def test_ping_once_windows_espanol(monkeypatch):
    monkeypatch.setattr(network.subprocess, "run",
                        _fake_run("Respuesta desde 10.0.0.1: bytes=32 tiempo=12ms TTL=128"))
    assert network.ping_once("10.0.0.1") == (True, 12.0)


@pytest.mark.xfail(strict=True, reason="BUG: 'tiempo<1m' (LAN rapida, Windows en espanol) "
                                       "no se reconoce")
def test_ping_once_windows_espanol_menor_1ms(monkeypatch):
    monkeypatch.setattr(network.subprocess, "run",
                        _fake_run("Respuesta desde 10.0.0.1: bytes=32 tiempo<1m TTL=128"))
    ok, lat = network.ping_once("10.0.0.1")
    assert ok and lat is not None
