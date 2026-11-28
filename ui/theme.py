"""Tema «negro cristalino» — tokens reutilizables del rediseño.

Fondo negro puro OLED (#000000); cristal con desenfoque real del
fondo (gaussiano de 28 dp en ``ui/blur.py``) sobre el que se pinta
el relleno degradado blanco 9 % → 3,5 % (145°), borde blanco
14-16 %, brillo interior superior y sombra suave. Acento verde
menta #34F5A5, secundario lavanda #B9A7FF. Las etiquetas pequeñas
en MAYÚSCULAS llevan espaciado de letra de 0,06 em (hair space,
ver ``TrackedLabel`` en ``ui/common.py``).

La fuente Inter está instalada en ``assets/fonts/`` y registrada
en ``ui/fonts.py`` (reemplaza a la fuente por defecto de Kivy);
los tamaños de este tema son los del pliego (28/48/30/14/12 dp).
"""
from __future__ import annotations

BG = (0, 0, 0, 1)  # negro puro OLED, sólido y opaco

# Acentos.
MINT = (0x34 / 255, 0xF5 / 255, 0xA5 / 255, 1)
MINT_DARK = (0x1F / 255, 0xBF / 255, 0x86 / 255, 1)
LAVENDER = (0xB9 / 255, 0xA7 / 255, 0xFF / 255, 1)
PINK_LAV = (0xE8 / 255, 0xBF / 255, 0xE8 / 255, 1)

# Texto.
WHITE = (1, 1, 1, 1)
WHITE_65 = (1, 1, 1, 0.65)
GRAY = (0x99 / 255, 0xA0 / 255, 0xA5 / 255, 1)

# Calidad de señal (el núcleo decide el nivel con sus umbrales; la
# UI solo asigna el color del tema a ese nivel, ver quality_rgba).
Q_EXCELLENT = MINT
Q_GOOD = (0xD4 / 255, 0xF2 / 255, 0x6B / 255, 1)
Q_FAIR = (0xFF / 255, 0xB8 / 255, 0x6B / 255, 1)
Q_BAD = (0xFF / 255, 0x6B / 255, 0x6B / 255, 1)

# Aviso de modo demo.
AMBER = (0xFF / 255, 0xB0 / 255, 0x20 / 255, 1)
RED = (0xE0 / 255, 0x4F / 255, 0x4F / 255, 1)
DARK_TEXT = (0x12 / 255, 0x14 / 255, 0x13 / 255, 1)

# Acento histórico (alias del menta).
GREEN = MINT
CARD = (0x1E / 255, 0x1F / 255, 0x1F / 255, 1)  # compatibilidad

# Cristal: relleno degradado blanco 9 % → 3,5 % (la textura de
# ``ui/common.py`` normaliza ese degradado; el alfa aquí escala).
GLASS = (1, 1, 1, 0.09)
GLASS_BORDER = (1, 1, 1, 0.15)
GLASS_SHINE = (1, 1, 1, 0.17)
GLASS_SHEEN = (1, 1, 1, 0.10)
# Rellenos de acento translúcido (botón activo, chip activo).
MINT_GLASS = (0x34 / 255, 0xF5 / 255, 0xA5 / 255, 0.30)
MINT_BORDER = (0x34 / 255, 0xF5 / 255, 0xA5 / 255, 0.50)
MINT_ACTIVE = (0x34 / 255, 0xF5 / 255, 0xA5 / 255, 0.24)
LAVENDER_GLASS = (0xB9 / 255, 0xA7 / 255, 0xFF / 255, 0.30)
LAVENDER_BORDER = (0xB9 / 255, 0xA7 / 255, 0xFF / 255, 0.50)
AMBER_GLASS = (0xFF / 255, 0xB0 / 255, 0x20 / 255, 0.14)
AMBER_BORDER = (0xFF / 255, 0xB0 / 255, 0x20 / 255, 0.45)

# Compatibilidad con el acabado anterior (ya no es el relleno).
CRYSTAL_GLASS = (0x22 / 255, 0x26 / 255, 0x2C / 255, 0.82)
BORDER_LIGHT = GLASS_BORDER
SHINE = GLASS_SHINE
SHEEN = GLASS_SHEEN

# Radios (dp): un solo radio para todas las tarjetas (32) y uno
# para los campos de texto (16); botones y chips son píldora
# (radio = alto / 2).
R_HERO = 32
R_SECTION = 32
R_MINI = 32
R_PILL = 26
R_FIELD = 16

# Desenfoque real del fondo (backdrop blur, ui/blur.py) y
# espaciado de letra (ui/common.py: TrackedLabel, hair space).
BLUR_RADIUS_DP = 28  # radio del desenfoque del pliego
BLUR_SCALE = 0.125  # el fondo se reduce a 1/8 antes de difuminar
BLUR_SIZE = 7.0  # ancho del núcleo gaussiano (× densidad, en dp)
TRACKING_EM = 0.06  # espaciado de letra de las etiquetas (0,06 em)

# Espaciados (dp).
SPACE_S = 16
SPACE_M = 20
SPACE_L = 24

# Tipografía (dp; Inter instalada en assets/fonts/ y registrada
# en ui/fonts.py: todos los textos usan Inter).
FONT = "Inter"
FONT_MEDIUM = "Inter-Medium"
FONT_SEMIBOLD = "Inter-SemiBold"
FONT_TITLE = 28
FONT_HERO = 48
FONT_VALUE = 30
FONT_UNIT = 14
FONT_LABEL = 12
FONT_BODY = 14
FONT_CHIP = 13
