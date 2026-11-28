"""Widgets compartidos por las pantallas nuevas.

Rediseño «negro cristalino»: acabado de cristal con desenfoque
real del fondo (gaussiano de 28 dp en ``ui/blur.py``) sobre el que
se pinta el relleno degradado blanco 9 % → 3,5 % (145°), borde fino
blanco 14-16 %, brillo interior superior y reflejo. Si el
desenfoque no puede correr (FBO o shader no disponibles), el
cristal usa solo el degradado, como antes. El resplandor radial
usa una textura (``radial_texture``). Todas las pantallas usan
estos widgets; nada aquí toca ``core/``. Sin KV.

La fuente es Inter (``assets/fonts/``, registrada en ``ui/fonts.py``
y aplicada a todos los textos como fuente por defecto de Kivy).
"""
from __future__ import annotations

from kivy.core.clipboard import Clipboard
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.graphics.texture import Texture
from kivy.metrics import dp, sp
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

import ui.fonts  # noqa: F401 - registra Inter como fuente por defecto
from ui.blur import backdrop_blur
from ui.theme import (
    AMBER,
    AMBER_BORDER,
    AMBER_GLASS,
    BORDER_LIGHT,
    CARD,
    GLASS,
    GRAY,
    GREEN,
    LAVENDER,
    LAVENDER_BORDER,
    LAVENDER_GLASS,
    MINT,
    MINT_BORDER,
    MINT_GLASS,
    Q_BAD,
    Q_EXCELLENT,
    Q_FAIR,
    Q_GOOD,
    R_FIELD,
    R_SECTION,
    SHEEN,
    SHINE,
    WHITE,
)

# Colores que devuelve el núcleo (evaluate_signal) → color de
# calidad del tema. Los umbrales los decide el núcleo; aquí solo se
# asigna el color del pliego al nivel calculado.
_QUALITY_MAP = {
    "#00b894": Q_EXCELLENT,
    "#2ecc71": Q_GOOD,
    "#fdcb6e": Q_FAIR,
    "#d63031": Q_BAD,
}


def quality_rgba(value: str):
    """Color del núcleo → color de calidad del tema (sin tocar core/)."""
    if value == "gray":
        return GRAY
    key = value.strip().lower()
    if key in _QUALITY_MAP:
        return _QUALITY_MAP[key]
    try:
        h = key.lstrip("#")
        if len(h) == 3:
            h = "".join(c * 2 for c in h)
        r = int(h[0:2], 16) / 255
        g = int(h[2:4], 16) / 255
        b = int(h[4:6], 16) / 255
        return (r, g, b, 1)
    except (ValueError, IndexError):
        return GRAY


# ---- texturas (caché de módulo) ----

_glass_tex = None
_radial_tex = None
_plain_tex = None
_h_grad_tex: dict = {}


def glass_texture():
    """64x64: blanco con alfa normalizada 1,0 arriba-izquierda →
    0,39 abajo-derecha (145°; con alfa de Color 0,09 equivale al
    degradado 9 % → 3,5 %). La fila y=0 del búfer es la parte
    inferior de la textura, así que se invierte para que lo
    brillante quede arriba."""
    global _glass_tex
    if _glass_tex is None:
        w = h = 64
        buf = bytearray()
        for y in range(h):
            for x in range(w):
                t = ((h - 1 - y) / (h - 1)) * 0.6 + (x / (w - 1)) * 0.4
                a = round(255 * (1.0 - 0.61 * t))
                buf += bytes([255, 255, 255, a])
        _glass_tex = Texture.create(size=(w, h), colorfmt="rgba")
        _glass_tex.blit_buffer(bytes(buf), colorfmt="rgba",
                               bufferfmt="ubyte")
    return _glass_tex


