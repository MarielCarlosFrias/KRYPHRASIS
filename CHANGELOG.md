# Changelog

## Unreleased

### Added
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
