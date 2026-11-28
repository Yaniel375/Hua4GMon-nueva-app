"""Panel de bloqueo de bandas (compartido por Red y por la pantalla
Bandas).

Ejecuta las acciones reales del núcleo (``core/band_lock.py``,
``RouterSession``): nada se simula y no se cambia la lógica. Las
lecturas y escrituras de red corren en hilo de fondo a través de
``app.run_session_action``; el panel solo muestra el resultado.

``on_config`` recibe la configuración leída (``RouterConfig``) para
que la pantalla Red actualice también la antena con la misma
lectura.
"""
from __future__ import annotations

from kivy.animation import Animation
from kivy.graphics import Color, Ellipse, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import ListProperty, NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.widget import Widget

from core.band_lock import lock_warnings, lockable_bands
from core.constants import BAND_FREQ_MAP
from core.errors import humanize_error
from ui.common import (
    _button,
    _confirm_popup,
    _label,
    _section_card,
    _wrap_label,
)
from ui.theme import CARD, GRAY, GREEN, RED, WHITE

# Color de la pista del interruptor cuando está apagado (gris iOS).
_SWITCH_OFF = (0x3A / 255, 0x3A / 255, 0x3C / 255, 1)

# Datos por banda para las filas estilo Apple (frecuencia, EARFCN y
# ancho máximo, de la referencia del usuario). Para bandas fuera de
# la tabla solo se muestra la frecuencia del núcleo y «EARFCN —».
BAND_INFO: dict[int, tuple[str, int, int]] = {
    1: ("2100 MHz", 500, 20),
    3: ("1800 MHz", 1300, 20),
    7: ("2600 MHz", 2850, 20),
    8: ("900 MHz", 3500, 10),
    20: ("800 MHz", 6150, 10),
    28: ("700 MHz", 9210, 10),
    38: ("2600 MHz", 37750, 20),
}


class _ToggleSwitch(Widget):
    """Interruptor estilo Apple: pista gris/verde y círculo blanco
    que se desliza con animación (0,2 s)."""

    _knob_x = NumericProperty(0)
    _track_color = ListProperty(list(_SWITCH_OFF))

    def __init__(self, active: bool = False, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(51), dp(31))
        self._active = active
        with self.canvas:
            self._track_rgba = Color(*_SWITCH_OFF)
            self._track = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(15.5)] * 4)
            Color(1, 1, 1, 1)
            self._knob = Ellipse(pos=self.pos, size=(dp(27), dp(27)))
        self.bind(pos=self._redraw, size=self._redraw,
                  _knob_x=self._redraw, _track_color=self._redraw)
        self._apply(active, animate=False)

    @property
    def active(self) -> bool:
        return self._active

    def set_active(self, value: bool, animate: bool = True) -> None:
        if value == self._active:
            return
        self._active = value
        self._apply(value, animate=animate)

    def _apply(self, active: bool, animate: bool) -> None:
        target_x = dp(22) if active else dp(2)
        target_color = list(GREEN) if active else list(_SWITCH_OFF)
        Animation.cancel_all(self, "_knob_x", "_track_color")
        if animate:
            Animation(_knob_x=target_x, _track_color=target_color,
                      duration=0.2, t="out_quad").start(self)
        else:
            self._knob_x = target_x
            self._track_color = target_color

    def _redraw(self, *_args) -> None:
        self._track.pos = self.pos
        self._track.size = self.size
        self._track_rgba.rgba = self._track_color
        knob = dp(27)
        self._knob.pos = (self.x + self._knob_x, self.y + dp(2))
        self._knob.size = (knob, knob)


def _divider() -> Widget:
    """Línea fina entre filas (blanco 8 %, estilo lista de Apple)."""
    line = Widget(size_hint_y=None, height=dp(1))
    with line.canvas:
        Color(1, 1, 1, 0.08)
        rect = Rectangle(pos=line.pos, size=line.size)
    line.bind(pos=lambda i, p: setattr(rect, "pos", p),
              size=lambda i, s: setattr(rect, "size", s))
    return line