def radial_texture():
    """128x128: blanco con alfa radial 1 en el centro → 0 en el
    borde (resplandor suave detrás de la tarjeta principal)."""
    global _radial_tex
    if _radial_tex is None:
        w = h = 128
        buf = bytearray()
        cx = cy = (w - 1) / 2
        for y in range(h):
            for x in range(w):
                d = ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5 / (w / 2)
                a = round(255 * max(0.0, 1.0 - d) ** 1.25)
                buf += bytes([255, 255, 255, a])
        _radial_tex = Texture.create(size=(w, h), colorfmt="rgba")
        _radial_tex.blit_buffer(bytes(buf), colorfmt="rgba",
                                bufferfmt="ubyte")
    return _radial_tex


def plain_texture():
    """1x1 blanco opaco (rellenos sólidos: el degradado se desactiva)."""
    global _plain_tex
    if _plain_tex is None:
        _plain_tex = Texture.create(size=(1, 1), colorfmt="rgba")
        _plain_tex.blit_buffer(b"\xff\xff\xff\xff", colorfmt="rgba",
                               bufferfmt="ubyte")
    return _plain_tex


def h_gradient_texture(c1, c2):
    """64x1: degradado horizontal opaco entre dos colores RGB."""
    key = (tuple(c1), tuple(c2))
    tex = _h_grad_tex.get(key)
    if tex is None:
        w = 64
        buf = bytearray()
        for x in range(w):
            t = x / (w - 1)
            r = round(255 * (c1[0] + (c2[0] - c1[0]) * t))
            g = round(255 * (c1[1] + (c2[1] - c1[1]) * t))
            b = round(255 * (c1[2] + (c2[2] - c1[2]) * t))
            buf += bytes([r, g, b, 255])
        tex = Texture.create(size=(w, 1), colorfmt="rgba")
        tex.blit_buffer(bytes(buf), colorfmt="rgba", bufferfmt="ubyte")
        _h_grad_tex[key] = tex
    return tex


_HAIR_SPACE = "\u200a"  # hair space: 0,083 em medido en Inter-Medium 12 sp


class TrackedLabel(Label):
    """Etiqueta con espaciado real de letras (0,06 em del pliego).

    Kivy Label no tiene letter-spacing: se inserta un hair space
    (U+200A) entre caracteres que no son espacios. Medido en
    Inter-Medium a 12 sp, el hair space son 0,083 em por hueco
    (≈ 0,06 em; la diferencia es sub-píxel por hueco a 12 dp).
    El texto se re-aplica al cambiar (``on_text`` idempotente), así
    que los rótulos dinámicos (idioma, valores) siguen espaciados.
    Solo para etiquetas pequeñas en MAYÚSCULAS, no para el resto
    de textos.
    """

    def __init__(self, **kwargs) -> None:
        self._retracking = False
        super().__init__(**kwargs)
        self._retrack()

    @staticmethod
    def _tracked(text: str) -> str:
        if not text:
            return text
        out = []
        for i, ch in enumerate(text):
            if i and ch != " " and text[i - 1] != " ":
                out.append(_HAIR_SPACE)
            out.append(ch)
        return "".join(out)

    def _retrack(self) -> None:
        raw = self.text.replace(_HAIR_SPACE, "")
        tracked = self._tracked(raw)
        if tracked != self.text:
            self._retracking = True
            try:
                self.text = tracked
            finally:
                self._retracking = False

    def on_text(self, _inst, _value) -> None:
        if self._retracking:
            return
        self._retrack()


def _label(text: str = "", size: int = 15, color=WHITE, bold: bool = False,
           height: int = 22, font_name: str | None = None,
           tracking: bool = False) -> Label:
    # shorten: un valor largo nunca se desborda sobre la fila de
    # arriba; se recorta con «…».
    cls = TrackedLabel if tracking else Label
    lbl = cls(text=text, font_size=sp(size), color=color, bold=bold,
              halign="left", valign="middle", size_hint_y=None,
              height=dp(height), shorten=True, shorten_from="right")
    if font_name is not None:
        lbl.font_name = font_name
    lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
    return lbl


