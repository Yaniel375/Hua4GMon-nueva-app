"""Pantalla de Conexión — Hua4GMon nueva (Paso 1).

UI construida desde cero en Python (sin KV). Solo usa el núcleo
funcional de ``core/`` a través de la app; no copia nada de la
interfaz antigua.
"""
from __future__ import annotations

from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from core.i18n import LANGUAGES
from ui.common import (
    CrystalSpinner,
    CrystalTextInput,
    DemoPill,
    TrackedLabel,
    _button,
    _fill_viewport,
    _flex_spacer,
    _pill_button,
    _popup,
)
from ui.theme import BG, CARD, FONT_MEDIUM, GRAY, GREEN, WHITE, WHITE_65

STRINGS = {
    "es": {
        "subtitle": "Monitor portátil LTE/5G Huawei",
        "ip": "DIRECCIÓN IP",
        "password": "CONTRASEÑA",
        "find": "Buscar",
        "connect": "Conectar",
        "connecting": "Conectando…",
        "disconnect": "Desconectar",
        "demo": "Modo de prueba",
        "help": "Ayuda",
        "language": "Idioma:",
        "show": "Mostrar",
        "hide": "Ocultar",
        "ready": "Introduce la IP del router y pulsa Conectar.",
        "pw_hint": "Contraseña del router",
    },
    "en": {
        "subtitle": "Portable Huawei LTE/5G monitor",
        "ip": "IP ADDRESS",
        "password": "PASSWORD",
        "find": "Find",
        "connect": "Connect",
        "connecting": "Connecting…",
        "disconnect": "Disconnect",
        "demo": "Demo mode",
        "help": "Help",
        "language": "Language:",
        "show": "Show",
        "hide": "Hide",
        "ready": "Enter the router IP and tap Connect.",
        "pw_hint": "Router password",
    },
    "ru": {
        "subtitle": "Портативный монитор LTE/5G Huawei",
        "ip": "IP-АДРЕС",
        "password": "ПАРОЛЬ",
        "find": "Найти",
        "connect": "Подключиться",
        "connecting": "Подключение…",
        "disconnect": "Отключиться",
        "demo": "Тестовый режим",
        "help": "Справка",
        "language": "Язык:",
        "show": "Показать",
        "hide": "Скрыть",
        "ready": "Введите IP роутера и нажмите «Подключиться».",
        "pw_hint": "Пароль роутера",
    },
}

# Texto de ayuda: solo en español en este paso (la app es en español
# por defecto); las etiquetas sí cambian con el selector de idioma.
HELP_BODY = (
    "IP por defecto: 192.168.8.1 (para B315/B525: 192.168.1.1 o "
    "192.168.3.1). El botón «Buscar» las comprueba sola. Usuario: admin; "
    "contraseña: la de la etiqueta del router.\n\n"
    "Errores frecuentes:\n"
    "• 108006: usuario o contraseña incorrectos.\n"
    "• 108007: demasiados intentos fallidos; el router bloqueó el acceso "
    "unos minutos.\n"
    "• 108003: ya hay una sesión abierta en otro dispositivo; cierra la "
    "web del router.\n"
    "• 100002: función no soportada por este modelo o firmware; es normal "
    "que falten opciones.\n"
    "• 100003 / 125002 / 125003: sesión caducada; la app vuelve a entrar "
    "sola.\n"
    "• Sin respuesta: comprueba que el teléfono está en el Wi-Fi de ese "
    "router y que la IP es correcta.\n\n"
    "El modo de prueba muestra la app sin router, con datos simulados "
    "(DEMO)."
)


def _label(text: str, size: int = 16, color=WHITE, bold: bool = False,
           height: int | None = None,
           font_name: str | None = None,
           tracking: bool = False) -> Label:
    cls = TrackedLabel if tracking else Label
    lbl = cls(text=text, font_size=sp(size), color=color, bold=bold,
              halign="left", valign="middle", size_hint_y=None,
              height=dp(height) if height else dp(24))
    if font_name is not None:
        lbl.font_name = font_name
    lbl.bind(width=lambda inst, w: setattr(inst, "text_size", (w, None)))
    return lbl


