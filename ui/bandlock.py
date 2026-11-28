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

from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label

from core.band_lock import lock_warnings, lockable_bands
from core.errors import humanize_error
from ui.common import (
    _button,
    _confirm_popup,
    _label,
    _section_card,
    _wrap_label,
)
from ui.theme import CARD, GRAY, GREEN, RED, WHITE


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
        self.band_grid = GridLayout(cols=4, spacing=dp(6),
                                    size_hint_y=None, height=dp(48))
        body.add_widget(self.band_grid)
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
        self._refresh_band_grid()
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
        self._refresh_band_grid()
        if self._locked is None:
            self.lock_status.text = "Bandas actuales: sin datos"
        elif not self._locked:
            self.lock_status.text = "Bandas actuales: AUTO (todas)"
        else:
            self.lock_status.text = (
                "Bandas actuales: "
                + "+".join(f"B{b}" for b in self._locked))
        self.lock_status.color = WHITE
        self.band_hint.text = "Toca las bandas para elegirlas y pulsa Aplicar."
        self.status_lbl.text = "Configuración actualizada."
        self.status_lbl.color = GREEN
        if self._on_config_cb is not None:
            self._on_config_cb(config)

    def _refresh_band_grid(self) -> None:
        grid = self.band_grid
        grid.clear_widgets()
        self._band_btns: dict[int, Button] = {}
        if not self._bands:
            grid.height = dp(48)
            hint = Label(text="Sin bandas para mostrar", font_size=sp(14),
                         color=GRAY, halign="center", valign="middle",
                         size_hint_y=None, height=dp(48))
            hint.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            grid.add_widget(hint)
        else:
            rows = (len(self._bands) + 3) // 4
            grid.height = dp(rows * 48 + (rows - 1) * 6)
            for band in self._bands:
                selected = band in self._selected
                current = self._locked is not None and band in self._locked
                text = f"B{band}" + (" •" if current else "")
                btn = _button(text, GREEN if selected else CARD, height=48)
                btn.bind(on_release=lambda _b, b=band: self._toggle_band(b))
                self._band_btns[band] = btn
                grid.add_widget(btn)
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
        btn = self._band_btns.get(band)
        if btn is not None:
            btn.background_color = (
                GREEN if band in self._selected else CARD)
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