def _wrap_label(text: str = "", size: int = 15, color=WHITE,
                bold: bool = False, font_name: str | None = None) -> Label:
    """Etiqueta que crece en alto según su texto (para mensajes)."""
    lbl = Label(text=text, font_size=sp(size), color=color, bold=bold,
                halign="left", valign="top", size_hint_y=None,
                height=dp(24))
    if font_name is not None:
        lbl.font_name = font_name
    lbl.bind(width=lambda i, w: setattr(i, "text_size", (w, None)))
    lbl.bind(texture_size=lambda i, ts: setattr(
        i, "height", max(dp(24), ts[1] + dp(4))))
    return lbl


def _flex_spacer() -> Widget:
    """Separador flexible: absorbe el espacio extra cuando la caja
    de contenido es más alta que su contenido (pantallas altas)."""
    return Widget(size_hint_y=1)


def _fill_viewport(box: BoxLayout, scroll: ScrollView) -> None:
    """La caja de contenido ocupa al menos el alto visible del
    scroll: en pantallas altas el espacio extra se reparte entre
    los separadores flexibles y el contenido corto queda centrado
    en vez de dejar todo el vacío abajo. En pantallas cortas no
    cambia nada (la caja sigue midiendo su contenido)."""
    def _fit(*_args) -> None:
        box.height = max(box.minimum_height, scroll.height)

    box.bind(minimum_height=lambda *_a: _fit())
    scroll.bind(height=lambda *_a: _fit())
    _fit()


# ---- acabado cristal (compartido por todas las pantallas) ----

def _glass_fill(bg) -> tuple:
    """Color de relleno cristal: CARD → cristal; GREEN → menta 30 %;
    LAVENDER → lavanda 30 %; AMBER → ámbar 14 %; el resto tal cual."""
    if bg is None:
        return GLASS
    if tuple(bg) == tuple(CARD):
        return GLASS
    if tuple(bg) == tuple(GREEN):
        return MINT_GLASS
    if tuple(bg) == tuple(LAVENDER):
        return LAVENDER_GLASS
    if tuple(bg) == tuple(AMBER):
        return AMBER_GLASS
    return tuple(bg)


def _border_for(fill) -> tuple:
    """Borde del acento que corresponde al relleno (o borde cristal)."""
    rgb = fill[:3]
    for ref, border in ((MINT, MINT_BORDER), (LAVENDER, LAVENDER_BORDER),
                        (AMBER, AMBER_BORDER)):
        if all(abs(a - b) < 0.02 for a, b in zip(rgb, ref[:3])):
            return border
    return BORDER_LIGHT


