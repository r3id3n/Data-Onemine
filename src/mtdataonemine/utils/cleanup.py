from __future__ import annotations
import os
import time
import threading
import logging
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

_CL_TZ = ZoneInfo("America/Santiago")

# Candado compartido para los .txt de control de equipos. La limpieza
# programada corre en su propio hilo y borra los mismos archivos que la
# interfaz escribe: sin esto, un borrado podia caer justo en medio de una
# escritura y dejar el listado del turno a medias.
ARCHIVO_LOCK = threading.RLock()

def app_data_dir() -> str:
    """
    Carpeta donde la app deja los .txt de control de equipos.
    Configurable con APP_DATA_DIR en el .env; si no esta definida se usa
    <Escritorio del usuario actual>\\app, en vez de una ruta fija de otro equipo.
    """
    env_dir = os.getenv("APP_DATA_DIR")
    if env_dir:
        return os.path.expandvars(os.path.expanduser(env_dir.strip()))
    return os.path.join(os.path.expanduser("~"), "Desktop", "app")


def listado_actual_path() -> str:
    return os.path.join(app_data_dir(), "listado_actual.txt")


def equipos_completados_path() -> str:
    return os.path.join(app_data_dir(), "equipos_completados.txt")


def nightshift_exe_path() -> str:
    """Ejecutable externo de turno noche (NIGHTSHIFT_EXE en .env)."""
    env_exe = os.getenv("NIGHTSHIFT_EXE")
    if env_exe:
        return os.path.expandvars(os.path.expanduser(env_exe.strip()))
    return os.path.join(app_data_dir(), "CARTIR_NightShift.exe")


def default_log_paths() -> list[str]:
    return [listado_actual_path(), equipos_completados_path()]


def _safe_remove(path: str):
    try:
        with ARCHIVO_LOCK:
            if not os.path.exists(path):
                logging.info(f"[cleanup] No existe: {path}")
                return
            os.remove(path)
        logging.info(f"[cleanup] Eliminado: {path}")
    except Exception as e:
        logging.error(f"[cleanup] Error al eliminar {path}: {e}")

def _next_run_time(hour: int, minute: int = 0) -> datetime:
    now = datetime.now(_CL_TZ)
    candidate = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if candidate <= now:
        candidate += timedelta(days=1)
    return candidate

def _sleep_until(dt: datetime):
    # dormir en tramos para poder salir limpio si se necesitara
    while True:
        now = datetime.now(_CL_TZ)
        remaining = (dt - now).total_seconds()
        if remaining <= 0:
            break
        time.sleep(min(remaining, 30))  # 30s para no “martillar” el CPU

def _run_cleanup_loop(paths: list[str], hours: tuple[int, int] = (8, 20)):
    """
    Bucle infinito que:
    - Programa el próximo evento a las HH:00 (con TZ CL).
    - A esa hora, borra todos los paths indicados.
    - Repite para el próximo disparo.
    """
    # Pre-run-run
    now = datetime.now(_CL_TZ)
    if now.minute == 0 and now.hour in hours:
        for p in paths:
            _safe_remove(p)

    idx = 0  # alternar 8 ↔ 20
    while True:
        target_hour = hours[idx % len(hours)]
        idx += 1
        target_dt = _next_run_time(target_hour, 0)
        _sleep_until(target_dt)
        # Ejecutar borrado
        ts = datetime.now(_CL_TZ).strftime("%Y-%m-%d %H:%M:%S %z")
        logging.info(f"[cleanup] Ejecutando limpieza programada ({ts})")
        for p in paths:
            _safe_remove(p)

def start_daily_log_reset(paths: list[str] | None = None, hours: tuple[int, int] = (8, 20)) -> threading.Thread:
    """
    Lanza el hilo daemon que borra `paths` cada día a las HH:00 indicadas.
    Devuelve el hilo, por si quieres guardarlo.
    """
    if not paths:
        paths = default_log_paths()
    t = threading.Thread(target=_run_cleanup_loop, args=(paths, hours), daemon=True)
    t.start()
    return t
