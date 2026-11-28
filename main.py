"""Hua4GMon nueva — Pasos 1, 2 y 3 + rediseño «negro cristalino».

App Kivy mínima para Android: pantalla de Conexión, Inicio
(destino tras conectar), Señal, Información, Red, Menú, Bandas y
Celda, construidas desde cero. La lógica funcional (sesión con el
router, descubrimiento, modo demo, errores) es el núcleo
reutilizado de ``core/`` sin cambios.

Uso (pruebas en este equipo):
    xvfb-run -a ~/workspace/.venv-hua/bin/python main.py

Variables para verificación automática:
    HUA_SHOT=<archivo.png>   captura la ventana y cierra la app.
    HUA_SHOT_DELAY=<seg>     retraso de la captura (por defecto 3).
    HUA_DEMO=1               entra en modo de prueba al arrancar.
    HUA_CONNECT=1            intenta conectar a 192.168.8.1 al arrancar.
    HUA_SCREEN=<inicio|senal|info|red|menu|bandas|celda>
                             cambia a esa pantalla antes de la captura.
    HUA_SURVEY=1             abre el escáner antes de la captura.
"""
from __future__ import annotations

import importlib
import importlib.abc
import importlib.util
import logging
import os
import sys
import threading
import time
from functools import partial

# --- Compatibilidad crypto en Android (ANTES del primer uso de huawei_lte_api) ---
# huawei-lte-api exige pycryptodomex (espacio de nombres Cryptodome), pero
# no tiene receta python-for-android y sus .so nativos no cargan en
# Android. En cambio pycryptodome (espacio Crypto) sí tiene receta. El
# código de ambos paquetes es idéntico: redirigimos Cryptodome.* ->
# Crypto.*. En el escritorio, donde el Cryptodome real existe, el alias
# no se activa. Copiado de android_main.py del proyecto original.


class _CryptodomeAliasFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    PREFIX = 'Cryptodome'

    def find_spec(self, fullname, path=None, target=None):
        if fullname == self.PREFIX or fullname.startswith(self.PREFIX + '.'):
            return importlib.util.spec_from_loader(fullname, self)
        return None

    def create_module(self, spec):
        real_name = 'Crypto' + spec.name[len(self.PREFIX):]
        module = importlib.import_module(real_name)
        sys.modules[spec.name] = module
        return module

    def exec_module(self, module):
        pass


try:
    import Cryptodome  # noqa: F401  (existe en escritorio: pycryptodomex)
except ImportError:
    sys.meta_path.insert(0, _CryptodomeAliasFinder())

from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line
from kivy.metrics import Metrics, dp, sp
from kivy.storage.jsonstore import JsonStore
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.screenmanager import ScreenManager
from kivy.uix.widget import Widget
from kivy.utils import platform

# Escala global de la interfaz (0.9×): todo el diseño usa dp/sp, así
# que bajar la densidad reduce todo de forma uniforme y legible, sin
# tocar ningún tamaño a mano. Subir o bajar UI_SCALE ajusta el tamaño.
UI_SCALE = 0.9
Metrics.density = Metrics.density * UI_SCALE

from core.constants import DISCOVERY_CANDIDATES
from core.demo import DemoModem, demo_factory
from core.discovery import discover_router
from core.errors import humanize_error
from core.i18n import LANGUAGES, set_language
from core.parsers import is_valid_ip
from core.router import (
    RouterSession,
    SessionWorker,
    configure_library_logging,
    huawei_client_factory,
)
from core.scanner import Survey
from core.state import SignalState
from ui.bands import BandsScreen
from ui.blur import update_backdrop_blur
from ui.cell import CellScreen
from ui.common import CrystalMixin
from ui.connection import ConnectionScreen, build_help_popup
from ui.home import HomeScreen
from ui.info import InfoScreen
from ui.menu import MenuScreen, build_survey_popup
from ui.network import NetworkScreen
from ui.signal import SignalScreen
from ui.theme import AMBER, BG, GREEN, MINT, MINT_ACTIVE, MINT_BORDER, RED, WHITE_65

