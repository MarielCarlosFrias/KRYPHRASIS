[app]
# Aplicação KRYPHRASIS — o main.py fica no mesmo diretório deste ficheiro.
title = KRYPHRASIS
package.name = kryphrasis
package.domain = org.kryphrasis
source.dir = .
source.include_exts = py,json,png,jpg,kv,atlas,ttf,txt,xml
source.exclude_dirs = tests, venv, .venv, .kivyenv, refapp, .runtime-data, .pytest_cache
source.exclude_patterns = *.pyc, *.tmp, *~, .*
version = 1.4.1
# Sem pillow de propósito: a receita Pillow do p4a antigo constrói a
# wheel com o hostpython via pyproject_hooks e falha ('No module math'
# no subprocesso isolado). O Kivy usa os providers SDL2 para PNG/TTF.
requirements = python3,kivy==2.3.1,segno
# Toolchain p4a atual (master)/hostpython moderno, mas com a receita
# python3 local fixada em CPython 3.11.13 (ver p4a-recipes/README.md):
# o master passou a Python 3.14, incompatível com o C do Kivy 2.3.x.
p4a.local_recipes = ./p4a-recipes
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
# Receber texto partilhado de outras apps (ACTION_SEND) em Decifrar.
# Chave correta do buildozer/p4a (confirmado no manifesto do APK:
# `android.intent_filters` é ignorada silenciosamente).
android.manifest.intent_filters = intent_filters.xml
android.presplash_color = #0D1117
icon.filename = %(source.dir)s/assets/branding/app_icon.png
android.adaptive_icon.foreground_432x432 = %(source.dir)s/assets/branding/adaptive_foreground.png
android.adaptive_icon.background_432x432 = %(source.dir)s/assets/branding/adaptive_background.png
presplash.filename = %(source.dir)s/assets/branding/banner.png

[buildozer]
log_level = 2
warn_on_root = 1
