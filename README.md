# Hua4GMon nueva — rediseño desde cero (Pasos 1, 2 y 3 + rediseño «negro cristalino»)

App nueva en Python con Kivy para Android. Solo se mantiene el código
funcional de Hua4GMon; la interfaz se construye desde cero. La APK se
compila con GitHub Actions (ver «APK» al final).

## Estructura

- `main.py` — punto de entrada; app Kivy, gestión de sesión y worker.
- `core/` — núcleo funcional reutilizado **sin cambios** del proyecto
  original (`~/workspace/Hua4GMon/core/`): sesión con el router Huawei
  (`router.py`), descubrimiento (`discovery.py`), modo demo (`demo.py`),
  modelos y cálculo de señal (`models.py`, `signal_analysis.py`,
  `rf.py`, `parsers.py`), Band Lock (`band_lock.py`), errores (`errors.py`),
  traducciones (`i18n.py`) y resto de lógica. Ningún módulo de `core/`
  importa Kivy ni Tkinter.
- `ui/` — interfaz nueva desde cero (Python, sin KV):
  - `ui/theme.py` — tokens del rediseño «negro cristalino»: fondo
    negro puro #000000, acento menta #34F5A5, lavanda #B9A7FF,
    colores de calidad, radios (32/28/24/26/12 dp), espaciados
    (16/20/24 dp) y tipografías (28/48/30/14/12 dp). Todas las
    pantallas usan estos tokens.
  - `ui/common.py` — widgets compartidos con el acabado cristal
    (texturas de degradado y resplandor radial, `CrystalMixin`,
    `CrystalCard`, `CrystalButton`, `CrystalTextInput`,
    `CrystalSpinner`, `_Bar`, `_Chip`, `DemoPill`, `_pill_button`,
    `_solid_card`, `_section_card`, `_popup`, formato de valores).
  - `ui/connection.py` — pantalla de Conexión.
  - `ui/home.py` — pantalla Inicio (destino tras conectar): hero
    con el estado del bloqueo de bandas («Libre»/«Fijado», leído
    del router), sección Conexión y sección Banda. Sin sección
    Módem. Los chips VoLTE/VoWiFi NO se muestran: el núcleo no
    entrega ese dato.
  - `ui/signal.py` — pantalla Señal: cabecera con operador y
    tecnología, banner DEMO, salud con anillo de progreso (104 dp),
    cuadrícula 2×2 de mini-tarjetas (SINR, RSRP, RSRQ, RSSI), Banda,
    Carrier Aggregation con chips, Celda y gráfico con controles.
  - `ui/bandlock.py` — panel de bloqueo de bandas compartido por
    Red y por la pantalla Bandas (contador de selección en vivo,
    Aplicar/Todas (AUTO)/Restaurar/Actualizar, confirmaciones).
  - `ui/bands.py` — pantalla Bandas (botón «Atrás» → Inicio + panel
    de Band Lock).
  - `ui/cell.py` — pantalla Celda: celda real (eNb, CI, TAC, PCI,
    EARFCN) y campos PCI (0–503) / EARFCN (0–262143) con validación
    y error en pantalla. **No aplica ningún bloqueo de celda al
    router**: el bloqueo de celda no está verificado en el
    E8372h-153 y el núcleo no tiene esa función; la pantalla solo
    muestra la celda real y valida los datos.
  - `ui/info.py` — pantalla Información: estación, 5G NR, mejores
    celdas de la sesión (SignalState), SIM y dispositivo, estado del
    módem, velocidades, modulación/MIMO/RRC.
  - `ui/network.py` — pantalla Red: bloqueo de bandas (panel
    compartido), antena, reconectar, reiniciar, copiar diagnóstico
    y listas blancas.
  - `ui/menu.py` — pantalla Menú (escáner de observaciones con
    `core/scanner.py`, tema, modo demo, desconectar) y la ventana
    del escáner.
- Barra inferior flotante en píldora en `main.py` (Inicio, Señal,
  Información, Red, Menú), solo visible tras conectar; al conectar
  se entra en Inicio y Desconectar vuelve a Conexión y oculta la
  barra. Las acciones de red (bandas, antena, router) corren en
  hilo de fondo con `app.run_session_action` y reportan en la UI.

## Paso 1 (hecho)

