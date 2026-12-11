from __future__ import annotations
from mtdataonemine.config.env_loader import (
    load_env_once, debug_dump, diagnostico as env_diagnostico, faltantes,
)
_RUTA_ENV = load_env_once(verbose=False)

import logging
import time

from mtdataonemine.core.logging_conf import configurar as configurar_logging

_RUTA_LOG = configurar_logging()
log = logging.getLogger("mtdataonemine.arranque")

_t_inicio = time.perf_counter()

# Variables sin las cuales no hay conexion posible.
_OBLIGATORIAS = ("SQL_SERVER", "SQL_DATABASE", "SQL_USER")


def _revisar_entorno() -> list[str]:
    """
    Deja en el log que .env se cargo y, si falta algo, DONDE se buscó.

    Antes, si no se encontraba ningun .env, la carga fallaba en silencio: la
    aplicacion arrancaba con todas las variables vacias y el operador solo
    veia 'Faltan variables de entorno LOCAL (SQL_*)' sin ninguna pista.
    """
    if _RUTA_ENV:
        log.info("[arranque] .env cargado: %s", _RUTA_ENV)
    else:
        log.error("[arranque] NO se cargó ningún .env")

    ausentes = faltantes(_OBLIGATORIAS)
    if ausentes or not _RUTA_ENV:
        log.error("[arranque] variables obligatorias sin valor: %s",
                  ", ".join(ausentes) or "(ninguna)")
        log.error("[arranque] rutas revisadas:")
        for linea in env_diagnostico():
            log.error("           %s", linea)
    return ausentes


def _hito(nombre: str) -> None:
    """Deja en el log cuanto llevamos desde el inicio, por etapa."""
    log.info("[arranque] %-28s %6.2f s", nombre, time.perf_counter() - _t_inicio)

import threading
import tkinter as tk
import customtkinter as ctk
from tkinter import messagebox

from mtdataonemine.services.machines_service import obtener_maquinas
from mtdataonemine.services.vnc import conectar_vnc, VncError
from mtdataonemine.ui import theme
from mtdataonemine.ui.components.ping_panel import PingPanel
from mtdataonemine.ui.components.scroll import scrollable_page
from mtdataonemine.ui.tabs.cartir_view import build_cartir_tab
from mtdataonemine.ui.tabs.loopdata_view import build_loopdata_tab
from mtdataonemine.ui.tabs.operators_view import build_operators_tab
from mtdataonemine.ui.tabs.estado_view import build_estado_tab
from mtdataonemine.ui.tabs.tags_view import build_tags_tab
from mtdataonemine.ui.tabs.comp_ctlprod_view import build_comp_ctlprod_tab
from mtdataonemine.utils.cleanup import start_daily_log_reset

# Techo razonable para no estirar la UI en monitores ultrapanoramicos,
# y minimo por debajo del cual no tiene sentido encoger la ventana.
_MAX_W, _MAX_H = 1400, 880
_MIN_W, _MIN_H = 820, 560


