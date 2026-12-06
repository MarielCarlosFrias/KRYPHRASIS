[app]
# Aplicação Frases Secretas — o main.py fica no mesmo diretório deste ficheiro.
title = Frases Secretas
package.name = frasessecretas
package.domain = org.frasessecretas
source.dir = .
source.include_exts = py,json,png,jpg,kv,atlas,ttf,txt
source.exclude_dirs = tests, venv, .venv, .kivyenv, refapp, .runtime-data, .pytest_cache
source.exclude_patterns = *.pyc, *.tmp, *~, .*
version = 1.2.0
requirements = python3,kivy==2.3.0
orientation = all
fullscreen = 0

# Compatibilidade para dispositivos Android atuais e 32/64 bits.
android.api = 35
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
android.presplash_color = #0D1117
icon.filename = %(source.dir)s/assets/branding/app_icon.png
presplash.filename = %(source.dir)s/assets/branding/banner.png

[buildozer]
log_level = 2
warn_on_root = 1
