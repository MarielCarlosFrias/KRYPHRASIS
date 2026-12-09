# Local p4a recipes

`python3/` is a verbatim copy of python-for-android's `python3` recipe
at commit `9720dbd5489ebf0e8490a9fb930828f4426b8a20` (2025-10-14,
CPython 3.11.13), distributed under the MIT license by the
python-for-android project (https://github.com/kivy/python-for-android).

It exists because current p4a master targets CPython 3.14, whose
C-API breaks the Cython-generated C of Kivy 2.3.1, while older full
p4a checkouts have a broken hostpython build. Using the current
toolchain with this pinned recipe gives us modern build machinery
with a Kivy-compatible target Python. Remove this directory and the
`p4a.local_recipes` spec entry once Kivy ships a release supporting
Python 3.14.