# Ventana con proporción de teléfono para las capturas de verificación.
# HUA_WINDOW=<ancho>x<alto> permite probar otro tamaño en píxeles
# (p. ej. 370x783 ≈ el espacio en dp del S21+, 411x870 dp, con la
# densidad de escritorio): en Android esta línea no tiene efecto.
_size = os.environ.get("HUA_WINDOW", "360x640")
try:
    _w, _h = (int(v) for v in _size.lower().split("x"))
    Window.size = (_w, _h)
except ValueError:
    Window.size = (360, 640)

logger = logging.getLogger(__name__)


def set_keep_screen_on(on: bool) -> None:
    """Mantiene la pantalla encendida mientras hay monitoreo (F3).

    Usa FLAG_KEEP_SCREEN_ON: no necesita permiso WAKE_LOCK y el
    sistema lo quita solo cuando la app pasa a segundo plano.
    Recuperado de android_main.py del proyecto original.
    """
    if platform != "android":
        return
    try:
        from android.runnable import run_on_ui_thread
        from jnius import autoclass
    except ImportError:
        logger.warning("pyjnius/android no disponibles: keep-screen-on omitido")
        return

    @run_on_ui_thread
    def apply() -> None:
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        flag = autoclass("android.view.WindowManager$LayoutParams").FLAG_KEEP_SCREEN_ON
        window = activity.getWindow()
        if on:
            window.addFlags(flag)
        else:
            window.clearFlags(flag)

    apply()


def _android_socket_binder():
    """Binder de sockets a la Wi-Fi del router (H-31) o None.

    Solo en Android: amarra cada socket a la red Wi-Fi que contiene
    la IP del router, para que Android no enrute por los datos
    móviles cuando esa Wi-Fi no tiene internet. Si el amarre falla,
    se sigue sin amarrar (comportamiento actual) y se registra.
    """
    if platform != "android":
        return None
    try:
        from core.local_transport import bind_android_socket
    except ImportError:
        return None

    def _bind(sock, host):
        try:
            bind_android_socket(sock, host)
        except Exception as exc:  # noqa: BLE001 - degradación segura
            logger.warning("bind al Wi-Fi del router falló (%s); sigo sin amarrar", exc)

    return _bind


