# mtdataonemine/ui/tabs/comp_ctlprod_view.py
"""
Pestaña 'Comp. Ctlprod' (base CtrlProdServerV2), con dos sub-pestañas:

  - Comp. Log : movimientos de componentes por equipo (MachineComponentLog).
  - Compo     : catalogo de componentes agrupado por CP (Component).

Cada sub-pestaña lleva su propio scroll, igual que las paginas de Tag's.

Compo se construye la primera vez que se abre: dibujar sus controles
cuesta ~1,4 s y no tiene sentido cargarlo al arranque de la aplicacion si
el operador no la usa.
"""
from __future__ import annotations

import customtkinter as ctk

from mtdataonemine.ui import theme
from mtdataonemine.ui.components.scroll import scrollable_page
from mtdataonemine.ui.tabs.componentes_view import build_componentes_tab
from mtdataonemine.ui.tabs.compo_view import build_compo_tab

LOG = "Comp. Log"
COMPO = "Compo"


def build_comp_ctlprod_tab(parent: ctk.CTkFrame):
    parent.grid_rowconfigure(0, weight=1)
    parent.grid_columnconfigure(0, weight=1)

    vistas: dict = {}

    def _al_cambiar():
        if sub.get() == COMPO and COMPO not in vistas:
            vistas[COMPO] = build_compo_tab(scrollable_page(tab_compo))

    sub = ctk.CTkTabview(parent, command=_al_cambiar)
    sub.grid(row=0, column=0, sticky="nsew", padx=theme.GAP(), pady=(0, theme.GAP()))

    tab_log = sub.add(LOG)
    tab_compo = sub.add(COMPO)

    vistas[LOG] = build_componentes_tab(scrollable_page(tab_log))
    # Sin sub.set(...): la primera pestaña ya es la activa, y set() programa
    # un grid_forget diferido (100 ms) que ocultaria la otra si el usuario
    # cambia de pestaña antes de que se cumpla.
    return vistas
