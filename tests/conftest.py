"""
Configuracion comun de los tests.

Convencion usada en esta carpeta:
  - Un test normal documenta un comportamiento que HOY funciona y que no
    debe romperse (regresion).
  - Un test marcado con @pytest.mark.xfail(strict=True, reason="BUG: ...")
    o reason="MEJORA: ..." documenta una falla conocida. Hoy falla a
    proposito; cuando se corrija el codigo pasara, pytest lo marcara como
    XPASS (error, por strict=True) y bastara con quitar el marcador.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parents[1] / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))


@pytest.fixture
def app_dir(tmp_path, monkeypatch):
    """Redirige APP_DATA_DIR a una carpeta temporal (no toca el Escritorio)."""
    monkeypatch.setenv("APP_DATA_DIR", str(tmp_path))
    return tmp_path
