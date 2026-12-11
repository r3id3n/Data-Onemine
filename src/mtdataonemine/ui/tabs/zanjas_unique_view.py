from __future__ import annotations
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox
import pandas as pd

from mtdataonemine.services.zanjas_unique_service import (
    obtener_zanjas_unique,
    exportar_zanjas_unique_excel,
)
from mtdataonemine.ui import theme

COLS = ["TagId", "Calle", "Zanja", "BatteryStatus"]


def build_zanjas_unique_tab(parent: ctk.CTkFrame, get_selected_ip_cb):
    """
    Pestaña 'Zanjas (únicas)': TagId, Calle, Zanja, BatteryStatus,
    deduplicado por (TagId, Calle, Zanja), con filtros aproximados.
    """
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(2, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # --------- Parámetros de consulta ---------
    params = ctk.CTkFrame(parent)
    params.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    params.grid_columnconfigure(6, weight=1)

    ctk.CTkLabel(params, text="Zanjas (lecturas únicas por TagId/Calle/Zanja)",
                 font=theme.FONT_TITLE())\
        .grid(row=0, column=0, columnspan=8, sticky="w", padx=pad, pady=(gap, 2))

    ctk.CTkLabel(params, text="Inicio:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    d1 = theme.date_entry(params)
    d1.grid(row=1, column=1, sticky="w", padx=(0, 4))
    h1_var = ctk.StringVar(value="00:00")
    ctk.CTkEntry(params, textvariable=h1_var, width=theme.px(70))\
        .grid(row=1, column=2, sticky="w", padx=(0, pad))

    ctk.CTkLabel(params, text="Fin:", font=theme.FONT_TEXT())\
        .grid(row=1, column=3, sticky="w", padx=(pad, 4))
    d2 = theme.date_entry(params)
    d2.grid(row=1, column=4, sticky="w", padx=(0, 4))
    h2_var = ctk.StringVar(value="23:59")
    ctk.CTkEntry(params, textvariable=h2_var, width=theme.px(70))\
        .grid(row=1, column=5, sticky="w", padx=(0, pad))

    btns = ctk.CTkFrame(params, fg_color="transparent")
    btns.grid(row=1, column=6, sticky="e", padx=pad, pady=gap)
    ctk.CTkButton(btns, text="Consultar", width=theme.px(110),
                  command=lambda: _consultar()).pack(side="left", padx=(0, gap))
    ctk.CTkButton(btns, text="Exportar a Excel", width=theme.px(140),
                  command=lambda: _exportar()).pack(side="left")

    # --------- Filtros ---------
    filtros = ctk.CTkFrame(parent)
    filtros.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    filtros.grid_columnconfigure(1, weight=1)
    filtros.grid_columnconfigure(3, weight=1)

    ctk.CTkLabel(filtros, text="Filtros", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=4, sticky="w", padx=pad, pady=(gap, 2))

    filtro_calle_var = ctk.StringVar(value="")
    filtro_zanja_var = ctk.StringVar(value="")

    ctk.CTkLabel(filtros, text="Calle:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    e_calle = ctk.CTkEntry(filtros, textvariable=filtro_calle_var)
    e_calle.grid(row=1, column=1, sticky="ew", padx=(0, pad))

    ctk.CTkLabel(filtros, text="Zanja:", font=theme.FONT_TEXT())\
        .grid(row=1, column=2, sticky="w", padx=(pad, 4))
    e_zanja = ctk.CTkEntry(filtros, textvariable=filtro_zanja_var)
    e_zanja.grid(row=1, column=3, sticky="ew", padx=(0, pad))

    ctk.CTkButton(filtros, text="Aplicar Filtro", width=theme.px(130),
                  command=lambda: _filtrar())\
        .grid(row=2, column=0, columnspan=2, sticky="w", padx=pad, pady=(0, gap))
    ctk.CTkButton(filtros, text="Limpiar Filtros", width=theme.px(130),
                  command=lambda: _limpiar_filtros())\
        .grid(row=2, column=2, columnspan=2, sticky="w", padx=pad, pady=(0, gap))

    # --------- Resultados ---------
    body = ctk.CTkFrame(parent)
    body.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    body.grid_rowconfigure(1, weight=1)
    body.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(body, text="Detalle (único por TagId, Calle, Zanja)",
                 font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    cont = tk.Frame(body, bg=theme.BG_DARK)
    cont.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    cont.grid_rowconfigure(0, weight=1)
    cont.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(cont, columns=COLS, show="headings")
    sy = ttk.Scrollbar(cont, orient="vertical", command=tree.yview)
    sx = ttk.Scrollbar(cont, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")

    for c in COLS:
        tree.heading(c, text=c)
    theme.stretch_columns(tree, COLS, base_width=160)

    contador_var = ctk.StringVar(value="Filas: 0")
    ctk.CTkLabel(body, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=2, column=0, sticky="e", padx=pad, pady=(0, gap))

    # --------- Estado interno ---------
    _df: pd.DataFrame | None = None

    def _fill_tree(df: pd.DataFrame | None):
        tree.delete(*tree.get_children())
        if df is None or df.empty:
            contador_var.set("Filas: 0")
            return
        cols_presentes = [c for c in COLS if c in df.columns]
        for row in df[cols_presentes].itertuples(index=False):
            valores = dict(zip(cols_presentes, row))
            tree.insert("", "end", values=[valores.get(c, "") for c in COLS])
        contador_var.set(f"Filas: {len(df)}")

    def _consultar():
        nonlocal _df
        ip = get_selected_ip_cb()
        if not ip:
            messagebox.showerror("Error", "Selecciona una máquina válida en el combo superior.")
            return
        try:
            _df = obtener_zanjas_unique(
                ip=ip,
                start_date=d1.get_date(), start_hhmm=h1_var.get(),
                end_date=d2.get_date(),   end_hhmm=h2_var.get(),
            )
            if _df is None or _df.empty:
                messagebox.showinfo("Sin datos", "No se encontraron lecturas en el rango seleccionado.")
            _fill_tree(_df)
        except Exception as e:
            messagebox.showerror("Error", f"Error consultando Zanjas únicas: {e}")

    def _filtrar():
        if _df is None or _df.empty:
            messagebox.showinfo("Sin datos", "No hay datos cargados para filtrar.")
            return
        calle = filtro_calle_var.get().strip()
        zanja = filtro_zanja_var.get().strip()
        df_filt = _df.copy()
        if calle and "Calle" in df_filt.columns:
            df_filt = df_filt[df_filt["Calle"].astype(str).str.contains(calle, case=False, na=False)]
        if zanja and "Zanja" in df_filt.columns:
            df_filt = df_filt[df_filt["Zanja"].astype(str).str.contains(zanja, case=False, na=False)]
        if df_filt.empty:
            messagebox.showinfo(
                "Sin coincidencias",
                f"Ningún registro coincide con Calle='{calle}' / Zanja='{zanja}'."
            )
        _fill_tree(df_filt)

    def _limpiar_filtros():
        filtro_calle_var.set("")
        filtro_zanja_var.set("")
        _fill_tree(_df)

    def _exportar():
        try:
            if _df is None or _df.empty:
                messagebox.showwarning("Atención", "No hay datos para exportar.")
                return
            ruta = exportar_zanjas_unique_excel(_df)
            messagebox.showinfo("Exportación", f"Archivo generado:\n{ruta}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar: {e}")

    e_calle.bind("<Return>", lambda _e: _filtrar())
    e_zanja.bind("<Return>", lambda _e: _filtrar())
