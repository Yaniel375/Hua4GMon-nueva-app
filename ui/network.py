"""Pantalla Red — Hua4GMon nueva (Paso 3, rediseño «negro cristalino»).

Bloqueo de bandas (panel compartido ``ui/bandlock.py``), cambio de
antena y gestión del router. Los controles ejecutan las acciones
reales del núcleo (``core/band_lock.py``, ``RouterSession``): nada
se simula y no se cambia la lógica. Las lecturas y escrituras de
red corren en hilo de fondo a través de ``app.run_session_action``;
la pantalla solo muestra el resultado.
"""
from __future__ import annotations

import json

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core.errors import humanize_error
from core.export import mask_sensitive
from core.whitelist import run_whitelist_check
from ui.bandlock import BandLockPanel
from ui.common import (
    DemoPill,
    _button,
    _confirm_popup,
    _info_popup,
    _label,
    _section_card,
    _wrap_label,
    copy_text,
)
from ui.theme import BG, CARD, GRAY, GREEN, RED, WHITE

# Modos de antena (códigos exactos del enum huawei-lte-api).
ANTENNA_ES = [("Auto", 3), ("Interna", 0), ("Externa", 1), ("Mixta", 2)]


class NetworkScreen(Screen):
    """Bloqueo de bandas, antena y gestión del router."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self._antenna: int | None = None
        self._busy = False

        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, p: setattr(self._bg_rect, "pos", p),
                  size=lambda i, s: setattr(self._bg_rect, "size", s))

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.scroll = scroll
        box = BoxLayout(orientation="vertical", spacing=dp(16),
                        padding=(dp(16), dp(16), dp(16), dp(110)),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.add_widget(box)
        self.add_widget(scroll)

        box.add_widget(_label("Red", size=28, bold=True, height=40))

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        self.status_lbl = _wrap_label("Sin datos", size=13, color=GRAY)
        box.add_widget(self.status_lbl)

        # ---- Bloqueo de bandas (panel compartido con Bandas) ----
        # Se construye aquí pero se añade después de la antena (M3):
        # la fila de antena debe verse entera en reposo.
        self.band_panel = BandLockPanel(app, on_config=self._on_band_config)

        # ---- Antena ----
        card, body = _section_card("Antena")
        self.antenna_status = _label("Antena actual: sin datos", size=14,
                                     color=GRAY, height=22)
        body.add_widget(self.antenna_status)
        ant_row = BoxLayout(orientation="horizontal", spacing=dp(6),
                            size_hint_y=None, height=dp(44))
        self._antenna_btns: dict[int, Button] = {}
        for name, code in ANTENNA_ES:
            btn = _button(name, CARD, height=44)
            btn.font_size = 14
            btn.bind(on_release=lambda _b, c=code: self._set_antenna(c))
            self._antenna_btns[code] = btn
            ant_row.add_widget(btn)
        body.add_widget(ant_row)
        box.add_widget(card)

        # ---- Bloqueo de bandas (después de la antena, M3) ----
        box.add_widget(self.band_panel)

        # ---- Gestión del router ----
        card, body = _section_card("Gestión del router")
        for text, action in (
                ("Reconectar enlace", self._reconnect),
                ("Reiniciar router", self._confirm_reboot),
                ("Copiar diagnóstico", self._copy_diagnostics),
                ("Listas blancas", self._check_whitelist)):
            btn = _button(text, CARD, height=48)
            btn.bind(on_release=lambda _b, fn=action: fn())
            body.add_widget(btn)
        box.add_widget(card)
        self.reset()

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar)."""
        self.scroll.scroll_y = 0

    # ---- estado ----

    def set_demo(self, demo: bool) -> None:
        self.demo_pill.set_visible(demo)

    def reset(self) -> None:
        self.demo_pill.set_visible(False)
        self._antenna = None
        self._busy = False
        self.band_panel.reset()
        self._refresh_antenna_buttons()
        self.antenna_status.text = "Antena actual: sin datos"
        self.status_lbl.text = "Sin datos"

    def on_enter(self, *_args) -> None:
        """Al entrar en la pantalla se lee la configuración."""
        self.status_lbl.text = "Leyendo configuración…"
        self.status_lbl.color = GRAY
        self.band_panel.refresh_config()

    def update_snapshot(self, snap, state) -> None:
        """Guarda el último snapshot para las advertencias de Band Lock."""
        self.band_panel.update_snapshot(snap, state)

    def _on_band_config(self, config) -> None:
        """Antena, leída con la misma configuración que las bandas."""
        self._antenna = config.antenna
        self._refresh_antenna_buttons()
        if self._antenna is None:
            self.antenna_status.text = "Antena actual: sin datos"
        else:
            name = next((n for n, c in ANTENNA_ES if c == self._antenna),
                        str(self._antenna))
            self.antenna_status.text = f"Antena actual: {name}"
        self.antenna_status.color = WHITE
        # La configuración ya se leyó: el estado no es «Sin datos» (M4).
        self.status_lbl.text = "Configuración leída."
        self.status_lbl.color = GREEN

    def _refresh_antenna_buttons(self) -> None:
        for code, btn in self._antenna_btns.items():
            btn.background_color = (
                GREEN if code == self._antenna else CARD)

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        self.band_panel._set_busy(busy)

    # ---- antena ----

    def _set_antenna(self, code: int) -> None:
        name = next((n for n, c in ANTENNA_ES if c == code), str(code))
        popup = _confirm_popup(
            "Cambio de antena",
            f"Cambiar la antena a «{name}».",
            "Cambiar",
            lambda: self._run_antenna(code, name))
        popup.open()

    def _run_antenna(self, code: int, name: str) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = f"Cambiando antena a {name}…"
        self.status_lbl.color = GRAY

        def _done(read_back, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED
                return
            if read_back is None:
                self.status_lbl.text = (
                    f"Antena {name}: comando enviado, sin confirmar.")
                self.status_lbl.color = (0xE8 / 255, 0xA3 / 255,
                                         0x1A / 255, 1)
            else:
                self._antenna = read_back
                self._refresh_antenna_buttons()
                back = next((n for n, c in ANTENNA_ES if c == read_back),
                            str(read_back))
                self.status_lbl.text = f"Antena actual: {back}."
                self.status_lbl.color = GREEN

        self.app.run_session_action(
            lambda s: s.apply_antenna(code), _done)

    # ---- gestión del router ----

    def _reconnect(self) -> None:
        popup = _confirm_popup(
            "Reconectar enlace",
            "Apaga y vuelve a encender los datos móviles del router. "
            "Internet se cortará unos segundos.",
            "Reconectar",
            self._run_reconnect)
        popup.open()

    def _run_reconnect(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = "Reconectando enlace…"
        self.status_lbl.color = GRAY

        def _done(ok, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED
            elif ok:
                self.status_lbl.text = "Enlace reconectado."
                self.status_lbl.color = GREEN
            else:
                self.status_lbl.text = (
                    "No se pudo reconectar el enlace.")
                self.status_lbl.color = RED

        self.app.run_session_action(lambda s: s.reattach(), _done)

    def _confirm_reboot(self) -> None:
        popup = _confirm_popup(
            "Reiniciar router",
            "El router se reiniciará y la conexión se cortará unos "
            "minutos. La app volverá a la pantalla de Conexión.",
            "Reiniciar",
            self._run_reboot)
        popup.open()

    def _run_reboot(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = "Reiniciando el router…"
        self.status_lbl.color = GRAY

        def _done(_result, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED

        self.app.run_session_action(lambda s: s.reboot(), _done)

    def _copy_diagnostics(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = "Recogiendo diagnóstico…"
        self.status_lbl.color = GRAY

        def _done(result, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED
                return
            dumps, errors = result
            lines = []
            for name, data in dumps.items():
                lines.append(f"=== {name} ===")
                try:
                    # Sin IMEI/IMSI/ICCID/serie/teléfono en claro (H-07).
                    lines.append(json.dumps(mask_sensitive(data),
                                            ensure_ascii=False,
                                            default=str, indent=1)[:4000])
                except Exception:  # noqa: BLE001 - se usa str() y ya
                    lines.append(str(data)[:4000])
            for name, err in errors.items():
                lines.append(f"=== {name} (error) ===\n{err}")
            text = "\n".join(lines)
            if copy_text(text):
                self.status_lbl.text = (
                    "Diagnóstico copiado al portapapeles.")
                self.status_lbl.color = GREEN
            else:
                self.status_lbl.text = (
                    "No se pudo copiar al portapapeles.")
                self.status_lbl.color = RED

        self.app.run_session_action(
            lambda s: s.collect_diagnostics(), _done)

    def _check_whitelist(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = "Comprobando listas blancas…"
        self.status_lbl.color = GRAY

        def _done(report, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED
                return
            self.status_lbl.text = report.title
            self.status_lbl.color = GREEN
            _info_popup("Listas blancas",
                        f"{report.title}\n\n{report.detail}").open()

        self.app.run_session_action(
            lambda s: run_whitelist_check(), _done)
