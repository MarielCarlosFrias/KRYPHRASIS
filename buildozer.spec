[app]
# Aplicação KRYPHRASIS — o main.py fica no mesmo diretório deste ficheiro.
title = KRYPHRASIS
package.name = kryphrasis
package.domain = org.kryphrasis
source.dir = .
source.include_exts = py,json,png,jpg,kv,atlas,ttf,txt
source.exclude_dirs = tests, venv, .venv, .kivyenv, refapp, .runtime-data, .pytest_cache
source.exclude_patterns = *.pyc, *.tmp, *~, .*
version = 1.3.0
requirements = python3,kivy==2.3.0,pillow
orientation = all
fullscreen = 0

# Compatibilidade para dispositivos Android atuais e 32/64 bits.
android.api = 35
android.minapi = 24
android.ndk = 25b
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True
android.allow_backup = True
# Picker de ficheiros em Androids antigos; a partir do Android 11 o
# acesso sem permissões especiais fica limitado às pastas da própria app.
android.permissions = READ_EXTERNAL_STORAGE,WRITE_EXTERNAL_STORAGE
android.presplash_color = #0D1117
icon.filename = %(source.dir)s/assets/branding/app_icon.png
android.adaptive_icon.foreground_432x432 = %(source.dir)s/assets/branding/adaptive_foreground.png
android.adaptive_icon.background_432x432 = %(source.dir)s/assets/branding/adaptive_background.png
presplash.filename = %(source.dir)s/assets/branding/banner.png

[buildozer]
log_level = 2
warn_on_root = 1