class _NavIcon(Widget):
    """Icono de línea (trazo 2 dp, extremos redondeados, sin emojis)
    de la barra inferior: casa, barras de señal, «i», globo y menú."""

    def __init__(self, kind: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.kind = kind
        self.size_hint = (None, None)
        self.size = (dp(24), dp(24))
        with self.canvas:
            self._color = Color(1, 1, 1, 0.65)
            self._a = Line(points=[], width=dp(2), cap="round",
                           joint="round")
            self._b = Line(points=[], width=dp(2), cap="round",
                           joint="round")
            self._c = Line(points=[], width=dp(2), cap="round",
                           joint="round")
            self._d = Line(points=[], width=dp(2), cap="round",
                           joint="round")
            self._dot = Ellipse(size=(0, 0))
            self._circle = Line(circle=(0, 0, 0, 0, 360), width=dp(2))
            self._ellipse = Line(ellipse=(0, 0, 0, 0), width=dp(2))
        self.bind(pos=self._redraw, size=self._redraw)

    def set_color(self, rgba) -> None:
        self._color.rgba = rgba

    def _redraw(self, *_args) -> None:
        x, y = self.pos
        for ln in (self._a, self._b, self._c, self._d):
            ln.points = []
        self._dot.size = (0, 0)
        self._circle.circle = (0, 0, 0, 0, 360)
        self._ellipse.ellipse = (0, 0, 0, 0)
        if self.kind == "inicio":
            # Casa: tejado + cuerpo en U.
            self._a.points = [x + dp(3), y + dp(12), x + dp(12),
                              y + dp(21), x + dp(21), y + dp(12)]
            self._b.points = [x + dp(6), y + dp(12), x + dp(6),
                              y + dp(4), x + dp(18), y + dp(4),
                              x + dp(18), y + dp(12)]
        elif self.kind == "senal":
            # Barras de señal ascendentes.
            for i, hh in enumerate((6, 10, 14, 18)):
                ln = (self._a, self._b, self._c, self._d)[i]
                xx = x + dp(4.5 + i * 5)
                ln.points = [xx, y + dp(4), xx, y + dp(4 + hh)]
        elif self.kind == "info":
            # «i» dentro de un círculo.
            self._circle.circle = (x + dp(12), y + dp(12), dp(8.5),
                                   0, 360)
            self._dot.pos = (x + dp(12) - dp(1.3), y + dp(16.5))
            self._dot.size = (dp(2.6), dp(2.6))
            self._a.points = [x + dp(12), y + dp(14), x + dp(12),
                              y + dp(8)]
        elif self.kind == "red":
            # Globo: círculo + meridiano + ecuador.
            self._circle.circle = (x + dp(12), y + dp(12), dp(8.5),
                                   0, 360)
            self._ellipse.ellipse = (x + dp(8), y + dp(3.5), dp(8),
                                     dp(17))
            self._a.points = [x + dp(3.5), y + dp(12), x + dp(20.5),
                              y + dp(12)]
        elif self.kind == "menu":
            # Tres líneas horizontales.
            for i, yy in enumerate((17, 12, 7)):
                ln = (self._a, self._b, self._c)[i]
                ln.points = [x + dp(5), y + dp(yy), x + dp(19),
                             y + dp(yy)]


class _NavItem(ButtonBehavior, BoxLayout, CrystalMixin):
    """Ítem de la barra inferior: solo el activo lleva icono +
    texto (en píldora menta); los demás solo icono."""

    def __init__(self, name: str, text: str, **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.spacing = dp(2)
        self.padding = (dp(2), dp(4))
        self.size_hint_x = None
        self.width = dp(48)
        icon_wrap = AnchorLayout(anchor_x="center", anchor_y="center")
        self._icon = _NavIcon(name)
        icon_wrap.add_widget(self._icon)
        self.add_widget(icon_wrap)
        self._label = Label(text=text, font_size=sp(12), bold=True,
                            color=WHITE_65, halign="center",
                            valign="middle", size_hint_y=None, height=0)
        self._label.bind(size=lambda i, v: setattr(i, "text_size", v))
        self._label.opacity = 0
        self.add_widget(self._label)
        self._init_crystal(radius=24, fill=(0, 0, 0, 0))
        self.set_crystal_border((0, 0, 0, 0))

    def set_active(self, active: bool) -> None:
        if active:
            self.size_hint_x = 1
            self._label.height = dp(16)
            self._label.opacity = 1
            self.set_crystal_fill(MINT_ACTIVE)
            self.set_crystal_border(MINT_BORDER)
            self._icon.set_color(MINT)
            self._label.color = MINT
        else:
            self.size_hint_x = None
            self.width = dp(48)
            self._label.height = 0
            self._label.opacity = 0
            self.set_crystal_fill((0, 0, 0, 0))
            self.set_crystal_border((0, 0, 0, 0))
            self._icon.set_color(WHITE_65)
            self._label.color = WHITE_65


class _NavBar(BoxLayout, CrystalMixin):
    """Barra inferior flotante en píldora (68 dp) con 5 accesos:
    Inicio, Señal, Información, Red y Menú. Solo visible tras
    conectar. El botón activo va en menta."""

    SECTIONS = (("inicio", "Inicio"), ("senal", "Señal"),
                ("info", "Información"), ("red", "Red"), ("menu", "Menú"))

    def __init__(self, app, **kwargs) -> None:
        super().__init__(**kwargs)
        self.app = app
        self.orientation = "horizontal"
        self.spacing = dp(4)
        self.padding = dp(6)
        self.size_hint_y = None
        self.height = dp(68)
        self.wrap = None
        self._init_crystal(radius=34)
        self._buttons: dict[str, _NavItem] = {}
        for name, label in self.SECTIONS:
            item = _NavItem(name=name, text=label)
            item.bind(on_release=lambda _b, n=name: self.app.go(n))
            self._buttons[name] = item
            self.add_widget(item)

    def show(self, current: str) -> None:
        if self.wrap is not None:
            self.wrap.height = dp(86)
            self.wrap.opacity = 1
            self.wrap.disabled = False
        self.opacity = 1
        self.disabled = False
        for name, item in self._buttons.items():
            item.set_active(name == current)

    def hide(self) -> None:
        if self.wrap is not None:
            self.wrap.height = 0
            self.wrap.opacity = 0
            self.wrap.disabled = True
        self.opacity = 0
        self.disabled = True


class Hua4GMonNuevaApp(App):
    def build(self):
        configure_library_logging()
        Window.clearcolor = BG
        # Ajustes guardados (F1): idioma y última IP sobreviven al cierre.
        try:
            self._settings = JsonStore(os.path.join(
                self.user_data_dir, "settings.json"))
        except Exception:  # noqa: BLE001 - sin ajustes no se cae la app
            self._settings = None
        saved_lang = self._settings_get("language", "code")
        if saved_lang:
            try:
                set_language(saved_lang)
            except Exception as exc:  # noqa: BLE001 - idioma guardado inválido
                logger.debug("idioma guardado inválido %r: %s", saved_lang, exc)
        self._settings_put("theme", name="negro cristalino")
        self._worker: SessionWorker | None = None
        self._demo_modem: DemoModem | None = None
        self._connected_name = ""
        self._got_snapshot = False
        self._help_popup = None
        self._survey_popup = None
        # Estado acumulado de la sesión (mejores celdas, picos) y
        # escáner de observaciones; se reinician con cada sesión.
        self.state = SignalState()
        self.survey = Survey()
        self.device_info: dict = {}
        self.last_snapshot = None

        self.sm = ScreenManager()
        self.conn_screen = ConnectionScreen(self, name="conexion")
        self.sm.add_widget(self.conn_screen)
        saved_ip = self._settings_get("last_ip", "ip")
        if saved_ip:
            self.conn_screen.ip_input.text = saved_ip
        self.home_screen = HomeScreen(self, name="inicio")
        self.sm.add_widget(self.home_screen)
        self.signal_screen = SignalScreen(self, name="senal")
        self.sm.add_widget(self.signal_screen)
        self.info_screen = InfoScreen(self, name="info")
        self.sm.add_widget(self.info_screen)
        self.network_screen = NetworkScreen(self, name="red")
        self.sm.add_widget(self.network_screen)
        self.menu_screen = MenuScreen(self, name="menu")
        self.sm.add_widget(self.menu_screen)
        self.bands_screen = BandsScreen(self, name="bandas")
        self.sm.add_widget(self.bands_screen)
        self.cell_screen = CellScreen(self, name="celda")
        self.sm.add_widget(self.cell_screen)
        self._schedule_test_hooks()

        self._nav = _NavBar(self)
        # La barra flota en píldora a 18 dp de los bordes.
        self._nav_wrap = BoxLayout(
            orientation="vertical",
            padding=(dp(18), 0, dp(18), dp(18)),
            size_hint_y=None, height=0)
        self._nav_wrap.add_widget(self._nav)
        self._nav.wrap = self._nav_wrap
        root = BoxLayout(orientation="vertical")
        root.add_widget(self.sm)
        root.add_widget(self._nav_wrap)
        self._nav.hide()
        # Desenfoque del fondo: se recalcula al cambiar de pantalla
        # o de tamaño de ventana (con debounce); las tarjetas lo
        # muestrean y si falla queda el degradado (ui/blur.py).
        self._blur_event = None
        Window.bind(size=self._schedule_blur_update)
        Clock.schedule_once(lambda _dt: self._update_blur(), 0.5)
        # Tecla atrás de Android (F4) y verificación de cifrado (H-26).
        Window.bind(on_keyboard=self._on_keyboard)
        try:
            importlib.import_module("Cryptodome.Cipher.AES")
            self._crypto_ok = True
        except Exception:  # noqa: BLE001 - cualquier fallo es «sin cifrado»
            self._crypto_ok = False
        return root

    def _settings_get(self, key: str, field: str):
        """Lee un campo de los ajustes guardados (None si no existe)."""
        store = getattr(self, "_settings", None)
        if store is None:
            return None
        try:
            if store.exists(key):
                return store.get(key).get(field)
        except Exception:  # noqa: BLE001 - ajustes corruptos, se ignora
            return None
        return None

    def _settings_put(self, key: str, **values) -> None:
        """Guarda ajustes (sin efecto si no hay almacén disponible)."""
        store = getattr(self, "_settings", None)
        if store is None:
            return
        try:
            store.put(key, **values)
        except Exception as exc:  # noqa: BLE001 - no se pudo guardar
            logger.debug("no se pudo guardar %s: %s", key, exc)

    def _on_keyboard(self, _window, key, _scancode, _codepoint, _modifiers) -> bool:
        """Botón de atrás de Android (F4): vuelve, no cierra de golpe."""
        if key != 27:
            return False
        popup = self._survey_popup
        if popup is not None and getattr(popup, "_is_open", False):
            popup.dismiss()
            return True
        current = self.sm.current
        if current in ("bandas", "celda", "senal", "info", "red", "menu"):
            self.go("inicio")
            return True
        # En Inicio y Conexión: comportamiento por defecto (salir).
        return False

    def _update_blur(self, *_args) -> None:
        update_backdrop_blur(self.sm.current_screen)

    def _schedule_blur_update(self, *args) -> None:
        # Desde Window.bind(size=...) llega (ventana, tamaño);
        # desde go() llega el retardo en segundos.
        delay = 0.15
        if args and isinstance(args[0], (int, float)):
            delay = float(args[0])
        if self._blur_event is not None:
            self._blur_event.cancel()
        self._blur_event = Clock.schedule_once(
            lambda _dt: self._update_blur(), delay)

    # ---- navegación ----

    def go(self, name: str) -> None:
        """Cambia de pantalla y actualiza la barra inferior."""
        self.sm.current = name
        if name in ("inicio", "senal", "info", "red", "menu"):
            self._nav.show(name)
        elif name in ("bandas", "celda"):
            # Subpantallas de Inicio: la barra sigue con Inicio activo.
            self._nav.show("inicio")
        else:
            self._nav.hide()
        # El fondo cambió: el desenfoque se recalcula cuando la
        # transición deslizante termina (0,4 s), no al instante, o
        # capturaría el halo a mitad del deslizamiento.
        self._schedule_blur_update(
            getattr(self.sm.transition, "duration", 0.4) + 0.1)

    @property
    def is_demo(self) -> bool:
        return self._demo_modem is not None

    @property
    def session(self) -> RouterSession | None:
        worker = self._worker
        return worker.session if worker is not None else None

    def run_session_action(self, fn, on_done) -> None:
        """Ejecuta fn(session) en hilo de fondo; on_done(result, exc)
        vuelve en el hilo principal. Sin sesión: error inmediato."""
        session = self.session
        if session is None or not session.is_open:
            on_done(None, RuntimeError("Sin conexión con el router."))
            return

        def _run() -> None:
            try:
                result = fn(session)
            except BaseException as exc:  # noqa: BLE001 - se reporta
                # «exc» se borra al salir del except: se captura por
                # valor en el lambda para que el error llegue a la UI.
                Clock.schedule_once(
                    lambda _dt, err=exc: on_done(None, err))
            else:
                Clock.schedule_once(lambda _dt: on_done(result, None))

        threading.Thread(target=_run, daemon=True).start()

    def show_survey(self, start: bool = False) -> None:
        if self._survey_popup is None:
            self._survey_popup = build_survey_popup(self)
        self._survey_popup.open()
        if start:
            self._survey_popup.start()

    # ---- ganchos solo para verificación (variables de entorno) ----

    def _schedule_test_hooks(self) -> None:
        if os.environ.get("HUA_DEMO") == "1":
            Clock.schedule_once(lambda _dt: self.on_start_demo(), 1.0)
        elif os.environ.get("HUA_CONNECT") == "1":
            Clock.schedule_once(
                lambda _dt: self.on_connect("192.168.8.1", ""), 1.0)
        shot = os.environ.get("HUA_SHOT")
        if shot:
            delay = float(os.environ.get("HUA_SHOT_DELAY", "3"))
            Clock.schedule_once(lambda _dt: self._take_shot(shot), delay)
        if os.environ.get("HUA_SCROLL_BOTTOM") == "1":
            delay = float(os.environ.get("HUA_SHOT_DELAY", "3"))
            Clock.schedule_once(
                lambda _dt: self._scroll_current_to_bottom(),
                max(0.5, delay - 1.0))
        screen = os.environ.get("HUA_SCREEN")
        if screen:
            delay = float(os.environ.get("HUA_SHOT_DELAY", "3"))
            Clock.schedule_once(lambda _dt: self.go(screen),
                                max(1.5, delay - 2.0))
        if os.environ.get("HUA_SURVEY") == "1":
            delay = float(os.environ.get("HUA_SHOT_DELAY", "3"))
            Clock.schedule_once(
                lambda _dt: self.show_survey(start=True),
                max(1.5, delay - 2.0))

    def _take_shot(self, filename: str) -> None:
        Window.screenshot(name=filename)
        Clock.schedule_once(lambda _dt: self.stop(), 0.6)

    def _scroll_current_to_bottom(self) -> None:
        """Baja el scroll de la pantalla visible (verificación)."""
        screen = self.sm.current_screen
        scroll_to_bottom = getattr(screen, "scroll_to_bottom", None)
        if callable(scroll_to_bottom):
            scroll_to_bottom()

    # ---- acciones de la pantalla de Conexión ----

    def on_find(self, ip_text: str) -> None:
        self.conn_screen.set_status("Buscando router Huawei…", AMBER)
        def _run() -> None:
            candidates = [ip_text] if ip_text else []
            candidates += [c for c in DISCOVERY_CANDIDATES
                           if c != ip_text]
            found = discover_router(candidates,
                                    socket_binder=_android_socket_binder())
            Clock.schedule_once(lambda _dt: self._ui_found(found))
        threading.Thread(target=_run, daemon=True).start()

    def _ui_found(self, found) -> None:
        if found is not None:
            self.conn_screen.ip_input.text = found.ip
            detail = f" ({found.model})" if found.model else ""
            self.conn_screen.set_status(
                f"Router encontrado: {found.ip}{detail}", GREEN)
        else:
            self.conn_screen.set_status(
                "No se encontró ningún router Huawei en la red.", RED)

    def on_connect(self, ip: str, password: str) -> None:
        if not is_valid_ip(ip):
            self.conn_screen.set_status(
                f"IP no válida: {ip}\nEjemplo: 192.168.8.1", RED)
            return
        if not getattr(self, "_crypto_ok", True):
            self.conn_screen.set_status(
                "No se pudo cargar el cifrado (Crypto). "
                "Reinstala la app.", RED)
            return
        binder = _android_socket_binder()
        factory = None
        if binder is not None:
            factory = partial(huawei_client_factory, socket_binder=binder)
        self._start_session(RouterSession(ip, password, factory=factory),
                            demo=False)

    def on_start_demo(self) -> None:
        self._demo_modem = DemoModem()
        session = RouterSession(
            "demo", "", factory=demo_factory(self._demo_modem))
        self._start_session(session, demo=True)

    def _start_session(self, session: RouterSession, demo: bool) -> None:
        self._stop_worker()
        self._got_snapshot = False
        self._connected_name = ""
        self.state = SignalState()
        self.survey = Survey()
        self.device_info = {}
        self.last_snapshot = None
        self.signal_screen.reset()
        self.home_screen.reset()
        self.info_screen.reset()
        self.network_screen.reset()
        self.bands_screen.reset()
        self.cell_screen.reset()
        for screen in (self.signal_screen, self.home_screen,
                       self.info_screen, self.network_screen,
                       self.menu_screen, self.bands_screen,
                       self.cell_screen):
            screen.set_demo(demo)
        self.conn_screen.set_connecting(True)
        self.conn_screen.show_demo(demo)
        self.conn_screen.set_status(
            "Conectando (DEMO)…" if demo else "Conectando…", AMBER)
        worker = SessionWorker(
            session,
            interval=lambda: 2.0,
            on_connected=lambda info: self._on_main(self._ui_connected, info),
            on_snapshot=lambda snap: self._on_main(self._ui_snapshot, snap),
            on_status=lambda k, d, e: self._on_main(self._ui_status, k, d, e),
            on_fatal=lambda exc: self._on_main(self._ui_fatal, exc),
        )
        self._worker = worker
        worker.start()

    def on_disconnect(self) -> None:
        set_keep_screen_on(False)
        self.survey.stop()
        session = self.session
        if session is not None:
            session.survey_enabled = False
        self._stop_worker()
        self._demo_modem = None
        self.conn_screen.show_demo(False)
        self.conn_screen.set_connected(False)
        self.conn_screen.set_status("Desconectado.")
        self.go("conexion")

    def set_language(self, name: str) -> None:
        code = {v: k for k, v in LANGUAGES.items()}.get(name)
        if code:
            set_language(code)
            self._settings_put("language", code=code)
            self.conn_screen.refresh_texts(code)

    def show_help(self) -> None:
        if self._help_popup is None:
            self._help_popup = build_help_popup()
        self._help_popup.open()

    # ---- callbacks del worker (llegan en hilo de fondo) ----

    def _on_main(self, fn, *args) -> None:
        Clock.schedule_once(lambda _dt: fn(*args))

    def _ui_connected(self, info: dict) -> None:
        name = str(info.get("DeviceName") or "").strip()
        self._connected_name = name
        self.device_info = dict(info or {})
        self.info_screen.set_device_info(self.device_info)
        self.conn_screen.set_connecting(False)
        self.conn_screen.set_connected(True)
        label = f"Conectado: {name}" if name else "Conectado"
        if self._demo_modem is not None:
            label += " · DEMO"
        self.conn_screen.set_status(label, GREEN)
        set_keep_screen_on(True)
        session = self.session
        if session is not None and self._demo_modem is None:
            self._settings_put("last_ip", ip=session.ip)
        self.go("inicio")

    def _ui_snapshot(self, snap) -> None:
        self.last_snapshot = snap
        # Estado acumulado de la sesión y escáner (solo hilo principal).
        self.state.ingest(snap, time.monotonic())
        self.survey.observe(snap)
        # Sin registro, las pantallas reciben la vista de display (H-08):
        # métricas en None («—») en vez de valores sin confirmar.
        shown = snap if snap.registered else snap.display()
        self.signal_screen.update_snapshot(
            shown, demo=self._demo_modem is not None)
        self.home_screen.update_snapshot(shown)
        self.info_screen.update_snapshot(shown, self.state,
                                         self.device_info)
        self.network_screen.update_snapshot(shown, self.state)
        self.bands_screen.update_snapshot(shown, self.state)
        self.cell_screen.update_snapshot(shown)
        if self._got_snapshot:
            return
        self._got_snapshot = True
        label = "Conectado"
        if self._connected_name:
            label += f": {self._connected_name}"
        if self._demo_modem is not None:
            label += " · DEMO"
        label += " · recibiendo datos"
        self.conn_screen.set_status(label, GREEN)

    def _ui_status(self, kind: str, _delay, _exc) -> None:
        if kind == "reconnecting":
            self.conn_screen.set_status("Reconectando…", AMBER)
        elif kind == "connected" and self._connected_name:
            self.conn_screen.set_status(
                f"Conectado: {self._connected_name}", GREEN)

    def _ui_fatal(self, exc: BaseException) -> None:
        self._worker = None
        set_keep_screen_on(False)
        self.conn_screen.set_connecting(False)
        self.conn_screen.set_connected(False)
        self.conn_screen.show_demo(False)
        self.conn_screen.set_status(humanize_error(exc), RED)
        self.go("conexion")

    # ---- ciclo de vida ----

    def _stop_worker(self) -> None:
        worker = self._worker
        self._worker = None
        if worker is not None:
            worker.stop()

    def on_stop(self) -> None:
        set_keep_screen_on(False)
        self._stop_worker()

    def on_pause(self) -> bool:
        """Al pasar a segundo plano: pausar el sondeo sin cerrar (H-27)."""
        worker = self._worker
        if worker is not None:
            worker.pause()
        return True

    def on_resume(self) -> None:
        """Al volver a primer plano: reanudar el sondeo."""
        worker = self._worker
        if worker is not None:
            worker.resume()


if __name__ == "__main__":
    Hua4GMonNuevaApp().run()