class CrystalMixin:
    """Dibuja el acabado cristal en ``canvas.before`` del widget:
    desenfoque real del fondo (textura difuminada de ``ui/blur.py``,
    muestreada en la región del widget), tinte degradado
    translúcido, reflejo superior, borde fino claro y brillo sutil
    arriba. Si el desenfoque no está listo, el tinte degradado
    queda como respaldo."""

    def _init_crystal(self, radius: int = 16, fill=GLASS) -> None:
        self._crystal_radius = dp(radius)
        self._crystal_fill = tuple(fill)
        with self.canvas.before:
            self._blur_color = Color(1, 1, 1, 0)
            self._crystal_blur = RoundedRectangle(
                pos=self.pos, size=(0, 0),
                radius=[self._crystal_radius])
            self._fill_color = Color(*self._crystal_fill)
            self._crystal_bg = RoundedRectangle(
                pos=self.pos, size=self.size,
                radius=[self._crystal_radius],
                texture=self._texture_for(self._crystal_fill))
            Color(*SHEEN)
            self._crystal_sheen = RoundedRectangle(
                pos=(self.x, self.top - dp(40)),
                size=(self.width, dp(40)),
                radius=[self._crystal_radius])
            self._border_color = Color(*BORDER_LIGHT)
            self._crystal_border = Line(
                rounded_rectangle=(self.x, self.y, self.width,
                                   self.height, self._crystal_radius),
                width=1)
            Color(*SHINE)
            self._crystal_shine = RoundedRectangle(
                pos=(self.x + dp(16), self.top - dp(6)),
                size=(self.width - dp(32), dp(3)), radius=[dp(2)])
        self.bind(pos=self._update_crystal, size=self._update_crystal)

    @staticmethod
    def _texture_for(fill) -> Texture:
        """Relleno sólido y opaco → textura plana; el resto, el
        degradado del cristal."""
        if fill[3] >= 0.99 and tuple(fill[:3]) != (1, 1, 1):
            return plain_texture()
        return glass_texture()

    def set_crystal_fill(self, rgba) -> None:
        """Cambia el color de fondo cristal (p. ej. botón activo)."""
        self._crystal_fill = tuple(rgba)
        self._fill_color.rgba = rgba
        self._crystal_bg.texture = self._texture_for(self._crystal_fill)

    def set_crystal_border(self, rgba) -> None:
        """Cambia el color del borde cristal."""
        self._border_color.rgba = rgba

    def _update_crystal(self, *_args) -> None:
        sheen_h = min(dp(40), self.height * 0.45)
        self._crystal_bg.pos = self.pos
        self._crystal_bg.size = self.size
        self._update_blur_bg()
        self._crystal_sheen.pos = (self.x, self.top - sheen_h)
        self._crystal_sheen.size = (self.width, sheen_h)
        self._crystal_sheen.radius = [
            min(self._crystal_radius, sheen_h / 2)]
        self._crystal_border.rounded_rectangle = (
            self.x, self.y, self.width, self.height, self._crystal_radius)
        self._crystal_shine.pos = (self.x + dp(16), self.top - dp(6))
        self._crystal_shine.size = (self.width - dp(32), dp(3))

    def _update_blur_bg(self) -> None:
        """Muestrea la región del widget en la textura de fondo
        difuminada (``ui/blur.py``). Si el desenfoque no está listo
        (sin FBO, sin actualizar o sin ventana), oculta el rectángulo
        y queda solo el tinte degradado."""
        blur = backdrop_blur()
        win = self.get_parent_window()
        if blur.ready and blur.texture is not None and win is not None:
            wx, wy = self.to_window(0, 0)
            w, h = win.size
            self._blur_color.a = 1
            self._crystal_blur.pos = self.pos
            self._crystal_blur.size = self.size
            self._crystal_blur.texture = blur.texture
            self._crystal_blur.tex_coords = (
                wx / w, wy / h,
                (wx + self.width) / w, wy / h,
                (wx + self.width) / w, (wy + self.height) / h,
                wx / w, (wy + self.height) / h)
        else:
            self._blur_color.a = 0
            self._crystal_blur.size = (0, 0)


