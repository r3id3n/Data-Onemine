from __future__ import annotations
import tkinter as tk
import customtkinter as ctk
from tkinter import ttk, messagebox, filedialog
import pandas as pd
from datetime import datetime

from mtdataonemine.services.rssi_service import (
    obtener_rssi, obtener_ultimo_lado, exportar_rssi_a_excel
)
from mtdataonemine.ui import theme

# Columnas tal como las devuelve el repositorio (rssi_repo._RSSI_SQL).
COLS = ["TagId", "Calle", "Zanja", "RSSI", "Timestamp", "BatteryStatus"]


def build_rssi_tab(parent: ctk.CTkFrame, get_selected_ip_cb):
    # El contenedor reparte el alto: la tabla (fila 3) es la que crece.
    parent.grid_rowconfigure(2, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    pad, gap = theme.PAD_X(), theme.GAP()

    # ---------- Parámetros ----------
    params = ctk.CTkFrame(parent)
    params.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    params.grid_columnconfigure(6, weight=1)   # empuja el botón a la derecha

    ctk.CTkLabel(params, text="Parámetros de Consulta RSSI", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=8, sticky="w", padx=pad, pady=(gap, 2))

    ctk.CTkLabel(params, text="Fecha Inicio:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    start_date = theme.date_entry(params)
    start_date.grid(row=1, column=1, sticky="w", padx=(0, 4))
    start_hhmm = ctk.StringVar(value="00:00")
    ctk.CTkEntry(params, textvariable=start_hhmm, width=theme.px(70))\
        .grid(row=1, column=2, sticky="w", padx=(0, pad))

    ctk.CTkLabel(params, text="Fecha Fin:", font=theme.FONT_TEXT())\
        .grid(row=1, column=3, sticky="w", padx=(pad, 4))
    end_date = theme.date_entry(params)
    end_date.grid(row=1, column=4, sticky="w", padx=(0, 4))
    end_hhmm = ctk.StringVar(value="23:59")
    ctk.CTkEntry(params, textvariable=end_hhmm, width=theme.px(70))\
        .grid(row=1, column=5, sticky="w", padx=(0, pad))

    rssi_df: pd.DataFrame | None = None

    # ---------- Filtros ----------
    filtros = ctk.CTkFrame(parent)
    filtros.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    # Las columnas de las cajas de texto absorben el ancho sobrante.
    filtros.grid_columnconfigure(1, weight=1)
    filtros.grid_columnconfigure(3, weight=1)

    ctk.CTkLabel(filtros, text="Filtro por Calle y Zanja", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=4, sticky="w", padx=pad, pady=(gap, 2))

    f_calle = ctk.StringVar()
    f_zanja = ctk.StringVar()

    ctk.CTkLabel(filtros, text="Calle:", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="w", padx=(pad, 4), pady=gap)
    e_calle = ctk.CTkEntry(filtros, textvariable=f_calle)
    e_calle.grid(row=1, column=1, sticky="ew", padx=(0, pad))

    ctk.CTkLabel(filtros, text="Zanja:", font=theme.FONT_TEXT())\
        .grid(row=1, column=2, sticky="w", padx=(pad, 4))
    e_zanja = ctk.CTkEntry(filtros, textvariable=f_zanja)
    e_zanja.grid(row=1, column=3, sticky="ew", padx=(0, pad))

    # ---------- Última selección de lado (fila compacta) ----------
    ctk.CTkLabel(filtros, text="Último lado:", font=theme.FONT_TEXT())\
        .grid(row=3, column=0, sticky="w", padx=(pad, 4), pady=(0, gap))
    lado_var = ctk.StringVar()
    ctk.CTkEntry(filtros, textvariable=lado_var, state="readonly")\
        .grid(row=3, column=1, columnspan=3, sticky="ew", padx=(0, pad), pady=(0, gap))

    # ---------- Resultados ----------
    res = ctk.CTkFrame(parent)
    res.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    res.grid_rowconfigure(1, weight=1)
    res.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(res, text="Resultados RSSI", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    wrap = tk.Frame(res, bg=theme.BG_DARK)
    wrap.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    wrap.grid_rowconfigure(0, weight=1)
    wrap.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(wrap, columns=COLS, show="headings")
    scroll_y = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    scroll_x = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

    tree.grid(row=0, column=0, sticky="nsew")
    scroll_y.grid(row=0, column=1, sticky="ns")
    scroll_x.grid(row=1, column=0, sticky="ew")

    for c in COLS:
        tree.heading(c, text=c)
    theme.stretch_columns(tree, COLS, base_width=140)
    tree.column("RSSI", width=theme.px(90), minwidth=theme.px(60), stretch=True)
    tree.column("TagId", width=theme.px(90), minwidth=theme.px(60), stretch=True)

    # Coloreo por RSSI
    tree.tag_configure("green", foreground="#22c55e")
    tree.tag_configure("yellow", foreground="#f59e0b")
    tree.tag_configure("red", foreground="#ef4444")
    tree.tag_configure("default", foreground=theme.FG_TEXT)

    def _fill_tree(df: pd.DataFrame | None):
        tree.delete(*tree.get_children())
        if df is None or df.empty:
            contador_var.set("Filas: 0")
            return
        # itertuples es bastante mas rapido que iterrows en tablas grandes.
        cols_presentes = [c for c in COLS if c in df.columns]
        for row in df[cols_presentes].itertuples(index=False):
            valores = dict(zip(cols_presentes, row))
            try:
                rssi = int(float(valores.get("RSSI", -999)))
                if 0 >= rssi >= -59:
                    tag = "green"
                elif -60 >= rssi >= -69:
                    tag = "yellow"
                elif -70 >= rssi >= -100:
                    tag = "red"
                else:
                    tag = "default"
            except (TypeError, ValueError):
                tag = "default"
            tree.insert("", "end", values=[valores.get(c, "") for c in COLS], tags=(tag,))
        contador_var.set(f"Filas: {len(df)}")

    # ---------- Acciones ----------
    def _consultar():
        nonlocal rssi_df
        ip = get_selected_ip_cb()
        if not ip:
            messagebox.showerror("Error", "Seleccione una máquina válida.")
            return
        # Lado
        try:
            last = obtener_ultimo_lado(ip)
            lado_var.set(last or "No se encontró información de lado.")
        except Exception as e:
            lado_var.set(f"No se pudo obtener el lado: {e}")
        # Datos
        try:
            rssi_df = obtener_rssi(
                ip,
                start_date.get_date(), start_hhmm.get(),
                end_date.get_date(),   end_hhmm.get()
            )
            _fill_tree(rssi_df)
        except Exception as e:
            messagebox.showerror("Error", f"Error en consulta RSSI: {e}")

    def _aplicar_filtro():
        if rssi_df is None or rssi_df.empty:
            messagebox.showinfo("Sin datos", "No hay datos para filtrar.")
            return
        df = rssi_df.copy()
        calle = f_calle.get().strip()
        zanja = f_zanja.get().strip()

        # Coincidencia aproximada (contains, sin distinguir mayusculas).
        # Antes se filtraba por la columna "MB", que ya no existe: la consulta
        # devuelve "Calle", por lo que este boton siempre lanzaba KeyError.
        if calle and "Calle" in df.columns:
            df = df[df["Calle"].astype(str).str.contains(calle, case=False, na=False)]
        if zanja and "Zanja" in df.columns:
            df = df[df["Zanja"].astype(str).str.contains(zanja, case=False, na=False)]

        if df.empty:
            messagebox.showinfo(
                "Sin coincidencias",
                f"Ningún registro coincide con Calle='{calle}' / Zanja='{zanja}'."
            )
        _fill_tree(df)

    def _limpiar_filtro():
        f_calle.set("")
        f_zanja.set("")
        _fill_tree(rssi_df if rssi_df is not None else pd.DataFrame())

    def _exportar():
        if rssi_df is None or rssi_df.empty:
            messagebox.showinfo("Sin datos", "No hay datos para exportar.")
            return
        try:
            path = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel", "*.xlsx")],
                initialfile=f"RSSI_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
            )
            if not path:
                return
            exportar_rssi_a_excel(rssi_df, destino=path)
            messagebox.showinfo("Exportación", f"Archivo guardado en:\n{path}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar: {e}")

    # Filtrar tambien con Enter desde cualquiera de las dos cajas.
    e_calle.bind("<Return>", lambda _e: _aplicar_filtro())
    e_zanja.bind("<Return>", lambda _e: _aplicar_filtro())

    # ---------- Botones ----------
    # Botonera unificada: la accion principal y la exportacion siempre juntas,
    # al final de la fila de parametros, igual en todas las vistas.
    acciones = ctk.CTkFrame(params, fg_color="transparent")
    acciones.grid(row=1, column=6, sticky="e", padx=pad, pady=gap)
    ctk.CTkButton(acciones, text="Consultar", width=theme.px(110), command=_consultar)\
        .pack(side="left", padx=(0, gap))
    ctk.CTkButton(acciones, text="Exportar a Excel", width=theme.px(140), command=_exportar)\
        .pack(side="left")

    ctk.CTkButton(filtros, text="Aplicar Filtro", width=theme.px(130), command=_aplicar_filtro)\
        .grid(row=2, column=0, columnspan=2, sticky="w", padx=pad, pady=(0, gap))
    ctk.CTkButton(filtros, text="Limpiar Filtros", width=theme.px(130), command=_limpiar_filtro)\
        .grid(row=2, column=2, columnspan=2, sticky="w", padx=pad, pady=(0, gap))

    footer = ctk.CTkFrame(parent, fg_color="transparent")
    footer.grid(row=3, column=0, sticky="ew", padx=pad, pady=(0, gap))
    footer.grid_columnconfigure(0, weight=1)

    contador_var = ctk.StringVar(value="Filas: 0")
    ctk.CTkLabel(footer, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=0, column=0, sticky="e")
