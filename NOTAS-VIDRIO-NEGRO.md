# Vidrio negro — tokens del rediseño (Hua4GMon nueva)

Pliego del usuario del 2026-11-28 (mensaje «Rediseña la interfaz completa…»):
estilo «negro cristalino» (glassmorphism sobre negro OLED), Material 3
Expressive en modo oscuro. Solo cambia la interfaz y el tema; TODA la
funcionalidad se mantiene, con los umbrales de calidad ya existentes.

Este documento es la entrega de tokens reutilizables que pidió el usuario,
más la verificación contra el código real y las preguntas que quedan.

## Tokens

### Color

| Token | Valor | Uso |
|---|---|---|
| `BG` | `#000000` | Fondo OLED puro |
| `GLOW_SIGNAL` | `#34F5A5` al 12–14 % radial | Resplandor detrás de la tarjeta principal (Señal) |
| `GLOW_HOME` | `#B9A7FF` al 6–8 % radial | Resplandor detrás de la tarjeta principal (Inicio) |
| `ACCENT` | `#34F5A5` | Acento de identidad (verde menta) |
| `ACCENT_DARK` | `#1FBF86` | Variante oscura para degradados |
| `ACCENT_2` | `#B9A7FF` | Acento secundario (títulos de sección en Inicio) |
| `TEXT` | `#FFFFFF` | Texto principal |
| `TEXT_65` | blanco al 65 % | Texto secundario |
| `GLASS_FILL` | blanco 9 % → 3.5 % (145°) | Relleno degradado de tarjetas de cristal |
| `GLASS_BORDER` | blanco al 14–16 %, 1 dp | Borde de tarjetas |
| `GLASS_SHINE` | blanco 16–18 % | Brillo interior del borde superior |
| `CHIP_FILL` | blanco 10 % | Chips y píldoras |
| `CHIP_BORDER` | blanco 16–18 % | Borde de chips |
| `CHIP_ACTIVE_FILL` | verde al 14 % | Chip activo / estado positivo |
| `CHIP_ACTIVE_BORDER` | verde al 40–45 % | Borde del chip activo |
| `TRACK` | blanco 8 % | Pista de barras de progreso |
| `DEMO_TEXT` | `#FFB020` | Aviso de modo demo |
| `DEMO_BORDER` | ámbar al 45 % | Borde de la píldora demo |
| `DEMO_FILL` | ámbar al 14 % | Relleno de la píldora demo |
| `BAND_GRADIENT` | `#E8BFE8 → #B9A7FF` | Barra de progreso de ancho de banda (Inicio) |

### Calidad de señal (con ligero glow en el texto)

| Calidad | Color | Color actual del núcleo (referencia) |
|---|---|---|
| Excelente | `#34F5A5` | `#00b894` |
| Buena | `#D4F26B` | `#2ecc71` |
| Regular | `#FFB86B` | `#fdcb6e` |
| Mala | `#FF6B6B` | `#d63031` |

Los umbrales NO cambian: siguen siendo `SIGNAL_THRESHOLDS` y
`HEALTH_CURVES` de `core/constants.py`, vía `evaluate_signal()` y
`calculate_overall_health()` de `core/signal_analysis.py`. Solo cambia
el color de presentación.

### Radios y desenfoque

| Token | Valor |
|---|---|
| `RADIUS_HERO` | 32 dp (tarjeta principal) |
| `RADIUS_SECTION` | 28 dp (secciones) |
| `RADIUS_MINI` | 24 dp (mini-tarjetas) |
| `BLUR_GLASS` | 28 dp (desenfoque de fondo) |
| `NAV_HEIGHT` | 68 dp, flotante en píldora a 18 dp de los bordes |
| `NAV_ACTIVE_FILL` | acento al 18–30 %, borde al 45–50 % |
| `BUTTON_H` | 52 dp (botones principales en píldora) |
| `BAR_H` | 6 dp (12 dp en barras grandes) |
| `COOKIE` | contenedor 54–76 dp (iconos e insignias destacadas) |
| `SPACING` | 16 / 20 / 24 dp |

