# mtdataonemine/ui/tabs/componentes_view.py
"""
Pestaña 'Comp. Ctlprod': historial de componentes por equipo.

El log es pequeño (unos miles de filas), asi que se carga entero una vez y
todos los filtros se aplican en memoria: responden mientras el operador
escribe, sin volver al servidor.
"""
from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta
from tkinter import ttk, messagebox

import customtkinter as ctk
import pandas as pd

from mtdataonemine.services import componentes_service as comp
from mtdataonemine.services.catalogo_componentes_service import clasificar_estado
from mtdataonemine.ui import theme
from mtdataonemine.ui.components import tarea

COLS = comp.COLUMNAS_VISIBLES

# Colores por estado: es el dato operativo que se lee de un vistazo.
_TAGS = {
    "BAD": "#ef4444",        # a reparación
    "AVAILABLE": "#22c55e",  # vuelve a stock
}


def build_componentes_tab(parent: ctk.CTkFrame):
    pad, gap = theme.PAD_X(), theme.GAP()
    estado_datos = {"df": pd.DataFrame()}

    parent.grid_rowconfigure(2, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # ------------------------------- Parámetros de carga -------------------
    params = ctk.CTkFrame(parent)
    params.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    params.grid_columnconfigure(5, weight=1)

    ctk.CTkLabel(params, text="Historial de componentes", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=7, sticky="w", padx=pad, pady=(gap, 2))

    todo_var = ctk.BooleanVar(value=True)

    ctk.CTkLabel(params, text="Desde:", font=theme.FONT_TEXT())\
        .grid(row=1, column=1, sticky="e", padx=(pad, 4), pady=gap)
    f_desde = theme.date_entry(params)
    f_desde.grid(row=1, column=2, sticky="w", padx=(0, pad))
    f_desde.set_date(date.today() - timedelta(days=90))

    ctk.CTkLabel(params, text="Hasta:", font=theme.FONT_TEXT())\
        .grid(row=1, column=3, sticky="e", padx=(0, 4))
    f_hasta = theme.date_entry(params)
    f_hasta.grid(row=1, column=4, sticky="w", padx=(0, pad))

    def _alternar_rango():
        estado = "disabled" if todo_var.get() else "normal"
        for campo in (f_desde, f_hasta):
            campo.configure_state(estado)

    chk = ctk.CTkCheckBox(params, text="Todo el historial", variable=todo_var,
                          font=theme.FONT_TEXT(), command=_alternar_rango)
    chk.grid(row=1, column=0, sticky="w", padx=(pad, pad), pady=gap)

    acciones = ctk.CTkFrame(params, fg_color="transparent")
    acciones.grid(row=1, column=5, sticky="e", padx=pad, pady=gap)

    # ------------------------------- Filtros -------------------------------
    filtros = ctk.CTkFrame(parent)
    filtros.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    for col in (1, 3, 5, 7):
        filtros.grid_columnconfigure(col, weight=1)

    ctk.CTkLabel(filtros, text="Filtros", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=4, sticky="w", padx=pad, pady=(gap, 2))

    mov_var = ctk.StringVar(value="Todos")
    segm = ctk.CTkSegmentedButton(filtros, values=list(comp.MOVIMIENTOS),
                                  variable=mov_var, font=theme.FONT_SMALL())
    segm.grid(row=1, column=0, columnspan=8, sticky="w", padx=pad, pady=(0, gap))

    equipo_var = ctk.StringVar()
    componente_var = ctk.StringVar()
    instalado_var = ctk.StringVar()
    retirado_var = ctk.StringVar()

    def _campo(texto, var, fila, col, ancho_etiqueta=(pad, 4)):
        ctk.CTkLabel(filtros, text=texto, font=theme.FONT_TEXT())\
            .grid(row=fila, column=col, sticky="e", padx=ancho_etiqueta, pady=3)
        e = ctk.CTkEntry(filtros, textvariable=var)
        e.grid(row=fila, column=col + 1, sticky="ew", padx=(0, pad), pady=3)
        return e

    _campo("Equipo:", equipo_var, 2, 0)
    _campo("Componente:", componente_var, 2, 2)
    _campo("Instalado:", instalado_var, 3, 0)
    _campo("Retirado:", retirado_var, 3, 2)

    def _limpiar():
        mov_var.set("Todos")
        for v in (equipo_var, componente_var, instalado_var, retirado_var):
            v.set("")

    ctk.CTkButton(filtros, text="Limpiar", width=theme.px(110), command=_limpiar)\
        .grid(row=3, column=4, sticky="w", padx=(pad, 0), pady=3)

    # ------------------------------- Resultados ----------------------------
    res = ctk.CTkFrame(parent)
    res.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    res.grid_rowconfigure(1, weight=1)
    res.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(res, text="Detalle", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=(gap, 2))

    wrap = tk.Frame(res, bg=theme.BG_DARK)
    wrap.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    wrap.grid_rowconfigure(0, weight=1)
    wrap.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(wrap, columns=COLS, show="headings")
    sy = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    sx = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")

    for c in COLS:
        tree.heading(c, text=comp.ENCABEZADOS.get(c, c))
    theme.stretch_columns(tree, COLS, base_width=110)
    tree.column("Fecha", width=theme.px(135), minwidth=theme.px(110))
    tree.column("Componente", width=theme.px(130))

    tree.tag_configure("bad", foreground=_TAGS["BAD"])
    tree.tag_configure("ok", foreground=_TAGS["AVAILABLE"])

    pie = ctk.CTkFrame(res, fg_color="transparent")
    pie.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, gap))
    pie.grid_columnconfigure(0, weight=1)
    contador_var = ctk.StringVar(value="Sin datos")
    ctk.CTkLabel(pie, textvariable=contador_var, font=theme.FONT_SMALL())\
        .grid(row=0, column=0, sticky="e")

    # ------------------------------- Pintado -------------------------------
    def _pintar(df: pd.DataFrame | None):
        tree.delete(*tree.get_children())
        total = len(estado_datos["df"]) if estado_datos["df"] is not None else 0
        if df is None or df.empty:
            contador_var.set(f"Mostrando 0 de {total}")
            return
        for fila in df[COLS].itertuples(index=False):
            valores = list(fila)
            # Cada estado se clasifica por separado: antes se buscaba el texto
            # 'AVAILABLE' y GOOD-UNAVAILABLE (en uso) salia verde como si
            # estuviera libre.
            clases = {
                clasificar_estado(valores[COLS.index("EstadoInstalado")]),
                clasificar_estado(valores[COLS.index("EstadoRetirado")]),
            }
            if "bad" in clases:
                etiqueta = "bad"
            elif "ok" in clases:
                etiqueta = "ok"
            else:
                etiqueta = ""
            tree.insert("", "end", values=valores, tags=(etiqueta,) if etiqueta else ())
        contador_var.set(f"Mostrando {len(df)} de {total}")

    def _aplicar_filtros(*_args):
        _pintar(comp.filtrar(
            estado_datos["df"],
            equipo=equipo_var.get(),
            componente=componente_var.get(),
            instalado=instalado_var.get(),
            retirado=retirado_var.get(),
            movimiento=mov_var.get(),
        ))

    # Filtrado instantáneo: se reacciona al cambio de cada variable en vez de
    # obligar al operador a pulsar un botón.
    for var in (equipo_var, componente_var, instalado_var, retirado_var, mov_var):
        var.trace_add("write", _aplicar_filtros)

    # ------------------------------- Acciones ------------------------------
    def _consultar():
        usar_todo = todo_var.get()
        desde = None if usar_todo else f_desde.get_date()
        hasta = None if usar_todo else f_hasta.get_date()

        if desde and hasta and desde > hasta:
            messagebox.showerror("Rango inválido", "La fecha inicial es posterior a la final.")
            return

        def _trabajo():
            return comp.obtener_componentes(desde, hasta)

        def _al_terminar(resultado, error):
            if error is not None:
                messagebox.showerror("Componentes", f"Error al consultar:\n{error}")
                return
            estado_datos["df"] = resultado if resultado is not None else pd.DataFrame()
            if estado_datos["df"].empty:
                messagebox.showinfo("Sin datos", "No se encontraron registros en el rango indicado.")
            _aplicar_filtros()

        tarea.ejecutar(
            parent, _trabajo, _al_terminar,
            controles=(btn_consultar, btn_exportar),
            texto_ocupado="Consultando…",
        )

    def _exportar():
        df = comp.filtrar(
            estado_datos["df"],
            equipo=equipo_var.get(), componente=componente_var.get(),
            instalado=instalado_var.get(), retirado=retirado_var.get(),
            movimiento=mov_var.get(),
        )
        if df is None or df.empty:
            messagebox.showinfo("Exportar", "No hay datos para exportar.")
            return
        try:
            # Se exporta lo filtrado y con TODAS las columnas, incluidos los
            # ids y la revisión que no se muestran en pantalla.
            destino = comp.exportar_excel(df)
            messagebox.showinfo("Exportación", f"Archivo creado:\n{destino}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar: {e}")

    btn_consultar = ctk.CTkButton(acciones, text="Consultar", width=theme.px(110),
                                  command=_consultar)
    btn_consultar.pack(side="left", padx=(0, gap))
    btn_exportar = ctk.CTkButton(acciones, text="Exportar a Excel", width=theme.px(140),
                                 command=_exportar)
    btn_exportar.pack(side="left")

    _alternar_rango()
    return {"tree": tree, "state": estado_datos, "reload": _consultar}
