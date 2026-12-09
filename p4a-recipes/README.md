# Local p4a recipes

`python3/` and `hostpython3/` are copies of the current upstream
python-for-android recipes (MIT license,
https://github.com/kivy/python-for-android) with only the CPython
`version` changed from `3.14.2` to `3.11.13`, because:

- current upstream targets CPython 3.14, whose C-API breaks the
  Cython-generated C of Kivy 2.3.1 (the latest Kivy release), and
- older upstream checkouts have a broken hostpython build with
  today's setuptools/pip.

The toolchain requires target and host Python versions to match
exactly, hence pinning both. Everything else — including the
version-guarded patch selection in the recipes — is verbatim
upstream, so the current toolchain machinery (venv, pip, recipes)
is used as-is. Remove this directory and the `p4a.local_recipes`
spec entry once Kivy ships a release supporting Python 3.14.
