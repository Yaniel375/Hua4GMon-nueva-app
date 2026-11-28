[app]

# Nombre de la aplicación y del paquete
title = Hua4GMon-nueva
package.name = hua4gmonnueva
package.domain = io.github.yaniel375

# Fuentes. La entrada es main.py (Kivy); no hay versión Tkinter.
source.dir = .
source.include_exts = py,png,ttf,txt
# Las fuentes Inter van en el paquete: en este equipo viven en
# assets/fonts/; en CI se generan antes de la compilación (ver
# .github/workflows/build-android.yml) porque no se suben al repo.
source.include_patterns = assets/fonts/*.ttf

# Versión — única fuente: __version__ en core/__init__.py.
version.regex = __version__ = ['"](.*)['"]
version.filename = %(source.dir)s/core/__init__.py

# DEPENDENCIAS.
# python-for-android instala los paquetes Python puros con --no-deps,
# así que todas las dependencias transitivas van listadas aquí
# explícitamente (igual que en el proyecto original Hua4GMon).
#   * kivy, pycryptodome — recetas p4a (la versión la fija el p4a
#     anclado: Kivy 2.3.0, pycryptodome 3.6.3). La receta de Kivy
#     instala además chardet sin versión fijada — requests acepta 3.0.2–7.x.
#   * huawei-lte-api exige pycryptodomex (espacio Cryptodome), pero p4a
#     no tiene su receta. Se instala pycryptodome (espacio Crypto) y
#     main.py redirige Cryptodome.* -> Crypto.* al arrancar.
requirements = python3,kivy,huawei-lte-api,requests,urllib3,certifi,idna,charset-normalizer,xmltodict,pycryptodome

# Orientación y pantalla completa
orientation = portrait
fullscreen = 0

# Permisos: solo red. La pantalla se mantiene encendida durante el
# monitoreo con el flag de ventana FLAG_KEEP_SCREEN_ON — no necesita
# permiso WAKE_LOCK.
android.permissions = INTERNET,ACCESS_NETWORK_STATE

# HTTP al router va por sockets Python, a los que no se aplica la
# política cleartext de Android (Network Security Config), así que no
# hace falta configuración aparte.
# La app no guarda nada: a la copia de seguridad de Android no hay
# nada que copiar.
android.allow_backup = False

# Versiones de API. targetSdk 33 (Android 13): la app funciona en
# Android 7–16. Pasar a 35 activaría edge-to-edge forzado (Android 15+),
# para el que haría falta un margen propio de la interfaz respecto a
# los paneles del sistema.
android.api = 33
android.minapi = 24
# NDK 25b alinea las librerías a 4 KB: en dispositivos con páginas de
# memoria de 16 KB (parte de Android 15+) la APK podría no arrancar —
# limitación del stack anclado, igual que en el proyecto original.
android.ndk = 25b
android.archs = arm64-v8a,armeabi-v7a

# Release — APK (por defecto buildozer hace AAB para Google Play; para
# repartir por GitHub hace falta APK). Sin secretos de firma en el
# repositorio, el workflow compila APK debug solo como artefacto.
android.release_artifact = apk

# CRÍTICO: fijamos un python-for-android estable.
# El p4a reciente (master) usa por defecto Python 3.14 + NDK r28c, para
# los que aún no hay pyjnius funcional. La versión v2024.01.21 usa
# Python 3.11 y compila pyjnius desde la receta. Compatible con
# buildozer 1.5.0, Cython 0.29.36 y NDK 25b (fijados en CI).
p4a.branch = v2024.01.21

# 2 — registro detallado de buildozer (CI ya lo lanza con -v).
log_level = 2

[buildozer]
warn_on_root = 1