Solo la pantalla de Conexión: título Hua4GMon, IP (192.168.8.1) con
Buscar, contraseña con ojo (Mostrar/Ocultar), Conectar, Modo de prueba
(DEMO, con pastilla ámbar), Ayuda e Idioma (Español/English/Русский).
El botón Conectar usa la sesión real (`RouterSession` + `SessionWorker`);
el modo de prueba usa `DemoModem` y se marca como DEMO. Fondo negro
cristalino sólido (#000000, opaco) en toda la interfaz, con acento
verde; el estilo final de la pantalla Señal lo decide el usuario.

## Paso 2 (hecho)

Pantalla Señal, interfaz principal tras conectar (o en modo DEMO):
cabecera con operador, PLMN, tecnología (4G LTE / 5G NSA / 5G SA) y
celda (eNb:CID, TAC, PCI, EARFCN, frecuencia); 4 tarjetas cristalinas
3D con SINR, RSRP, RSRQ y RSSI (cristal oscuro semitransparente,
esquinas redondeadas, borde fino claro, reflejo superior y brillo
sutil arriba; valor grande, unidad pequeña en gris, color según
calidad); salud de señal con `calculate_overall_health` arriba de las
4 tarjetas; celda y Banda en tarjetas compactas («B3+B1»);
Carrier Aggregation con PCC/SCC cuando el módem desglosa las
portadoras, «CA activa» con la etiqueta de banda cuando no, y «Sin
datos de agregación» cuando no hay datos (nunca se inventan
portadoras); gráfico de señal con selector de parámetro (SINR, RSRP,
RSRQ, RSSI), Pausar/Seguir, Limpiar, «• máx» y eje visible, dibujado
con los segmentos de `GraphViewport` de `core/graph.py`. Todo con datos
reales de los snapshots; los textos de estado rusos del núcleo se
traducen a español en la pantalla. Desconectar vuelve a Conexión.

## Verificación

```sh
cd ~/workspace/Hua4GMon-nueva
xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
```

Capturas automáticas (para verificación, no para la app):

```sh
HUA_SHOT=captura-conexion.png xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SHOT=captura-demo.png xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_CONNECT=1 HUA_SHOT_DELAY=25 HUA_SHOT=captura-error.png xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
# Señal en DEMO (tarjetas, salud, CA) y con el gráfico visible:
HUA_DEMO=1 HUA_SHOT=captura-senal-demo.png HUA_SHOT_DELAY=10 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCROLL_BOTTOM=1 HUA_SHOT=captura-senal-grafico.png HUA_SHOT_DELAY=12 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
# Paso 3 en DEMO (una captura por pantalla):
HUA_DEMO=1 HUA_SCREEN=info HUA_SHOT=captura-info.png HUA_SHOT_DELAY=10 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=info HUA_SCROLL_BOTTOM=1 HUA_SHOT=captura-info-abajo.png HUA_SHOT_DELAY=12 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=red HUA_SHOT=captura-red.png HUA_SHOT_DELAY=12 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=menu HUA_SHOT=captura-menu.png HUA_SHOT_DELAY=10 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SURVEY=1 HUA_SHOT=captura-escaner.png HUA_SHOT_DELAY=12 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
# Rediseño «negro cristalino» en DEMO (una captura por pantalla):
HUA_SHOT=captura-rediseno-conexion.png HUA_SHOT_DELAY=6 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=inicio HUA_SHOT=captura-rediseno-inicio.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=senal HUA_SHOT=captura-rediseno-senal.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=info HUA_SHOT=captura-rediseno-info.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=red HUA_SHOT=captura-rediseno-red.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=menu HUA_SHOT=captura-rediseno-menu.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=bandas HUA_SHOT=captura-rediseno-bandas.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
HUA_DEMO=1 HUA_SCREEN=celda HUA_SHOT=captura-rediseno-celda.png HUA_SHOT_DELAY=8 xvfb-run -a ~/workspace/.venv-hua/bin/python main.py
```

## Paso 3 (hecho)

Pantallas Información, Red y Menú + barra inferior (Señal,
Información, Red, Menú), sobre el tema negro cristalino. Información
usa los snapshots y `SignalState` (mejores celdas); Red ejecuta las
acciones reales del núcleo (Band Lock, antena, reconectar, reiniciar,
diagnóstico, listas blancas) en hilo de fondo; Menú abre el escáner
de observaciones (`Survey`, informe en español), muestra el tema
actual y desconecta con confirmación. Verificado en DEMO con
capturas de las 3 pantallas y del escáner, y en modo normal sin
router (falla con elegancia en Conexión).

## Estilo 3D en toda la app

El acabado cristal 3D de las tarjetas de Señal se aplicó a toda la
interfaz: fondo negro cristalino sólido, y tarjetas, botones, campos,
selector de idioma, barra inferior y ventanas con cristal oscuro
semitransparente, esquinas redondeadas, borde fino claro, reflejo
superior y brillo sutil arriba. El estilo vive centralizado en
`ui/common.py` (`CrystalCard`, `CrystalButton`, `CrystalTextInput`,
`CrystalSpinner`, `_popup`) con la paleta en `ui/theme.py`; `ui/signal.py`
usa esos widgets compartidos en vez de duplicarlos. El botón activo
(verde) y el botón de Conectar mantienen el verde de acento con el
mismo acabado. Solo cambia el acabado: títulos, textos, organización
y lógica no se tocaron. El desplegable del selector de idioma mantiene
los colores por defecto de Kivy (pendiente conocido). Verificado en
DEMO con capturas de todas las pantallas (`captura-3d-*.png`) y en modo
normal sin router (falla con elegancia en Conexión).

## Rediseño «negro cristalino» (hecho)

La app quedó igual que la vista previa interactiva «Rediseño negro
cristalino»: fondo negro puro #000000, tarjetas de cristal con
relleno degradado blanco 9 % → 3,5 %, borde blanco 14–16 % y brillo
superior, acento menta #34F5A5 y lavanda #B9A7FF, radios 32/28/24
dp, barra inferior flotante en píldora con 5 pestañas (Inicio,
Señal, Información, Red, Menú) e Inicio como destino tras conectar.
Pantallas nuevas: Inicio (hero Libre/Fijado + Conexión + Banda, sin
Módem), Bandas (panel de Band Lock) y Celda (celda real con
validación, sin aplicar bloqueo). Solo cambió la interfaz y el tema:
la lógica, los datos y las funciones del núcleo no se tocaron
(`core/` sigue verbatim). Verificado en DEMO con capturas de las 8
pantallas (`captura-rediseno-*.png`), incluido el final del scroll
de Señal y Celda por encima de la barra inferior, y con `ruff check
main.py ui/` limpio.

Aproximaciones por limitaciones de Kivy: el resplandor radial
detrás de la tarjeta principal es una textura radial (no un
desenfoque del contenido de la pantalla), y el cristal muestra
difuminado solo ese fondo (negro + halo). La barra de ancho de
banda de Inicio muestra el ancho total respecto a 20 MHz (1
portadora LTE completa) como aproximación de presentación, no
como dato del router.

## Pase de fidelidad (hecho)

Tras la primera aplicación del rediseño se corrigieron estas
desviaciones frente al pliego y la vista previa, y se verificó con
capturas nuevas de las 8 pantallas (`fidelidad-*.png`):

- Tipografía Inter instalada: la fuente variable de Google Fonts se
  instanció en pesos estáticos (Regular 400, Medium 500, SemiBold
  600, Bold 700) en `assets/fonts/` y se registra en `ui/fonts.py`:
  «Roboto» se re-registra con Inter, así TODOS los textos de la app
  usan Inter. Las etiquetas pequeñas en mayúsculas usan Medium y
  la banda de Inicio usa SemiBold (21 dp). Para Android hay que
  incluir `assets/fonts/` en el paquete (buildozer.spec). El
  espaciado de letra de 0,06 em y el desenfoque real llegaron
  después (ver la sección siguiente).
- Barra inferior: solo el ítem activo lleva icono + texto (en
  píldora menta); los demás solo icono, con iconos de línea de
  2 dp (casa, barras, «i», globo, menú). La etiqueta es
  «Información» completa, no «Info».
- Candado del hero redibujado: grillete en semicírculo (polilínea
  explícita) + cuerpo redondeado + ojo de cerradura, trazo lavanda
  de 2 dp, en su cookie lavanda de 64 dp. El dibujo anterior con
  `Line(circle=...)` se veía como una flecha curva.
- Resplandor radial reforzado: elipse de 440 dp (antes 340) con
  caída más suave y alfa 0.16 en Señal (menta) y 0.10 en Inicio
  (lavanda), visible como halo suave detrás de la tarjeta
  principal.
- Cristal: el degradado de relleno estaba invertido (brillante
  abajo); ahora es brillante arriba-izquierda → oscuro
  abajo-derecha (145°), como el pliego. El reflejo superior subió
  a blanco 10 % (antes 6 %); el brillo superior sigue en 17 %.
- Tarjeta Banda de Inicio: «B3 1815» + chip «Primaria» + píldora
  de potencia ya no se desbordan a 360 dp (chip con menos relleno
  lateral, píldora 14 dp, espaciado 8 dp); la cookie «4G» es de
  54 dp, dentro del rango 54–76 dp del pliego.
- Espaciados de Conexión, Información y Menú a 16 dp (tokens del
  pliego); las etiquetas pequeñas de Conexión usan Medium.
- Sin chips «VoLTE activo»/«VoWiFi activo»: se buscó en todo
  `core/` y el núcleo no entrega ningún dato del que derivar el
  estado de VoLTE/VoWiFi; no se inventan. Es la única diferencia
  conocida frente a la vista previa.

## Espaciado de letra y desenfoque real (hecho)

Las dos cosas del pliego que faltaban, integradas en el código
para que Kivy las aplique (nada de `core/` tocado):

- **Espaciado de letra 0,06 em** (`TrackedLabel` en `ui/common.py`,
  `tracking=True` en `_label`): Kivy Label no tiene
  letter-spacing, así que se inserta un hair space (U+200A) entre
  caracteres que no son espacios. Medido en Inter-Medium a 12 sp,
  el hair space son 0,083 em por hueco (≈ 0,06 em; la diferencia
  es sub-píxel por hueco a 12 dp). El texto se re-aplica al cambiar
  (`on_text` idempotente), así que los rótulos dinámicos siguen
  espaciados. Aplicado solo a las etiquetas pequeñas en
  MAYÚSCULAS: «SALUD DE SEÑAL», «BANDA», SINR/RSRP/RSRQ/RSSI
  (Señal), «CONEXIÓN», «BANDA», RSRP/RSRQ/SINR (Inicio), PCI y
  EARFCN (Celda), «DIRECCIÓN IP» y «CONTRASEÑA» (Conexión).
  Tokens en `ui/theme.py`: `TRACKING_EM = 0.06`.
- **Desenfoque real del fondo, 28 dp** (`ui/blur.py`,
  `BackdropBlur`): el fondo de cada pantalla (negro + halo
  radial) se renderiza en un FBO reducido a 1/8 y se difumina
  con un gaussiano de 9 puntos en dos pasadas (horizontal y
  vertical, sigma ≈ 28 dp, escalado con la densidad para que en
  Android sean 28 dp reales). `CrystalMixin` (`ui/common.py`)
  dibuja esa textura difuminada debajo del tinte degradado,
  muestreando la región de cada tarjeta con coordenadas de
  textura según su rectángulo en ventana. El desenfoque se
  recalcula solo al cambiar de pantalla (tras terminar la
  transición deslizante de 0,4 s) o al cambiar el tamaño de
  ventana (con debounce de 0,15 s); al desplazar el scroll solo se
  recalculan las coordenadas de textura. Si el FBO o el shader
  fallan, el cristal usa solo el degradado (respaldo). Las
  ventanas emergentes (`_popup`) conservan el degradado: su fondo
  real es el contenido de la app detrás, no el negro + halo.
  Tokens en `ui/theme.py`: `BLUR_RADIUS_DP = 28`,
  `BLUR_SCALE = 0.125`, `BLUR_SIZE = 7.0`.
- Verificado en DEMO con capturas nuevas de las 8 pantallas
  (`desenfoque-*.png`) y con `ruff check main.py ui/` limpio. El
  desenfoque se comprobó en píxeles contra las capturas sin
  desenfoque: dentro de la tarjeta de salud de Señal el verde
  baja de 58 a 37 (y de 31 a 15) porque el gaussiano reparte el
  pico del halo, mientras fuera de las tarjetas los valores son
  idénticos; en el hero de Inicio el azul lavanda baja de 57 a 38
  (y de 38 a 14) con la misma firma.

## APK (GitHub Actions)

Cada push a `main` compila la APK con Buildozer
(`.github/workflows/build-android.yml`, stack anclado: buildozer
1.5.0, p4a v2024.01.21, Python 3.11, NDK 25b, API 33). La APK debug
queda como artefacto `Hua4GMon-nueva-Android`
(`Hua4GMon-nueva-v1.5.0-debug-<sha>.apk` + `.sha256`).

- La entrada es `main.py` (Kivy). El arranque instala un alias
  `Cryptodome.* -> Crypto.*` (pycryptodome) porque huawei-lte-api
  exige pycryptodomex y p4a no tiene su receta.
- Las fuentes Inter (`assets/fonts/`) **no están en el repo**: la
  subida a GitHub solo admite archivos UTF-8 y los `.ttf` son
  binarios. El workflow las genera antes de compilar (fuente
  variable de Google Fonts instanciada en 400/500/600/700 con
  fonttools). En este equipo ya existen en `assets/fonts/`; si
  faltan, la app arranca igual con la fuente por defecto de Kivy.
- `buildozer.spec` incluye `assets/fonts/*.ttf` en el paquete y
  fija la versión desde `core/__init__.py` (`__version__`).

## Pendiente

Afinar el desplegable del selector de idioma (colores por defecto de
Kivy). `ruff check main.py ui/` está limpio, sin avisos.
