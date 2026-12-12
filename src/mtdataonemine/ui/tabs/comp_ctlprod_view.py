# mtdataonemine/ui/tabs/comp_ctlprod_view.py
"""
Pestaña 'Comp. Ctlprod' (base CtrlProdServerV2), con menú lateral igual al
de Tag's, Cartir y Estado:

  - Comp. Log : movimientos de componentes por equipo (MachineComponentLog).
  - Compo     : catalogo de componentes agrupado por CP (Component).

Compo se construye la primera vez que se abre: dibujar sus controles
cuesta ~1,4 s y no tiene sentido cargarlo al arranque de la aplicacion si
el operador no la usa.
"""
from __future__ import annotations

import customtkinter as ctk

from mtdataonemine.ui.components.layout import menu_lateral
from mtdataonemine.ui.tabs.componentes_view import build_componentes_tab
from mtdataonemine.ui.tabs.compo_view import build_compo_tab

LOG = "log"
COMPO = "compo"


def build_comp_ctlprod_tab(parent: ctk.CTkFrame):
    vistas: dict = {}

    def _al_mostrar(clave: str):
        if clave == COMPO and COMPO not in vistas:
            vistas[COMPO] = build_compo_tab(menu.paginas[COMPO])

    menu = menu_lateral(parent, {LOG: "Comp. Log", COMPO: "Compo"},
                        al_mostrar=_al_mostrar)
    vistas[LOG] = build_componentes_tab(menu.paginas[LOG])
    vistas["menu"] = menu
    return vistas
