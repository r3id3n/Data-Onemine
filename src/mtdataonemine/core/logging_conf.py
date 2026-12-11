# mtdataonemine/core/logging_conf.py
"""
Configuracion de logging.

El .env define LOG_FILE y LOG_LEVEL desde el principio, pero nadie los usaba:
logging solo escribia a consola, que en el ejecutable con --noconsole no
existe. Los errores de produccion se perdian.
"""
from __future__ import annotations

import logging
import os
import sys
from logging.handlers import RotatingFileHandler

from mtdataonemine.config.env_loader import get_env

_FORMATO = "%(asctime)s %(levelname)-7s %(name)s | %(message)s"
_MAX_BYTES = 2 * 1024 * 1024      # 2 MB por archivo
_COPIAS = 3

_configurado = False


def ruta_log() -> str:
    """Archivo de log: LOG_FILE del .env, o uno junto al ejecutable."""
    configurado = (get_env("LOG_FILE") or "").strip()
    if configurado:
        return os.path.expandvars(os.path.expanduser(configurado))
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.join(os.path.expanduser("~"), "Desktop", "app")
    return os.path.join(base, "mtdataonemine.log")


def configurar(verbose_consola: bool = True) -> str | None:
    """
    Deja el logging escribiendo a archivo con rotacion. Devuelve la ruta.

    Es idempotente: llamarla dos veces no duplica los mensajes.
    """
    global _configurado
    if _configurado:
        return ruta_log()

    nivel = getattr(logging, (get_env("LOG_LEVEL") or "INFO").upper(), logging.INFO)
    root = logging.getLogger()
    root.setLevel(nivel)

    # basicConfig pudo haber dejado un handler de consola: se limpia.
    for h in list(root.handlers):
        root.removeHandler(h)

    destino = None
    try:
        ruta = ruta_log()
        os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
        fh = RotatingFileHandler(ruta, maxBytes=_MAX_BYTES, backupCount=_COPIAS,
                                 encoding="utf-8")
        fh.setFormatter(logging.Formatter(_FORMATO))
        root.addHandler(fh)
        destino = ruta
    except Exception as e:
        print(f"[logging] No se pudo abrir el archivo de log: {e}")

    if verbose_consola and not getattr(sys, "frozen", False):
        ch = logging.StreamHandler()
        ch.setFormatter(logging.Formatter(_FORMATO))
        root.addHandler(ch)

    _configurado = True
    return destino
