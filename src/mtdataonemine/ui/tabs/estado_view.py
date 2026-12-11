from __future__ import annotations
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox

import pandas as pd

from mtdataonemine.services.estado_service import (
    obtener_estado, filtrar_estado, exportar_estado_excel,
    obtener_machine_status, exportar_machine_status_excel,
)
from mtdataonemine.ui import theme
from mtdataonemine.ui.components.scroll import scrollable_page

COLS_ESTADO = ["LHD", "Operator", "Status", "Cambio", "CreatedAt"]


def _tabla(parent, columns: list[str] | None, pad: int, gap: int):
    """Crea un Treeview con scrollbars dentro de un contenedor que se estira."""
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
        theme.stretch_columns(tree, columns, base_width=150)
    return cont, tree


def build_estado_tab(parent: ctk.CTkFrame, get_selected_ip_cb):
    """Tab 'Estado' con subpaneles: Estado Select y Machine Status."""
    estado_df: pd.DataFrame | None = pd.DataFrame()
    machine_df: pd.DataFrame | None = pd.DataFrame()

    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    cont = ctk.CTkFrame(parent)
    cont.grid(row=0, column=0, sticky="nsew", padx=pad, pady=pad)
    cont.grid_rowconfigure(0, weight=1)
    cont.grid_columnconfigure(0, weight=0, minsize=theme.px(180))
    cont.grid_columnconfigure(1, weight=1)

    # ----- Menú lateral -----
    left = ctk.CTkFrame(cont, width=theme.px(180))
    left.grid(row=0, column=0, sticky="ns", padx=(gap, gap), pady=gap)
    ctk.CTkLabel(left, text="Menú", font=theme.FONT_TITLE()).pack(pady=(gap, pad))

    right = ctk.CTkFrame(cont)
    right.grid(row=0, column=1, sticky="nsew", padx=(0, gap), pady=gap)
    right.grid_rowconfigure(0, weight=1)
    right.grid_columnconfigure(0, weight=1)

    panel_estado = ctk.CTkFrame(right)
    panel_machine = ctk.CTkFrame(right)
    for p in (panel_estado, panel_machine):
        p.grid(row=0, column=0, sticky="nsew")
        p.grid_columnconfigure(0, weight=1)

    # Contenido de cada panel dentro de un area con scroll vertical.
    est = scrollable_page(panel_estado)
    mach = scrollable_page(panel_machine)
    est.grid_columnconfigure(0, weight=1)
    mach.grid_columnconfigure(0, weight=1)

    botones: dict[str, ctk.CTkButton] = {}

    def _activar(nombre: str):
        (panel_estado if nombre == "estado" else panel_machine).tkraise()
        for key, b in botones.items():
            b.configure(fg_color="transparent" if key != nombre else theme.BTN_ACTIVE)

    def _add_btn(key, text):
        btn = ctk.CTkButton(left, text=text, command=lambda: _activar(key))
        btn.pack(fill="x", padx=gap, pady=gap // 2 or 2)
        botones[key] = btn

    _add_btn("estado", "Estado Select")
    _add_btn("machine", "Máquina Status")

    # ==================== PANEL: ESTADO ====================
    est.grid_rowconfigure(2, weight=1)

    p1 = ctk.CTkFrame(est)
    p1.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    p1.grid_columnconfigure(5, weight=1)

    ctk.CTkLabel(p1, text="Consulta de Estado", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=6, sticky="w", padx=pad, pady=(gap, 2))

    fecha_ini = theme.date_entry(p1)
    fecha_ini.grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    hora_ini_var = ctk.StringVar(value="00:00")
    ctk.CTkEntry(p1, textvariable=hora_ini_var, width=theme.px(70))\
        .grid(row=1, column=1, sticky="w", padx=(0, pad))

    fecha_fin = theme.date_entry(p1)
    fecha_fin.grid(row=1, column=2, sticky="w", padx=(0, 4))
    hora_fin_var = ctk.StringVar(value="23:59")
    ctk.CTkEntry(p1, textvariable=hora_fin_var, width=theme.px(70))\
        .grid(row=1, column=3, sticky="w", padx=(0, pad))

    def _cargar_estado():
        nonlocal estado_df
        try:
            estado_df = obtener_estado(fecha_ini.get_date(), hora_ini_var.get(),
                                       fecha_fin.get_date(), hora_fin_var.get())
            _aplicar_filtro()
        except Exception as e:
            messagebox.showerror("Error", f"Error ejecutando consulta Estado: {e}")

    acciones_est = ctk.CTkFrame(p1, fg_color="transparent")
    acciones_est.grid(row=1, column=4, sticky="w", padx=(0, pad))
    ctk.CTkButton(acciones_est, text="Consultar", width=theme.px(110), command=_cargar_estado)\
        .pack(side="left", padx=(0, gap))
    ctk.CTkButton(acciones_est, text="Exportar a Excel", width=theme.px(140),
                  command=lambda: _exportar_estado()).pack(side="left")

    # Filtros
    p2 = ctk.CTkFrame(est)
    p2.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    p2.grid_columnconfigure(1, weight=1)
    p2.grid_columnconfigure(3, weight=1)

    lhd_var = ctk.StringVar()
    op_var = ctk.StringVar()

    ctk.CTkLabel(p2, text="LHD:", font=theme.FONT_TEXT())\
        .grid(row=0, column=0, sticky="w", padx=(pad, 4), pady=gap)
    e_lhd = ctk.CTkEntry(p2, textvariable=lhd_var)
    e_lhd.grid(row=0, column=1, sticky="ew", padx=(0, pad))

    ctk.CTkLabel(p2, text="Operador:", font=theme.FONT_TEXT())\
        .grid(row=0, column=2, sticky="w", padx=(pad, 4))
    e_op = ctk.CTkEntry(p2, textvariable=op_var)
    e_op.grid(row=0, column=3, sticky="ew", padx=(0, pad))

    def _aplicar_filtro():
        tree.delete(*tree.get_children())
        if estado_df is None or estado_df.empty:
            contador_var.set("Filas: 0")
            return
        df = filtrar_estado(estado_df, lhd_var.get(), op_var.get())
        cols_presentes = [c for c in COLS_ESTADO if c in df.columns]
        for row in df[cols_presentes].itertuples(index=False):
            valores = dict(zip(cols_presentes, row))
            tree.insert("", "end", values=[valores.get(c, "") for c in COLS_ESTADO])
        contador_var.set(f"Filas: {len(df)}")

    def _limpiar_filtro():
        lhd_var.set("")
        op_var.set("")
        _aplicar_filtro()

    e_lhd.bind("<Return>", lambda _e: _aplicar_filtro())
    e_op.bind("<Return>", lambda _e: _aplicar_filtro())

    ctk.CTkButton(p2, text="Filtrar", width=theme.px(110), command=_aplicar_filtro)\
        .grid(row=0, column=4, sticky="w", padx=(0, gap))
    ctk.CTkButton(p2, text="Limpiar", width=theme.px(110), command=_limpiar_filtro)\
        .grid(row=0, column=5, sticky="w", padx=(0, pad))

    # Resultados + exportar
    p3 = ctk.CTkFrame(est)
    p3.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    p3.grid_rowconfigure(1, weight=1)
    p3.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(p3, text="Resultados Estado", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    container, tree = _tabla(p3, COLS_ESTADO, pad, gap)
    container.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))

    foot1 = ctk.CTkFrame(p3, fg_color="transparent")
    foot1.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, gap))
    foot1.grid_columnconfigure(0, weight=1)
    contador_var = ctk.StringVar(value="Filas: 0")
    ctk.CTkLabel(foot1, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=0, column=0, sticky="w")

    def _exportar_estado():
        try:
            if estado_df is None or estado_df.empty:
                messagebox.showinfo("Info", "No hay datos para exportar.")
                return
            destino = exportar_estado_excel(estado_df)
            messagebox.showinfo("Exportación", f"Archivo creado:\n{destino}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar Estado: {e}")



    # ==================== PANEL: MACHINE STATUS ====================
    mach.grid_rowconfigure(1, weight=1)

    q1 = ctk.CTkFrame(mach)
    q1.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    q1.grid_columnconfigure(5, weight=1)

    ctk.CTkLabel(q1, text="Consulta de Estado Máquina", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=6, sticky="w", padx=pad, pady=(gap, 2))

    ms_ini = theme.date_entry(q1)
    ms_ini.grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    ms_hh_ini = ctk.StringVar(value="00:00")
    ctk.CTkEntry(q1, textvariable=ms_hh_ini, width=theme.px(70))\
        .grid(row=1, column=1, sticky="w", padx=(0, pad))

    ms_fin = theme.date_entry(q1)
    ms_fin.grid(row=1, column=2, sticky="w", padx=(0, 4))
    ms_hh_fin = ctk.StringVar(value="23:59")
    ctk.CTkEntry(q1, textvariable=ms_hh_fin, width=theme.px(70))\
        .grid(row=1, column=3, sticky="w", padx=(0, pad))

    def _cargar_machine():
        nonlocal machine_df
        ip = get_selected_ip_cb()
        if not ip:
            messagebox.showerror("Error", "Seleccione un equipo válido (combo superior).")
            return
        try:
            machine_df = obtener_machine_status(ip, ms_ini.get_date(), ms_hh_ini.get(),
                                                ms_fin.get_date(), ms_hh_fin.get())
            _mostrar_machine()
        except Exception as e:
            messagebox.showerror("Error", f"Error consultando MachineStatusLog: {e}")

    acciones_ms = ctk.CTkFrame(q1, fg_color="transparent")
    acciones_ms.grid(row=1, column=4, sticky="w", padx=(0, pad))
    ctk.CTkButton(acciones_ms, text="Consultar", width=theme.px(110), command=_cargar_machine)\
        .pack(side="left", padx=(0, gap))
    ctk.CTkButton(acciones_ms, text="Exportar a Excel", width=theme.px(140),
                  command=lambda: _exportar_machine()).pack(side="left")

    q2 = ctk.CTkFrame(mach)
    q2.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    q2.grid_rowconfigure(1, weight=1)
    q2.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(q2, text="Resultados Machine Status", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    container2, tree2 = _tabla(q2, None, pad, gap)
    container2.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))

    def _mostrar_machine():
        tree2.delete(*tree2.get_children())
        if machine_df is None or machine_df.empty:
            return
        cols2 = list(machine_df.columns)
        tree2["columns"] = cols2
        for c in cols2:
            tree2.heading(c, text=c)
        theme.stretch_columns(tree2, cols2, base_width=150)
        for row in machine_df.itertuples(index=False):
            tree2.insert("", "end", values=list(row))

    def _exportar_machine():
        try:
            if machine_df is None or machine_df.empty:
                messagebox.showinfo("Info", "No hay datos para exportar.")
                return
            destino = exportar_machine_status_excel(machine_df)
            messagebox.showinfo("Exportación", f"Archivo creado:\n{destino}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar Machine Status: {e}")



    _activar("estado")
