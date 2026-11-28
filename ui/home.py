"""Pantalla Inicio — Hua4GMon nueva (rediseño «negro cristalino»).

Destino tras conectar: hero con el estado del bloqueo de bandas
(«Libre»/«Fijado», leído del router), sección Conexión y sección
Banda. Sin sección Módem (el usuario pidió quitarla). Todos los
valores son datos reales del núcleo; sin dato → «—». Los chips
«VoLTE activo» / «VoWiFi activo» NO se muestran: el núcleo no
entrega ese dato.

La barra de progreso de Conexión muestra el ancho de banda total
respecto a una portadora LTE completa (20 MHz = lleno): es una
aproximación de presentación de la barra del pliego, no un dato
del router.
"""
from __future__ import annotations

import math

from kivy.graphics import Color, Ellipse, Line, Rectangle, Triangle
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget

from core.signal_analysis import evaluate_signal
from ui.common import (
    CrystalMixin,
    DemoPill,
    _Bar,
    _Chip,
    _fill_viewport,
    _flex_spacer,
    _fmt_num,
    _label,
    _pill_button,
    _solid_card,
    quality_rgba,
    radial_texture,
)
from ui.theme import (
    AMBER,
    BG,
    CARD,
    FONT_MEDIUM,
    FONT_SEMIBOLD,
    LAVENDER,
    LAVENDER_BORDER,
    LAVENDER_GLASS,
    MINT,
    PINK_LAV,
    R_HERO,
    R_SECTION,
    SPACE_S,
    WHITE,
    WHITE_65,
)

RAT_ES = {"lte": "4G LTE", "nr_nsa": "5G NSA", "nr_sa": "5G SA"}


class _Cookie(AnchorLayout, CrystalMixin):
    """Contenedor «galleta» (cookie) con cristal de acento."""

    def __init__(self, size_dp: int = 64, radius: int = 20,
                 fill=LAVENDER_GLASS, border=LAVENDER_BORDER,
                 **kwargs) -> None:
        super().__init__(anchor_x="center", anchor_y="center", **kwargs)
        self.size_hint = (None, None)
        self.size = (dp(size_dp), dp(size_dp))
        self._init_crystal(radius=radius, fill=fill)
        self.set_crystal_border(border)


class _LockIcon(Widget):
    """Candado dibujado con trazo lavanda de 2 dp (sin emojis):
    grillete en semicírculo (polilínea explícita, sin ambigüedad
    de ángulos) + cuerpo redondeado + ojo de cerradura."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(32), dp(36))
        with self.canvas:
            Color(*LAVENDER)
            self._shackle = Line(points=[], width=dp(2), cap="round",
                                 joint="round")
            self._body = Line(rounded_rectangle=(0, 0, 0, 0, dp(5)),
                              width=dp(2))
            self._hole = Ellipse(size=(dp(3.5), dp(3.5)))
            self._stem = Line(points=[], width=dp(2), cap="round")
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *_args) -> None:
        cx = self.center_x
        body_x = self.x + dp(4)
        body_y = self.y + dp(2)
        body_w = dp(24)
        body_h = dp(18)
        self._body.rounded_rectangle = (body_x, body_y, body_w, body_h,
                                        dp(5))
        # Grillete: semicírculo de radio 8 centrado en el borde
        # superior del cuerpo; sus extremos caen sobre ese borde.
        cy = body_y + body_h
        r = dp(8)
        pts = []
        for i in range(25):
            a = math.pi * i / 24
            pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
        self._shackle.points = pts
        self._hole.pos = (cx - dp(1.75), body_y + dp(10))
        self._hole.size = (dp(3.5), dp(3.5))
        self._stem.points = [cx, body_y + dp(10), cx, body_y + dp(5)]


class _RefreshIcon(Widget):
    """Flecha circular de refrescar (trazo blanco de 2 dp)."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(24), dp(24))
        with self.canvas:
            Color(1, 1, 1, 1)
            self._arc = Line(circle=(0, 0, 0, 40, 320), width=dp(2),
                             cap="round")
            self._head = Triangle(points=(0, 0, 0, 0, 0, 0))
        self.bind(pos=self._redraw, size=self._redraw)

    def _redraw(self, *_args) -> None:
        cx, cy = self.center_x, self.center_y
        r = min(self.width, self.height) / 2 - dp(3)
        self._arc.circle = (cx, cy, r, 40, 320)
        a = math.radians(320)
        ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
        tx, ty = -math.sin(a), math.cos(a)
        nx, ny = -math.cos(a), -math.sin(a)
        tip = (ex + tx * dp(6), ey + ty * dp(6))
        p1 = (ex + nx * dp(3.5), ey + ny * dp(3.5))
        p2 = (ex - nx * dp(3.5), ey - ny * dp(3.5))
        self._head.points = [tip[0], tip[1], p1[0], p1[1], p2[0], p2[1]]


