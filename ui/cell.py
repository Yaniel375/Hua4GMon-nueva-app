"""Pantalla Celda — Hua4GMon nueva (rediseño «negro cristalino»).

Muestra la celda real (eNb, CI, TAC, PCI, EARFCN) y valida los
datos de una posible fijación (PCI entero 0–503, EARFCN entero
0–262143) con el error en pantalla.

IMPORTANTE — qué hace y qué NO hace esta pantalla: el bloqueo de
celda (Cell Lock, POST /api/net/lock-freq) solo está verificado en
un CPE 5G H168-383 y NO está probado en el router E8372h-153, y el
núcleo no tiene ninguna función para aplicarlo. Por eso esta
pantalla NO aplica ningún bloqueo al router ni finge haberlo
hecho: solo muestra la celda real, valida los campos y permite
restablecerlos a los valores actuales. La nota de la pantalla lo
dice así.
"""
from __future__ import annotations

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ui.common import (
    CrystalTextInput,
    _kv_row,
    _label,
    _pill_button,
    _section_card,
    _wrap_label,
)
from ui.theme import BG, GRAY, GREEN, RED, WHITE_65

CELL_NOTE = (
    "El bloqueo de celda no está verificado en este router "
    "(E8372h-153). Esta pantalla muestra la celda real y valida "
    "los datos, pero no aplica ningún bloqueo al router.")


class CellScreen(Screen):
    """Celda actual con validación de PCI y EARFCN (sin aplicar)."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self._last_pci = None
        self._last_earfcn = None

        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, p: setattr(self._bg_rect, "pos", p),
                  size=lambda i, s: setattr(self._bg_rect, "size", s))

        scroll = ScrollView(size_hint=(1, 1))
        self.scroll = scroll
        box = BoxLayout(orientation="vertical", spacing=dp(16),
                        padding=(dp(16), dp(16), dp(16), dp(110)),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.add_widget(box)
        self.add_widget(scroll)

        back = _pill_button("Atrás", height=44)
        back.size_hint_x = None
        back.width = dp(120)
        back.bind(on_release=lambda *_: self.app.go("inicio"))
        box.add_widget(back)

        box.add_widget(_label("Celda", size=28, bold=True, height=40))

        # Celda actual (datos reales del último snapshot).
        card, body = _section_card("Celda actual")
        self._values: dict[str, Label] = {}
        for key, label_text in (
                ("enb_cid", "eNb:CID"), ("tac", "TAC"), ("pci", "PCI"),
                ("earfcn", "EARFCN"), ("freq", "Frecuencia")):
            row, value = _kv_row(label_text)
            body.add_widget(row)
            self._values[key] = value
        box.add_widget(card)

        # Fijación: campos con validación (no se aplica al router).
        card, body = _section_card("Fijar celda")
        body.add_widget(_label("PCI", size=13, color=GRAY, height=20,
                               tracking=True))
        self.pci_input = CrystalTextInput(text="", hint_text="0 – 503",
                                          input_filter="int")
        body.add_widget(self.pci_input)
        body.add_widget(_label("EARFCN", size=13, color=GRAY, height=20,
                               tracking=True))
        self.earfcn_input = CrystalTextInput(text="",
                                             hint_text="0 – 262143",
                                             input_filter="int")
        body.add_widget(self.earfcn_input)
        self.error_lbl = _label("", size=13, color=RED, height=20)
        body.add_widget(self.error_lbl)

        row = BoxLayout(orientation="horizontal", spacing=dp(8),
                        size_hint_y=None, height=dp(48))
        check = _pill_button("Comprobar", GREEN, height=48)
        check.bind(on_release=lambda *_: self._check())
        row.add_widget(check)
        reset = _pill_button("Restablecer valores", height=48)
        reset.bind(on_release=lambda *_: self._refill())
        row.add_widget(reset)
        body.add_widget(row)
        box.add_widget(card)

        box.add_widget(_wrap_label(CELL_NOTE, size=13, color=WHITE_65))
        self.reset()

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar)."""
        self.scroll.scroll_y = 0

    # ---- estado ----

    def reset(self) -> None:
        self._last_pci = None
        self._last_earfcn = None
        for value in self._values.values():
            value.text = "—"
        self.pci_input.text = ""
        self.earfcn_input.text = ""
        self.error_lbl.text = ""

    def update_snapshot(self, snap, _state=None) -> None:
        v = self._values
        if snap.enodeb is not None and snap.sector is not None:
            v["enb_cid"].text = f"{snap.enodeb}:{snap.sector}"
        else:
            v["enb_cid"].text = "—"
        v["tac"].text = snap.tac if snap.tac else "—"
        v["pci"].text = "—" if snap.pci is None else str(snap.pci)
        v["earfcn"].text = "—" if snap.earfcn is None else str(snap.earfcn)
        v["freq"].text = ("—" if snap.freq_mhz is None
                          else f"{snap.freq_mhz:g} MHz".replace(".", ","))
        # Los campos siguen a la celda real mientras el usuario no
        # los haya cambiado: se rellenan cuando cambia la celda.
        if (snap.pci, snap.earfcn) != (self._last_pci, self._last_earfcn):
            self._last_pci = snap.pci
            self._last_earfcn = snap.earfcn
            self._refill()

    # ---- validación (solo local; nada se escribe en el router) ----

    def _refill(self) -> None:
        self.pci_input.text = ("" if self._last_pci is None
                               else str(self._last_pci))
        self.earfcn_input.text = ("" if self._last_earfcn is None
                                  else str(self._last_earfcn))
        self.error_lbl.text = ""

    def _check(self) -> None:
        pci_text = self.pci_input.text.strip()
        ear_text = self.earfcn_input.text.strip()
        try:
            pci = int(pci_text)
        except ValueError:
            pci = None
        try:
            ear = int(ear_text)
        except ValueError:
            ear = None
        if pci is None or not 0 <= pci <= 503:
            self.error_lbl.text = "PCI no válido: entero entre 0 y 503."
            self.error_lbl.color = RED
            return
        if ear is None or not 0 <= ear <= 262143:
            self.error_lbl.text = "EARFCN no válido: entero entre 0 y 262143."
            self.error_lbl.color = RED
            return
        self.error_lbl.text = (
            f"Valores válidos: PCI {pci} · EARFCN {ear}. "
            "No se aplicó ningún bloqueo al router.")
        self.error_lbl.color = GREEN
