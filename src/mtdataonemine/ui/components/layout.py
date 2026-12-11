# mtdataonemine/ui/components/layout.py
"""
Piezas de layout reutilizables, escaladas segun theme.

Este modulo estaba sin uso: cada vista repetia su propio menu lateral y su
propia tabla. Queda aqui como base para unificar esas copias.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

from mtdataonemine.ui import theme


def build_left_menu_right_panel(parent: ctk.CTkFrame, left_width: int = 190):
    """
    Menu lateral fijo + panel derecho elastico, ambos con grid.
    Devuelve (left, right).
    """
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    container = ctk.CTkFrame(parent)
    container.grid(row=0, column=0, sticky="nsew")
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=0, minsize=theme.px(left_width))
    container.grid_columnconfigure(1, weight=1)

    left = ctk.CTkFrame(container, width=theme.px(left_width))
    left.grid(row=0, column=0, sticky="ns", padx=(pad, gap), pady=pad)

    right = ctk.CTkFrame(container)
    right.grid(row=0, column=1, sticky="nsew", padx=(0, pad), pady=pad)
    right.grid_rowconfigure(0, weight=1)
    right.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(left, text="Menú", font=theme.FONT_TITLE()).pack(pady=(gap, pad))
    return left, right


def stacked_pages(right: ctk.CTkFrame, keys) -> dict[str, ctk.CTkFrame]:
    """Paginas apiladas en la misma celda; se alternan con tkraise()."""
    paginas: dict[str, ctk.CTkFrame] = {}
    for key in keys:
        pg = ctk.CTkFrame(right)
        pg.grid(row=0, column=0, sticky="nsew")
        pg.grid_rowconfigure(0, weight=1)
        pg.grid_columnconfigure(0, weight=1)
        paginas[key] = pg
    return paginas


def menu_switcher(left: ctk.CTkFrame, paginas: dict[str, ctk.CTkFrame], etiquetas: dict[str, str]):
    """Botonera lateral que conmuta paginas y resalta la activa."""
    botones: dict[str, ctk.CTkButton] = {}
    gap = theme.GAP()

    def mostrar(nombre: str):
        paginas[nombre].tkraise()
        for key, b in botones.items():
            b.configure(fg_color="transparent" if key != nombre else theme.BTN_ACTIVE)

    for key, texto in etiquetas.items():
        btn = ctk.CTkButton(left, text=texto, command=lambda k=key: mostrar(k))
        btn.pack(fill="x", padx=gap, pady=max(2, gap // 2))
        botones[key] = btn

    return mostrar, botones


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
