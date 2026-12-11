# mtdataonemine/ui/components/date_field.py
"""
Campo de fecha con calendario emergente y confirmacion explicita.

Reemplaza a tkcalendar.DateEntry, cuyo desplegable se cierra al perder el
foco: al navegar a un mes anterior la seleccion se perdia y habia que
corregir la fecha a mano. Aqui el calendario es una ventana propia con
grab, y la fecha solo cambia al Aceptar (o con doble clic en el dia).

Mantiene la interfaz que ya usan las vistas:
    campo = DateField(parent)
    campo.get_date()        -> datetime.date
    campo.set_date(fecha)

Ademas admite escribir la fecha a mano (varios formatos), ajustarla con las
flechas del teclado y los atajos rapidos Hoy / Ayer.
"""
from __future__ import annotations

import tkinter as tk
from datetime import date, timedelta

import customtkinter as ctk

from mtdataonemine.ui import theme

# Formato que se muestra y se escribe. Es el habitual en Chile.
_FORMATO = "%d-%m-%Y"

# Formatos aceptados al escribir a mano.
_FORMATOS_ENTRADA = (
    "%d-%m-%Y", "%d/%m/%Y", "%d.%m.%Y",
    "%Y-%m-%d", "%Y/%m/%d",
    "%d-%m-%y", "%d/%m/%y",
)

_PALABRAS = {
    "hoy": 0, "today": 0,
    "ayer": -1, "yesterday": -1,
    "anteayer": -2,
    "mañana": 1, "manana": 1,
}


def parse_fecha(texto: str, fallback: date | None = None) -> date | None:
    """Interpreta un texto como fecha. Devuelve None si no se puede."""
    from datetime import datetime

    t = (texto or "").strip().lower()
    if not t:
        return fallback

    if t in _PALABRAS:
        return date.today() + timedelta(days=_PALABRAS[t])

    # Solo digitos: 19092026 o 190926
    solo_digitos = t.replace(" ", "")
    if solo_digitos.isdigit() and len(solo_digitos) in (6, 8):
        patron = "%d%m%Y" if len(solo_digitos) == 8 else "%d%m%y"
        try:
            return datetime.strptime(solo_digitos, patron).date()
        except ValueError:
            pass

    for f in _FORMATOS_ENTRADA:
        try:
            return datetime.strptime(t, f).date()
        except ValueError:
            continue
    return fallback


def _devolver_foco(top, campo) -> None:
    """Reactiva la ventana principal y deja el cursor en el campo de fecha."""
    try:
        if not top.winfo_exists():
            return
        # Por si quedo algun grab activo en la aplicacion.
        try:
            actual = top.grab_current()
            if actual is not None:
                actual.grab_release()
        except Exception:
            pass
        top.focus_force()
        top.lift()
        if campo.winfo_exists():
            campo.entry.focus_set()
    except Exception:
        pass