class CrystalCard(BoxLayout, CrystalMixin):
    """Tarjeta cristal: desenfoque real del fondo + tinte degradado
    translúcido, esquinas redondeadas, borde fino claro, reflejo
    superior y brillo sutil arriba."""

    def __init__(self, padding: int = 8, radius: int = R_SECTION,
                 fill=GLASS, **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "vertical"
        self.spacing = dp(2)
        self.padding = dp(padding)
        self._init_crystal(radius=radius, fill=fill)
        self.set_crystal_border(_border_for(fill))


class CrystalButton(Button, CrystalMixin):
    """Botón con el mismo acabado cristal de las tarjetas.

    El fondo propio de ``Button`` se mantiene transparente: los
    cambios de ``background_color`` (p. ej. botón activo en verde)
    se traducen al relleno cristal.
    """

    def __init__(self, text: str = "", bg=None, height: int = 48,
                 font_size: int = 15, radius: int | None = None,
                 **kwargs) -> None:
        super().__init__(text=text, font_size=sp(font_size), bold=True,
                         size_hint_y=None, height=dp(height),
                         background_normal="", background_down="",
                         background_disabled_normal="",
                         background_disabled_down="",
                         background_color=(0, 0, 0, 0), color=WHITE,
                         **kwargs)
        self._base_fill = _glass_fill(bg)
        # Sin radio explícito el botón es píldora (alto / 2): todos
        # los botones comparten el mismo acabado redondeado.
        if radius is None:
            radius = height // 2
        self._init_crystal(radius=radius, fill=self._base_fill)
        self.set_crystal_border(_border_for(self._base_fill))
        self.bind(state=self._refresh_crystal,
                  disabled=self._refresh_crystal,
                  background_color=self._on_bg_color)

    def _on_bg_color(self, _inst, value) -> None:
        if tuple(value) == (0, 0, 0, 0):
            return
        self._base_fill = _glass_fill(value)
        self.background_color = (0, 0, 0, 0)
        self._refresh_crystal()

    def _refresh_crystal(self, *_args) -> None:
        fill = self._base_fill
        if self.state == "down":
            fill = fill[:3] + (fill[3] * 0.7,)
        elif self.disabled:
            fill = tuple(c * 0.6 for c in fill[:3]) + (fill[3] * 0.5,)
        self.set_crystal_fill(fill)
        self.set_crystal_border(
            BORDER_LIGHT if self.disabled else _border_for(self._base_fill))


class CrystalTextInput(TextInput, CrystalMixin):
    """Campo de texto con acabado cristal; el borde se pone verde
    al tener el foco. Con ``height=None`` crece hasta llenar su caja.
    """

    def __init__(self, height: int | None = 48, multiline: bool = False,
                 **kwargs) -> None:
        kwargs.setdefault("background_normal", "")
        kwargs.setdefault("background_active", "")
        kwargs.setdefault("background_color", (0, 0, 0, 0))
        kwargs.setdefault("foreground_color", WHITE)
        kwargs.setdefault("cursor_color", GREEN)
        kwargs.setdefault("hint_text_color", GRAY)
        kwargs.setdefault("font_size", sp(16))
        if height is None:
            super().__init__(multiline=multiline, **kwargs)
        else:
            super().__init__(multiline=multiline, size_hint_y=None,
                             height=dp(height), **kwargs)
        self._init_crystal(radius=R_FIELD)
        # El cristal se añade al final de canvas.before: el último
        # Color propio de TextInput (el del texto) queda tapado por el
        # brillo y el cursor queda tapado por el fondo. Se reponen
        # aquí, en este orden: cursor y, al final, color del texto
        # (el texto de canvas hereda el último Color de canvas.before).
        with self.canvas.before:
            self._cursor_color = Color(0, 0, 0, 0)
            self._cursor_rect = Rectangle(pos=(0, 0), size=(0, 0))
            self._text_color = Color(1, 1, 1, 1)
        self.bind(focus=self._refresh_text_and_cursor,
                  cursor_pos=self._refresh_text_and_cursor,
                  _cursor_blink=self._refresh_text_and_cursor,
                  text=self._refresh_text_and_cursor,
                  disabled=self._refresh_text_and_cursor,
                  x=self._refresh_text_and_cursor,
                  width=self._refresh_text_and_cursor,
                  padding=self._refresh_text_and_cursor)
        self.bind(focus=self._on_focus)
        self._refresh_text_and_cursor()

    def _refresh_text_and_cursor(self, *_args) -> None:
        if self.disabled:
            self._text_color.rgba = self.disabled_foreground_color
        elif not self.text:
            self._text_color.rgba = self.hint_text_color
        else:
            self._text_color.rgba = self.foreground_color
        show = (self.focus and not self._cursor_blink
                and int(self.x + self.padding[0])
                <= self._cursor_visual_pos[0]
                <= int(self.x + self.width - self.padding[2]))
        self._cursor_color.rgba = (
            self.cursor_color if show else (0, 0, 0, 0))
        self._cursor_rect.pos = self._cursor_visual_pos
        self._cursor_rect.size = (self.cursor_width,
                                  -self._cursor_visual_height)

    def _on_focus(self, _inst, focused: bool) -> None:
        self._border_color.rgba = GREEN if focused else BORDER_LIGHT


class CrystalSpinner(Spinner, CrystalMixin):
    """Selector con acabado cristal. El desplegable mantiene los
    colores por defecto de Kivy (pendiente conocido)."""

    def __init__(self, height: int = 48, **kwargs) -> None:
        super().__init__(background_normal="", background_down="",
                         background_disabled_normal="",
                         background_disabled_down="",
                         background_color=(0, 0, 0, 0),
                         size_hint_y=None, height=dp(height), **kwargs)
        self._init_crystal(radius=R_FIELD)


class _Chip(Label, CrystalMixin):
    """Píldora pequeña (chip) con cristal y texto centrado."""

    def __init__(self, text: str, accent: str | None = None,
                 height: int = 32, font_size: int = 13,
                 radius: int | None = None, pad: int = 24,
                 **kwargs) -> None:
        super().__init__(text=text, font_size=sp(font_size), bold=True,
                         color=WHITE, halign="center", valign="middle",
                         size_hint=(None, None), height=dp(height),
                         **kwargs)
        if accent == "mint":
            fill, border = MINT_GLASS, MINT_BORDER
        elif accent == "lavender":
            fill, border = LAVENDER_GLASS, LAVENDER_BORDER
        elif accent == "amber":
            fill, border = AMBER_GLASS, AMBER_BORDER
        else:
            fill, border = GLASS, BORDER_LIGHT
        self._init_crystal(
            radius=height // 2 if radius is None else radius, fill=fill)
        self.set_crystal_border(border)
        self._chip_pad = dp(pad)
        self.bind(texture_size=lambda i, ts: setattr(
            self, "width", ts[0] + self._chip_pad))


class _Dot(Widget):
    """Punto luminoso (con halo) para el banner DEMO."""

    def __init__(self, color=AMBER, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint = (None, None)
        self.size = (dp(10), dp(10))
        with self.canvas:
            Color(color[0], color[1], color[2], 0.35)
            self._halo = Ellipse(pos=self.pos, size=(dp(16), dp(16)))
            Color(*color)
            self._dot = Ellipse(pos=self.pos, size=self.size)
        self.bind(pos=self._update, size=self._update)

    def _update(self, *_args) -> None:
        self._dot.pos = self.pos
        self._dot.size = self.size
        self._halo.pos = (self.x - dp(3), self.y - dp(3))
        self._halo.size = (dp(16), dp(16))


class DemoPill(BoxLayout, CrystalMixin):
    """Banner DEMO: píldora ámbar con punto luminoso y texto."""

    def __init__(self, **kwargs) -> None:
        super().__init__(**kwargs)
        self.orientation = "horizontal"
        self.spacing = dp(8)
        self.padding = (dp(14), 0)
        self.size_hint_y = None
        self.height = 0
        self.opacity = 0
        dot_wrap = AnchorLayout(size_hint_x=None, width=dp(16),
                                anchor_x="center", anchor_y="center")
        dot_wrap.add_widget(_Dot())
        self.add_widget(dot_wrap)
        self._label = Label(text="DEMO · datos simulados",
                            font_size=sp(14), bold=True, color=AMBER,
                            halign="center", valign="middle")
        self._label.bind(size=lambda i, v: setattr(i, "text_size", v))
        self.add_widget(self._label)
        self._init_crystal(radius=14, fill=AMBER_GLASS)
        self.set_crystal_border(AMBER_BORDER)

    def set_visible(self, visible: bool) -> None:
        self.height = dp(28) if visible else 0
        self.opacity = 1 if visible else 0


class _Bar(Widget):
    """Barra de progreso en píldora: pista de vidrio (blanco 8 %)
    y relleno de color (o degradado horizontal si se pasa
    ``gradient`` con dos colores RGB)."""

    def __init__(self, height: int = 6, gradient=None, **kwargs) -> None:
        super().__init__(**kwargs)
        self.size_hint_y = None
        self.height = dp(height)
        self._fraction = 0.0
        self._gradient = gradient
        with self.canvas:
            Color(1, 1, 1, 0.08)
            self._bg = RoundedRectangle(
                pos=self.pos, size=self.size, radius=[dp(height) / 2])
            if gradient is not None:
                self._fill_color = Color(1, 1, 1, 1)
                self._fill = RoundedRectangle(
                    pos=self.pos, size=(0, self.height),
                    radius=[dp(height) / 2],
                    texture=h_gradient_texture(gradient[0], gradient[1]))
            else:
                self._fill_color = Color(*GRAY)
                self._fill = RoundedRectangle(
                    pos=self.pos, size=(0, self.height),
                    radius=[dp(height) / 2])
        self.bind(pos=self._redraw, size=self._redraw)

    def set(self, fraction: float, color=None) -> None:
        self._fraction = max(0.0, min(1.0, fraction))
        if self._gradient is None and color is not None:
            self._fill_color.rgba = color
        self._redraw()

    def _redraw(self, *_args) -> None:
        self._bg.pos = self.pos
        self._bg.size = self.size
        self._fill.pos = self.pos
        self._fill.size = (max(0.0, self.width * self._fraction),
                           self.height)


def _button(text: str, bg=CARD, height: int = 48,
            radius: int | None = None) -> Button:
    # Sin radio explícito el botón es píldora (alto / 2).
    if radius is None:
        radius = height // 2
    return CrystalButton(text=text, bg=bg, height=height, radius=radius)


def _pill_button(text: str, bg=CARD, height: int = 52) -> Button:
    """Botón principal en píldora (52 dp de alto)."""
    return CrystalButton(text=text, bg=bg, height=height,
                         radius=height // 2)


def _solid_card(padding: int = 12, radius: int = R_SECTION) -> BoxLayout:
    """Caja con fondo cristal del tema (radio único de tarjeta, 32 dp)."""
    card = CrystalCard(padding=padding, radius=radius)
    card.size_hint_y = None
    return card


def _section_card(title: str) -> tuple[BoxLayout, BoxLayout]:
    """Sección con título en lavanda, mayúsculas, fuera de la tarjeta
    (mismo patrón que Inicio, M8). Devuelve (envoltorio, caja de contenido)."""
    wrap = BoxLayout(orientation="vertical", spacing=dp(8),
                     size_hint_y=None)
    wrap.bind(minimum_height=wrap.setter("height"))
    wrap.add_widget(_label(title.upper(), size=12, bold=True,
                           color=LAVENDER, height=16, tracking=True))
    card = _solid_card()
    body = BoxLayout(orientation="vertical", spacing=dp(2),
                     size_hint_y=None)
    body.bind(minimum_height=body.setter("height"))
    card.add_widget(body)
    card.bind(minimum_height=card.setter("height"))
    wrap.add_widget(card)
    return wrap, body


def _kv_row(label_text: str) -> tuple[BoxLayout, Label]:
    """Fila «etiqueta: valor». Devuelve (fila, etiqueta del valor)."""
    row = BoxLayout(orientation="horizontal", spacing=dp(8),
                    size_hint_y=None, height=dp(22))
    key = _label(label_text, size=14, color=GRAY, height=22)
    key.size_hint_x = None
    key.width = dp(132)
    row.add_widget(key)
    value = _label("—", size=14, color=WHITE, height=22)
    value.halign = "right"
    row.add_widget(value)
    return row, value


def _popup(title: str, content, height_hint: float = 0.85) -> Popup:
    """Ventana con marco cristal (el fondo atlas de Popup queda
    desactivado con ``background=""`` y se dibuja el cristal)."""
    popup = Popup(title=title, content=content,
                  size_hint=(0.92, height_hint), background="",
                  background_color=(0, 0, 0, 0),
                  title_color=WHITE, separator_color=GREEN)
    # Marco cristal en canvas (no en canvas.before): el velo
    # oscuro de ModalView se dibuja en canvas antes que el fondo, así
    # que en canvas.before el cristal quedaría oscurecido por el velo.
    with popup.canvas:
        Color(1, 1, 1, 0.09)
        bg = RoundedRectangle(pos=popup.pos, size=popup.size,
                              radius=[dp(24)], texture=glass_texture())
        Color(*SHEEN)
        sheen = RoundedRectangle(pos=popup.pos, size=popup.size,
                                 radius=[dp(24)])
        Color(*BORDER_LIGHT)
        border = Line(rounded_rectangle=(popup.x, popup.y, popup.width,
                                         popup.height, dp(24)), width=1)

    def _update(_inst, _value) -> None:
        sheen_h = min(dp(40), popup.height * 0.45)
        bg.pos = popup.pos
        bg.size = popup.size
        sheen.pos = (popup.x, popup.top - sheen_h)
        sheen.size = (popup.width, sheen_h)
        sheen.radius = [min(dp(24), sheen_h / 2)]
        border.rounded_rectangle = (popup.x, popup.y, popup.width,
                                    popup.height, dp(24))

    popup.bind(pos=_update, size=_update)
    return popup


def _confirm_popup(title: str, message: str, yes_text: str,
                   on_yes) -> Popup:
    """Ventana de confirmación con Atrás / acción."""
    content = BoxLayout(orientation="vertical", spacing=dp(10),
                        padding=dp(10))
    content.add_widget(_wrap_label(message, size=15))
    btns = BoxLayout(orientation="horizontal", spacing=dp(10),
                     size_hint_y=None, height=dp(48))
    popup = _popup(title, content, height_hint=0.45)
    no = _button("Atrás", CARD, height=48)
    no.bind(on_release=lambda *_: popup.dismiss())
    yes = _button(yes_text, GREEN, height=48)
    yes.bind(on_release=lambda *_: (popup.dismiss(), on_yes()))
    btns.add_widget(no)
    btns.add_widget(yes)
    content.add_widget(btns)
    return popup


def _info_popup(title: str, message: str) -> Popup:
    """Ventana informativa con un botón Cerrar."""
    from kivy.uix.scrollview import ScrollView
    content = BoxLayout(orientation="vertical", spacing=dp(10),
                        padding=dp(4))
    scroll = ScrollView(size_hint=(1, 1), do_scroll_x=False)
    body = _wrap_label(message, size=15)
    scroll.add_widget(body)
    content.add_widget(scroll)
    popup = _popup(title, content)
    close = _button("Cerrar", GREEN, height=48)
    close.bind(on_release=lambda *_: popup.dismiss())
    content.add_widget(close)
    return popup


def copy_text(text: str) -> bool:
    """Copia al portapapeles (en Android funciona; en este Linux de
    pruebas puede no haber xsel/xclip y la copia queda en silencio)."""
    try:
        Clipboard.copy(text)
        return True
    except Exception:  # noqa: BLE001 - sin portapapeles no se cae la app
        return False


# ---- formato de valores (solo presentación, sin tocar el núcleo) ----

def _fmt_num(value, decimals: int = 0) -> str:
    if value is None:
        return "—"
    return f"{value:.{decimals}f}".replace(".", ",")


def fmt_rate(bytes_per_s) -> str:
    """Bytes/s → «12,4 KB/s», «3,2 MB/s» o «—»."""
    if bytes_per_s is None:
        return "—"
    value = float(bytes_per_s)
    for unit in ("B/s", "KB/s", "MB/s", "GB/s"):
        if value < 1024 or unit == "GB/s":
            return f"{value:.1f}".replace(".", ",") + f" {unit}"
        value /= 1024
    return "—"


def fmt_bytes(value) -> str:
    """Bytes → «1,2 GB» o «—»."""
    if value is None:
        return "—"
    total = float(value)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if total < 1024 or unit == "TB":
            return f"{total:.1f}".replace(".", ",") + f" {unit}"
        total /= 1024
    return "—"


def fmt_seconds(value) -> str:
    """Segundos → «02:14:33» o «—»."""
    if value is None:
        return "—"
    total = int(value)
    hours, rem = divmod(total, 3600)
    minutes, seconds = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def fmt_val(value) -> str:
    """Cualquier valor crudo del núcleo → texto o «—»."""
    if value is None or value == "":
        return "—"
    return str(value)
