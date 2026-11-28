"""Pantalla Señal — Hua4GMon nueva (rediseño «negro cristalino»).

Cabecera con operador y tecnología, banner DEMO ámbar, tarjeta de
salud con anillo de progreso, cuadrícula 2×2 de mini-tarjetas
(SINR, RSRP, RSRQ, RSSI), tarjeta Banda, Carrier Aggregation con
chips por portadora, tarjeta Celda y gráfico. Solo usa datos reales
del núcleo (``core/``): snapshots de SessionWorker, evaluate_signal
y calculate_overall_health de ``core/signal_analysis.py`` y
GraphViewport de ``core/graph.py``. No cambia cálculos ni umbrales;
los textos de estado rusos del núcleo se traducen aquí a español.
El color de calidad lo asigna el tema al nivel que calcula el
núcleo (``quality_rgba`` en ``ui/common.py``).

Resplandor radial menta detrás de la tarjeta principal (textura
radial), que las tarjetas muestran difuminado con el desenfoque
real de ``ui/blur.py``.
"""
from __future__ import annotations

import math
import time

from kivy.graphics import Color, Ellipse, Line, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from core.constants import BAND_FREQ_MAP
from core.graph import GraphViewport
from core.signal_analysis import calculate_overall_health, evaluate_signal
from ui.common import (
    CrystalCard,
    CrystalMixin,
    DemoPill,
    _Bar,
    _Chip,
    _label,
    _pill_button,
    _solid_card,
    _wrap_label,
    quality_rgba,
    radial_texture,
)
from ui.theme import (
    BG,
    CARD,
    FONT_MEDIUM,
    GRAY,
    GREEN,
    MINT,
    MINT_BORDER,
    R_MINI,
    R_SECTION,
    SPACE_S,
    WHITE,
    WHITE_65,
)

# Textos de estado del núcleo (rusos) → español.
STATUS_ES = {
    "Отличный": "Excelente",
    "Хороший": "Buena",
    "Средний": "Regular",
    "Плохой": "Mala",
    "Идеальный": "Ideal",
    "Шумный": "Con ruido",
    "Критичный": "Crítica",
    "Сильный": "Fuerte",
    "Нормальный": "Normal",
    "Слабый": "Débil",
    "Очень слабый": "Muy débil",
    "Загрузка/помехи": "Congestión/ruido",
    "Нет данных": "Sin datos",
    "Н/Д": "Sin datos",
}

PARAMS = ("sinr", "rsrp", "rsrq", "rssi")
PARAM_LABEL = {"sinr": "SINR", "rsrp": "RSRP", "rsrq": "RSRQ",
               "rssi": "RSSI", "band": "Banda"}
PARAM_UNIT = {"sinr": "dB", "rsrp": "dBm", "rsrq": "dB", "rssi": "dBm",
              "band": ""}
RAT_ES = {"lte": "4G LTE", "nr_nsa": "5G NSA", "nr_sa": "5G SA"}
HISTORY_MAX = 120


def _fmt(value, decimals: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:.{decimals}f}"


