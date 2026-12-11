# mtdataonemine/services/equipos_manuales.py
"""
Nombres de equipo que NO estan en MTOnemineServer.Machine.

Algunos MachineId del log de componentes no tienen equipo en el servidor y
salian todos como "Sin Maquina Asignada". La correspondencia se mantenia a
mano dentro de la consulta, en un CTE con VALUES; eso obliga a recompilar la
aplicacion cada vez que entra un equipo nuevo.

Aqui la lista vive en un archivo JSON editable:

    {"1": "CE001", "5008": "CE008", ...}

Ruta: variable EQUIPOS_MANUALES del .env; si no esta, <APP_DATA_DIR>/
equipos_manuales.json. Si el archivo no existe se usa la lista incorporada,
de modo que la aplicacion funciona igual recien instalada.

REGLA: es un RESPALDO, nunca un reemplazo. Si MTOnemineServer conoce ese
MachineId, manda el nombre del servidor. Los ids 1..7 existen en ambos lados
y significan equipos distintos.
"""
from __future__ import annotations

import json
import logging
import os
import re
from typing import Dict

from mtdataonemine.config.env_loader import get_env
from mtdataonemine.utils.cleanup import app_data_dir

log = logging.getLogger("mtdataonemine.services.equipos_manuales")

NOMBRE_ARCHIVO = "equipos_manuales.json"

# Lista incorporada: la misma que estaba en el CTE de la consulta.
POR_DEFECTO: Dict[int, str] = {
    1: "CE001", 2: "CE002", 3: "CE003", 4: "CE004", 5: "CE005",
    6: "CE006", 7: "CE007",
    5008: "CE008", 5009: "CE009", 5010: "CE010", 5011: "CE011",
    5012: "CE012", 5013: "CE013", 5014: "CE014", 5015: "CE015",
    5016: "CE016", 5017: "CE017", 5018: "CE018", 5019: "CE019",
    5020: "CE020",
}

_RE_NOMBRE = re.compile(r"^[A-Za-z0-9 _\-\.]{1,64}$")

_cache: Dict[int, str] | None = None


def ruta_archivo() -> str:
    configurada = (get_env("EQUIPOS_MANUALES") or "").strip()
    if configurada:
        return os.path.expandvars(os.path.expanduser(configurada))
    return os.path.join(app_data_dir(), NOMBRE_ARCHIVO)


def _normalizar(bruto: dict) -> Dict[int, str]:
    """
    Convierte el JSON a {int: str}, descartando entradas invalidas.

    Un id repetido o un nombre con caracteres raros se ignora con aviso, en
    vez de tumbar la carga entera o duplicar filas mas adelante.
    """
    salida: Dict[int, str] = {}
    for clave, valor in (bruto or {}).items():
        try:
            mid = int(clave)
        except (TypeError, ValueError):
            log.warning("equipos manuales: id no numérico %r, se omite", clave)
            continue
        nombre = str(valor or "").strip()
        if not _RE_NOMBRE.match(nombre):
            log.warning("equipos manuales: nombre inválido %r para el id %s", valor, mid)
            continue
        if mid in salida:
            log.warning("equipos manuales: id %s repetido, se conserva %r", mid, salida[mid])
            continue
        salida[mid] = nombre
    return salida


def cargar(forzar: bool = False) -> Dict[int, str]:
    """Devuelve el mapeo id -> nombre. Cachea salvo que se pida recargar."""
    global _cache
    if _cache is not None and not forzar:
        return _cache

    ruta = ruta_archivo()
    try:
        if os.path.isfile(ruta):
            with open(ruta, "r", encoding="utf-8") as f:
                datos = _normalizar(json.load(f))
            if datos:
                log.info("Equipos manuales: %d desde %s", len(datos), ruta)
                _cache = datos
                return _cache
            log.warning("Equipos manuales: %s no tiene entradas válidas", ruta)
        else:
            log.info("Equipos manuales: no existe %s; se usa la lista incorporada", ruta)
    except Exception as e:
        log.error("Equipos manuales: error al leer %s (%s); se usa la incorporada", ruta, e)

    _cache = dict(POR_DEFECTO)
    return _cache


def recargar() -> Dict[int, str]:
    return cargar(forzar=True)


def crear_plantilla(destino: str | None = None) -> str:
    """Escribe el archivo con la lista incorporada, para poder editarlo."""
    ruta = destino or ruta_archivo()
    os.makedirs(os.path.dirname(ruta) or ".", exist_ok=True)
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({str(k): v for k, v in sorted(POR_DEFECTO.items())},
                  f, indent=2, ensure_ascii=False)
    return ruta
