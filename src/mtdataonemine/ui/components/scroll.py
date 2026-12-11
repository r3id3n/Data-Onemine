# mtdataonemine/ui/components/scroll.py
"""
Area con scroll vertical que se comporta de las dos formas necesarias:

  - Si el contenido CABE en el espacio disponible, se estira para ocuparlo
    (las tablas siguen creciendo con la ventana, como antes).
  - Si NO cabe, aparece la barra de scroll y todo el contenido queda
    alcanzable en vez de quedar cortado fuera de pantalla.

customtkinter trae CTkScrollableFrame, pero siempre deja el contenido a su
alto natural, por lo que las tablas dejarian de expandirse. Por eso se usa un
Canvas propio con control explicito del alto.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from mtdataonemine.ui import theme

# Widgets que manejan su propio scroll: la rueda sobre ellos no debe mover
# la pagina completa.
_SCROLL_PROPIO = (ttk.Treeview, tk.Text, tk.Listbox, tk.Canvas)


class ScrollableArea(ctk.CTkFrame):
    def __init__(self, master, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)
        # La columna de la barra se reserva SIEMPRE, aunque la barra este
        # oculta: si apareciera y desapareciera cambiando el ancho del lienzo,
        # el contenido se re-ajustaria y podria oscilar sin parar.
        self.grid_columnconfigure(1, minsize=theme.px(14))

        self._canvas = tk.Canvas(
            self, highlightthickness=0, borderwidth=0, bg=theme.BG_DARK
        )
        self._canvas.grid(row=0, column=0, sticky="nsew")

        self._vbar = ttk.Scrollbar(self, orient="vertical", command=self._canvas.yview)
        self._vbar.grid(row=0, column=1, sticky="ns")
        self._canvas.configure(yscrollcommand=self._on_scroll_set)

        # Frame interior: aqui se construye la vista.
        self.inner = ctk.CTkFrame(self._canvas, fg_color="transparent")
        self._window = self._canvas.create_window((0, 0), window=self.inner, anchor="nw")

        self.inner.bind("<Configure>", self._on_inner_configure)
        self._canvas.bind("<Configure>", self._on_canvas_configure)

        # La rueda solo se captura mientras el puntero esta dentro del area.
        self._canvas.bind("<Enter>", self._bind_wheel)
        self._canvas.bind("<Leave>", self._unbind_wheel)

        self._bar_visible = True

    # ---------------------------------------------------------------- scroll
    def _on_scroll_set(self, first, last):
        """
        Oculta la barra cuando no hace falta, sin liberar su columna:
        el ancho util del contenido no cambia, asi que no hay reflow.
        """
        necesita = not (float(first) <= 0.0 and float(last) >= 1.0)
        if necesita and not self._bar_visible:
            self._vbar.grid()
            self._bar_visible = True
        elif not necesita and self._bar_visible:
            self._vbar.grid_remove()
            self._bar_visible = False
        self._vbar.set(first, last)

    def _on_inner_configure(self, _evt=None):
        self._canvas.configure(scrollregion=self._canvas.bbox("all"))

    def _on_canvas_configure(self, event):
        # El contenido siempre ocupa todo el ancho disponible.
        self._canvas.itemconfigure(self._window, width=event.width)

        # Si sobra alto, se estira el contenido; si falta, se deja su alto
        # natural y el canvas se encarga del scroll.
        natural = self.inner.winfo_reqheight()
        self._canvas.itemconfigure(
            self._window, height=event.height if natural <= event.height else 0
        )
        self._on_inner_configure()

    # ----------------------------------------------------------------- rueda
    def _bind_wheel(self, _evt=None):
        self._canvas.bind_all("<MouseWheel>", self._on_wheel)
        self._canvas.bind_all("<Button-4>", self._on_wheel)   # Linux
        self._canvas.bind_all("<Button-5>", self._on_wheel)

    def _unbind_wheel(self, _evt=None):
        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            try:
                self._canvas.unbind_all(seq)
            except Exception:
                pass

    def _on_wheel(self, event):
        # Nada que desplazar: no robar el evento.
        try:
            first, last = self._canvas.yview()
            if first <= 0.0 and last >= 1.0:
                return
        except Exception:
            return

        # Si el puntero esta sobre una tabla o un cuadro de texto,
        # que sea ese widget el que haga scroll.
        w = event.widget
        while w is not None and w is not self._canvas:
            if isinstance(w, _SCROLL_PROPIO) and w is not self._canvas:
                return
            w = getattr(w, "master", None)

        if getattr(event, "num", None) == 4:
            delta = -1
        elif getattr(event, "num", None) == 5:
            delta = 1
        else:
            delta = -1 if event.delta > 0 else 1
        self._canvas.yview_scroll(delta, "units")


def scrollable_page(parent) -> ctk.CTkFrame:
    """
    Envuelve un contenedor (normalmente el frame de una pestaña) en un area
    con scroll y devuelve el frame interior donde construir la vista.
    """
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)
    area = ScrollableArea(parent)
    area.grid(row=0, column=0, sticky="nsew")
    return area.inner