class _TechPill(Label, CrystalMixin):
    """Píldora verde con la tecnología (5G NSA / 4G LTE)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(text="—", font_size=sp(13), bold=True,
                         color=(0, 0, 0, 1), halign="center",
                         valign="middle", size_hint=(None, None),
                         size=(dp(76), dp(30)), **kwargs)
        self._init_crystal(radius=15, fill=MINT)
        self.set_crystal_border(MINT_BORDER)


class _Ring(Widget):
    """Anillo de progreso de 104 dp: pista de vidrio, arco de color
    con extremos redondeados y halo suave."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(104), dp(104))
        self._fraction = 0.0
        self._color = MINT
        with self.canvas:
            Color(1, 1, 1, 0.08)
            self._track = Line(circle=(0, 0, 0, 0, 360), width=dp(9))
            self._halo_color = Color(MINT[0], MINT[1], MINT[2], 0.20)
            self._halo = Line(circle=(0, 0, 0, 0, 360), width=dp(13))
            self._arc_color = Color(*MINT)
            self._arc = Line(circle=(0, 0, 0, 0, 360), width=dp(9))
            self._cap_color = Color(*MINT)
            self._cap1 = Ellipse(size=(dp(9), dp(9)))
            self._cap2 = Ellipse(size=(dp(9), dp(9)))
        self.bind(pos=self._redraw, size=self._redraw)

    def set(self, fraction: float, color) -> None:
        self._fraction = max(0.0, min(1.0, fraction))
        self._color = color
        self._redraw()

    def _redraw(self, *_args) -> None:
        cx, cy = self.center_x, self.center_y
        r = min(self.width, self.height) / 2 - dp(6)
        self._track.circle = (cx, cy, r, 0, 360)
        frac = self._fraction
        start = 450 - 360 * frac
        self._halo.circle = (cx, cy, r, start, 450)
        self._arc.circle = (cx, cy, r, start, 450)
        self._arc_color.rgba = self._color
        self._halo_color.rgba = (self._color[0], self._color[1],
                                 self._color[2],
                                 0.20 if frac > 0.001 else 0.0)
        cap_alpha = 1.0 if frac > 0.001 else 0.0
        self._cap_color.rgba = (self._color[0], self._color[1],
                                self._color[2], cap_alpha)
        a0 = math.radians(90)
        self._cap1.pos = (cx + r * math.cos(a0) - dp(4.5),
                          cy + r * math.sin(a0) - dp(4.5))
        a1 = math.radians(90 - 360 * frac)
        self._cap2.pos = (cx + r * math.cos(a1) - dp(4.5),
                          cy + r * math.sin(a1) - dp(4.5))