def _field(text: str = "", password: bool = False,
           hint: str = "") -> TextInput:
    """Campo de texto con acabado cristal 3D (borde verde al enfocar)."""
    return CrystalTextInput(text=text, password=password, hint_text=hint,
                            padding=(dp(10), dp(12)))


class ConnectionScreen(Screen):
    """Pantalla de conexión con el router."""

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self.lang = "es"
        self._demo_visible = False

        # Fondo negro cristalino de la pantalla (sólido y opaco, del
        # tema base); así todas las pantallas heredan el mismo fondo.
        with self.canvas.before:
            Color(*BG)
            self._bg_rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=lambda i, p: setattr(self._bg_rect, "pos", p),
                  size=lambda i, s: setattr(self._bg_rect, "size", s))

        scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
        box = BoxLayout(orientation="vertical", spacing=dp(16),
                        padding=dp(16), size_hint_y=None)
        _fill_viewport(box, scroll)
        scroll.add_widget(box)
        self.add_widget(scroll)

        # En pantallas altas el formulario queda centrado.
        box.add_widget(_flex_spacer())

        self.title_lbl = _label("Hua4GMon", size=28, bold=True, height=40)
        self.subtitle_lbl = _label("", size=14, color=WHITE_65, height=22)
        box.add_widget(self.title_lbl)
        box.add_widget(self.subtitle_lbl)

        # Pastilla DEMO (oculta hasta entrar en modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        self.ip_lbl = _label("", size=13, color=GRAY, height=20,
                             font_name=FONT_MEDIUM, tracking=True)
        box.add_widget(self.ip_lbl)
        ip_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                           size_hint_y=None, height=dp(48))
        self.ip_input = _field(text="192.168.8.1")
        self.ip_input.size_hint_x = 1
        self.find_btn = _button("", CARD)
        self.find_btn.size_hint_x = None
        self.find_btn.width = dp(96)
        self.find_btn.bind(on_release=lambda *_: self.app.on_find(
            self.ip_input.text.strip()))
        ip_row.add_widget(self.ip_input)
        ip_row.add_widget(self.find_btn)
        box.add_widget(ip_row)

        self.pw_lbl = _label("", size=13, color=GRAY, height=20,
                             font_name=FONT_MEDIUM, tracking=True)
        box.add_widget(self.pw_lbl)
        pw_row = BoxLayout(orientation="horizontal", spacing=dp(8),
                           size_hint_y=None, height=dp(48))
        self.pw_input = _field(password=True)
        self.pw_input.size_hint_x = 1
        self.eye_btn = _button("", CARD)
        self.eye_btn.size_hint_x = None
        self.eye_btn.width = dp(96)
        self.eye_btn.bind(on_release=self._toggle_password)
        pw_row.add_widget(self.pw_input)
        pw_row.add_widget(self.eye_btn)
        box.add_widget(pw_row)

        self.connect_btn = _pill_button("", GREEN, height=52)
        self.connect_btn.bind(on_release=lambda *_: self.app.on_connect(
            self.ip_input.text.strip(), self.pw_input.text))
        box.add_widget(self.connect_btn)

        self.disconnect_btn = _pill_button("", CARD, height=52)
        self.disconnect_btn.bind(on_release=lambda *_: self.app.on_disconnect())
        self.disconnect_btn.opacity = 0
        self.disconnect_btn.disabled = True
        self.disconnect_btn.height = 0
        box.add_widget(self.disconnect_btn)

        self.demo_btn = _pill_button("", CARD, height=52)
        self.demo_btn.bind(on_release=lambda *_: self.app.on_start_demo())
        box.add_widget(self.demo_btn)

        bottom = BoxLayout(orientation="horizontal", spacing=dp(8),
                           size_hint_y=None, height=dp(48))
        self.help_btn = _button("", CARD)
        self.help_btn.size_hint_x = None
        self.help_btn.width = dp(110)
        self.help_btn.bind(on_release=lambda *_: self.app.show_help())
        self.lang_lbl = _label("", size=15, color=GRAY)
        self.lang_lbl.size_hint_x = None
        self.lang_lbl.width = dp(64)
        self.lang_spinner = CrystalSpinner(
            text="Español", values=list(LANGUAGES.values()),
            font_size=sp(15), color=WHITE)
        self.lang_spinner.bind(text=lambda _s, name: self.app.set_language(name))
        bottom.add_widget(self.help_btn)
        bottom.add_widget(self.lang_lbl)
        bottom.add_widget(self.lang_spinner)
        box.add_widget(bottom)

        self.status_lbl = Label(text="", font_size=sp(14), color=GRAY,
                                halign="left", valign="top",
                                size_hint_y=None, height=dp(48))
        self.status_lbl.bind(
            width=lambda i, w: setattr(i, "text_size", (w, None)))
        self.status_lbl.bind(
            texture_size=lambda i, ts: setattr(
                i, "height", max(dp(48), ts[1] + dp(8))))
        box.add_widget(self.status_lbl)
        box.add_widget(_flex_spacer())

        self.refresh_texts("es")

    # ---- textos e idioma ----

    def refresh_texts(self, lang: str) -> None:
        self.lang = lang
        s = STRINGS.get(lang, STRINGS["es"])
        self.subtitle_lbl.text = s["subtitle"]
        self.ip_lbl.text = s["ip"]
        self.pw_lbl.text = s["password"]
        self.pw_input.hint_text = s["pw_hint"]
        self.find_btn.text = s["find"]
        self.connect_btn.text = s["connect"]
        self.disconnect_btn.text = s["disconnect"]
        self.demo_btn.text = s["demo"]
        self.help_btn.text = s["help"]
        self.lang_lbl.text = s["language"]
        self.eye_btn.text = s["hide"] if not self.pw_input.password else s["show"]
        self.status_lbl.text = s["ready"]

    # ---- estado ----

    def set_status(self, text: str, color=GRAY) -> None:
        self.status_lbl.text = text
        self.status_lbl.color = color

    def set_connecting(self, busy: bool) -> None:
        s = STRINGS.get(self.lang, STRINGS["es"])
        self.connect_btn.disabled = busy
        self.connect_btn.text = s["connecting"] if busy else s["connect"]
        self.demo_btn.disabled = busy

    def set_connected(self, connected: bool) -> None:
        self.connect_btn.opacity = 0 if connected else 1
        self.connect_btn.disabled = connected
        self.connect_btn.height = 0 if connected else dp(52)
        self.disconnect_btn.opacity = 1 if connected else 0
        self.disconnect_btn.disabled = not connected
        self.disconnect_btn.height = dp(52) if connected else 0
        if not connected:
            self.set_connecting(False)

    def show_demo(self, visible: bool) -> None:
        self._demo_visible = visible
        self.demo_pill.set_visible(visible)

    # ---- acciones locales ----

    def _toggle_password(self, *_args) -> None:
        s = STRINGS.get(self.lang, STRINGS["es"])
        self.pw_input.password = not self.pw_input.password
        self.eye_btn.text = s["hide"] if not self.pw_input.password else s["show"]


def build_help_popup() -> Popup:
    """Ventana de ayuda de conexión (texto en español)."""
    content = BoxLayout(orientation="vertical", spacing=dp(10),
                        padding=dp(4))
    scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
    body = Label(text=HELP_BODY, font_size=sp(14), color=WHITE,
                 halign="left", valign="top", size_hint_y=None)
    body.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
    body.bind(texture_size=lambda i, ts: setattr(i, "height", ts[1]))
    scroll.add_widget(body)
    content.add_widget(scroll)
    close_btn = _button("Cerrar", GREEN, height=48)
    content.add_widget(close_btn)
    popup = _popup("Conexión y errores frecuentes", content)
    close_btn.bind(on_release=popup.dismiss)
    return popup
