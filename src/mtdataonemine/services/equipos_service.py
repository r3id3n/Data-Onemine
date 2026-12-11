# mtdataonemine/services/equipos_service.py
"""
Control del listado de equipos actualizados y ejecucion del proceso externo.

Esta logica vivia dentro de cartir_view.py, mezclada con la construccion de
widgets. Aqui queda aislada, sin dependencias de tkinter, y con tres
garantias que antes no existian:

  - el proceso externo se puede vigilar, cancelar y limitar en tiempo;
  - los archivos .txt se escriben de forma atomica (temporal + reemplazo),
    de modo que una caida a medio camino no deja el listado del turno a
    medias;
  - el acceso a esos archivos esta serializado con un candado compartido
    con el hilo de limpieza programada, que borra los mismos archivos.
"""
from __future__ import annotations

import logging
import os
import signal
import subprocess
import tempfile
import threading
import time
from datetime import datetime

from mtdataonemine.config.env_loader import get_env
from mtdataonemine.utils.cleanup import (
    ARCHIVO_LOCK,
    equipos_completados_path,
    listado_actual_path,
    nightshift_exe_path,
)

log = logging.getLogger("mtdataonemine.services.equipos")

_ES_WIN = os.name == "nt"
_CREATE_NO_WINDOW = 0x08000000 if _ES_WIN else 0
_NUEVO_GRUPO = 0x00000200 if _ES_WIN else 0   # CREATE_NEW_PROCESS_GROUP

_TIMEOUT_POR_DEFECTO = 900          # 15 minutos
_INTERVALO_SONDEO = 0.25            # s entre comprobaciones de cancelacion


class EquiposError(Exception):
    """Error con un mensaje ya redactado para el operador."""


class Cancelado(EquiposError):
    """El operador detuvo el proceso."""


# ------------------------------------------------------------------ util ---
def _limpiar(nombres) -> set[str]:
    """Descarta vacios y espacios: evita los '--' dobles en el archivo."""
    return {n.strip() for n in nombres if n and n.strip()}


def _escribir_atomico(ruta: str, contenido: str) -> None:
    """
    Escribe mediante temporal + os.replace.

    Antes se escribia directamente sobre el archivo: si el proceso moria
    entre el truncado y el volcado, el listado del turno se perdia.
    """
    carpeta = os.path.dirname(ruta) or "."
    os.makedirs(carpeta, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=carpeta, prefix=".tmp_", suffix=".txt")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(contenido)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, ruta)       # atomico en el mismo volumen
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# ------------------------------------------------------- listado actual ----
def leer_listado_actual() -> tuple[str, set[str]]:
    """Devuelve (texto_de_fecha, equipos). Tolera archivo ausente o corto."""
    ruta = listado_actual_path()
    with ARCHIVO_LOCK:
        if not os.path.exists(ruta):
            return "", set()
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                lineas = f.readlines()
        except OSError as e:
            log.warning("No se pudo leer %s: %s", ruta, e)
            return "", set()

    if not lineas:
        return "", set()
    fecha = lineas[0].strip()
    equipos = _limpiar(lineas[1].strip().split("-")) if len(lineas) >= 2 else set()
    return fecha, equipos


def escribir_listado_actual(equipos) -> set[str]:
    """Guarda el listado con la marca de tiempo actual. Devuelve lo guardado."""
    limpios = _limpiar(equipos)
    contenido = (
        f"Ejecutado: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
        + "-".join(sorted(limpios))
    )
    with ARCHIVO_LOCK:
        _escribir_atomico(listado_actual_path(), contenido)
    return limpios


def agregar_equipo(nombre: str) -> set[str]:
    """Añade un equipo al listado sin perder los que ya estaban."""
    if not nombre or not nombre.strip():
        _, actuales = leer_listado_actual()
        return actuales
    with ARCHIVO_LOCK:
        _, actuales = leer_listado_actual()
        actuales.add(nombre.strip())
        return escribir_listado_actual(actuales)


def leer_completados() -> set[str]:
    """
    Equipos que reporto el proceso externo.

    Se toma la ultima linea no vacia del archivo, que es el formato que
    escribe el EXE actual.
    """
    ruta = equipos_completados_path()
    with ARCHIVO_LOCK:
        if not os.path.exists(ruta):
            return set()
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                lineas = [l.strip() for l in f if l.strip()]
        except OSError as e:
            log.warning("No se pudo leer %s: %s", ruta, e)
            return set()
    return _limpiar(lineas[-1].split("-")) if lineas else set()


def calcular_faltantes(actualizados, todos) -> list[str]:
    if not todos:
        return []
    return sorted(set(todos) - _limpiar(actualizados))


# --------------------------------------------------- proceso externo -------
def _timeout() -> int:
    bruto = (get_env("NIGHTSHIFT_TIMEOUT") or "").strip()
    if not bruto:
        return _TIMEOUT_POR_DEFECTO
    try:
        return max(30, int(bruto))
    except ValueError:
        log.warning("NIGHTSHIFT_TIMEOUT inválido (%r); se usa el valor por defecto", bruto)
        return _TIMEOUT_POR_DEFECTO


