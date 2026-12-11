from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Iterable, List, Optional, Tuple

from dotenv import load_dotenv, find_dotenv

# Codificaciones que se prueban, en orden. Un .env guardado desde el Bloc de
# notas en un Windows en espanol puede quedar en cp1252 y romper la lectura
# UTF-8; antes eso hacia que NINGUNA variable se cargara, en silencio.
_CODIFICACIONES = ("utf-8-sig", "utf-8", "cp1252", "latin-1")

# Diagnostico del ultimo intento de carga: que rutas se probaron y por que
# se descartaron. main.py lo vuelca al log una vez que este esta configurado.
_diagnostico: List[str] = []
_ruta_cargada: Optional[Path] = None
_loaded = False


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False)) and hasattr(sys, "_MEIPASS")


def _candidates() -> Iterable[Tuple[str, Path]]:
    """
    Rutas donde buscar el .env, de mayor a menor prioridad.

    La raiz del proyecto (parents[3]) FALTABA: al ejecutar desde codigo, el
    .env de la raiz solo se encontraba si la carpeta actual coincidia con
    ella. Lanzando la aplicacion desde un acceso directo o desde el IDE con
    otro directorio de trabajo, no se cargaba nada.
    """
    aqui = Path(__file__).resolve()

    if _is_frozen():
        yield ("junto al ejecutable", Path(sys.executable).parent / ".env")

    yield ("raíz del proyecto", aqui.parents[3] / ".env")   # <proyecto>/.env
    yield ("carpeta src", aqui.parents[2] / ".env")         # <proyecto>/src/.env
    yield ("paquete", aqui.parents[1] / ".env")             # src/mtdataonemine/.env
    yield ("carpeta actual", Path.cwd() / ".env")

    encontrado = find_dotenv(usecwd=True)
    if encontrado:
        yield ("búsqueda ascendente", Path(encontrado))


def _cargar(cand: Path) -> bool:
    """Intenta cargar un .env probando varias codificaciones."""
    for enc in _CODIFICACIONES:
        try:
            if load_dotenv(cand, override=False, encoding=enc):
                if enc not in ("utf-8", "utf-8-sig"):
                    _diagnostico.append(
                        f"AVISO: {cand} se leyó como {enc}; conviene guardarlo en UTF-8."
                    )
                return True
            # Archivo legible pero sin ninguna clave util.
            _diagnostico.append(f"{cand}: se leyó pero no contiene variables.")
            return False
        except UnicodeDecodeError:
            continue
        except Exception as e:
            _diagnostico.append(f"{cand}: error al leer ({e}).")
            return False
    _diagnostico.append(
        f"{cand}: no se pudo decodificar con ninguna codificación conocida."
    )
    return False


def load_env_once(verbose: bool = False) -> Optional[Path]:
    """Carga el primer .env utilizable. Idempotente."""
    global _loaded, _ruta_cargada
    if _loaded:
        return _ruta_cargada

    _diagnostico.clear()
    for etiqueta, cand in _candidates():
        try:
            if not cand.exists():
                _diagnostico.append(f"no existe  [{etiqueta}] {cand}")
                continue
        except Exception as e:
            _diagnostico.append(f"no accesible [{etiqueta}] {cand}: {e}")
            continue

        if _cargar(cand):
            _loaded = True
            _ruta_cargada = cand
            _diagnostico.append(f"CARGADO    [{etiqueta}] {cand}")
            if verbose:
                print(f"[env_loader] .env: {cand}")
            return cand

    _diagnostico.append("No se encontró ningún .env utilizable.")
    if verbose:
        print("[env_loader] .env no encontrado")
    return None


def diagnostico() -> List[str]:
    """Bitácora del último intento de carga, para volcarla al log."""
    return list(_diagnostico)


def ruta_cargada() -> Optional[Path]:
    return _ruta_cargada


def get_env(key: str, default: Optional[str] = None, strip_space: bool = True) -> Optional[str]:
    val = os.getenv(key, default)
    return val.strip() if (strip_space and isinstance(val, str)) else val


_SECRET_HINTS = ("PASSWORD", "PWD", "SECRET", "TOKEN", "KEY")


def _is_secret(key: str) -> bool:
    up = key.upper()
    return any(h in up for h in _SECRET_HINTS)


def debug_dump(keys: Iterable[str]) -> str:
    """
    Diagnostico de entorno. NUNCA imprime el valor de una variable sensible:
    para contrasenas solo indica <SET>/<MISSING>, y para el resto muestra el
    valor porque es informacion de conexion no secreta (host, puerto, base).
    """
    lines = []
    for k in keys:
        val = os.getenv(k)
        if not val:
            lines.append(f"{k}=<MISSING>")
        elif _is_secret(k):
            lines.append(f"{k}=<SET>")
        else:
            lines.append(f"{k}=<SET> {val!r}")
    return "\n".join(lines)


def faltantes(claves: Iterable[str]) -> List[str]:
    """Claves obligatorias que no tienen valor."""
    return [k for k in claves if not (os.getenv(k) or "").strip()]
