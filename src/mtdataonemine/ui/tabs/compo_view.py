# mtdataonemine/ui/tabs/compo_view.py
"""
Sub-pestaña 'Compo' (dentro de Comp. Ctlprod): catalogo de componentes
agrupado por CP.

Cada CP es una fila desplegable con sus componentes (RD, UPS, DIO, HAT)
debajo; lo que no esta asignado a ninguna CP va al grupo 'En stock'.
El catalogo se carga una vez y los filtros responden mientras se escribe.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk, messagebox

import customtkinter as ctk
import pandas as pd

from mtdataonemine.services import catalogo_componentes_service as cat
from mtdataonemine.ui import theme
from mtdataonemine.ui.components import tarea

# Columna #0 (arbol) = Código. El resto:
COLS = ("Nombre", "Tipo", "Estado", "Modelo", "CodMT", "Reparable",
        "Creado", "CreadoPor", "ModificadoPor", "Nota")
ENCABEZADOS = {
    "Nombre": "Nombre", "Tipo": "Tipo", "Estado": "Estado", "Modelo": "Modelo",
    "CodMT": "COD-MT", "Reparable": "Rep.", "Creado": "Creado",
    "CreadoPor": "Creado por", "ModificadoPor": "Modificado por", "Nota": "Nota",
}

_COLORES = {
    "bad": "#ef4444",   # BAD / BAD-REPAIR
    "ok": "#22c55e",    # GOOD-AVAILABLE: disponible en stock
    "obs": "#f59e0b",   # OBSERVATION
}

# Con pocos grupos en pantalla se despliegan solos.
_MAX_GRUPOS_ABIERTOS = 8


def _valores(fila: dict | None) -> list:
    if not fila:
        return [""] * len(COLS)
    out = []
    for c in COLS:
        v = fila.get(c)
        if c == "Estado" and not v:
            v = "-"
        out.append("" if v is None or (isinstance(v, float) and pd.isna(v)) else v)
    return out


def build_compo_tab(parent: ctk.CTkFrame):
    pad, gap = theme.PAD_X(), theme.GAP()
    datos = {"df": pd.DataFrame(), "filtrado": pd.DataFrame()}

    parent.grid_rowconfigure(2, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    # ------------------------------- Encabezado ----------------------------
    cab = ctk.CTkFrame(parent)
    cab.grid(row=0, column=0, sticky="ew", padx=pad, pady=(pad, gap))
    cab.grid_columnconfigure(0, weight=1)
    ctk.CTkLabel(cab, text="Catálogo de componentes por CP", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, sticky="w", padx=pad, pady=gap)
    acciones = ctk.CTkFrame(cab, fg_color="transparent")
    acciones.grid(row=0, column=1, sticky="e", padx=pad, pady=gap)

    # ------------------------------- Filtros -------------------------------
    filtros = ctk.CTkFrame(parent)
    filtros.grid(row=1, column=0, sticky="ew", padx=pad, pady=(0, gap))
    filtros.grid_columnconfigure(1, weight=1)
    filtros.grid_columnconfigure(3, weight=1)

    ctk.CTkLabel(filtros, text="Filtros", font=theme.FONT_SUBTITLE())\
        .grid(row=0, column=0, columnspan=4, sticky="w", padx=pad, pady=(gap, 2))

    equipo_var = ctk.StringVar()
    componente_var = ctk.StringVar()
    tipo_var = ctk.StringVar(value=cat.TODOS)
    asig_var = ctk.StringVar(value=cat.TODOS)
    estado_var = ctk.StringVar(value=cat.TODOS)
    insumos_var = ctk.BooleanVar(value=False)

    ctk.CTkLabel(filtros, text="Equipo (CP / MTB):", font=theme.FONT_TEXT())\
        .grid(row=1, column=0, sticky="e", padx=(pad, 4), pady=3)
    ctk.CTkEntry(filtros, textvariable=equipo_var,
                 placeholder_text="CP-048 o MTB-487")\
        .grid(row=1, column=1, sticky="ew", padx=(0, pad), pady=3)

    ctk.CTkLabel(filtros, text="Componente:", font=theme.FONT_TEXT())\
        .grid(row=1, column=2, sticky="e", padx=(pad, 4), pady=3)
    ctk.CTkEntry(filtros, textvariable=componente_var,
                 placeholder_text="RD-048, UPS, monitor…")\
        .grid(row=1, column=3, sticky="ew", padx=(0, pad), pady=3)

    fila2 = ctk.CTkFrame(filtros, fg_color="transparent")
    fila2.grid(row=2, column=0, columnspan=4, sticky="ew", padx=pad, pady=(3, gap))

    ctk.CTkLabel(fila2, text="Tipo:", font=theme.FONT_TEXT()).pack(side="left", padx=(0, 4))
    tipo_menu = ctk.CTkOptionMenu(fila2, variable=tipo_var, values=[cat.TODOS],
                                  width=theme.px(90))
    tipo_menu.pack(side="left", padx=(0, pad))

    ctk.CTkLabel(fila2, text="Asignación:", font=theme.FONT_TEXT()).pack(side="left", padx=(0, 4))
    ctk.CTkSegmentedButton(fila2, values=list(cat.ASIGNACIONES), variable=asig_var,
                           font=theme.FONT_SMALL()).pack(side="left", padx=(0, pad))

    ctk.CTkLabel(fila2, text="Estado:", font=theme.FONT_TEXT()).pack(side="left", padx=(0, 4))
    ctk.CTkOptionMenu(fila2, variable=estado_var, values=list(cat.ESTADOS),
                      width=theme.px(150)).pack(side="left", padx=(0, pad))

    ctk.CTkCheckBox(fila2, text="Incluir insumos sin código", variable=insumos_var,
                    font=theme.FONT_SMALL()).pack(side="left", padx=(0, pad))

    def _limpiar():
        for v in (equipo_var, componente_var):
            v.set("")
        for v in (tipo_var, asig_var, estado_var):
            v.set(cat.TODOS)
        insumos_var.set(False)

    ctk.CTkButton(fila2, text="Limpiar", width=theme.px(90), command=_limpiar)\
        .pack(side="right")

    # ------------------------------- Resultados ----------------------------
    res = ctk.CTkFrame(parent)
    res.grid(row=2, column=0, sticky="nsew", padx=pad, pady=(0, pad))
    res.grid_rowconfigure(1, weight=1)
    res.grid_columnconfigure(0, weight=1)

    barra = ctk.CTkFrame(res, fg_color="transparent")
    barra.grid(row=0, column=0, sticky="ew", padx=pad, pady=(gap, 2))
    ctk.CTkLabel(barra, text="Detalle", font=theme.FONT_SUBTITLE()).pack(side="left")

    wrap = tk.Frame(res, bg=theme.BG_DARK)
    wrap.grid(row=1, column=0, sticky="nsew", padx=pad, pady=(0, gap))
    wrap.grid_rowconfigure(0, weight=1)
    wrap.grid_columnconfigure(0, weight=1)

    tree = ttk.Treeview(wrap, columns=COLS, show="tree headings", height=18)
    sy = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
    sx = ttk.Scrollbar(wrap, orient="horizontal", command=tree.xview)
    tree.configure(yscrollcommand=sy.set, xscrollcommand=sx.set)
    tree.grid(row=0, column=0, sticky="nsew")
    sy.grid(row=0, column=1, sticky="ns")
    sx.grid(row=1, column=0, sticky="ew")

    tree.heading("#0", text="Código", anchor="w")
    tree.column("#0", width=theme.px(150), minwidth=theme.px(110), stretch=False)
    for c in COLS:
        tree.heading(c, text=ENCABEZADOS[c])
    # (ancho, minimo, alineacion). Los minimos evitan que Estado y las fechas
    # se corten al repartir el ancho; Nota absorbe lo que sobre.
    anchos = {
        "Nombre": (175, 165, "w"), "Tipo": (45, 40, "center"),
        "Estado": (150, 150, "center"), "Modelo": (110, 80, "center"),
        "CodMT": (75, 70, "center"), "Reparable": (45, 40, "center"),
        "Creado": (125, 120, "center"), "CreadoPor": (125, 90, "w"),
        "ModificadoPor": (125, 90, "w"), "Nota": (120, 60, "w"),
    }
    for c, (ancho, minimo, alin) in anchos.items():
        tree.column(c, width=theme.px(ancho), minwidth=theme.px(minimo),
                    anchor=alin, stretch=(c == "Nota"))

    for etiqueta, color in _COLORES.items():
        tree.tag_configure(etiqueta, foreground=color)
    tree.tag_configure("cp", font=theme.font(10, bold=True))
    tree.tag_configure("contexto", foreground=theme.FG_MUTED)
    tree.tag_configure("seccion", font=theme.font(10, bold=True), foreground=theme.FG_MUTED)

    def _todos(abrir: bool):
        for item in tree.get_children(""):
            tree.item(item, open=abrir)

    ctk.CTkButton(barra, text="Contraer todo", width=theme.px(110),
                  command=lambda: _todos(False)).pack(side="right")
    ctk.CTkButton(barra, text="Expandir todo", width=theme.px(110),
                  command=lambda: _todos(True)).pack(side="right", padx=(0, gap))

    pie = ctk.CTkFrame(res, fg_color="transparent")
    pie.grid(row=2, column=0, sticky="ew", padx=pad, pady=(0, gap))
    contador_var = ctk.StringVar(value="Sin datos. Pulse Consultar.")
    ctk.CTkLabel(pie, textvariable=contador_var, font=theme.FONT_SMALL())\
        .pack(side="right")

    # ------------------------------- Pintado -------------------------------
    def _tags(fila: dict, *extra) -> tuple:
        etiqueta = cat.clasificar_estado(fila.get("Estado") if fila else None)
        return tuple(t for t in (etiqueta, *extra) if t)

    def _pintar():
        tree.delete(*tree.get_children())
        completo = datos["df"]
        filtrado = datos["filtrado"]
        total = len(completo)
        if filtrado is None or filtrado.empty:
            contador_var.set(f"Sin coincidencias — de {total} registros" if total
                             else "Sin datos. Pulse Consultar.")
            return

        grupos, stock = cat.agrupar(filtrado, completo)
        hay_busqueda = bool(equipo_var.get().strip() or componente_var.get().strip())
        abrir = hay_busqueda or len(grupos) <= _MAX_GRUPOS_ABIERTOS

        for g in grupos:
            # Si la CP no paso el filtro (se busco un componente), su fila
            # se muestra atenuada: esta solo para dar contexto.
            extra = ("cp",) if g.cp_coincide else ("cp", "contexto")
            texto = f"{g.cp}  ({len(g.hijos)})" if g.hijos else g.cp
            nodo = tree.insert("", "end", text=texto, values=_valores(g.fila),
                               open=abrir,
                               tags=_tags(g.fila, *extra) if g.cp_coincide else extra)
            for h in g.hijos:
                tree.insert(nodo, "end", text=h["Codigo"], values=_valores(h), tags=_tags(h))

        if stock is not None and not stock.empty:
            nodo = tree.insert("", "end", text=f"En stock  ({len(stock)})",
                               values=[""] * len(COLS), open=abrir or not grupos,
                               tags=("seccion",))
            for h in stock.to_dict("records"):
                tree.insert(nodo, "end", text=h["Codigo"], values=_valores(h), tags=_tags(h))

        contador_var.set(cat.resumen(grupos, stock, total))

    def _aplicar_filtros(*_args):
        datos["filtrado"] = cat.filtrar(
            datos["df"],
            equipo=equipo_var.get(),
            componente=componente_var.get(),
            tipo=tipo_var.get(),
            asignacion=asig_var.get(),
            estado=estado_var.get(),
            incluir_insumos=insumos_var.get(),
        )
        _pintar()

    def _actualizar_tipos(*_args):
        tipos = cat.tipos_disponibles(datos["df"], incluir_insumos=insumos_var.get())
        tipo_menu.configure(values=tipos)
        if tipo_var.get() not in tipos:
            tipo_var.set(cat.TODOS)

    insumos_var.trace_add("write", _actualizar_tipos)
    for var in (equipo_var, componente_var, tipo_var, asig_var, estado_var, insumos_var):
        var.trace_add("write", _aplicar_filtros)

    # ------------------------------- Acciones ------------------------------
    def _consultar():
        def _al_terminar(resultado, error):
            if error is not None:
                messagebox.showerror("Componentes", f"Error al consultar:\n{error}")
                return
            datos["df"] = resultado if resultado is not None else pd.DataFrame()
            if datos["df"].empty:
                messagebox.showinfo("Sin datos", "El catálogo de componentes está vacío.")
            _actualizar_tipos()
            _aplicar_filtros()

        tarea.ejecutar(
            parent, cat.obtener_catalogo, _al_terminar,
            controles=(btn_consultar, btn_exportar),
            texto_ocupado="Consultando…",
        )

    def _exportar():
        df = datos["filtrado"]
        if df is None or df.empty:
            messagebox.showinfo("Exportar", "No hay datos para exportar.")
            return
        try:
            destino = cat.exportar_excel(df)
            messagebox.showinfo("Exportación", f"Archivo creado:\n{destino}")
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo exportar: {e}")

    btn_consultar = ctk.CTkButton(acciones, text="Consultar", width=theme.px(110),
                                  command=_consultar)
    btn_consultar.pack(side="left", padx=(0, gap))
    btn_exportar = ctk.CTkButton(acciones, text="Exportar a Excel", width=theme.px(140),
                                 command=_exportar)
    btn_exportar.pack(side="left")

    return {"tree": tree, "state": datos, "reload": _consultar}
