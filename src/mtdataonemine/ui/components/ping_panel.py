from __future__ import annotations
import tkinter as tk
import customtkinter as ctk
from datetime import datetime

from mtdataonemine.services.network import ping_once, PingRunner
from mtdataonemine.ui import theme

# Numero maximo de lineas que se conservan en la consola de ping.
# Sin este limite el widget crece de forma indefinida durante el turno.
_MAX_LINEAS = 500


class PingPanel(ctk.CTkFrame):
    def __init__(self, master, get_selected_ip_cb, **kwargs):
        super().__init__(master, **kwargs)
        self.get_selected_ip_cb = get_selected_ip_cb
        self.runner: PingRunner | None = None

        self.grid_columnconfigure(1, weight=1)

        # Cabecera: estado + boton para plegar la consola.
        # La consola ocupaba 140 px fijos de alto que en pantallas ajustadas
        # se los quitaba a las pestanas.
        self._abierto = True
        self._toggle = ctk.CTkButton(
            self, text="▾", width=theme.px(28), font=theme.FONT_TEXT(),
            command=self.toggle
        )
        self._toggle.grid(row=0, column=0, sticky="w",
                          padx=(theme.PAD_X(), theme.GAP()), pady=(theme.GAP(), 0))

        self.status = tk.StringVar(value="Seleccione una máquina para ping / VNC")
        ctk.CTkLabel(self, textvariable=self.status, anchor="w", font=theme.FONT_TEXT())\
            .grid(row=0, column=1, sticky="ew", padx=(0, theme.PAD_X()),
                  pady=(theme.GAP(), 0))

        # Consola (solo UI, NO consola del sistema)
        self.output = ctk.CTkTextbox(self, height=theme.px(96), font=theme.font(10))
        self.output.grid(row=1, column=0, columnspan=2, sticky="ew",
                         padx=theme.PAD_X(), pady=(theme.GAP(), theme.GAP()))
        self.output.configure(state="disabled")

        self.bind("<Destroy>", self._on_destroy, add="+")

    # --- plegado de la consola ---
    def toggle(self):
        """Muestra u oculta la consola de ping para liberar alto en pantalla."""
        self._abierto = not self._abierto
        if self._abierto:
            self.output.grid()
            self._toggle.configure(text="▾")
        else:
            self.output.grid_remove()
            self._toggle.configure(text="▸")

    # --- helpers de UI (siempre ejecutados en el hilo principal) ---
    def _append(self, text: str):
        self.output.configure(state="normal")
        ts = datetime.now().strftime("[%H:%M:%S] ")
        self.output.insert(tk.END, ts + text + "\n")
        # Recorta el historial para que el textbox no crezca sin limite.
        try:
            total = int(self.output.index("end-1c").split(".")[0])
            if total > _MAX_LINEAS:
                self.output.delete("1.0", f"{total - _MAX_LINEAS}.0")
        except Exception:
            pass
        self.output.see(tk.END)
        self.output.configure(state="disabled")

    def _clear(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", tk.END)
        self.output.configure(state="disabled")

    # --- ciclo de vida ---
    def _on_destroy(self, _evt=None):
        try:
            self.stop()
        except Exception:
            pass

    # --- control del ping ---
    def _start(self, ip: str):
        self.stop()
        self._clear()
        self._append(f"▶️ Ping a {ip} iniciado…")

        # Los callbacks llegan desde un hilo: se reenvian al hilo de Tk con after().
        self.runner = PingRunner(
            ip=ip,
            on_line=lambda line: self.after(0, self._append, line),
            on_stop=lambda: self.after(0, self._append, "⛔ Ping detenido.")
        )
        self.runner.start()

    def stop(self):
        if self.runner and self.runner.is_running():
            self.runner.stop()
        self.runner = None

    def on_combo_change(self):
        """Se llama cuando el usuario elige un equipo en el combobox."""
        ip = self.get_selected_ip_cb()
        if not ip:
            self.status.set("⚠️ Selección inválida")
            self.stop()
            return

        ok, latency = ping_once(ip, timeout_sec=1.2)
        self.status.set(
            f"Ping {ip}: {'OK ✅' if ok else 'FALLÓ ❌'}"
            + (f" ({latency:.1f} ms)" if ok and latency is not None else "")
        )
        self._start(ip)
