from __future__ import annotations
import logging
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox
import pandas as pd

from mtdataonemine.services.calle_service import (
    obtener_calle,
    exportar_calle_excel,
    obtener_lista_calles_unicas,
)
from mtdataonemine.ui import theme

COLS = ["Name", "SectorName", "MapPoint", "ZoneName", "Date", "Time"]


def build_calle_tab(parent: ctk.CTkFrame):
    """
    Pestaña 'Calle': consulta vwTransit filtrando por Calle (ZoneName) y rango
    de fecha/hora. ComboBox de calles desde el servidor. Exporta a Excel.
    """
    result_df: pd.DataFrame | None = pd.DataFrame()
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(1, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # ---------- Parámetros ----------
    frame_params = ctk.CTkFrame(parent)
    frame_params.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    frame_params.grid_columnconfigure(1, weight=1)   # el combo se estira
    frame_params.grid_columnconfigure(7, weight=1)   # empuja el botón

    ctk.CTkLabel(frame_params, text="Consulta de Calle (Último tránsito por punto)",
                 font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=8, sticky="w", padx=pad, pady=(gap, 2))

    calle_var = ctk.StringVar(value="")
    ctk.CTkLabel(frame_params, text="Calle:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)

    # El catalogo se pedia al servidor aqui mismo, durante la construccion de
    # la pestaña, y por tanto durante el arranque de la aplicacion. Ahora la
    # lista se rellena despues, con la ventana ya visible.
    combo_calle = ctk.CTkComboBox(frame_params, variable=calle_var,
                                  values=["(cargando…)"])
    combo_calle.grid(row=1, column=1, sticky="ew", padx=(0, pad))

    def _cargar_catalogo():
        try:
            valores = obtener_lista_calles_unicas() or []
            combo_calle.configure(values=valores or ["(sin calles)"])
            calle_var.set("")
        except Exception as e:
            combo_calle.configure(values=["(error al cargar)"])
            logging.error("Catálogo de calles: %s", e)

    parent.after(600, _cargar_catalogo)

    start_date = theme.date_entry(frame_params)
    start_date.grid(row=1, column=2, sticky="w", padx=(0, 4))
    start_hh = ctk.StringVar(value="00:00")
    ctk.CTkEntry(frame_params, textvariable=start_hh, width=theme.px(70))\
        .grid(row=1, column=3, sticky="w", padx=(0, pad))

    end_date = theme.date_entry(frame_params)
    end_date.grid(row=1, column=4, sticky="w", padx=(0, 4))
    end_hh = ctk.StringVar(value="23:59")
    ctk.CTkEntry(frame_params, textvariable=end_hh, width=theme.px(70))\
        .grid(row=1, column=5, sticky="w", padx=(0, pad))

    def _consultar():
        nonlocal result_df
        try:
            result_df = obtener_calle(
                calle_var.get(), start_date.get_date(), start_hh.get(),
                end_date.get_date(), end_hh.get()
            )
            _mostrar(result_df)
        except Exception as e:
            messagebox.showerror("Error", f"Error ejecutando consulta Calle: {e}")

    acciones = ctk.CTkFrame(frame_params, fg_color="transparent")
    acciones.grid(row=1, column=6, sticky="w", padx=(0, pad))
    ctk.CTkButton(acciones, text="Consultar", width=theme.px(110), command=_consultar)\
        .pack(side="left", padx=(0, gap))
    ctk.CTkButton(acciones, text="Exportar a Excel", width=theme.px(140),
                  command=lambda: _exportar()).pack(side="left")

    # ---------- Resultados ----------
    frame_result = ctk.CTkFrame(parent)
    frame_result.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    frame_result.grid_rowconfigure(1, weight=1)
    frame_result.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(frame_result, text="Resultados Calle", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    container = tk.Frame(frame_result, bg=theme.BG_DARK)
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
    theme.stretch_columns(tree, COLS, base_width=140)

    footer = ctk.CTkFrame(frame_result, fg_color="transparent")
    footer.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, gap))
    footer.grid_columnconfigure(0, weight=1)

    contador_var = ctk.StringVar(value="Filas: 0")
    ctk.CTkLabel(footer, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=0, column=0, sticky="w")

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

    def _exportar():
        try:
            if result_df is None or result_df.empty:
                messagebox.showinfo("Info", "No hay datos para exportar.")
                return
            destino = exportar_calle_excel(result_df)
            messagebox.showinfo("Exportación", f"Archivo creado:\n{destino}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar: {e}")


