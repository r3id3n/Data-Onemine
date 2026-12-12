# mtdataonemine/ui/components/layout.py
"""
Piezas de layout reutilizables, escaladas segun theme.

El menu lateral de Cartir, Tag's, Estado y Comp. Ctlprod sale de aqui:
antes cada vista tenia su propia copia, con anchos y margenes distintos.
Las medidas son las de Tag's, que se tomo como referencia.
"""
from __future__ import annotations

import tkinter as tk
from dataclasses import dataclass, field
from tkinter import ttk
from typing import Callable, Optional

import customtkinter as ctk

from mtdataonemine.ui import theme
from mtdataonemine.ui.components.scroll import scrollable_page

# Ancho fijo del menu lateral (px sin escalar). El marco no se encoge ni
# crece con el texto de los botones: todas las pestañas lo ven igual.
ANCHO_MENU = 170


@dataclass
class MenuLateral:
    """Menu lateral + paginas apiladas a la derecha."""
    menu: ctk.CTkFrame
    contenido: ctk.CTkFrame
    paginas: dict = field(default_factory=dict)     # clave -> frame donde construir la vista
    botones: dict = field(default_factory=dict)     # clave -> CTkButton del menu
    actual: Optional[str] = None
    _marcos: dict = field(default_factory=dict)     # clave -> frame apilado (para tkraise)
    _al_mostrar: Optional[Callable[[str], None]] = None

    def mostrar(self, clave: str) -> None:
        """Trae al frente la pagina y resalta su boton."""
        self._marcos[clave].tkraise()
        for k, b in self.botones.items():
            b.configure(fg_color=theme.BTN_ACTIVE if k == clave else "transparent")
        self.actual = clave
        if self._al_mostrar is not None:
            self._al_mostrar(clave)

    def accion(self, texto: str, comando: Callable[[], None]) -> ctk.CTkButton:
        """
        Boton de accion arriba del menu, bajo el titulo y antes de la
        navegacion (p. ej. 'Actualizar Cartir'): se usa a cada rato y debe
        quedar a mano. El borde y el espacio extra lo distinguen de los
        botones que cambian de pagina.
        """
        gap = theme.GAP()
        btn = ctk.CTkButton(self.menu, text=texto, command=comando,
                            fg_color="transparent", border_width=1,
                            border_color=theme.BTN_ACTIVE)
        primero = next(iter(self.botones.values()), None)
        extra = {"before": primero} if primero is not None else {}
        btn.pack(fill="x", padx=gap, pady=(0, theme.PAD_Y()), **extra)
        return btn


def menu_lateral(
    parent: ctk.CTkFrame,
    opciones: dict[str, str],
    *,
    inicial: Optional[str] = None,
    scroll: bool = True,
    al_mostrar: Optional[Callable[[str], None]] = None,
) -> MenuLateral:
    """
    Arma el menu lateral con las medidas de Tag's.

    opciones   : {clave: texto del boton}, en el orden del menu.
    inicial    : pagina visible al abrir (por defecto, la primera).
    scroll     : cada pagina lleva su propia area con scroll vertical.
    al_mostrar : se llama con la clave cada vez que se cambia de pagina
                 (sirve para construir una pagina la primera vez que se abre).

    Las vistas se construyen dentro de menu.paginas[clave].
    """
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    container = ctk.CTkFrame(parent)
    container.grid(row=0, column=0, sticky="nsew")
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=0, minsize=theme.px(ANCHO_MENU))
    container.grid_columnconfigure(1, weight=1)

    left = ctk.CTkFrame(container, width=theme.px(ANCHO_MENU))
    left.grid(row=0, column=0, sticky="ns", padx=(pad, gap), pady=pad)
    left.pack_propagate(False)          # ancho fijo, no el de los botones

    right = ctk.CTkFrame(container)
    right.grid(row=0, column=1, sticky="nsew", padx=(0, pad), pady=pad)
    right.grid_rowconfigure(0, weight=1)
    right.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(left, text="Menú", font=theme.FONT_TITLE()).pack(pady=(gap, pad))

    m = MenuLateral(menu=left, contenido=right, _al_mostrar=al_mostrar)
    for clave, texto in opciones.items():
        marco = ctk.CTkFrame(right)
        marco.grid(row=0, column=0, sticky="nsew")
        marco.grid_rowconfigure(0, weight=1)
        marco.grid_columnconfigure(0, weight=1)
        m._marcos[clave] = marco
        m.paginas[clave] = scrollable_page(marco) if scroll else marco

        btn = ctk.CTkButton(left, text=texto, command=lambda k=clave: m.mostrar(k))
        btn.pack(fill="x", padx=gap, pady=gap // 2 or 2)
        m.botones[clave] = btn

    if opciones:
        m.mostrar(inicial or next(iter(opciones)))
    return m


def section_title(parent: ctk.CTkFrame, text: str, row: int = 0, column: int = 0, span: int = 1):
    lbl = ctk.CTkLabel(parent, text=text, font=theme.FONT_SUBTITLE())
    lbl.grid(row=row, column=column, columnspan=span, sticky="w",
             padx=theme.PAD_X(), pady=(theme.GAP(), 2))
    return lbl


def tree_with_scrollbars(parent, columns: list[str] | None = None, base_width: int = 140):
    """
    Tabla con scroll vertical y horizontal dentro de un contenedor elastico.
    Devuelve (contenedor, tree). El contenedor se posiciona con .grid() afuera.
    """
    cont = tk.Frame(parent, bg=theme.BG_DARK)
    cont.grid_rowconfigure(0, weight=1)
    cont.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(cont, columns=columns or [], show="headings")
    sy = ttk.Scrollbar(cont, orient="vertical", command=tree.yview)
    sx = ttk.Scrollbar(cont, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)

    tree.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")

    if columns:
        for c in columns:
            tree.heading(c, text=c)
        theme.stretch_columns(tree, columns, base_width=base_width)
    return cont, tree
