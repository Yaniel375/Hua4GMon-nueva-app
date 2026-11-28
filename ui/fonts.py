"""Fuente Inter del tema «negro cristalino».

La fuente se descarga una vez (Inter variable de Google Fonts) y
se instancia en pesos estáticos (400/500/600/700) en
``assets/fonts/``. Aquí se registran en Kivy:

- «Roboto» se re-registra con Inter Regular/Bold: es la fuente
  por defecto de Kivy, así TODOS los textos de la app (Label,
  Button, TextInput, Spinner, títulos de Popup) usan Inter sin
  tocar cada widget.
- «Inter» (regular/bold), «Inter-Medium» e «Inter-SemiBold» como
  nombres propios para los pesos medios.

Para Android hay que incluir ``assets/fonts/`` en el paquete
(buildozer.spec); en este equipo la ruta se resuelve desde el
proyecto. Si los archivos faltan, la app sigue con la fuente por
defecto de Kivy (``REGISTERED`` es False).
"""
from __future__ import annotations

import os

from kivy.core.text import LabelBase

_FONTS_DIR = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "assets", "fonts")

_FILES = {
    "regular": os.path.join(_FONTS_DIR, "Inter-Regular.ttf"),
    "medium": os.path.join(_FONTS_DIR, "Inter-Medium.ttf"),
    "semibold": os.path.join(_FONTS_DIR, "Inter-SemiBold.ttf"),
    "bold": os.path.join(_FONTS_DIR, "Inter-Bold.ttf"),
}

REGISTERED = all(os.path.isfile(p) for p in _FILES.values())

if REGISTERED:
    # Reemplaza la fuente por defecto de Kivy por Inter.
    LabelBase.register(name="Roboto", fn_regular=_FILES["regular"],
                       fn_bold=_FILES["bold"])
    LabelBase.register(name="Inter", fn_regular=_FILES["regular"],
                       fn_bold=_FILES["bold"])
    LabelBase.register(name="Inter-Medium",
                       fn_regular=_FILES["medium"],
                       fn_bold=_FILES["medium"])
    LabelBase.register(name="Inter-SemiBold",
                       fn_regular=_FILES["semibold"],
                       fn_bold=_FILES["semibold"])

FONT = "Inter"
FONT_MEDIUM = "Inter-Medium"
FONT_SEMIBOLD = "Inter-SemiBold"
