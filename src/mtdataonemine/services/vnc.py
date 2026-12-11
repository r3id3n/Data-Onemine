# mtdataonemine/services/vnc.py
"""
Lanzamiento del visor VNC.

Antes se automatizaba la interfaz del visor con pyautogui: se abria el
programa, se esperaban ventanas por su titulo en ingles y se tecleaban la IP
y la contrasena. Eso dependia de los tiempos de Windows y, sobre todo,
escribia la contrasena en la ventana que tuviera el foco en ese momento.

Ahora se invoca el visor con sus argumentos de linea de comandos: una sola
llamada, sin esperas, sin depender del idioma del sistema y sin teclear nada
en ninguna ventana.

Este modulo no muestra dialogos: lanza VncError y la vista decide como
informarlo.
"""
from __future__ import annotations

import ipaddress
import logging
import os
import platform
import re
import shutil
import subprocess

from mtdataonemine.config.env_loader import get_env

log = logging.getLogger("mtdataonemine.services.vnc")

_ES_WIN = platform.system().lower().startswith("win")
_CREATE_NO_WINDOW = 0x08000000 if _ES_WIN else 0
_DETACHED = 0x00000008 if _ES_WIN else 0

# Plantilla de argumentos. Se deja configurable porque cada visor usa su
# propia sintaxis: si tu version de TightVNC espera otros parametros, se
# cambia VNC_ARGS en el .env sin tocar el codigo.
#   TightVNC 2.x : -host={host} -port={port} -password={password}
#   alternativa  : {host}::{port} -password={password}
# Verificable en el equipo con:  tvnviewer.exe -help
_ARGS_POR_DEFECTO = "-host={host} -port={port} -password={password}"

_RUTAS_HABITUALES = (
    r"C:\Program Files\TightVNC\tvnviewer.exe",
    r"C:\Program Files (x86)\TightVNC\tvnviewer.exe",
)

# Nombre de host valido (por si algun equipo se identifica por nombre y no por IP).
_RE_HOST = re.compile(r"^[A-Za-z0-9]([A-Za-z0-9\-\.]{0,251}[A-Za-z0-9])?$")


class VncError(Exception):
    """Error al preparar o lanzar la conexion VNC."""


# --------------------------------------------------------------- validacion --
def validar_host(valor: str | None) -> str:
    """
    Devuelve el host normalizado o lanza VncError.

    Se valida de verdad en vez de solo quitar espacios: antes, cualquier texto
    acababa tecleado dentro del cuadro de dialogo del visor.
    """
    host = (valor or "").strip().replace(" ", "")
    if not host:
        raise VncError("No hay ningún equipo seleccionado.")

    try:
        return str(ipaddress.ip_address(host))
    except ValueError:
        pass

    # Si solo tiene digitos y puntos era una IP, no un nombre de equipo:
    # "192.168.1.999" es un hostname valido para el RFC, pero aqui siempre
    # significa que alguien escribio mal la direccion.
    if all(c.isdigit() or c == "." for c in host):
        raise VncError(f"Dirección IP inválida: {valor!r}")

    if _RE_HOST.match(host):
        return host

    raise VncError(f"Dirección de equipo inválida: {valor!r}")


def _puerto() -> int:
    bruto = (get_env("VNC_PORT") or "5900").strip()
    try:
        p = int(bruto)
    except ValueError:
        raise VncError(f"VNC_PORT no es un número válido: {bruto!r}")
    if not (1 <= p <= 65535):
        raise VncError(f"VNC_PORT fuera de rango: {p}")
    return p


def resolver_visor() -> str:
    """Ubica el ejecutable del visor: .env, luego PATH, luego rutas conocidas."""
    configurado = (get_env("VNC_EXE") or "").strip().strip('"')
    if configurado:
        if os.path.isfile(configurado):
            return configurado
        raise VncError(f"No se encontró el visor VNC en la ruta configurada:\n{configurado}")

    encontrado = shutil.which("tvnviewer") or shutil.which("tvnviewer.exe")
    if encontrado:
        return encontrado

    for ruta in _RUTAS_HABITUALES:
        if os.path.isfile(ruta):
            return ruta

    raise VncError(
        "No se encontró el visor de TightVNC.\n"
        "Indique su ubicación en la variable VNC_EXE del archivo .env."
    )


def construir_argumentos(host: str, port: int, password: str) -> list[str]:
    plantilla = (get_env("VNC_ARGS") or _ARGS_POR_DEFECTO).strip()
    try:
        texto = plantilla.format(host=host, port=port, password=password)
    except KeyError as e:
        raise VncError(f"VNC_ARGS contiene un campo desconocido: {e}")
    return texto.split()


def _enmascarar(args: list[str], password: str) -> str:
    """Version del comando apta para el log, sin la contrasena."""
    if not password:
        return " ".join(args)
    return " ".join(a.replace(password, "***") for a in args)


# ------------------------------------------------------------------ lanzar --
def conectar_vnc(ip: str | None, verificar_alcance: bool = True) -> subprocess.Popen:
    """
    Abre el visor VNC contra el equipo indicado.

    No bloquea ni espera: devuelve el proceso lanzado. Debe llamarse fuera del
    hilo de la interfaz si verificar_alcance es True (hace un ping de ~1 s).

    Lanza VncError con un mensaje ya redactado para el operador.
    """
    host = validar_host(ip)
    port = _puerto()
    visor = resolver_visor()
    password = get_env("VNC_PASSWORD") or ""

    if not password:
        log.warning("VNC_PASSWORD no está definido; el visor pedirá la contraseña.")

    if verificar_alcance:
        # Un ping previo evita que el operador se quede mirando un visor
        # colgado cuando el equipo simplemente no está en red.
        from mtdataonemine.services.network import ping_once

        alcanzable, _ = ping_once(host, timeout_sec=1.2)
        if not alcanzable:
            raise VncError(
                f"El equipo {host} no responde a ping.\n"
                "Verifique que esté encendido y conectado a la red."
            )

    args = [visor] + construir_argumentos(host, port, password)
    log.info("Lanzando visor VNC: %s", _enmascarar(args, password))

    try:
        proc = subprocess.Popen(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=_CREATE_NO_WINDOW | _DETACHED,
            close_fds=True,
        )
    except FileNotFoundError:
        raise VncError(f"No se pudo ejecutar el visor:\n{visor}")
    except OSError as e:
        raise VncError(f"No se pudo iniciar el visor VNC: {e}")

    # Si el visor muere de inmediato, casi siempre es por argumentos que esa
    # version no entiende: conviene decirlo en vez de dejarlo en silencio.
    try:
        codigo = proc.wait(timeout=0.8)
    except subprocess.TimeoutExpired:
        return proc   # sigue vivo: conexion en curso

    if codigo != 0:
        raise VncError(
            f"El visor VNC se cerró de inmediato (código {codigo}).\n"
            "Es probable que esta versión use otros parámetros: ajuste "
            "VNC_ARGS en el .env (ver 'tvnviewer.exe -help')."
        )
    return proc


# Nombre anterior, para no romper llamadas existentes.
conectar_tightvnc = conectar_vnc
