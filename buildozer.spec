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
# Sem pillow de propósito: a receita Pillow do p4a antigo constrói a
# wheel com o hostpython via pyproject_hooks e falha ('No module math'
# no subprocesso isolado). O Kivy usa os providers SDL2 para PNG/TTF.
requirements = python3,kivy==2.3.1
# p4a fixado no último commit com Python 3.11.13 (out/2025, Kivy 2.3.1):
# o master passou a Python 3.14, incompatível com o C do Kivy 2.3.x;
# commits mais antigos têm o hostpython partido com o setuptools atual.
p4a.branch = master
p4a.commit = 9720dbd5489ebf0e8490a9fb930828f4426b8a20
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
