# mtdataonemine/ui/theme.py
"""
Tema y escalado adaptativo de la interfaz.

La app se adapta a la resolucion y al DPI de Windows mediante un factor
de escala global que afecta a:
  - tipografias           -> font()
  - paddings y anchos     -> px()
  - widgets customtkinter -> ctk.set_widget_scaling()
  - tablas ttk.Treeview   -> apply_ttk_style()

Uso desde app/main.py:
    from mtdataonemine.ui import theme
    root = ctk.CTk()
    theme.init(root)        # detecta pantalla, fija escala y estilo ttk
"""
from __future__ import annotations

import tkinter as tk
from tkinter import ttk

import customtkinter as ctk

# ---------------------------------------------------------------- escala ----
# Resolucion de referencia: Full HD. En un monitor 1920x1080 la escala es 1.0,
# es decir la app se ve igual que antes. Por debajo se reduce, por encima crece.
_BASE_W, _BASE_H = 1920, 1080

# Limites: por debajo de 0.75 el texto deja de leerse; por encima de 1.20
# los widgets se ven desproporcionados.
_MIN_SCALE, _MAX_SCALE = 0.75, 1.20

# Densidad de la interfaz: unica perilla para compactar o soltar TODA la app
# (tipografias, paddings, anchos, alto de fila de las tablas).
#   1.00 = tamanos de referencia   0.85 = compacto   0.75 = muy compacto
#   1.10 = actual, un punto por encima de la referencia para lectura comoda
_DENSITY = 1.10

_scale: float = 1.0

FONT_FAMILY = "Segoe UI"


def get_scale() -> float:
    """Factor de escala vigente."""
    return _scale


def detect_scale(root: tk.Misc) -> float:
    """Calcula el factor segun la resolucion util de la pantalla."""
    try:
        sw = root.winfo_screenwidth()
        sh = root.winfo_screenheight()
    except Exception:
        return 1.0
    raw = min(sw / _BASE_W, sh / _BASE_H)
    return round(max(_MIN_SCALE, min(_MAX_SCALE, raw)), 3)


def set_scale(value: float) -> float:
    """Fija el factor manualmente (util para pruebas)."""
    global _scale
    _scale = round(max(_MIN_SCALE, min(_MAX_SCALE, float(value))), 3)
    return _scale


# ------------------------------------------------------------- primitivas ---
def set_density(value: float) -> float:
    """Cambia la densidad global. Afecta a font(), px() y al estilo ttk."""
    global _DENSITY
    _DENSITY = max(0.65, min(1.25, float(value)))
    return _DENSITY


def get_density() -> float:
    return _DENSITY


def px(value: int | float) -> int:
    """Escala una medida en pixeles (anchos, paddings, alturas)."""
    return max(1, int(round(float(value) * _scale * _DENSITY)))


def font(size: int = 12, bold: bool = False, family: str | None = None):
    """Tipografia escalada. Reemplaza a los ('Arial', 14, 'bold') dispersos."""
    return (
        family or FONT_FAMILY,
        max(8, int(round(size * _scale * _DENSITY))),
        "bold" if bold else "normal",
    )


# ------------------------------------------------- tipografias con nombre ---
def FONT_TITLE():
    return font(14, bold=True)


def FONT_SUBTITLE():
    return font(12, bold=True)


def FONT_SECTION():
    return font(11, bold=True)


def FONT_TEXT():
    return font(11)


def FONT_SMALL():
    return font(10)


# -------------------------------------------------------------- paletas -----
BTN_ACTIVE = ("#3B82F6", "#1E40AF")
BG_DARK = "#1a1a1a"
BG_PANEL = "#2b2b2b"
FG_TEXT = "#e6e6e6"
FG_MUTED = "#9aa0a6"


# --------------------------------------------------------- espaciados -------
def PAD_X() -> int:
    return px(8)


def PAD_Y() -> int:
    return px(8)


def GAP() -> int:
    return px(5)


# --------------------------------------------------------- estilo ttk -------
def apply_ttk_style(root: tk.Misc) -> None:
    """
    customtkinter no escala los widgets ttk (Treeview, Scrollbar).
    Aqui se alinean tipografia, alto de fila y colores con el tema oscuro.
    """
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(
        "Treeview",
        font=font(10),
        rowheight=px(22),
        background=BG_PANEL,
        fieldbackground=BG_PANEL,
        foreground=FG_TEXT,
        borderwidth=0,
    )
    style.configure(
        "Treeview.Heading",
        font=font(10, bold=True),
        background="#1f1f1f",
        foreground="#ffffff",
        relief="flat",
        padding=px(3),
    )
    style.map(
        "Treeview",
        background=[("selected", BTN_ACTIVE[1])],
        foreground=[("selected", "#ffffff")],
    )
    style.map("Treeview.Heading", background=[("active", "#333333")])

    style.configure(
        "Vertical.TScrollbar",
        background="#3a3a3a",
        troughcolor=BG_DARK,
        borderwidth=0,
        arrowsize=px(12),
    )
    style.configure(
        "Horizontal.TScrollbar",
        background="#3a3a3a",
        troughcolor=BG_DARK,
        borderwidth=0,
        arrowsize=px(12),
    )


def init(root: tk.Misc, appearance: str = "dark") -> float:
    """
    Punto de entrada unico: detecta la escala, la aplica a customtkinter
    y configura el estilo de los widgets ttk. Devuelve la escala usada.
    """
    ctk.set_appearance_mode(appearance)
    s = set_scale(detect_scale(root))
    try:
        # CTk combina este factor con el DPI que reporta Windows.
        ctk.set_widget_scaling(s)
        ctk.set_window_scaling(s)
    except Exception:
        pass
    apply_ttk_style(root)
    return s


# ------------------------------------------------- helpers de layout --------
def stretch_columns(tree: ttk.Treeview, columns, base_width: int = 120) -> None:
    """
    Deja que las columnas de una tabla repartan el ancho disponible
    en vez de quedar fijas y generar scroll horizontal innecesario.
    """
    for c in columns:
        tree.column(
            c,
            anchor="center",
            width=px(base_width),
            minwidth=px(55),
            stretch=True,
        )


def grid_weights(widget: tk.Misc, cols: int = 0, rows: int = 0, weight: int = 1) -> None:
    """Asigna peso a filas/columnas para que el contenedor crezca con la ventana."""
    for c in range(cols):
        widget.grid_columnconfigure(c, weight=weight)
    for r in range(rows):
        widget.grid_rowconfigure(r, weight=weight)


def date_entry(parent, width: int = 110, **kwargs):
    """
    Campo de fecha de la aplicacion.

    Antes devolvia un tkcalendar.DateEntry, cuyo desplegable se cerraba al
    perder el foco y descartaba la fecha elegida al navegar a un mes anterior.
    Ahora devuelve un DateField propio (entrada + calendario con Aceptar),
    con la misma interfaz .get_date() / .set_date().
    """
    from mtdataonemine.ui.components.date_field import DateField

    return DateField(parent, width=width, **kwargs)
