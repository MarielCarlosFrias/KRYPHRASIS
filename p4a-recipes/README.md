# Local p4a recipes

`python3/` is a verbatim copy of python-for-android's `python3` recipe
at commit `9720dbd5489ebf0e8490a9fb930828f4426b8a20` (2025-10-14,
CPython 3.11.13), distributed under the MIT license by the
python-for-android project (https://github.com/kivy/python-for-android).

`hostpython3/` is a copy of the current upstream `hostpython3`
recipe with only its `version` changed to `3.11.13`, because the
toolchain requires target and host Python versions to match exactly.
Everything else is verbatim upstream (MIT).

`sqlite3/` is a verbatim copy of the same 2025-10-14 commit: the
local `python3` recipe expects the old NDKRecipe layout
(`get_lib_dir`), which upstream's current sqlite3 recipe dropped.

The local `python3` copy has two small marked patches: it takes the
hostpython binary from the recipe's `python_exe` property instead of
assuming a `python3` executable inside the hostpython build dir
(current upstream hostpython exposes `.../bin/python`).

It exists because current p4a master targets CPython 3.14, whose
C-API breaks the Cython-generated C of Kivy 2.3.1, while older full
p4a checkouts have a broken hostpython build. Using the current
toolchain with this pinned recipe gives us modern build machinery
with a Kivy-compatible target Python. Remove this directory and the
`p4a.local_recipes` spec entry once Kivy ships a release supporting
Python 3.14.