class _BandRow(ButtonBehavior, BoxLayout):
    """Fila de banda estilo Apple: nombre, EARFCN y ancho, interruptor.

    Tocar en cualquier parte de la fila cambia la selección y el
    interruptor se desliza con animación."""

    _highlight = NumericProperty(0)

    def __init__(self, band: int, selected: bool, on_toggle,
                 **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing = dp(12)
        self.padding = (dp(4), 0)
        self.size_hint_y = None
        self.height = dp(64)
        self.band = band
        self._on_toggle = on_toggle
        with self.canvas.before:
            self._hl_color = Color(1, 1, 1, 0)
            self._hl_rect = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(12)] * 4)
        self.bind(pos=self._redraw_hl, size=self._redraw_hl,
                  _highlight=self._redraw_hl)
        info = BAND_INFO.get(band)
        if info is not None:
            freq, earfcn, bw = info
            title = f"B{band} · {freq}"
            sub = f"EARFCN {earfcn} · hasta {bw} MHz"
        else:
            freq = BAND_FREQ_MAP.get(band)
            title = f"B{band}" + (f" · {freq} MHz"
                                  if freq and freq.isdigit() else "")
            sub = "EARFCN —"
        text_wrap = AnchorLayout(anchor_x="left", anchor_y="center")
        text_col = BoxLayout(orientation="vertical", spacing=dp(2),
                             size_hint=(1, None), height=dp(46))
        text_col.add_widget(_label(title, size=18, bold=True, height=24))
        text_col.add_widget(_label(sub, size=14, color=GRAY, height=20))
        text_wrap.add_widget(text_col)
        self.add_widget(text_wrap)
        switch_wrap = AnchorLayout(size_hint_x=None, width=dp(51),
                                   anchor_x="center", anchor_y="center")
        self.switch = _ToggleSwitch(active=selected)
        switch_wrap.add_widget(self.switch)
        self.add_widget(switch_wrap)

    def _redraw_hl(self, *_args) -> None:
        self._hl_rect.pos = self.pos
        self._hl_rect.size = self.size
        self._hl_color.a = self._highlight

    def on_state(self, _inst, value) -> None:
        Animation.cancel_all(self, "_highlight")
        target = 0.08 if value == "down" else 0
        Animation(_highlight=target, duration=0.15).start(self)

    def on_release(self, *_args) -> None:
        self._on_toggle(self.band)

    def set_selected(self, value: bool) -> None:
        self.switch.set_active(value, animate=True)


