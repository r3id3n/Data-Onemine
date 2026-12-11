from __future__ import annotations
import customtkinter as ctk
from tkinter import ttk, messagebox
import pandas as pd

from mtdataonemine.services.operators_service import (
    obtener_operadores_local,
    filtrar_operadores_df,
    subir_operadores_a_equipo,
)
from mtdataonemine.ui import theme

COLS = ["OperatorsId", "FirstName", "LastName", "TagId", "SapNumber"]


def build_operators_tab(parent: ctk.CTkFrame, get_selected_ip_cb):
    """UI del tab 'Operadores'."""
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(1, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # ---- Controles ----
    controls = ctk.CTkFrame(parent)
    controls.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    controls.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(controls, text="Controles Operador", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    btn_bar = ctk.CTkFrame(controls, fg_color="transparent")
    btn_bar.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    btn_bar.grid_columnconfigure(3, weight=1)   # la caja de búsqueda se estira

    filtro_var = ctk.StringVar(value="")
    operadores_df: pd.DataFrame | None = pd.DataFrame()

    # --- Tabla ---
    result = ctk.CTkFrame(parent)
    result.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    result.grid_rowconfigure(1, weight=1)
    result.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(result, text="Resultados Operadores", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    container = ctk.CTkFrame(result)
    container.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(container, columns=COLS, show="headings")
    sy = ttk.Scrollbar(container, orient="vertical", command=tree.yview)
    sx = ttk.Scrollbar(container, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")

    for c in COLS:
        tree.heading(c, text=c)
    theme.stretch_columns(tree, COLS, base_width=150)

    contador_var = ctk.StringVar(value="Filas: 0")
    ctk.CTkLabel(result, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=2, column=0, sticky="e", padx=pad, pady=(0, gap))

    # --- Helpers UI ---
    def _mostrar(df: pd.DataFrame | None):
        tree.delete(*tree.get_children())
        if df is None or df.empty:
            contador_var.set("Filas: 0")
            return
        cols_presentes = [c for c in COLS if c in df.columns]
        for row in df[cols_presentes].itertuples(index=False):
            valores = dict(zip(cols_presentes, row))
            tree.insert("", "end", values=[valores.get(c, "") for c in COLS])
        contador_var.set(f"Filas: {len(df)}")

    def _cargar():
        nonlocal operadores_df
        try:
            operadores_df = obtener_operadores_local()
            _mostrar(operadores_df)
        except Exception as e:
            messagebox.showerror("Error", f"Error al obtener operadores: {e}")

    def _filtrar():
        if operadores_df is None or operadores_df.empty:
            return
        _mostrar(filtrar_operadores_df(operadores_df, filtro_var.get()))

    def _limpiar():
        filtro_var.set("")
        _filtrar()

    def _subir():
        if operadores_df is None or operadores_df.empty:
            messagebox.showwarning("Advertencia", "Primero debes cargar los operadores.")
            return
        ip = get_selected_ip_cb()
        if not ip:
            messagebox.showerror("Error", "Selecciona un equipo válido (combo superior).")
            return
        try:
            affected = subir_operadores_a_equipo(ip, operadores_df)
            messagebox.showinfo("Éxito", f"Operadores sincronizados. Filas afectadas: {affected}")
        except Exception as e:
            messagebox.showerror("Error", f"Error al insertar/actualizar en equipo remoto: {e}")

    # --- Botonera ---
    ctk.CTkButton(btn_bar, text="Obtener Operadores", width=theme.px(170), command=_cargar)\
        .grid(row=0, column=0, sticky="w", padx=(0, gap))
    ctk.CTkButton(btn_bar, text="Subir al Equipo", width=theme.px(150), command=_subir)\
        .grid(row=0, column=1, sticky="w", padx=(0, pad))
    ctk.CTkLabel(btn_bar, text="Buscar:", font=theme.FONT_TEXT())\
        .grid(row=0, column=2, sticky="e", padx=(0, 4))
    e_buscar = ctk.CTkEntry(btn_bar, textvariable=filtro_var)
    e_buscar.grid(row=0, column=3, sticky="ew", padx=(0, gap))
    e_buscar.bind("<Return>", lambda _ev: _filtrar())
    ctk.CTkButton(btn_bar, text="Filtrar", width=theme.px(110), command=_filtrar)\
        .grid(row=0, column=4, sticky="e", padx=(0, gap))
    ctk.CTkButton(btn_bar, text="Limpiar", width=theme.px(110), command=_limpiar)\
        .grid(row=0, column=5, sticky="e")