def _center_window(win: ctk.CTk) -> None:
    """
    Dimensiona la ventana segun la pantalla real y la centra.

    Antes se abria siempre a 1280x800: en 1920x1080 desperdiciaba casi 200 px
    de alto utiles, que es justo lo que hacia que el contenido no entrara.
    """
    sw = win.winfo_screenwidth()
    sh = win.winfo_screenheight()

    # 85% de la pantalla como maximo, con tope y piso. Con la interfaz
    # compactada el contenido entra en una ventana bastante menor.
    w = max(_MIN_W, min(_MAX_W, int(sw * 0.85)))
    h = max(_MIN_H, min(_MAX_H, int(sh * 0.85)))

    x = max(0, (sw - w) // 2)
    y = max(0, (sh - h) // 3)
    win.geometry(f"{w}x{h}+{x}+{y}")
    win.minsize(min(_MIN_W, sw - 40), min(_MIN_H, sh - 80))
    win.resizable(True, True)


def build_tab_scaffold(parent: ctk.CTkFrame, title: str, subtitle: str | None = None):
    header = ctk.CTkFrame(parent)
    header.pack(fill="x", padx=theme.PAD_X(), pady=(theme.PAD_Y(), theme.GAP()))
    ctk.CTkLabel(header, text=title, font=theme.FONT_TITLE()).pack(anchor="w")
    if subtitle:
        ctk.CTkLabel(header, text=subtitle, font=theme.FONT_TEXT()).pack(anchor="w")

    toolbar = ctk.CTkFrame(parent)
    toolbar.pack(fill="x", padx=theme.PAD_X(), pady=(0, theme.GAP()))

    body = ctk.CTkFrame(parent)
    body.pack(fill="both", expand=True, padx=theme.PAD_X(), pady=(0, theme.PAD_Y()))

    footer = ctk.CTkFrame(parent)
    footer.pack(fill="x", padx=theme.PAD_X(), pady=(0, theme.PAD_Y()))
    summary = tk.StringVar(value="")
    ctk.CTkLabel(footer, textvariable=summary, anchor="w").pack(anchor="w")
    return toolbar, body, summary


def build_app():
    ausentes = _revisar_entorno()

    app = ctk.CTk()
    _hito("ventana creada")

    # Escala global (resolucion + DPI) y estilo de tablas ttk.
    # Debe ir antes de crear cualquier widget hijo.
    theme.init(app, appearance="dark")
    _hito("tema aplicado")

    app.title("Data Control Producción")
    _center_window(app)

    # La fila 1 (pestanas) es la que absorbe el espacio al redimensionar.
    app.grid_rowconfigure(2, weight=1)
    app.grid_columnconfigure(0, weight=1)

    # -------- Barra superior: Combo + VNC --------
    top = ctk.CTkFrame(app)
    top.grid(row=0, column=0, sticky="ew",
             padx=theme.PAD_X(), pady=(theme.PAD_Y(), theme.GAP()))
    top.grid_columnconfigure(0, weight=1)   # el combo se estira
    top.grid_columnconfigure(1, weight=0)

    ip_var = tk.StringVar()

    if ausentes:
        messagebox.showerror(
            "Configuración incompleta",
            "No se pudo leer la configuración de conexión.\n\n"
            f"Faltan: {', '.join(ausentes)}\n\n"
            + (f"Archivo .env usado:\n{_RUTA_ENV}" if _RUTA_ENV
               else "No se encontró ningún archivo .env.")
            + "\n\nRevise el detalle en:\n" + (str(_RUTA_LOG) or "el registro")
        )

    df = obtener_maquinas()
    _hito("lista de máquinas (SQL)")
    if df.empty:
        messagebox.showinfo("Sin datos", "No hay máquinas para listar (verifique conexión SQL y .env).")
        values = []
    else:
        # Concatenacion vectorizada: evita el indexado posicional de Series
        # (df.apply(lambda x: x[0]) quedo deprecado en pandas 2.x).
        values = (
            df["Name"].astype(str).str.strip()
            + " - "
            + df["IpAddress"].astype(str).str.strip()
        ).tolist()

    def _ip_from_combo(sel: str) -> str | None:
        if not sel or " - " not in sel:
            return None
        return sel.split(" - ")[1].strip()

    def get_selected_ip():
        return _ip_from_combo(ip_var.get())

    def get_selected_combo_text():
        return ip_var.get()

    combo = ctk.CTkComboBox(top, variable=ip_var, values=values)
    combo.grid(row=0, column=0, sticky="ew",
               padx=(theme.GAP(), theme.GAP()), pady=theme.GAP())

    def _conectar_vnc():
        """
        Lanza el visor en segundo plano: la comprobacion de red tarda ~1 s y
        antes congelaba la ventana. El resultado vuelve al hilo de Tk.
        """
        ip = get_selected_ip()
        vnc_btn.configure(state="disabled", text="Conectando…")

        def _terminado(error: str | None):
            vnc_btn.configure(text="Conectar VNC")
            _update_vnc_btn_state()
            if error:
                messagebox.showerror("VNC", error)

        def _trabajo():
            try:
                conectar_vnc(ip)
                error = None
            except VncError as e:
                error = str(e)
            except Exception as e:                      # imprevisto
                error = f"Error inesperado al abrir VNC: {e}"
            app.after(0, _terminado, error)

        threading.Thread(target=_trabajo, daemon=True).start()

    vnc_btn = ctk.CTkButton(top, text="Conectar VNC", width=theme.px(140),
                            command=_conectar_vnc)
    vnc_btn.grid(row=0, column=1, sticky="e",
                 padx=(0, theme.GAP()), pady=theme.GAP())

    def _update_vnc_btn_state():
        vnc_btn.configure(state=("normal" if get_selected_ip() else "disabled"))

    ping_panel = PingPanel(app, get_selected_ip_cb=get_selected_ip)
    ping_panel.grid(row=1, column=0, sticky="ew", padx=theme.PAD_X())

    combo.configure(command=lambda _sel: (ping_panel.on_combo_change(), _update_vnc_btn_state()))

    if values:
        ip_var.set(values[0])
        _update_vnc_btn_state()
        # El ping inicial hace una espera de ~1 s: se difiere para no
        # retrasar la aparicion de la ventana.
        app.after(400, ping_panel.on_combo_change)
    else:
        vnc_btn.configure(state="disabled")

    # -------- Contenedor de pestañas --------
    tabs = ctk.CTkTabview(app)
    tabs.grid(row=2, column=0, sticky="nsew",
              padx=theme.PAD_X(), pady=theme.PAD_Y())

    tab_cartir     = tabs.add("Cartir")
    tab_loop       = tabs.add("LoopData")
    tab_tags       = tabs.add("Tag's")
    tab_estado     = tabs.add("Estado")
    tab_operadores = tabs.add("Operadores")
    tab_comp       = tabs.add("Comp. Ctlprod")

    # LoopData y Operadores no tienen menu lateral: se envuelve la pestana
    # completa. Cartir, Tag's y Estado envuelven cada panel por dentro para
    # que su menu lateral quede siempre fijo.
    tab_loop       = scrollable_page(tab_loop)
    tab_operadores = scrollable_page(tab_operadores)

    # Cartir
    build_cartir_tab(
        tab_cartir,
        get_selected_ip_cb=get_selected_ip,
        all_equipment_names=[v.split(" - ")[0] for v in values] if values else None,
        get_selected_combo_text_cb=get_selected_combo_text,
    )
    _hito("pestaña Cartir")

    # LoopData
    build_loopdata_tab(tab_loop)
    _hito("pestaña LoopData")

    # Tag's (incluye RSSI / Zanjas / Calle con menú lateral)
    build_tags_tab(
        tab_tags,
        get_selected_ip_cb=get_selected_ip,
        get_selected_combo_text_cb=get_selected_combo_text,
    )
    _hito("pestaña Tag's")

    # Estado
    build_estado_tab(tab_estado, get_selected_ip_cb=get_selected_ip)
    _hito("pestaña Estado")

    # Operadores
    build_operators_tab(tab_operadores, get_selected_ip_cb=get_selected_ip)
    _hito("pestaña Operadores")

    # Comp. Ctlprod (base CtrlProdServerV2): sub-pestañas Comp. Log y Compo.
    # Cada una lleva su propio scroll, como las páginas de Tag's.
    build_comp_ctlprod_tab(tab_comp)
    _hito("pestaña Comp. Ctlprod")

    # -------- Cierre limpio --------
    def _on_close():
        try:
            ping_panel.stop()
        finally:
            app.destroy()
    app.protocol("WM_DELETE_WINDOW", _on_close)

    # Diagnostico de entorno: solo indica presencia, nunca el valor
    # (antes se imprimian las contrasenas en claro por stdout).
    log.info("Entorno:\n%s", debug_dump([
        "SQL_SERVER","SQL_DATABASE","SQL_USER","SQL_PASSWORD","SQL_PORT",
        "REMOTE_SQL_SERVER","REMOTE_SQL_DATABASE","REMOTE_SQL_USER","REMOTE_SQL_PASSWORD","REMOTE_SQL_PORT",
        "VNC_EXE","VNC_PASSWORD"
    ]))

    # Iniciar borrado programado 08:00 y 20:00
    start_daily_log_reset(hours=(8, 20))

    _hito("LISTO")
    if _RUTA_LOG:
        log.info("[arranque] registro en %s", _RUTA_LOG)
    return app


def main():
    app = build_app()
    app.mainloop()


if __name__ == "__main__":
    main()
