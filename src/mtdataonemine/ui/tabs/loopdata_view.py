from __future__ import annotations
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk

import pandas as pd

from mtdataonemine.services.loopdata_service import (
    load_loopdata, filter_df, export_df_to_excel
)
from mtdataonemine.utils.tz import current_cl_offset_str
from mtdataonemine.ui import theme

COLS = ["LHD", "Operador", "Calle", "Zanja", "CreatedAt", "Operacion"]


def build_loopdata_tab(parent: ctk.CTkFrame):
    state = {"df": pd.DataFrame()}
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(2, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # ---------------- Parámetros ----------------
    params = ctk.CTkFrame(parent)
    params.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    params.grid_columnconfigure(5, weight=1)

    ctk.CTkLabel(params, text="Parámetros de Consulta LoopData", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=7, sticky="w", padx=pad, pady=(gap, 2))

    ctk.CTkLabel(params, text="Inicio:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=(0, 2))
    fe_ini = theme.date_entry(params)
    fe_ini.grid(row=1, column=1, sticky="w", padx=(0, 4))
    t_ini_var = tk.StringVar(value="00:00")
    ctk.CTkEntry(params, textvariable=t_ini_var, width=theme.px(70))\
        .grid(row=1, column=2, sticky="w", padx=(0, pad))

    ctk.CTkLabel(params, text="Fin:", font=theme.FONT_TEXT())\
        .grid(row=2, column=0, sticky="w", padx=(pad, 4), pady=(0, gap))
    fe_fin = theme.date_entry(params)
    fe_fin.grid(row=2, column=1, sticky="w", padx=(0, 4), pady=(0, gap))
    t_fin_var = tk.StringVar(value="23:59")
    ctk.CTkEntry(params, textvariable=t_fin_var, width=theme.px(70))\
        .grid(row=2, column=2, sticky="w", padx=(0, pad), pady=(0, gap))

    ctk.CTkLabel(params, text=f"Offset CL actual: {current_cl_offset_str()}",
                 font=theme.FONT_SMALL())\
        .grid(row=1, column=3, sticky="w", padx=pad)

    def _cargar():
        date_start = fe_ini.get_date().strftime("%Y-%m-%d")
        date_end   = fe_fin.get_date().strftime("%Y-%m-%d")
        df = load_loopdata(date_start, t_ini_var.get(), date_end, t_fin_var.get())
        state["df"] = df
        _pintar(df)
        _recalc_totales(df)

    acciones = ctk.CTkFrame(params, fg_color="transparent")
    acciones.grid(row=1, column=5, rowspan=2, sticky="e", padx=pad, pady=gap)
    ctk.CTkButton(acciones, text="Cargar", width=theme.px(110),
                  command=_cargar).pack(side="left", padx=(0, gap))
    ctk.CTkButton(acciones, text="Exportar a Excel", width=theme.px(140),
                  command=lambda: export_df_to_excel(state["df"])).pack(side="left")

    # ---------------- Filtros ----------------
    filtros = ctk.CTkFrame(parent)
    filtros.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    for col in (1, 3):
        filtros.grid_columnconfigure(col, weight=1)

    ctk.CTkLabel(filtros, text="Filtros", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=4, sticky="w", padx=pad, pady=(gap, 2))

    lhd_var = tk.StringVar()
    op_var  = tk.StringVar()
    calle_var = tk.StringVar()
    zanja_var = tk.StringVar()
    total_var = tk.StringVar(value="Total: 0")

    def _campo(label, var, row, col):
        ctk.CTkLabel(filtros, text=label, font=theme.FONT_TEXT())\
            .grid(row=row, column=col, sticky="w", padx=(pad, 4), pady=4)
        e = ctk.CTkEntry(filtros, textvariable=var)
        e.grid(row=row, column=col + 1, sticky="ew", padx=(0, pad), pady=4)
        e.bind("<Return>", lambda _ev: _aplicar())
        return e

    _campo("LHD:", lhd_var, 1, 0)
    _campo("Operador:", op_var, 1, 2)
    _campo("Calle:", calle_var, 2, 0)
    _campo("Zanja:", zanja_var, 2, 2)

    def _aplicar():
        df2 = filter_df(state["df"], {
            "LHD": lhd_var.get(),
            "Operador": op_var.get(),
            "Calle": calle_var.get(),
            "Zanja": zanja_var.get(),
        })
        _pintar(df2)
        _recalc_totales(df2)

    def _limpiar():
        lhd_var.set(""); op_var.set(""); calle_var.set(""); zanja_var.set("")
        _pintar(state["df"]); _recalc_totales(state["df"])

    ctk.CTkButton(filtros, text="Aplicar Filtro", width=theme.px(130), command=_aplicar)\
        .grid(row=3, column=0, columnspan=2, sticky="w", padx=pad, pady=(gap, gap))
    ctk.CTkButton(filtros, text="Limpiar Filtros", width=theme.px(130), command=_limpiar)\
        .grid(row=3, column=2, columnspan=2, sticky="w", padx=pad, pady=(gap, gap))

    ctk.CTkLabel(filtros, textvariable=total_var, font=theme.FONT_SECTION())\
        .grid(row=4, column=0, columnspan=4, sticky="w", padx=pad, pady=(0, gap))

    # ---------------- Resultados ----------------
    results = ctk.CTkFrame(parent)
    results.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    results.grid_rowconfigure(1, weight=1)
    results.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(results, text="Resultados Loop", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    scroll = tk.Frame(results, bg=theme.BG_DARK)
    scroll.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    scroll.grid_rowconfigure(0, weight=1)
    scroll.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(scroll, columns=COLS, show="headings")
    tree_y = ttk.Scrollbar(scroll, orient="vertical", command=tree.yview)
    tree_x = ttk.Scrollbar(scroll, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=tree_y.set, xscrollcommand=tree_x.set)
    tree.grid(row=0, column=0, sticky="nsew")
    tree_y.grid(row=0, column=1, sticky="ns")
    tree_x.grid(row=1, column=0, sticky="ew")

    for c in COLS:
        tree.heading(c, text=c)
    theme.stretch_columns(tree, COLS, base_width=140)

    def _pintar(df: pd.DataFrame | None):
        tree.delete(*tree.get_children())
        if df is None or df.empty:
            return
        cols_presentes = [c for c in COLS if c in df.columns]
        for row in df[cols_presentes].itertuples(index=False):
            valores = dict(zip(cols_presentes, row))
            tree.insert("", "end", values=[valores.get(c, "") for c in COLS])

    def _recalc_totales(df: pd.DataFrame | None):
        total = int(df["Zanja"].notna().sum()) if (df is not None and "Zanja" in df.columns) else 0
        total_var.set(f"Total: {total}")

    return {"tree": tree, "state": state, "reload": _cargar}
