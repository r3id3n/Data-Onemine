from __future__ import annotations
import customtkinter as ctk

from mtdataonemine.ui.components.layout import menu_lateral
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
      - Menú lateral (RSSI / Zanjas / Calle) (componente común, medidas de referencia)
      - Panel derecho con páginas conmutables que ocupan todo el espacio
    """
    menu = menu_lateral(parent, {"rssi": "RSSI", "zanjas": "Zanjas", "calle": "Calle"})

    build_rssi_tab(menu.paginas["rssi"], get_selected_ip_cb=get_selected_ip_cb)
    build_zanjas_unique_tab(menu.paginas["zanjas"], get_selected_ip_cb=get_selected_ip_cb)
    build_calle_tab(menu.paginas["calle"])
    return menu
