from __future__ import annotations
import customtkinter as ctk

from mtdataonemine.ui import theme
from mtdataonemine.ui.components.scroll import scrollable_page
from mtdataonemine.ui.tabs.rssi_view import build_rssi_tab
from mtdataonemine.ui.tabs.zanjas_unique_view import build_zanjas_unique_tab
from mtdataonemine.ui.tabs.calle_view import build_calle_tab


def build_tags_tab(
    parent: ctk.CTkFrame,
    get_selected_ip_cb,
    get_selected_combo_text_cb=None,  # opcional
):
    """
    Pestaña 'Tag's':
      - Menú lateral (RSSI / Zanjas / Calle) de ancho proporcional
      - Panel derecho con páginas conmutables que ocupan todo el espacio
    """
    pad, gap = theme.PAD_X(), theme.GAP()

    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    container = ctk.CTkFrame(parent)
    container.grid(row=0, column=0, sticky="nsew")
    container.grid_rowconfigure(0, weight=1)
    container.grid_columnconfigure(0, weight=0, minsize=theme.px(170))
    container.grid_columnconfigure(1, weight=1)

    left = ctk.CTkFrame(container, width=theme.px(170))
    left.grid(row=0, column=0, sticky="ns", padx=(pad, gap), pady=pad)

    right = ctk.CTkFrame(container)
    right.grid(row=0, column=1, sticky="nsew", padx=(0, pad), pady=pad)
    right.grid_rowconfigure(0, weight=1)
    right.grid_columnconfigure(0, weight=1)

    ctk.CTkLabel(left, text="Menú", font=theme.FONT_TITLE()).pack(pady=(gap, pad))

    # Páginas: todas ocupan la misma celda; se muestra una a la vez.
    paginas: dict[str, ctk.CTkFrame] = {}
    for key in ("rssi", "zanjas", "calle"):
        pg = ctk.CTkFrame(right)
        pg.grid(row=0, column=0, sticky="nsew")
        pg.grid_rowconfigure(0, weight=1)
        pg.grid_columnconfigure(0, weight=1)
        paginas[key] = pg

    def _inner(page: ctk.CTkFrame) -> ctk.CTkFrame:
        # Area con scroll: si la vista no entra a lo alto, se puede recorrer.
        return scrollable_page(page)

    build_rssi_tab(_inner(paginas["rssi"]), get_selected_ip_cb=get_selected_ip_cb)
    build_zanjas_unique_tab(_inner(paginas["zanjas"]), get_selected_ip_cb=get_selected_ip_cb)
    build_calle_tab(_inner(paginas["calle"]))

    botones: dict[str, ctk.CTkButton] = {}

    def _mostrar(nombre: str):
        paginas[nombre].tkraise()
        for key, b in botones.items():
            b.configure(fg_color="transparent" if key != nombre else theme.BTN_ACTIVE)

    def _add_btn(key: str, text: str):
        btn = ctk.CTkButton(left, text=text, command=lambda: _mostrar(key))
        btn.pack(fill="x", padx=gap, pady=gap // 2 or 2)
        botones[key] = btn

    _add_btn("rssi",   "RSSI")
    _add_btn("zanjas", "Zanjas")
    _add_btn("calle",  "Calle")

    _mostrar("rssi")