class _CalendarioPopup(tk.Toplevel):
    """Ventana con el calendario. Solo confirma al Aceptar o con doble clic."""

    def __init__(self, master, fecha_inicial: date, on_accept):
        super().__init__(master)
        self.on_accept = on_accept
        self._seleccion = fecha_inicial
        self._campo = master          # el DateField que lo abrio
        self._cerrado = False

        self.withdraw()
        self.overrideredirect(True)          # sin barra de titulo
        self.transient(master.winfo_toplevel())
        self.configure(bg=theme.BG_PANEL)

        cont = ctk.CTkFrame(self, fg_color=theme.BG_PANEL)
        cont.pack(fill="both", expand=True, padx=2, pady=2)

        self._cal = None
        try:
            from tkcalendar import Calendar

            opciones = dict(
                selectmode="day",
                year=fecha_inicial.year,
                month=fecha_inicial.month,
                day=fecha_inicial.day,
                showweeknumbers=False,
                firstweekday="monday",
                background=theme.BG_PANEL,
                foreground=theme.FG_TEXT,
                headersbackground="#1f1f1f",
                headersforeground=theme.FG_TEXT,
                normalbackground=theme.BG_PANEL,
                normalforeground=theme.FG_TEXT,
                weekendbackground=theme.BG_PANEL,
                weekendforeground=theme.FG_MUTED,
                othermonthforeground=theme.FG_MUTED,
                othermonthbackground=theme.BG_DARK,
                othermonthweforeground=theme.FG_MUTED,
                othermonthwebackground=theme.BG_DARK,
                selectbackground=theme.BTN_ACTIVE[1],
                selectforeground="#ffffff",
                bordercolor=theme.BG_DARK,
                font=theme.font(10),
            )
            try:
                self._cal = Calendar(cont, locale="es_ES", **opciones)
            except Exception:
                # Si el locale no esta disponible en el equipo, se usa el
                # predeterminado en vez de quedarse sin calendario.
                self._cal = Calendar(cont, **opciones)

            self._cal.pack(padx=theme.GAP(), pady=theme.GAP())
            self._cal.bind("<<CalendarSelected>>", self._on_seleccion)
            self._cal.bind("<Double-Button-1>", lambda _e: self._aceptar())
        except Exception as e:
            ctk.CTkLabel(cont, text=f"Calendario no disponible:\n{e}",
                         font=theme.FONT_SMALL()).pack(padx=theme.PAD_X(), pady=theme.PAD_Y())

        barra = ctk.CTkFrame(cont, fg_color="transparent")
        barra.pack(fill="x", padx=theme.GAP(), pady=(0, theme.GAP()))

        ctk.CTkButton(barra, text="Hoy", width=theme.px(60), font=theme.FONT_SMALL(),
                      command=lambda: self._ir_a(date.today())).pack(side="left")
        ctk.CTkButton(barra, text="Ayer", width=theme.px(60), font=theme.FONT_SMALL(),
                      command=lambda: self._ir_a(date.today() - timedelta(days=1)))\
            .pack(side="left", padx=(theme.GAP(), 0))
        ctk.CTkButton(barra, text="Aceptar", width=theme.px(80), font=theme.FONT_SMALL(),
                      command=self._aceptar).pack(side="right")
        ctk.CTkButton(barra, text="Cancelar", width=theme.px(80), font=theme.FONT_SMALL(),
                      fg_color="transparent", border_width=1,
                      command=self.cerrar).pack(side="right", padx=(0, theme.GAP()))

        self.bind("<Escape>", lambda _e: self.cerrar())
        self.bind("<Return>", lambda _e: self._aceptar())
        self.bind("<FocusOut>", self._on_focus_out)
        # Con grab activo, los clics de fuera llegan igualmente a esta ventana:
        # si caen fuera de sus limites, se cierra sin cambiar la fecha.
        self.bind("<Button-1>", self._on_click, add="+")

    # ------------------------------------------------------------------
    def _on_seleccion(self, _evt=None):
        if self._cal is None:
            return
        try:
            self._seleccion = self._cal.selection_get()
        except Exception:
            pass

    def _ir_a(self, d: date):
        self._seleccion = d
        if self._cal is not None:
            try:
                self._cal.selection_set(d)
            except Exception:
                pass

    def _aceptar(self):
        self._on_seleccion()
        fecha = self._seleccion
        self.cerrar()
        if fecha:
            self.on_accept(fecha)

    def _on_click(self, event):
        if self._cerrado:
            return
        dentro = (0 <= event.x < self.winfo_width()) and (0 <= event.y < self.winfo_height())
        if not dentro:
            self.cerrar()

    def _on_focus_out(self, _evt=None):
        if self._cerrado:
            return
        # Solo cierra si el foco salio de esta ventana y de sus hijos.
        try:
            nuevo = self.focus_get()
        except Exception:
            nuevo = None
        if nuevo is None or str(nuevo).startswith(str(self)):
            return
        self.cerrar()

    def cerrar(self):
        """
        Cierra el calendario y devuelve el foco a la ventana principal.

        Sin esa devolucion explicita, al destruir esta ventana (que es
        override-redirect y tenia el grab) Windows deja el foco apuntando a
        una ventana inexistente: la aplicacion sigue viva pero no acepta
        teclado en ningun campo hasta minimizarla y restaurarla.
        """
        if self._cerrado:
            return
        self._cerrado = True

        campo = self._campo
        try:
            self.grab_release()
        except Exception:
            pass
        try:
            self.destroy()
        except Exception:
            pass

        try:
            campo.notificar_cierre()
        except Exception:
            pass

        # after_idle: la ventana debe estar realmente destruida antes de
        # reclamar el foco, o Windows se lo vuelve a quedar.
        try:
            top = campo.winfo_toplevel()
            top.after_idle(lambda: _devolver_foco(top, campo))
        except Exception:
            pass

    def mostrar(self, x: int, y: int):
        self.update_idletasks()
        w, h = self.winfo_reqwidth(), self.winfo_reqheight()
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        # No dejar el calendario fuera de pantalla.
        x = max(0, min(x, sw - w - 8))
        if y + h > sh:
            y = max(0, y - h - theme.px(30))
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        self.lift()
        try:
            self.grab_set()
        except Exception:
            pass
        self.focus_set()