class _RoundButton(ButtonBehavior, _Cookie):
    """Botón circular de vidrio (44 dp)."""

    def __init__(self, **kwargs) -> None:
        from ui.theme import BORDER_LIGHT, GLASS
        super().__init__(size_dp=44, radius=22, fill=GLASS,
                         border=BORDER_LIGHT, **kwargs)


def _total_bandwidth(snap):
    """(texto, fracción): ancho total respecto a 20 MHz (1 portadora)."""
    carriers = snap.lte_carriers or ()
    if carriers:
        total = sum(c.bandwidth for c in carriers)
        return f"{total:g} MHz", min(1.0, total / 20.0)
    bw = (snap.dl_bandwidth or "").strip()
    if bw:
        text = bw.replace("MHz", " MHz")
        try:
            val = float(bw.lower().replace("mhz", "").strip())
            frac = min(1.0, val / 20.0)
        except ValueError:
            frac = 0.0
        return text, frac
    return "—", 0.0


class HomeScreen(Screen):
    """Inicio: hero de bloqueo, Conexión y Banda."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self._last_snap = None

        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
            Color(LAVENDER[0], LAVENDER[1], LAVENDER[2], 0.10)
            self._glow = Ellipse(pos=(0, 0), size=(dp(440), dp(440)),
                                 texture=radial_texture())
        self.bind(pos=self._update_bg, size=self._update_bg)

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        self.scroll = scroll
        box = BoxLayout(orientation="vertical", spacing=dp(SPACE_S),
                        padding=(dp(SPACE_S), dp(SPACE_S), dp(SPACE_S),
                                 dp(110)),
                        size_hint_y=None)
        _fill_viewport(box, scroll)
        scroll.add_widget(box)
        self.add_widget(scroll)

        # Barra superior: título + refrescar.
        top = BoxLayout(orientation="horizontal", spacing=dp(8),
                        size_hint_y=None, height=dp(44))
        title_box = BoxLayout(orientation="vertical", spacing=dp(2))
        title_box.add_widget(_label("Hua4GMon", size=26, bold=True,
                                    height=26))
        title_box.add_widget(_label("Monitor LTE/5G", size=13,
                                    color=WHITE_65, height=16))
        top.add_widget(title_box)
        self.refresh_btn = _RoundButton()
        self.refresh_btn.add_widget(_RefreshIcon())
        self.refresh_btn.bind(on_release=lambda *_: self._refresh_hero())
        top.add_widget(self.refresh_btn)
        box.add_widget(top)

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        # En pantallas altas el contenido queda centrado: el espacio
        # extra se reparte entre los dos separadores flexibles.
        box.add_widget(_flex_spacer())

        # Tarjeta hero (32 dp).
        hero = _solid_card(padding=20, radius=R_HERO)
        hero_row = BoxLayout(orientation="horizontal", spacing=dp(12),
                             size_hint_y=None, height=dp(64))
        state_box = BoxLayout(orientation="vertical", spacing=dp(4))
        self.hero_state = Label(text="—", font_size=sp(48), bold=True,
                                color=MINT, halign="left", valign="middle",
                                size_hint_y=None, height=dp(48))
        self.hero_state.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        state_box.add_widget(self.hero_state)
        self.hero_desc = _label("Sin datos de bandas.", size=14,
                                color=WHITE_65, height=20)
        state_box.add_widget(self.hero_desc)
        hero_row.add_widget(state_box)
        lock_cookie = _Cookie(size_dp=64, radius=20)
        lock_cookie.add_widget(_LockIcon())
        hero_row.add_widget(lock_cookie)
        hero.add_widget(hero_row)
        hero_btns = BoxLayout(orientation="horizontal", spacing=dp(8),
                              size_hint_y=None, height=dp(52))
        self.bands_btn = _pill_button("Bandas", LAVENDER, height=52)
        self.bands_btn.bind(on_release=lambda *_: self.app.go("bandas"))
        hero_btns.add_widget(self.bands_btn)
        self.cell_btn = _pill_button("Celda", CARD, height=52)
        self.cell_btn.bind(on_release=lambda *_: self.app.go("celda"))
        hero_btns.add_widget(self.cell_btn)
        hero.add_widget(hero_btns)
        self.hero_status = _label("", size=13, color=WHITE_65, height=20)
        hero.add_widget(self.hero_status)
        hero.height = dp(64 + 52 + 20 + 2 * 2 + 2 * 20)
        box.add_widget(hero)

        # Sección Conexión (título en lavanda).
        box.add_widget(_label("CONEXIÓN", size=12, color=LAVENDER,
                              bold=True, height=16,
                              font_name=FONT_MEDIUM, tracking=True))
        conn = _solid_card(padding=16, radius=R_SECTION)
        conn_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                             size_hint_y=None, height=dp(40))
        left = BoxLayout(orientation="vertical", spacing=dp(2))
        self.conn_op = _label("—", size=14, color=WHITE, height=20)
        left.add_widget(self.conn_op)
        self.conn_carriers = _label("", size=12, color=WHITE_65,
                                    height=16)
        left.add_widget(self.conn_carriers)
        conn_row.add_widget(left)
        self.conn_bw = Label(text="—", font_size=sp(24), bold=True,
                             color=WHITE, halign="right", valign="middle",
                             size_hint=(None, None),
                             size=(dp(110), dp(40)))
        self.conn_bw.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        conn_row.add_widget(self.conn_bw)
        conn.add_widget(conn_row)
        self.conn_bar = _Bar(height=12, gradient=(PINK_LAV, LAVENDER))
        conn.add_widget(self.conn_bar)
        metrics = BoxLayout(orientation="horizontal", spacing=dp(8),
                            size_hint_y=None, height=dp(48))
        self._metrics: dict[str, dict] = {}
        for key, unit in (("rsrp", "dBm"), ("rsrq", "dB"),
                          ("sinr", "dB")):
            col = BoxLayout(orientation="vertical", spacing=dp(2))
            col.add_widget(_label(key.upper(), size=11, color=WHITE_65,
                                  height=14, tracking=True))
            val = Label(text="—", font_size=sp(18), bold=True,
                        color=WHITE, halign="left", valign="middle",
                        size_hint_y=None, height=dp(24))
            val.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
            col.add_widget(val)
            self._metrics[key] = {"value": val, "unit": unit}
            metrics.add_widget(col)
        conn.add_widget(metrics)
        conn.height = dp(40 + 12 + 48 + 2 * 2 + 2 * 16)
        box.add_widget(conn)

        # Sección Banda.
        box.add_widget(_label("BANDA", size=12, color=LAVENDER, bold=True,
                              height=16, font_name=FONT_MEDIUM,
                              tracking=True))
        band = _solid_card(padding=16, radius=R_SECTION)
        band_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                             size_hint_y=None, height=dp(54))
        cookie4g = _Cookie(size_dp=54, radius=18)
        cookie4g.add_widget(Label(text="4G", font_size=sp(16), bold=True,
                                  color=LAVENDER, halign="center",
                                  valign="middle"))
        band_row.add_widget(cookie4g)
        mid = BoxLayout(orientation="vertical", spacing=dp(2))
        band_top = BoxLayout(orientation="horizontal", spacing=dp(8),
                             size_hint_y=None, height=dp(26))
        self.band_name = Label(text="—", font_size=sp(21), bold=False,
                               font_name=FONT_SEMIBOLD,
                               color=WHITE, halign="left", valign="middle",
                               shorten=True, shorten_from="right",
                               size_hint_y=None, height=dp(26))
        self.band_name.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        band_top.add_widget(self.band_name)
        self.primary_chip = _Chip("Primaria", accent="mint", height=26,
                                  font_size=12, pad=16)
        band_top.add_widget(self.primary_chip)
        mid.add_widget(band_top)
        self.band_detail = _label("—", size=13, color=WHITE_65, height=20)
        mid.add_widget(self.band_detail)
        band_row.add_widget(mid)
        self.power_pill = _Chip("—", height=40, font_size=14, pad=16)
        band_row.add_widget(self.power_pill)
        band.add_widget(band_row)
        band.height = dp(54 + 2 * 16)
        box.add_widget(band)
        box.add_widget(_flex_spacer())
        self.reset()

    def _update_bg(self, *_args) -> None:
        self._bg_rect.pos = self.pos
        self._bg_rect.size = self.size
        self._glow.pos = (self.center_x - dp(220), self.top - dp(430))
        self._glow.size = (dp(440), dp(440))

    def scroll_to_bottom(self) -> None:
        """Baja el scroll al final (solo para verificar)."""
        self.scroll.scroll_y = 0

    def on_enter(self, *_args) -> None:
        """Al entrar se relee el estado del bloqueo de bandas."""
        self._refresh_hero()

    # ---- estado ----

    def set_demo(self, demo: bool) -> None:
        self.demo_pill.set_visible(demo)

    def reset(self) -> None:
        self.demo_pill.set_visible(False)
        self._last_snap = None
        self.hero_state.text = "—"
        self.hero_state.color = MINT
        self.hero_desc.text = "Sin datos de bandas."
        self.hero_status.text = ""
        self.conn_op.text = "—"
        self.conn_carriers.text = ""
        self.conn_bw.text = "—"
        self.conn_bar.set(0.0)
        for card in self._metrics.values():
            card["value"].text = "—"
            card["value"].color = WHITE
        self.band_name.text = "—"
        self.band_detail.text = "—"
        self.power_pill.text = "—"
        self.power_pill.color = WHITE

    def _refresh_hero(self) -> None:
        self.hero_status.text = "Leyendo configuración…"
        self.hero_status.color = WHITE_65
        self.app.run_session_action(
            lambda s: s.read_config(), self._on_config)

    def _on_config(self, config, exc) -> None:
        if exc is not None:
            self.hero_status.text = "No se pudo leer la configuración."
            self.hero_status.color = (0xE0 / 255, 0x4F / 255, 0x4F / 255, 1)
            return
        locked = config.locked
        if locked is None:
            self.hero_state.text = "—"
            self.hero_desc.text = "Sin datos de bandas."
            self.hero_state.color = MINT
        elif not locked:
            self.hero_state.text = "Libre"
            self.hero_desc.text = "Nada fijado."
            self.hero_state.color = MINT
        else:
            self.hero_state.text = "Fijado"
            self.hero_desc.text = (
                "Fijado: " + "+".join(f"B{b}" for b in locked) + ".")
            self.hero_state.color = AMBER
        self.hero_status.text = ""

    # ---- actualización con snapshots reales ----

    def update_snapshot(self, snap) -> None:
        self._last_snap = snap
        operator = (snap.operator or "").strip()
        rat = RAT_ES.get(snap.rat or "", (snap.rat or "").upper())
        carriers = snap.lte_carriers or ()
        n_carriers = len(carriers) if carriers else (1 if snap.bands else 0)
        if operator or rat:
            plural = "portadora" if n_carriers == 1 else "portadoras"
            self.conn_op.text = f"{operator or '—'} · {rat or '—'}"
            self.conn_carriers.text = f"{n_carriers} {plural}"
        else:
            self.conn_op.text = "—"
            self.conn_carriers.text = ""
        bw_text, bw_frac = _total_bandwidth(snap)
        self.conn_bw.text = bw_text
        self.conn_bar.set(bw_frac)
        self._set_metric("rsrp", snap.rsrp, 0)
        self._set_metric("rsrq", snap.rsrq, 1)
        self._set_metric("sinr", snap.sinr, 0)

        # Sección Banda (portadora primaria).
        bands = snap.bands or ()
        if bands:
            band = bands[0]
            freq = f" {snap.freq_mhz:g}" if snap.freq_mhz else ""
            self.band_name.text = f"B{band}{freq}"
        else:
            self.band_name.text = "—"
        detail = []
        if snap.earfcn is not None:
            detail.append(f"EARFCN {snap.earfcn}")
        if snap.pci is not None:
            detail.append(f"PCI {snap.pci}")
        # El ancho (20 MHz) ya se muestra en la sección Conexión.
        self.band_detail.text = " · ".join(detail) if detail else "—"
        if snap.rsrp is not None:
            self.power_pill.text = f"{snap.rsrp:g} dBm"
            _text, color, _pct = evaluate_signal("rsrp", snap.rsrp)
            self.power_pill.color = quality_rgba(color)
        else:
            self.power_pill.text = "—"
            self.power_pill.color = WHITE

    def _set_metric(self, key: str, value, decimals: int) -> None:
        _text, color, _pct = evaluate_signal(key, value)
        card = self._metrics[key]
        if value is None:
            card["value"].text = "—"
            card["value"].color = WHITE
        else:
            card["value"].text = _fmt_num(value, decimals)
            card["value"].color = quality_rgba(color)
