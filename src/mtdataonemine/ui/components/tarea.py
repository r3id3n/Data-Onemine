# mtdataonemine/ui/components/tarea.py
"""
Ejecucion de trabajo lento fuera del hilo de la interfaz.

Tkinter tiene un solo hilo: cualquier consulta a la base, llamada de red o
proceso externo que se ejecute dentro de un command() bloquea el mainloop,
la ventana deja de repintarse y Windows la marca como "No responde".

El patron es siempre el mismo:
    1. bloquear los controles y mostrar que hay algo en curso,
    2. ejecutar el trabajo en un hilo secundario,
    3. devolver el resultado al hilo de Tk con widget.after(),
       que es la UNICA forma segura de tocar widgets desde otro hilo.

Uso:
    tarea.ejecutar(
        widget,
        trabajo=lambda: consulta_lenta(...),
        al_terminar=lambda resultado, error: ...,
        controles=[boton_a, boton_b],
        estado=estado_var,
        progreso=barra,
    )
"""
from __future__ import annotations

import threading
import traceback
from typing import Callable

import customtkinter as ctk


class TareaEnCurso:
    """Mando de una tarea lanzada: permite pedir su cancelacion."""

    def __init__(self, cancelar: threading.Event, hilo: threading.Thread):
        self.cancelar_evt = cancelar
        self.hilo = hilo

    def cancelar(self) -> None:
        self.cancelar_evt.set()

    def viva(self) -> bool:
        return self.hilo.is_alive()


def ejecutar(
    widget,
    trabajo: Callable,
    al_terminar: Callable[[object, BaseException | None], None] | None = None,
    *,
    controles=(),
    estado: ctk.StringVar | None = None,
    progreso: ctk.CTkProgressBar | None = None,
    texto_ocupado: str = "Procesando…",
    texto_libre: str = "",
    pasar_cancelacion: bool = False,
) -> TareaEnCurso:
    """
    Lanza `trabajo` en un hilo y entrega el resultado en el hilo de Tk.

    trabajo             -- funcion sin argumentos; si pasar_cancelacion es
                           True recibe el threading.Event de cancelacion.
    al_terminar         -- f(resultado, error); se ejecuta en el hilo de Tk.
                           Exactamente uno de los dos vendra en None.
    controles           -- widgets que se deshabilitan mientras dura.
                           Evita el doble clic: sin esto los clics se
                           encolan y se ejecutan al liberarse el mainloop.
    estado / progreso   -- indicadores opcionales.
    """
    evento = threading.Event()

    for c in controles:
        try:
            c.configure(state="disabled")
        except Exception:
            pass
    if estado is not None:
        estado.set(texto_ocupado)
    if progreso is not None:
        try:
            progreso.grid()
        except Exception:
            pass
        progreso.configure(mode="indeterminate")
        progreso.start()

    def _finalizar(resultado, error):
        for c in controles:
            try:
                c.configure(state="normal")
            except Exception:
                pass
        if progreso is not None:
            try:
                progreso.stop()
                progreso.grid_remove()
            except Exception:
                pass
        if estado is not None:
            estado.set(texto_libre)
        if al_terminar is not None:
            al_terminar(resultado, error)

    def _correr():
        resultado, error = None, None
        try:
            resultado = trabajo(evento) if pasar_cancelacion else trabajo()
        except BaseException as e:                 # noqa: BLE001 - se reenvia tal cual
            error = e
            traceback.print_exc()
        try:
            widget.after(0, _finalizar, resultado, error)
        except Exception:
            # La ventana se cerro mientras la tarea corria: nada que hacer.
            pass

    hilo = threading.Thread(target=_correr, daemon=True)
    hilo.start()
    return TareaEnCurso(evento, hilo)


def informar(widget, estado: ctk.StringVar | None, texto: str) -> None:
    """
    Actualiza una etiqueta de estado DESDE UN HILO SECUNDARIO.

    Nunca se debe tocar un widget directamente fuera del hilo de Tk; este
    helper reenvia la actualizacion con after().
    """
    if estado is None:
        return
    try:
        widget.after(0, estado.set, texto)
    except Exception:
        pass