class DateField(ctk.CTkFrame):
    """Entrada de fecha + boton de calendario."""

    def __init__(self, master, fecha: date | None = None, width: int = 110, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)

        self._fecha: date = fecha or date.today()
        self._popup: _CalendarioPopup | None = None

        self.var = tk.StringVar(value=self._fecha.strftime(_FORMATO))

        self.entry = ctk.CTkEntry(self, textvariable=self.var,
                                  width=theme.px(width), font=theme.FONT_TEXT())
        self.entry.pack(side="left")

        self.boton = ctk.CTkButton(self, text="📅", width=theme.px(32),
                                   font=theme.FONT_TEXT(), command=self.abrir_calendario)
        self.boton.pack(side="left", padx=(max(2, theme.GAP() // 2), 0))

        # Texto escrito a mano: se valida al salir del campo o con Enter.
        self.entry.bind("<FocusOut>", self._normalizar)
        self.entry.bind("<Return>", self._normalizar)
        # Ajuste fino con el teclado.
        self.entry.bind("<Up>", lambda _e: self._desplazar(1))
        self.entry.bind("<Down>", lambda _e: self._desplazar(-1))
        self.entry.bind("<Prior>", lambda _e: self._desplazar(7))    # AvPag
        self.entry.bind("<Next>", lambda _e: self._desplazar(-7))    # RePag

    # ------------------------------------------------------------ API ---
    def get_date(self) -> date:
        """Fecha vigente. Misma firma que tkcalendar.DateEntry.get_date()."""
        self._normalizar()
        return self._fecha

    def set_date(self, d: date) -> None:
        if hasattr(d, "date") and not isinstance(d, date):
            d = d.date()
        self._fecha = d
        self.var.set(d.strftime(_FORMATO))

    def configure_state(self, state: str) -> None:
        self.entry.configure(state=state)
        self.boton.configure(state=state)

    # -------------------------------------------------------- internos ---
    def _normalizar(self, _evt=None):
        """Deja el campo siempre con una fecha valida y bien formateada."""
        d = parse_fecha(self.var.get(), fallback=None)
        if d is None:
            # Texto irrecuperable: se restaura la ultima fecha valida.
            self.var.set(self._fecha.strftime(_FORMATO))
            return
        self._fecha = d
        self.var.set(d.strftime(_FORMATO))

    def _desplazar(self, dias: int):
        self._normalizar()
        self.set_date(self._fecha + timedelta(days=dias))
        return "break"

    def notificar_cierre(self) -> None:
        """El calendario avisa que se cerro, para no dejar una referencia muerta."""
        self._popup = None

    def abrir_calendario(self):
        # Si ya habia uno abierto, el boton lo cierra.
        if self._popup is not None:
            try:
                existe = self._popup.winfo_exists()
            except Exception:
                existe = False
            if existe:
                self._popup.cerrar()
            self._popup = None
            return

        self._normalizar()
        self._popup = _CalendarioPopup(self, self._fecha, on_accept=self.set_date)
        # Posicion en coordenadas de pantalla: funciona igual dentro de un
        # area con scroll, porque no depende del contenedor.
        self._popup.mostrar(self.winfo_rootx(), self.winfo_rooty() + self.winfo_height() + 2)