### Tipografía (Inter)

| Token | Valor |
|---|---|
| `TITLE` | 28 dp bold (titular de pantalla; 26 dp en Inicio) |
| `HERO_VALUE` | 48 dp bold (estado principal) |
| `METRIC_VALUE` | 30 dp bold, unidad en 14 dp medium al 65 % |
| `LABEL` | 12 dp medium en MAYÚSCULAS, tracking 0.06 em |
| `BODY` | 14 dp regular al 65 % |
| `CHIP_TEXT` | 13–14 dp |

### Animación y comportamiento

- Aparición: fade + scale suave, 200–300 ms, escalonadas 40 ms.
- Al actualizar datos: valores con transición animada (count/morph),
  color interpolado, barras y anillo animados hasta el nuevo valor.
- Pulsación: ligero aumento de brillo del cristal y escala 0.98.
- Accesibilidad: contraste mínimo 4.5:1, áreas táctiles ≥ 44 dp,
  descripciones de contenido en iconos y en el anillo de progreso.

## Pantalla 1: Señal — correspondencia con el código real

Verificado contra `ui/signal.py`, `core/demo.py` y `core/constants.py`:

1. Cabecera: operador + «PLMN 25002» + píldora «5G NSA». En DEMO el
   núcleo entrega `FullName: MegaFon`, `Numeric: 25002`, `Rat: 7`
   (`core/demo.py:271-272`). En real, operador y PLMN salen del router.
2. Banner demo ámbar «DEMO · datos simulados»: ya existe
   (`ui/signal.py:207`, pastilla ámbar a lo ancho).
3. Tarjeta «Salud de señal» con anillo de 104 dp (trazo 9 dp, extremos
   redondeados, brillo verde) y 98 % al centro. **Cambio real**: hoy la
   salud es una tarjeta de 92 dp con barra (`ui/signal.py:228-249`); el
   anillo es nuevo. El 98 % cuadra con el núcleo: con RSRP −79 dBm y
   SINR 19 dB, `calculate_overall_health` da ≈98 % («Excelente»).
4. Cuadrícula 2×2: SINR 19 dB, RSRP −79 dBm, RSRQ −7.0 dB, RSSI
   −53 dBm. **Cambio real**: sustituye las 4 tarjetas en una sola fila
   que se acaban de aplicar (2026-11-28 16:16). Los valores cuadran con
   DEMO y con los umbrales: RSRP −79 → Excelente (≥ −80), SINR 19 →
   Bueno (13–20), RSRQ −7.0 → Excelente (≥ −10), RSSI −53 → Fuerte
   (≥ −65).
5. Tarjeta «Banda»: «EARFCN 1300 · 1815 MHz» + «B3+B1» en 32 dp bold.
   Ya existe como tarjeta compacta; solo cambia el estilo.
6. Tarjeta «Carrier Aggregation · CA» con chips por portadora
   («B3 · 1800+», «B1 · 2100»): ya existe (`ui/signal.py:551`); solo
   cambia el estilo de los chips.
7. Tarjeta «Celda»: eNb, CI, TAC y PCI en dos líneas. **Cambio real**:
   sustituye la cajita de celda que se acaba de aplicar (16:13).
8. Navegación inferior flotante en píldora (Señal activa, Información,
   Red, Menú). **Cambio real**: hoy la barra es fija y no flotante
   (`main.py:62-67`).

## Pantalla 2: Inicio / Conexión (LTE) — qué es real y qué es ejemplo

La pantalla 2 es NUEVA: hoy no existe una «Inicio» tras conectar; la
Conexión actual (`ui/connection.py`) es previa a conectar y la barra es
Señal / Información / Red / Menú (`main.py:62-67`).

