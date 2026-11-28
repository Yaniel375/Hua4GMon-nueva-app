"""Pantalla Bandas — Hua4GMon nueva (rediseño «negro cristalino»).

La interfaz de bloqueo de bandas (la misma que vive en Red), que
se abre desde el botón «Bandas» del hero de Inicio. Usa el panel
compartido ``ui/bandlock.py``: las acciones son las reales del
núcleo y el estado se lee del router al entrar.
"""
from __future__ import annotations

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from ui.bandlock import BandLockPanel
from ui.common import DemoPill, _label, _pill_button
from ui.theme import BG


class BandsScreen(Screen):
    """Bloqueo de bandas (desde Inicio)."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app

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

        back = _pill_button("Atrás", height=44)
        back.size_hint_x = None
        back.width = dp(120)
        back.bind(on_release=lambda *_: self.app.go("inicio"))
        box.add_widget(back)

        box.add_widget(_label("Bandas", size=28, bold=True, height=40))

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        self.panel = BandLockPanel(app)
        box.add_widget(self.panel)
        self.reset()

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar)."""
        self.scroll.scroll_y = 0

    def on_enter(self, *_args) -> None:
        """Al entrar se lee la configuración del router."""
        self.panel.refresh_config()

    def set_demo(self, demo: bool) -> None:
        self.demo_pill.set_visible(demo)

    def reset(self) -> None:
        self.demo_pill.set_visible(False)
        self.panel.reset()

    def update_snapshot(self, snap, state) -> None:
        self.panel.update_snapshot(snap, state)
