"""Pantalla Menú — Hua4GMon nueva (Paso 3, rediseño «negro cristalino»).

Las opciones de la app: escáner de observaciones (Beta), tema,
modo demo y desconectar. Cada opción ejecuta su acción real: el
escáner abre su ventana con Start/Stop, búsqueda de operadores y
copia del resultado; el tema muestra el tema actual (la app nueva
usa un solo tema); el modo demo solo informa del estado (para
entrar se usa «Modo de prueba» en Conexión); desconectar pide
confirmación y cierra la sesión.
"""
from __future__ import annotations

from kivy.clock import Clock
from kivy.graphics import Color, Rectangle
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView

from core import __version__
from core.errors import humanize_error
from ui.common import (
    CrystalButton,
    CrystalTextInput,
    DemoPill,
    _button,
    _confirm_popup,
    _fill_viewport,
    _flex_spacer,
    _info_popup,
    _label,
    _popup,
    copy_text,
)
from ui.theme import BG, CARD, GRAY, GREEN, RED, WHITE_65

SURVEY_HELP_ES = (
    "Pulsa Inicio, gira la antena despacio, con paradas, y pulsa "
    "Parar. Solo se guardan las observaciones que entrega el módem, "
    "no todas las estaciones cercanas. La búsqueda de operadores "
    "puede interrumpir internet temporalmente. La lista de operadores "
    "no incluye niveles de señal de cada estación.")

THEME_TEXT = (
    "Tema actual: negro cristalino.\n\n"
    "La app nueva usa un solo tema: fondo negro puro, cristal con "
    "acento verde menta y lavanda. No hay tema claro en esta "
    "versión.")

DEMO_TEXT_ON = (
    "Estás en modo demo: la app muestra datos simulados, sin "
    "router. Para salir, pulsa Desconectar.")

DEMO_TEXT_OFF = (
    "El modo demo muestra la app con datos simulados, sin router. "
    "Para entrar, desconecta y pulsa «Modo de prueba» en Conexión.")


def _menu_button(title: str, desc: str, danger: bool = False) -> Button:
    """Botón de menú de dos líneas (título + descripción), con el
    acabado cristal 3D de las tarjetas."""
    color = "e04f4f" if danger else "ffffff"
    btn = CrystalButton(
        text=(f"[size=16][b][color={color}]{title}[/color][/b][/size]\n"
              f"[size=13][color=99a0a5]{desc}[/color][/size]"),
        markup=True, halign="left", valign="middle", height=72)
    btn.bind(size=lambda i, v: setattr(
        i, "text_size", (i.width - dp(24), i.height)))
    return btn


class MenuScreen(Screen):
    """Menú: escáner, tema y desconectar."""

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
        _fill_viewport(box, scroll)
        scroll.add_widget(box)
        self.add_widget(scroll)

        box.add_widget(_label("Menú", size=28, bold=True, height=40))

        # Banner DEMO (oculto salvo modo de prueba).
        self.demo_pill = DemoPill()
        box.add_widget(self.demo_pill)

        scan = _menu_button("Escáner de observaciones · Beta",
                            "Observa celdas girando la antena")
        scan.bind(on_release=lambda *_: self.app.show_survey())
        box.add_widget(scan)

        theme = _menu_button("Tema", "Negro cristalino · único tema")
        theme.bind(on_release=lambda *_: _info_popup(
            "Tema", THEME_TEXT).open())
        box.add_widget(theme)

        self.demo_btn = _menu_button("Modo demo", "Inactivo")
        self.demo_btn.bind(on_release=lambda *_: self._show_demo_info())
        box.add_widget(self.demo_btn)

        disconnect = _menu_button("Desconectar",
                                  "Cerrar sesión con el router",
                                  danger=True)
        disconnect.bind(on_release=lambda *_: self._confirm_disconnect())
        box.add_widget(disconnect)

        # Pie de pantalla (anclado abajo en pantallas altas): la
        # versión real de la app, sin más texto.
        box.add_widget(_flex_spacer())
        footer = Label(text=f"Hua4GMon · v{__version__}",
                       font_size=sp(13), color=WHITE_65,
                       halign="center", valign="middle",
                       size_hint_y=None, height=dp(20))
        footer.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
        box.add_widget(footer)

    def set_demo(self, demo: bool) -> None:
        self.demo_pill.set_visible(demo)

    def on_enter(self, *_args) -> None:
        """Al entrar se actualiza el estado del modo demo."""
        self._refresh_demo()

    def _refresh_demo(self) -> None:
        demo = self.app.is_demo
        desc = "Activo · datos simulados" if demo else "Inactivo"
        self.demo_btn.text = (
            "[size=16][b][color=ffffff]Modo demo[/color][/b][/size]\n"
            f"[size=13][color=99a0a5]{desc}[/color][/size]")

    def _show_demo_info(self) -> None:
        _info_popup("Modo demo",
                    DEMO_TEXT_ON if self.app.is_demo else DEMO_TEXT_OFF
                    ).open()

    def _confirm_disconnect(self) -> None:
        _confirm_popup("Desconectar",
                       "¿Desconectarse del router?",
                       "Desconectar",
                       lambda: self.app.on_disconnect()).open()


# ---- escáner de observaciones ----