| Elemento del pliego | Estado en el código real |
|---|---|
| Hero «Libre» / «Nada fijado» + botones Bandas / Celda | Derivable: el estado de bloqueo de bandas existe (`core/band_lock.py`); el bloqueo de celda es la investigación LTE Cell Lock, aún sin implementar. «Libre» = nada fijado. |
| «Cubacel · LTE, 1 portadora» + «20 MHz» | El ancho de banda sí lo entrega el router (`dlbandwidth`, `core/models.py:293`; en DEMO `20MHz`, `core/demo.py:152`). El número de portadoras sale de `core/carriers.py`. |
| Barra rosa-lavanda de ancho de banda | Presentación nueva sobre un dato real. |
| Métricas RSRP / RSRQ / SINR | Reales, del núcleo. |
| Chips «VoLTE activo» / «VoWiFi activo» | **NO existen en el núcleo**: no hay ninguna mención a VoLTE ni VoWiFi en `core/`, `ui/` ni `main.py`. En la vista previa van como ejemplo; en la app real se omiten o se muestran como «no disponible», nunca inventados. |
| Sección «Banda»: «B1 2100», «EARFCN 500 · PCI 205 · 20 MHz», −98 dBm | Valores de ejemplo del pliego; EARFCN 500 / PCI 205 no son los de DEMO. En la app real salen del router. |
| Sección «Módem»: «Chipset → Qualcomm Snapdragon» | **NO existe en el núcleo**: no hay chipset en `core/` ni `ui/`. Lo que el router sí entrega es Modelo, N.º de serie, IMEI, IMSI y versión de software (`ui/info.py:51`, `core/demo.py:234-237`). En la vista previa va como ejemplo; en la app real la fila es Modelo / IMEI / versión, no chipset. |
| Navegación: inicio activo + ajustes finos, señal, herramientas, configuración (solo iconos) | **No coincide** con la navegación actual (Señal / Información / Red / Menú). Decidir con el usuario si Inicio es una pantalla nueva que se suma o si sustituye la Conexión. |

## Límites honestos de la implementación en Kivy

- **Desenfoque real (28 dp) no existe en Kivy**: el cristal se simula
  con relleno translúcido + borde claro + brillo superior, como ya hace
  `ui/common.py` (CrystalMixin). El blur 28 dp solo se ve tal cual en
  la vista previa web; en la app real es una aproximación.
- **Inter no está empaquetada en la app**: Kivy usa Roboto por defecto
  y no hay `font_name` Inter en `ui/`. En la vista previa web Inter
  carga desde Google Fonts; en la app real habría que empaquetar la
  fuente o seguir con Roboto.
- **Radio 32/28/24 dp y píldora flotante a 18 dp**: aplicables en Kivy
  con los widgets de cristal actuales, ajustando radios y márgenes.

## Qué sustituye este pliego (decisiones de hoy que quedan atrás)

- Las 4 tarjetas en una sola fila (16:16) → cuadrícula 2×2.
- La salud con barra (16:39) → salud con anillo de 104 dp.
- La cajita de celda a lo ancho (16:13) → tarjeta «Celda» de dos líneas.
- La barra inferior fija en píldora (Paso 3) → barra flotante a 18 dp.
- El cristal 3D aplicado a toda la app (16:39) → vidrio negro con
  menta `#34F5A5` y lavanda `#B9A7FF` según estos tokens. El fondo
  negro puro `#000000` se mantiene.

## Preguntas que quedan para el usuario (tras ver la vista previa)

1. Pantalla Inicio: ¿pantalla nueva tras conectar, o rediseño de la
   Conexión actual?
2. Navegación de Inicio (inicio, ajustes finos, señal, herramientas,
   configuración) frente a la actual (Señal, Información, Red, Menú):
   ¿se unifican o cada pantalla lleva su propia barra?
3. VoLTE / VoWiFi / chipset: al no entregarlos el router, ¿se quitan de
   la app real o se muestran como «no disponible»?