def ejecutar_actualizacion_equipos(
    cancelar: threading.Event | None = None,
    on_progreso=None,
) -> set[str]:
    """
    Ejecuta el proceso externo y fusiona su resultado con el listado actual.

    Debe llamarse desde un hilo secundario: antes corria en el hilo de la
    interfaz y congelaba la aplicacion hasta que el EXE terminaba.

    cancelar     -- Event que, al activarse, termina el proceso.
    on_progreso  -- callback opcional f(texto) con la salida del proceso.

    Devuelve el listado fusionado. Lanza EquiposError / Cancelado.
    """
    exe = nightshift_exe_path()
    if not os.path.isfile(exe):
        raise EquiposError(
            f"No se encontró el ejecutable de actualización:\n{exe}\n\n"
            "Revise NIGHTSHIFT_EXE en el archivo .env."
        )

    limite = _timeout()
    if on_progreso:
        on_progreso(f"Ejecutando {os.path.basename(exe)}…")

    # La salida va a un archivo temporal en vez de a una tuberia: leer de
    # una tuberia mientras se sondea la cancelacion puede bloquearse cuando
    # el buffer del sistema se llena.
    fd, ruta_salida = tempfile.mkstemp(prefix="nightshift_", suffix=".log")
    os.close(fd)

    inicio = time.monotonic()
    proc = None
    try:
        with open(ruta_salida, "w", encoding="utf-8", errors="replace") as salida:
            try:
                # start_new_session / CREATE_NEW_PROCESS_GROUP: el proceso
                # queda en su propio grupo, para poder detenerlo junto con
                # todos sus hijos y no dejar procesos huerfanos en la red.
                extra = {}
                if _ES_WIN:
                    extra["creationflags"] = _CREATE_NO_WINDOW | _NUEVO_GRUPO
                else:
                    extra["start_new_session"] = True

                proc = subprocess.Popen(
                    [exe],
                    cwd=os.path.dirname(exe) or None,
                    stdin=subprocess.DEVNULL,
                    stdout=salida,
                    stderr=subprocess.STDOUT,
                    **extra,
                )
            except OSError as e:
                raise EquiposError(f"No se pudo iniciar el proceso externo:\n{e}")

            leidos = 0
            while True:
                codigo = proc.poll()

                # Progreso: se informa lo nuevo que haya escrito el proceso.
                if on_progreso:
                    try:
                        with open(ruta_salida, "r", encoding="utf-8", errors="replace") as f:
                            f.seek(leidos)
                            nuevo = f.read()
                            leidos = f.tell()
                        for linea in (l.strip() for l in nuevo.splitlines()):
                            if linea:
                                on_progreso(linea)
                    except OSError:
                        pass

                if codigo is not None:
                    break

                if cancelar is not None and cancelar.is_set():
                    _terminar(proc)
                    raise Cancelado("Actualización cancelada por el operador.")

                if time.monotonic() - inicio > limite:
                    _terminar(proc)
                    raise EquiposError(
                        f"El proceso externo superó el tiempo máximo ({limite} s) "
                        "y fue detenido.\nPuede ajustarlo con NIGHTSHIFT_TIMEOUT en el .env."
                    )

                time.sleep(_INTERVALO_SONDEO)

        if codigo != 0:
            detalle = _ultimas_lineas(ruta_salida)
            raise EquiposError(
                f"El proceso externo terminó con error (código {codigo})."
                + (f"\n\nÚltimas líneas:\n{detalle}" if detalle else "")
            )

    finally:
        try:
            os.unlink(ruta_salida)
        except OSError:
            pass

    # Fusion: lo que ya habia + lo que reporto el proceso.
    if on_progreso:
        on_progreso("Fusionando listado de equipos…")
    with ARCHIVO_LOCK:
        _, existentes = leer_listado_actual()
        nuevos = leer_completados()
        return escribir_listado_actual(existentes | nuevos)


def _terminar(proc: subprocess.Popen) -> None:
    """
    Detiene el proceso Y SUS HIJOS.

    proc.terminate() solo alcanza al proceso lanzado: si el ejecutable abre
    subprocesos (uno por equipo, por ejemplo), estos quedan huerfanos
    corriendo contra la red despues de cancelar.
    """
    if proc.poll() is not None:
        return

    if _ES_WIN:
        # taskkill /T recorre el arbol completo; /F fuerza el cierre.
        try:
            subprocess.run(
                ["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=_CREATE_NO_WINDOW, timeout=10,
            )
        except Exception as e:
            log.warning("taskkill falló (%s); se intenta terminate()", e)
            try:
                proc.terminate()
            except Exception:
                pass
    else:
        for sig in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(os.getpgid(proc.pid), sig)
            except (ProcessLookupError, PermissionError, OSError):
                break
            try:
                proc.wait(timeout=3)
                return
            except subprocess.TimeoutExpired:
                continue

    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        log.warning("El proceso externo no terminó tras solicitar su cierre.")


def _ultimas_lineas(ruta: str, n: int = 8) -> str:
    try:
        with open(ruta, "r", encoding="utf-8", errors="replace") as f:
            lineas = [l.rstrip() for l in f if l.strip()]
    except OSError:
        return ""
    return "\n".join(lineas[-n:])