class _SurveyPopup:
    """Ventana del escáner: Start/Stop, búsqueda, copia e informe."""

    def __init__(self, app) -> None:
        self.app = app
        self._event = None
        content = BoxLayout(orientation="vertical", spacing=dp(8),
                            padding=dp(4))

        # Sin etiqueta de ayuda propia (E1/H-11): la ayuda ya es la
        # segunda línea del informe y se desbordaba sobre los botones.
        row1 = BoxLayout(orientation="horizontal", spacing=dp(8),
                         size_hint_y=None, height=dp(48))
        self.start_btn = _button("Iniciar", GREEN, height=48)
        self.start_btn.bind(on_release=lambda *_: self._start())
        row1.add_widget(self.start_btn)
        self.stop_btn = _button("Parar", CARD, height=48)
        self.stop_btn.bind(on_release=lambda *_: self._stop())
        row1.add_widget(self.stop_btn)
        content.add_widget(row1)

        row2 = BoxLayout(orientation="horizontal", spacing=dp(8),
                         size_hint_y=None, height=dp(48))
        self.search_btn = _button("Buscar operadores", CARD, height=48)
        self.search_btn.bind(on_release=lambda *_: self._search())
        row2.add_widget(self.search_btn)
        self.copy_btn = _button("Copiar resultado", CARD, height=48)
        self.copy_btn.bind(on_release=lambda *_: self._copy())
        row2.add_widget(self.copy_btn)
        content.add_widget(row2)

        self.report = CrystalTextInput(
            readonly=True, font_size=sp(14), multiline=True, height=None)
        content.add_widget(self.report)

        self.status_lbl = _label("", size=13, color=GRAY, height=20)
        content.add_widget(self.status_lbl)

        self.popup = _popup("Escáner de observaciones · Beta", content,
                            height_hint=0.92)
        close = _button("Cerrar", GREEN, height=48)
        close.bind(on_release=lambda *_: self.popup.dismiss())
        content.add_widget(close)
        self.popup.bind(on_dismiss=self._on_dismiss)

    def open(self) -> None:
        self._refresh()
        self.popup.open()
        self._event = Clock.schedule_interval(
            lambda _dt: self._refresh(), 2.0)

    def start(self) -> None:
        """Inicia el escaneo (lo usa la app al abrirlo en pruebas)."""
        self._do_start()

    def _on_dismiss(self, *_args) -> None:
        if self._event is not None:
            self._event.cancel()
            self._event = None

    def _refresh(self) -> None:
        survey = self.app.survey
        text = survey.report()
        if text != self.report.text:
            # Solo reasignar si cambió y conservar el scroll (E1):
            # si no, cada refresco salta la vista a mitad del texto.
            scroll_y = self.report.scroll_y
            self.report.text = text
            self.report.scroll_y = scroll_y
            Clock.schedule_once(
                lambda _dt: setattr(self.report, "scroll_y", scroll_y), 0)
        self.start_btn.disabled = survey.running
        self.stop_btn.disabled = not survey.running
        self.search_btn.disabled = not survey.running

    def _start(self) -> None:
        survey = self.app.survey
        if survey.rows:
            _confirm_popup(
                "Escáner de observaciones · Beta",
                "¿Empezar un nuevo escaneo? El resultado anterior se "
                "borrará.",
                "Iniciar", self._do_start).open()
        else:
            self._do_start()

    def _do_start(self) -> None:
        survey = self.app.survey
        survey.start()
        session = self.app.session
        if session is not None:
            session.survey_enabled = True
        self.status_lbl.text = "Escaneo en curso…"
        self.status_lbl.color = GREEN
        self._refresh()

    def _stop(self) -> None:
        survey = self.app.survey
        survey.stop()
        session = self.app.session
        if session is not None:
            session.survey_enabled = False
        self.status_lbl.text = "Escaneo detenido."
        self.status_lbl.color = GRAY
        self._refresh()

    def _search(self) -> None:
        survey = self.app.survey
        if not survey.running:
            self.status_lbl.text = "Primero pulsa Iniciar."
            self.status_lbl.color = RED
            return

        def _do_search() -> None:
            self.status_lbl.text = "Buscando operadores…"
            self.status_lbl.color = GRAY

            def _done(result, exc):
                if exc is not None:
                    self.status_lbl.text = (
                        f"Error: {humanize_error(exc)}")
                    self.status_lbl.color = RED
                    return
                dumps, errors = result
                survey.accept_discovery(dumps, errors)
                self.status_lbl.text = "Búsqueda terminada."
                self.status_lbl.color = GREEN
                self._refresh()

            self.app.run_session_action(
                lambda s: s.discover_networks(), _done)

        _confirm_popup("Buscar operadores", SURVEY_HELP_ES,
                       "Continuar", _do_search).open()

    def _copy(self) -> None:
        if copy_text(self.app.survey.report()):
            self.status_lbl.text = "Resultado copiado."
            self.status_lbl.color = GREEN
        else:
            self.status_lbl.text = "No se pudo copiar al portapapeles."
            self.status_lbl.color = RED


def build_survey_popup(app) -> Popup:
    """Crea la ventana del escáner (se abre desde el Menú)."""
    return _SurveyPopup(app)