class BandLockPanel(BoxLayout):
    """Bloqueo de bandas con contador de selección en vivo."""

    def __init__(self, app, on_config=None, **kwargs) -> None:
        super().__init__(orientation="vertical", **kwargs)
        # Altura propia: sin esto el panel aporta 0 a la altura del
        # ScrollView que lo contiene y su contenido se desborda
        # (en Red y en Bandas se dibujaba sobre el título).
        self.size_hint_y = None
        self.bind(minimum_height=self.setter("height"))
        self.app = app
        self._on_config_cb = on_config
        self._bands: list[int] = []
        self._selected: set[int] = set()
        self._locked: list[int] | None = None
        self._busy = False
        self._last_snap = None
        self._last_state = None

        card, body = _section_card("Bloqueo de bandas")
        self.lock_status = _label("Bandas actuales: sin datos", size=14,
                                  color=GRAY, height=22)
        body.add_widget(self.lock_status)
        self.band_list = BoxLayout(orientation="vertical", spacing=0,
                                   size_hint_y=None)
        self.band_list.bind(minimum_height=self.band_list.setter("height"))
        body.add_widget(self.band_list)
        self.counter_lbl = _label("Ninguna banda elegida", size=13,
                                  color=GRAY, height=20)
        body.add_widget(self.counter_lbl)
        self.band_hint = _label("Pulsa Actualizar para leer las bandas.",
                                size=13, color=GRAY, height=20)
        body.add_widget(self.band_hint)

        apply_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                              size_hint_y=None, height=dp(48))
        self.apply_btn = _button("Aplicar Band Lock", GREEN, height=48)
        self.apply_btn.bind(on_release=lambda *_: self._apply_lock())
        apply_row.add_widget(self.apply_btn)
        self.auto_btn = _button("Todas (AUTO)", CARD, height=48)
        self.auto_btn.bind(on_release=lambda *_: self._apply_auto())
        apply_row.add_widget(self.auto_btn)
        body.add_widget(apply_row)

        restore_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                                size_hint_y=None, height=dp(48))
        self.restore_btn = _button("Restaurar", CARD, height=48)
        self.restore_btn.bind(
            on_release=lambda *_: self._apply_restore())
        restore_row.add_widget(self.restore_btn)
        self.refresh_btn = _button("Actualizar", CARD, height=48)
        self.refresh_btn.bind(
            on_release=lambda *_: self.refresh_config())
        restore_row.add_widget(self.refresh_btn)
        body.add_widget(restore_row)
        self.add_widget(card)

        self.status_lbl = _wrap_label("Sin datos", size=13, color=GRAY)
        self.add_widget(self.status_lbl)
        self.reset()

    # ---- estado ----

    @property
    def locked(self) -> list[int] | None:
        """Bandas fijadas en el router: [] = AUTO, None = sin leer."""
        return self._locked

    def reset(self) -> None:
        self._bands = []
        self._selected = set()
        self._locked = None
        self._busy = False
        self._refresh_band_list()
        self.lock_status.text = "Bandas actuales: sin datos"
        self.counter_lbl.text = "Ninguna banda elegida"
        self.status_lbl.text = "Sin datos"

    def update_snapshot(self, snap, state) -> None:
        """Guarda el último snapshot para las advertencias de Band Lock."""
        self._last_snap = snap
        self._last_state = state

    # ---- configuración (lectura) ----

    def refresh_config(self) -> None:
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = "Leyendo configuración del router…"
        self.status_lbl.color = GRAY
        self.app.run_session_action(
            lambda s: s.read_config(), self._on_config)

    def _on_config(self, config, exc) -> None:
        self._set_busy(False)
        if exc is not None:
            self.status_lbl.text = f"Error: {humanize_error(exc)}"
            self.status_lbl.color = RED
            return
        self._locked = config.locked
        session = self.app.session
        supported = list(getattr(session, "supported_bands", []) or [])
        observed = set()
        state = getattr(self, "_last_state", None)
        if state is not None:
            observed = set(state.observed_bands or [])
        self._bands = lockable_bands(supported, observed)
        if self._locked:
            self._selected = set(self._locked)
        else:
            self._selected = set()
        self._refresh_band_list()
        if self._locked is None:
            self.lock_status.text = "Bandas actuales: sin datos"
        elif not self._locked:
            self.lock_status.text = "Bandas actuales: AUTO (todas)"
        else:
            self.lock_status.text = (
                "Bandas actuales: "
                + "+".join(f"B{b}" for b in self._locked))
        self.lock_status.color = WHITE
        self.band_hint.text = ("Toca el interruptor de cada banda "
                               "y pulsa Aplicar.")
        self.status_lbl.text = "Configuración actualizada."
        self.status_lbl.color = GREEN
        if self._on_config_cb is not None:
            self._on_config_cb(config)

    def _refresh_band_list(self) -> None:
        self.band_list.clear_widgets()
        self._band_rows: dict[int, _BandRow] = {}
        if not self._bands:
            hint = Label(text="Sin bandas para mostrar", font_size=sp(14),
                         color=GRAY, halign="center", valign="middle",
                         size_hint_y=None, height=dp(48))
            hint.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            self.band_list.add_widget(hint)
        else:
            for index, band in enumerate(self._bands):
                if index:
                    self.band_list.add_widget(_divider())
                row = _BandRow(band, selected=band in self._selected,
                               on_toggle=self._toggle_band)
                self._band_rows[band] = row
                self.band_list.add_widget(row)
        self._refresh_counter()

    def _refresh_counter(self) -> None:
        chosen = sorted(self._selected)
        if not chosen:
            self.counter_lbl.text = "Ninguna banda elegida"
        elif len(chosen) == 1:
            self.counter_lbl.text = f"1 elegida: B{chosen[0]}"
        else:
            self.counter_lbl.text = (
                f"{len(chosen)} elegidas: "
                + "+".join(f"B{b}" for b in chosen))

    def _toggle_band(self, band: int) -> None:
        if band in self._selected:
            self._selected.discard(band)
        else:
            self._selected.add(band)
        row = self._band_rows.get(band)
        if row is not None:
            row.set_selected(band in self._selected)
        self._refresh_counter()

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        for btn in (self.apply_btn, self.auto_btn, self.restore_btn,
                    self.refresh_btn):
            btn.disabled = busy

    # ---- Band Lock (escritura) ----

    def _apply_lock(self) -> None:
        bands = sorted(self._selected)
        if not bands:
            self.status_lbl.text = "Elige al menos una banda."
            self.status_lbl.color = RED
            return
        snap = getattr(self, "_last_snap", None)
        warnings = lock_warnings(bands, snap)
        label = "+".join(f"B{b}" for b in bands)
        message = f"Fijar solo las bandas {label}."
        if warnings:
            message += "\n\n" + "\n".join(f"• {w}" for w in warnings)
        popup = _confirm_popup(
            "Aplicar Band Lock", message, "Aplicar",
            lambda: self._run_plan(
                lambda s: s.plan_band_lock(bands),
                f"Band Lock {label}"))
        popup.open()

    def _apply_auto(self) -> None:
        popup = _confirm_popup(
            "Todas (AUTO)",
            "Volver a todas las bandas LTE (modo automático).",
            "Aplicar",
            lambda: self._run_plan(
                lambda s: s.plan_all_bands(), "AUTO"))
        popup.open()

    def _apply_restore(self) -> None:
        if self.app.session is None:
            self.status_lbl.text = "Sin conexión con el router."
            self.status_lbl.color = RED
            return
        if getattr(self.app.session, "original_net_mode", None) is None:
            self.status_lbl.text = (
                "No hay configuración original guardada en esta sesión.")
            self.status_lbl.color = RED
            return
        popup = _confirm_popup(
            "Restaurar",
            "Devolver la configuración de red a como estaba al conectar.",
            "Restaurar",
            lambda: self._run_plan(
                lambda s: s.plan_restore_original(), "Restaurar"))
        popup.open()

    def _run_plan(self, plan_fn, label: str) -> None:
        """Planifica y aplica en hilo de fondo; luego relee."""
        if self._busy:
            return
        self._set_busy(True)
        self.status_lbl.text = f"Aplicando {label}…"
        self.status_lbl.color = GRAY

        def _do(session):
            plan = plan_fn(session)
            if plan is None:
                raise ValueError("No se pudo planificar el cambio.")
            return session.apply_plan(plan)

        def _done(confirmed, exc):
            self._set_busy(False)
            if exc is not None:
                self.status_lbl.text = f"Error: {humanize_error(exc)}"
                self.status_lbl.color = RED
                return
            if confirmed:
                self.status_lbl.text = f"{label} aplicado (confirmado)."
                self.status_lbl.color = GREEN
            else:
                self.status_lbl.text = (
                    f"{label} enviado, sin confirmar por el router.")
                self.status_lbl.color = (0xE8 / 255, 0xA3 / 255,
                                         0x1A / 255, 1)
            self.refresh_config()

        self.app.run_session_action(_do, _done)
