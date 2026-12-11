# Changelog

## Unreleased

### Fixed
- **Android share intent (`ACTION_SEND`) end-to-end** (validated on a
  real emulator with logcat/screenshots): the buildozer key is
  `android.manifest.intent_filters` (the shorter variant is silently
  ignored, so v1.4.0's APK never registered for shares); the
  filters file must not carry an `<?xml?>` declaration (p4a inserts
  it mid-manifest); a shared text now opens the Decrypt tab
  automatically; and `on_new_intent` handling is scheduled onto the
  Kivy main thread (the Android callback runs on a Binder thread and
  widget updates there raise "Cannot change graphics instruction
  outside the main Kivy thread").

### Added
- **QR reading from image files** (`core/qr.py`): decode PNG/JPG QR
  images with `zxing-cpp`+Pillow (Vault → Ler QR de Imagem, CLI
  `qr-read`/`qr-make`), feeding the normal import routing. Live camera
  scanning is formally out of scope (no p4a recipe for the native
  decoder on Android; generation works everywhere, reading on
  desktop/CLI, import by file/clipboard on Android).
- **Persisted Encrypt/Decrypt drafts**: opt-in `keep_drafts`
  preference (Vault → Guardar Rascunhos) restores both text fields on
  restart; with a master passphrase active drafts are stored inside
  the sealed vault envelope automatically and restored on unlock.
  Clearing a field clears its draft.
- **Sealed crypto v2 (`KRYPH2:`)**: ChaCha20-Poly1305 AEAD (RFC 8439,
  pure Python, PBKDF2-HMAC-SHA256 600k) as the default seal format;
  legacy `KRYPH1:` seals still decrypt. `passphrase_strength()` gives a
  0–4 heuristic score/label used by the passphrase dialogs.
- **Masked passphrase dialogs**: `show_input_dialog` gained `password`,
  `confirm_password` and `strength` options (masked field, show/hide
  toggle, no stripping of the passphrase). Sealing a message, sealed
  backups and the master passphrase require confirmation; restoring
  only asks once, masked.
- **Encrypted vault at rest (optional)**: a master passphrase
  (Vault → Palavra-passe Mestra) writes the whole local store as a
  sealed v3 envelope (`kryphrasis_encrypted_vault`); startup asks to
  unlock and a locked store is never overwritten. Wrong passphrases
  leave the envelope untouched.
- **Alphabet metadata**: created/modified timestamps per alphabet,
  persisted in the v2 payload and in full backups, shown on Vault
  cards; snapshot/undo includes them.
- **Vault management**: card search/filter, duplicate (clone with a
  unique name), full-mapping preview, and a QR code of the active
  alphabet (`segno`, rendered with Kivy canvas; oversized content
  falls back to file/clipboard export).
- **Classic ciphers tab** (`core/classical.py`): Vigenère and Playfair
  by keyword (Playfair shows its 5×5 square), with copy/paste and
  `.txt` open/save. New editor presets: custom Caesar shift (1–25),
  keyword-derived mixed alphabet, and Affine cipher.
- **Solver upgrades**: English corpus/model selectable via
  `language="en"`, deterministic pair-polishing plus random-kick
  restarts that escape cyclic local optima, `guess_confidence()` /
  `solve_with_confidence()` (shown per token in Mode B), a cancel
  button while solving, and known-plaintext guesses
  (`guesses_from_known_plaintext`).
- **Headless CLI** (`cli.py`, `kryphrasis` entry point):
  encrypt/decrypt (mapping file or stored alphabet), caesar, atbash,
  keyword, affine, vigenere, playfair, seal/open, solve (with
  `--confidence`), validate, list.
- **File open/save in Encrypt/Decrypt** (`.txt`) and Android
  `ACTION_SEND` intake (`intent_filters.xml`, read in `_initial_sync`).
- **Optional history**: off by default; when enabled, copied/sent
  messages are kept (cap 20) in Vault → Histórico with reuse/clear.
- **Appearance preferences**: dark/light theme (`THEME_LIGHT`) and
  font scale (1.0/1.15/1.3), applied at startup after a restart.
- **Release**: macOS PyInstaller build added to the desktop matrix.
- **Version 1.4.0** (`core.__version__`, `pyproject.toml`,
  `buildozer.spec` kept in sync).
- **Undo/redo** (Anular/Refazer): snapshot transacional antes de
  edições em rajada e de operações discretas (modelos, aleatório,
  limpar, guardar/carregar/renomear/apagar, importar, restaurar),
  com botões no Editor e Ctrl+Z/Ctrl+Y (sem interferir no undo dos
  campos de texto). Limite de 50 passos.
- **Sealed full backup**: export/restore the whole collection sealed
  with a passphrase (Cofre → Backup Selado / Restaurar Selado), so
  alphabet keys no longer travel in plaintext JSON.
- **About dialog** (Cofre → Sobre, Atalhos e Licenças) with the app
  version from `core.__version__` (single source; 1.3.0).
- **CI coverage report** (`pytest-cov`, core+storage).

- **Language toggle PT/EN** (`core/i18n.py`): static UI strings are
  translated through the central funnels (`make_label`, `AppButton`,
  `AppTextInput`, dialogs, toasts) from a PT→EN catalog, and dynamic
  interpolated sentences (validator/repository errors, notifications
  with names/counts) via regex patterns in the same module; switching
  persists the preference and restarts (desktop) or asks for a manual
  restart (Android). Coverage of static strings is enforced by an AST
  catalog test.
- **File picker import/export** (Cofre): Kivy FileChooser popup for
  importing alphabet/full-backup/sealed files and exporting sealed
  backups straight to a chosen folder. The picker opens in the app's
  external-files directory on Android (scoped storage), with legacy
  storage permissions declared for older versions; clipboard dialogs
  remain the fallback everywhere.
- **Release automation** (`.github/workflows/release.yml`): tag
  pushes run verify (lint/mypy/tests) → Android APK via Buildozer
  (signed when keystore secrets are set, debug otherwise) + desktop
  PyInstaller builds (Linux/Windows, smoke-tested locally) → GitHub
  Release with artifacts. See `RELEASING.md`.
- **Passphrase-sealed encryption** (`core/secure_cipher.py`): real
  authenticated encryption (PBKDF2-HMAC-SHA256, 600k iterations,
  encrypt-then-MAC, stdlib only, `KRYPH1:` tokens) for actual secrets.
  Encrypt screen: "Selar com Palavra-passe"; Decrypt Mode C opens
  sealed messages. Sealed tokens sent to Decrypt switch to Mode C
  automatically.
- **Background solver**: the automatic cryptanalysis solver now runs
  in a worker thread with a generation guard — results are discarded
  if the ciphertext changed meanwhile, and the UI never freezes.
- **mypy now covers the whole codebase** (`core storage ui main.py`),
  not just core+storage.
- **Automatic cryptanalysis solver** (`core/solver.py`): trigram
  hill-climbing over a built-in Portuguese corpus, exposed in Decrypt
  Mode B as "Resolver Automaticamente". Manual guesses are locked and
  their letters are never reused for other tokens.
- **Honest security model**: in-app notice (Vault → "Modelo de
  segurança"), README warning, and `SECURITY_NOTICE` constant clarifying
  that substitution ciphers are puzzles, not secure encryption.
### Changed
- Canonical identity is **KRYPHRASIS** everywhere: class
  `KryphrasisApp` (old `FrasesSecretasApp` kept as alias), data file
  `kryphrasis.json`, backup type `kryphrasis_full_backup`.
- Extracted from `main.py`: `storage/autosave_coordinator.py`
  (background-write state, debounce, retry backoff) and
  `storage/app_state.py` (pure snapshots and naming helpers). The App
  keeps thin facade properties/methods with the historical private
  names used by the integration tests.

### Fixed
- `buildozer.spec`: adaptive-icon keys were `..._432x42` (truncated);
  corrected to `..._432x432`.
- Autosave now passes a copy of preferences to the writer thread.

### Compatibility
- Existing data files named `alfabetos_secretos.json` are migrated once
  to `kryphrasis.json` on first launch (falling back to the legacy path
  if the rename fails).
- Backups with the legacy type `secretspeaks_full_backup` still import;
  new exports use `kryphrasis_full_backup`.
- `FrasesSecretasApp` remains importable as an alias of `KryphrasisApp`.
