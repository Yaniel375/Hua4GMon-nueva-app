"""Desenfoque real del fondo (backdrop blur) para el cristal.

El fondo de cada pantalla es negro puro + un halo radial (menta en
Señal, lavanda en Inicio). Aquí se difumina de verdad con un
gaussiano en dos pasadas (FBO + shader, patrón de
``kivy.uix.effectwidget``): el fondo de la pantalla se renderiza
en un FBO reducido (1/8), se difumina en horizontal y en vertical
con un núcleo de 9 puntos (sigma ≈ 28 dp del pliego) y el
resultado se cachea por pantalla. Las tarjetas de cristal
(``CrystalMixin`` en ``ui/common.py``) muestrean su región de esa
textura difuminada, así que a través del cristal el halo se ve
suavizado, no como un degradado estático.

Rendimiento: el desenfoque solo se recalcula cuando cambia la
pantalla o el tamaño de ventana; al desplazar el scroll solo se
recalculan las coordenadas de textura de cada tarjeta (aritmética
barata). Si el FBO o el shader fallan, ``ready`` queda en False y
el cristal usa su degradado como respaldo (ver ``ui/common.py``).
En Android el radio se escala con la densidad (28 dp reales).
"""
from __future__ import annotations

from kivy.core.window import Window
from kivy.graphics import (
    ClearBuffers,
    ClearColor,
    Color,
    Fbo,
    PopMatrix,
    PushMatrix,
    Rectangle,
    Scale,
)
from kivy.metrics import dp
from kivy.uix.effectwidget import (
    EffectFbo,
    shader_footer_effect,
    shader_header,
    shader_uniforms,
)

# El fondo se reduce a 1/8 antes de difuminar: barato y suficiente
# porque el fondo es suave (negro + halo radial).
SCALE = 0.125

# Pesos de un gaussiano de 9 puntos con sigma = 2,0 pasos (suman 1).
_WEIGHTS = (0.0276, 0.0663, 0.1238, 0.1802, 0.2042,
            0.1802, 0.1238, 0.0663, 0.0276)


def _blur_glsl(dt: float, vertical: bool) -> str:
    """GLSL de una pasada gaussiana con el paso ``dt`` ya calculado
    (en UV). El radio efectivo es sigma ≈ 28 dp: con el FBO a 1/8,
    cada paso son 1,75 texels y sigma = 2,0 pasos × 1,75 × 8 px."""
    taps = []
    for i, w in enumerate(_WEIGHTS):
        off = i - 4
        if vertical:
            taps.append(
                f"sum += texture2D(texture, vec2(tex_coords.x, "
                f"tex_coords.y + {off:.1f}*dt)) * {w:.4f};")
        else:
            taps.append(
                f"sum += texture2D(texture, vec2(tex_coords.x + {off:.1f}*dt, "
                f"tex_coords.y)) * {w:.4f};")
    body = "\n    ".join(taps)
    return f"""
vec4 effect(vec4 color, sampler2D texture, vec2 tex_coords, vec2 coords)
{{
    float dt = {dt:.6f};
    vec4 sum = vec4(0.0);
    {body}
    return vec4(sum.xyz, color.w);
}}
"""


class BackdropBlur:
    """Desenfoque gaussiano real del fondo de una pantalla,
    cacheado por pantalla y tamaño de ventana."""

    def __init__(self) -> None:
        self.ready = False
        self.texture = None
        self._win = (0, 0)
        self._screen = None
        self._fbo_bg = None
        self._fbo_h = None
        self._fbo_v = None

    def update(self, screen) -> bool:
        """Recalcula el desenfoque del fondo de ``screen`` (su
        ``canvas.before``: negro + halo). Si la pantalla y el tamaño
        de ventana no cambiaron, no hace nada. Devuelve True si el
        desenfoque quedó listo para usar."""
        try:
            w, h = int(Window.width), int(Window.height)
            if (self.ready and (w, h) == self._win
                    and screen is self._screen):
                return True
            fw, fh = max(1, int(w * SCALE)), max(1, int(h * SCALE))
            # 1) fondo en FBO (comparte canvas.before, con escala).
            # Compartir el canvas no lo roba de la pantalla
            # (comprobado): se dibuja en ambos sitios.
            bg = Fbo(size=(fw, fh))
            with bg:
                ClearColor(0, 0, 0, 1)
                ClearBuffers()
                PushMatrix()
                Scale(SCALE, SCALE, 1)
                bg.add(screen.canvas.before)
                PopMatrix()
            bg.draw()
            # 2) pasada horizontal (sigma ≈ 28 dp).
            size = dp(7)
            dt_h = (size / 4.0) * (1.0 / fw)
            hf = EffectFbo(size=(fw, fh))
            hf.set_fs(shader_header + shader_uniforms
                      + _blur_glsl(dt_h, False) + shader_footer_effect)
            with hf:
                ClearColor(0, 0, 0, 1)
                ClearBuffers()
                Color(1, 1, 1, 1)
                Rectangle(size=(fw, fh), texture=bg.texture)
            hf.draw()
            # 3) pasada vertical.
            dt_v = (size / 4.0) * (1.0 / fh)
            vf = EffectFbo(size=(fw, fh))
            vf.set_fs(shader_header + shader_uniforms
                      + _blur_glsl(dt_v, True) + shader_footer_effect)
            with vf:
                ClearColor(0, 0, 0, 1)
                ClearBuffers()
                Color(1, 1, 1, 1)
                Rectangle(size=(fw, fh), texture=hf.texture)
            vf.draw()
            self._release_old()
            self._fbo_bg, self._fbo_h, self._fbo_v = bg, hf, vf
            self.texture = vf.texture
            self._win = (w, h)
            self._screen = screen
            self.ready = True
            return True
        except Exception:  # noqa: BLE001 - sin desenfoque no se cae
            self.ready = False
            self.texture = None
            return False

    def _release_old(self) -> None:
        for fbo in (self._fbo_bg, self._fbo_h, self._fbo_v):
            if fbo is not None:
                release = getattr(fbo, "release", None)
                if callable(release):
                    try:
                        release()
                    except Exception:  # noqa: BLE001, S110 - liberar
                        pass  # lo mejor posible; el GC recoge el resto


_manager: BackdropBlur | None = None


def backdrop_blur() -> BackdropBlur:
    """El desenfoque compartido de la app (se crea perezoso; los
    FBO se crean en el primer ``update``)."""
    global _manager
    if _manager is None:
        _manager = BackdropBlur()
    return _manager


def update_backdrop_blur(screen) -> bool:
    """Recalcula el desenfoque para ``screen`` si hace falta."""
    return backdrop_blur().update(screen)