class _GraphWidget(Widget):
    """Gráfico de línea con los segmentos de GraphViewport."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = dp(180)
        self._viewport: GraphViewport | None = None
        self._line_color = GREEN
        self.bind(pos=self._redraw, size=self._redraw)

    def draw(self, viewport: GraphViewport, line_color) -> None:
        self._viewport = viewport
        self._line_color = line_color
        self._redraw()

    def _redraw(self, *_args) -> None:
        self.canvas.clear()
        with self.canvas:
            Color(1, 1, 1, 0.04)
            Rectangle(pos=self.pos, size=self.size)
            Color(1, 1, 1, 0.08)
            for frac in (0.25, 0.5, 0.75):
                y = self.y + self.height * frac
                Line(points=[self.x, y, self.x + self.width, y], width=1)
            if self._viewport is None:
                return
            segments = self._viewport.segments()
            if not segments:
                return
            Color(*self._line_color)
            points = []
            for x0, y0, x1, y1 in segments:
                points += [self.x + x0 * self.width,
                           self.y + y0 * self.height,
                           self.x + x1 * self.width,
                           self.y + y1 * self.height]
            Line(points=points, width=dp(2), joint="round", cap="round")


class SignalScreen(Screen):
    """Señal: salud con anillo, cuadrícula 2×2, Banda, CA y gráfico."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self._param = "sinr"
        self._paused = False
        self._peak: float | None = None
        self._history: dict[str, list[float]] = {p: [] for p in PARAMS}
        self._times: list[float] = []
        self._t0 = time.monotonic()
        self._viewport = GraphViewport()
        self._demo = False

        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            Color(MINT[0], MINT[1], MINT[2], 0.16)
            self._glow = Ellipse(pos=(0, 0), size=(dp(440), dp(440)),
                                 texture=radial_texture())
        self.bind(pos=self._update_bg, size=self._update_bg)

        scroll = ScrollView(size_hint=(1, 1))
        self.scroll = scroll
        box = BoxLayout(orientation="vertical", spacing=dp(SPACE_S),
                        padding=(dp(SPACE_S), dp(SPACE_S), dp(SPACE_S),
                                 dp(110)),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        scroll.add_widget(box)
        self.add_widget(scroll)

        # Cabecera: operador + tecnología.
        head = BoxLayout(orientation="horizontal", spacing=dp(8),
                         size_hint_y=None, height=dp(40))
        self.operator_lbl = _label("—", size=28, bold=True, height=40)
        head.add_widget(self.operator_lbl)
        self.rat_lbl = _TechPill()
        head.add_widget(self.rat_lbl)
        box.add_widget(head)

        self.plmn_lbl = _label("—", size=14, color=WHITE_65, height=20)
        box.add_widget(self.plmn_lbl)

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        # Tarjeta de salud con anillo.
        health = CrystalCard(size_hint_y=None, radius=R_SECTION,
                             padding=16)
        health.height = dp(140)
        hrow = BoxLayout(orientation="horizontal", spacing=dp(16),
                         size_hint_y=None, height=dp(104))
        ring_box = FloatLayout(size_hint=(None, None),
                               size=(dp(104), dp(104)))
        self._ring = _Ring(pos_hint={"center_x": 0.5, "center_y": 0.5})
        ring_box.add_widget(self._ring)
        self.health_pct = Label(text="—", font_size=sp(22), bold=True,
                                color=WHITE, halign="center",
                                valign="middle", size_hint=(None, None),
                                size=(dp(104), dp(104)),
                                pos_hint={"center_x": 0.5,
                                          "center_y": 0.5})
        ring_box.add_widget(self.health_pct)
        hrow.add_widget(ring_box)
        right = BoxLayout(orientation="vertical", spacing=dp(4))
        right.add_widget(_label("SALUD DE SEÑAL", size=12, color=WHITE_65,
                                height=16, font_name=FONT_MEDIUM,
                                tracking=True))
        self.health_status = Label(text="Sin datos", font_size=sp(28),
                                   bold=True, color=WHITE, halign="left",
                                   valign="middle", size_hint_y=None,
                                   height=dp(36))
        self.health_status.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        right.add_widget(self.health_status)
        self.health_support = _wrap_label("Sin datos", size=14,
                                          color=WHITE_65)
        right.add_widget(self.health_support)
        hrow.add_widget(right)
        health.add_widget(hrow)
        box.add_widget(health)

        # Cuadrícula 2×2 de mini-tarjetas: SINR, RSRP, RSRQ y RSSI.
        self._cards: dict[str, dict] = {}
        cards_grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None,
                                height=dp(124 * 2 + 10))
        for key in ("sinr", "rsrp", "rsrq", "rssi"):
            cards_grid.add_widget(self._crystal_metric_card(key))
        box.add_widget(cards_grid)

        # Tarjeta Banda.
        band = CrystalCard(size_hint_y=None, radius=R_SECTION, padding=14)
        band.height = dp(76)
        band_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                             size_hint_y=None, height=dp(48))
        left = BoxLayout(orientation="vertical", spacing=dp(2))
        left.add_widget(_label("BANDA", size=12, color=WHITE_65,
                               height=16, font_name=FONT_MEDIUM,
                               tracking=True))
        self.band_detail = _label("Sin datos de banda", size=14,
                                  color=WHITE_65, height=20)
        left.add_widget(self.band_detail)
        band_row.add_widget(left)
        self.band_value = Label(text="—", font_size=sp(32), bold=True,
                                color=WHITE, halign="right",
                                valign="middle", size_hint=(None, None),
                                size=(dp(130), dp(48)))
        self.band_value.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        band_row.add_widget(self.band_value)
        band.add_widget(band_row)
        box.add_widget(band)

        # Carrier Aggregation con chips por portadora.
        ca = CrystalCard(size_hint_y=None, radius=R_SECTION, padding=14)
        ca.height = dp(104)
        self.ca_title = _label("Carrier Aggregation", size=15, bold=True,
                               height=22)
        ca.add_widget(self.ca_title)
        self.ca_chips = BoxLayout(orientation="horizontal", spacing=dp(8),
                                  size_hint_y=None, height=dp(32))
        ca.add_widget(self.ca_chips)
        self.ca_total = _label("", size=13, color=WHITE_65, height=18)
        ca.add_widget(self.ca_total)
        box.add_widget(ca)

        # Tarjeta Celda (eNb, CI, TAC y PCI en dos líneas).
        cell_card = CrystalCard(size_hint_y=None, radius=R_SECTION,
                                padding=14)
        cell_card.height = dp(76)
        self.cell_lbl = Label(text="Celda sin datos", font_size=sp(14),
                             color=WHITE_65, halign="left", valign="middle",
                             size_hint_y=None, height=dp(48),
                             line_height=1.6)
        self.cell_lbl.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        cell_card.add_widget(self.cell_lbl)
        box.add_widget(cell_card)

        # Gráfico.
        graph_card = _solid_card()
        graph_head = BoxLayout(orientation="horizontal", spacing=dp(8),
                               size_hint_y=None, height=dp(26))
        self.graph_title = _label("Gráfico de señal", size=15, bold=True,
                                  height=26)
        graph_head.add_widget(self.graph_title)
        self.graph_peak = _label("", size=13, color=WHITE_65, height=26)
        self.graph_peak.size_hint_x = None
        self.graph_peak.width = dp(120)
        self.graph_peak.halign = "right"
        graph_head.add_widget(self.graph_peak)
        graph_card.add_widget(graph_head)

        param_row = BoxLayout(orientation="horizontal", spacing=dp(6),
                              size_hint_y=None, height=dp(40))
        self._param_btns: dict[str, Button] = {}
        for key in PARAMS:
            btn = _pill_button(PARAM_LABEL[key], CARD, height=40)
            btn.bind(on_release=lambda _b, k=key: self.set_param(k))
            self._param_btns[key] = btn
            param_row.add_widget(btn)
        graph_card.add_widget(param_row)

        self.graph = _GraphWidget()
        graph_card.add_widget(self.graph)
        self.graph_range = _label("", size=12, color=WHITE_65, height=18)
        graph_card.add_widget(self.graph_range)

        graph_ctrl = BoxLayout(orientation="horizontal", spacing=dp(8),
                               size_hint_y=None, height=dp(48))
        self.pause_btn = _pill_button("Pausar", CARD, height=48)
        self.pause_btn.bind(on_release=lambda *_: self.toggle_pause())
        graph_ctrl.add_widget(self.pause_btn)
        self.clear_btn = _pill_button("Limpiar", CARD, height=48)
        self.clear_btn.bind(on_release=lambda *_: self.clear_graph())
        graph_ctrl.add_widget(self.clear_btn)
        graph_card.add_widget(graph_ctrl)
        graph_card.height = dp(26 + 40 + 180 + 18 + 48 + 4 * 4 + 24)
        box.add_widget(graph_card)

        # Desconectar y estado.
        self.disconnect_btn = _pill_button("Desconectar", CARD, height=52)
        self.disconnect_btn.bind(
            on_release=lambda *_: self.app.on_disconnect())
        box.add_widget(self.disconnect_btn)
        self.status_lbl = _label("Recibiendo datos…", size=13,
                                 color=WHITE_65, height=20)
        box.add_widget(self.status_lbl)

        self.reset()
        self._refresh_param_buttons()

    def _update_bg(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._glow.pos = (self.center_x - dp(220), self.top - dp(400))
        self._glow.size = (dp(440), dp(440))

    # ---- mini-tarjetas de métrica ----

    def _crystal_metric_card(self, key: str) -> BoxLayout:
        card = CrystalCard(size_hint_y=None, radius=R_MINI, padding=12)
        card.height = dp(124)
        title = _label(PARAM_LABEL[key], size=12, color=WHITE_65, height=16,
                       font_name=FONT_MEDIUM, tracking=True)
        card.add_widget(title)
        row = BoxLayout(orientation="horizontal", spacing=dp(2),
                        size_hint_y=None, height=dp(40))
        value = Label(text="—", font_size=sp(30), bold=True, color=WHITE,
                      halign="left", valign="middle", size_hint_y=None,
                      height=dp(40))
        value.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        row.add_widget(value)
        unit = _label(PARAM_UNIT[key], size=14, color=WHITE_65, height=40)
        unit.size_hint_x = None
        unit.width = dp(34)
        row.add_widget(unit)
        card.add_widget(row)
        status = _label("Sin datos", size=13, color=GRAY, height=18)
        card.add_widget(status)
        bar = _Bar(height=6)
        card.add_widget(bar)
        self._cards[key] = {"value": value, "status": status, "bar": bar}
        return card

    # ---- estado ----

    def reset(self) -> None:
        """Vuelve a 'sin datos' y limpia el historial del gráfico."""
        self._history = {p: [] for p in PARAMS}
        self._times = []
        self._t0 = time.monotonic()
        self._peak = None
        self._paused = False
        self._viewport = GraphViewport()
        self._viewport.param = self._param
        self.pause_btn.text = "Pausar"
        self.operator_lbl.text = "—"
        self.rat_lbl.text = "—"
        self.plmn_lbl.text = "—"
        self.cell_lbl.text = "Celda sin datos"
        self._ring.set(0.0, GRAY)
        self.health_pct.text = "—"
        self.health_pct.color = WHITE
        self.health_status.text = "Sin datos"
        self.health_status.color = WHITE
        self.health_support.text = "Sin datos"
        self.health_support.color = WHITE_65
        for card in self._cards.values():
            card["value"].text = "—"
            card["value"].color = WHITE
            card["status"].text = "Sin datos"
            card["status"].color = GRAY
            card["bar"].set(0.0, GRAY)
        self.band_value.text = "—"
        self.band_detail.text = "Sin datos de banda"
        self.ca_title.text = "Carrier Aggregation"
        self.ca_title.color = WHITE
        self.ca_chips.clear_widgets()
        self.ca_total.text = "Sin datos de agregación"
        self.graph_peak.text = ""
        self.graph_range.text = ""
        self.graph.draw(self._viewport, GREEN)
        self.status_lbl.text = "Recibiendo datos…"

    def set_demo(self, demo: bool) -> None:
        self._demo = demo
        self.demo_pill.set_visible(demo)

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar el gráfico)."""
        self.scroll.scroll_y = 0

    # ---- controles del gráfico ----

    def set_param(self, key: str) -> None:
        if key == self._param:
            return
        self._param = key
        self._peak = None
        self._viewport = GraphViewport()
        self._viewport.param = key
        self._refresh_viewport()
        self._refresh_param_buttons()

    def _refresh_param_buttons(self) -> None:
        for key, btn in self._param_btns.items():
            btn.background_color = GREEN if key == self._param else CARD

    def toggle_pause(self) -> None:
        self._paused = not self._paused
        self.pause_btn.text = "Seguir" if self._paused else "Pausar"

    def clear_graph(self) -> None:
        self._history = {p: [] for p in PARAMS}
        self._times = []
        self._t0 = time.monotonic()
        self._peak = None
        self._viewport = GraphViewport()
        self._viewport.param = self._param
        self._refresh_viewport()

    # ---- actualización con snapshots reales ----

    def update_snapshot(self, snap, demo: bool = False) -> None:
        if demo != self._demo:
            self.set_demo(demo)

        # Cabecera: operador, PLMN, tecnología y celda.
        operator = (snap.operator or "").strip()
        self.operator_lbl.text = operator if operator else "—"
        rat = RAT_ES.get(snap.rat or "", (snap.rat or "").upper())
        self.rat_lbl.text = rat if rat else "—"
        plmn = (snap.plmn or "").strip()
        self.plmn_lbl.text = f"PLMN {plmn}" if plmn else "—"
        line1 = []
        if snap.enodeb is not None and snap.sector is not None:
            line1.append(f"eNb {snap.enodeb}:{snap.sector}")
        if snap.cell_id is not None:
            line1.append(f"CI {snap.cell_id}")
        line2 = []
        if snap.tac:
            line2.append(f"TAC {snap.tac}")
        if snap.pci is not None:
            line2.append(f"PCI {snap.pci}")
        lines = []
        if line1:
            lines.append(" · ".join(line1))
        if line2:
            lines.append(" · ".join(line2))
        self.cell_lbl.text = "\n".join(lines) if lines else "Celda sin datos"

        # Métricas principales.
        self._set_metric("sinr", snap.sinr)
        self._set_metric("rsrp", snap.rsrp)
        self._set_metric("rsrq", snap.rsrq)
        self._set_metric("rssi", snap.rssi)

        # Salud de señal (cálculo del núcleo).
        pct, _template, color = calculate_overall_health(snap.rsrp, snap.sinr)
        health_color = quality_rgba(color)
        if snap.rsrp is None or snap.sinr is None:
            self._ring.set(0.0, GRAY)
            self.health_pct.text = "—"
            self.health_pct.color = WHITE
            self.health_status.text = "Sin datos"
            self.health_status.color = WHITE
            self.health_support.text = "Sin datos"
        else:
            self._ring.set(pct / 100.0, health_color)
            self.health_pct.text = f"{pct}%"
            self.health_pct.color = health_color
            if pct >= 85:
                label = "Excelente"
            elif pct >= 65:
                label = "Buena"
            elif pct >= 35:
                label = "Regular"
            else:
                label = "Débil"
            self.health_status.text = label
            self.health_status.color = health_color
            self.health_support.text = (
                f"Conexión {label.lower()} en {rat}" if rat else
                f"Conexión {label.lower()}")

        # Banda (tarjeta: banda + EARFCN/frecuencia).
        self.band_value.text = snap.bands_compact or snap.band_label or "—"
        if snap.earfcn is not None:
            detail = f"EARFCN {snap.earfcn}"
            if snap.freq_mhz:
                detail += f" · {snap.freq_mhz:g} MHz"
            self.band_detail.text = detail
        else:
            self.band_detail.text = "Sin datos de banda"

        # Carrier Aggregation (solo lo que el módem entregó).
        self._update_ca(snap)

        # Historial del gráfico.
        if not self._paused:
            now = time.monotonic() - self._t0
            self._times.append(now)
            for key in PARAMS:
                value = getattr(snap, key)
                self._history[key].append(
                    value if value is not None else float("nan"))
            if len(self._times) > HISTORY_MAX:
                self._times = self._times[-HISTORY_MAX:]
                for key in PARAMS:
                    self._history[key] = self._history[key][-HISTORY_MAX:]
            self._refresh_viewport()

        self.status_lbl.text = (
            "Última actualización: "
            + time.strftime("%H:%M:%S", time.localtime()))

    def _set_metric(self, key: str, value) -> None:
        text, color, pct = evaluate_signal(key, value)
        color_rgba = quality_rgba(color)
        label = STATUS_ES.get(text, text)
        card = self._cards[key]
        card["value"].text = _fmt(value, 1 if key == "rsrq" else 0)
        if value is not None:
            card["value"].color = color_rgba
        else:
            card["value"].color = WHITE
        card["status"].text = label
        card["status"].color = color_rgba
        card["bar"].set(pct / 100.0, color_rgba)

    def _update_ca(self, snap) -> None:
        carriers = snap.lte_carriers or ()
        self.ca_chips.clear_widgets()
        if len(carriers) > 1:
            total = sum(c.bandwidth for c in carriers)
            self.ca_title.text = "Carrier Aggregation · CA"
            self.ca_title.color = GREEN
            for index, carrier in enumerate(carriers):
                freq = BAND_FREQ_MAP.get(carrier.band, str(carrier.band))
                self.ca_chips.add_widget(_Chip(
                    f"B{carrier.band} · {freq}",
                    accent="mint" if index == 0 else None))
            self.ca_total.text = (
                f"Total: {total:g} MHz · {len(carriers)} portadoras")
        elif snap.ca is False:
            self.ca_title.text = "Carrier Aggregation"
            self.ca_title.color = WHITE
            self.ca_total.text = "Sin agregación (una portadora)"
        elif snap.ca is True:
            # CA activa pero el módem no desglosó las portadoras:
            # se muestra la etiqueta de banda, sin inventar PCC/SCC.
            self.ca_title.text = "Carrier Aggregation · CA"
            self.ca_title.color = GREEN
            self.ca_chips.add_widget(_Chip(
                snap.band_label or "CA activa", accent="mint"))
            self.ca_total.text = ""
        elif carriers:
            self.ca_title.text = "Carrier Aggregation"
            self.ca_title.color = WHITE
            only = carriers[0]
            freq = BAND_FREQ_MAP.get(only.band, str(only.band))
            self.ca_chips.add_widget(_Chip(f"B{only.band} · {freq}"))
            self.ca_total.text = snap.band_label or ""
        else:
            self.ca_title.text = "Carrier Aggregation"
            self.ca_title.color = WHITE
            self.ca_total.text = "Sin datos de agregación"

    def _refresh_viewport(self) -> None:
        values = self._history[self._param]
        finite = [v for v in values if not math.isnan(v)]
        self._peak = max(finite) if finite else None
        peak = self._peak
        self._viewport.update(list(values), list(self._times),
                              self._param, peak)
        last = values[-1] if values and values[-1] == values[-1] else None
        _text, color, _pct = evaluate_signal(self._param, last)
        line_color = quality_rgba(color)
        self.graph.draw(self._viewport, line_color)
        if peak is not None:
            self.graph_peak.text = (
                f"• máx {_fmt(peak, 1)} {PARAM_UNIT[self._param]}")
        else:
            self.graph_peak.text = ""
        lo, hi = self._viewport.y_range()
        self.graph_range.text = (
            f"Eje {PARAM_LABEL[self._param]}: {lo:g}…{hi:g} "
            f"{PARAM_UNIT[self._param]}")
