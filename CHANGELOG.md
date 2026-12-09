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

### Known future work (assessed, deferred deliberately)
- English UI toggle (i18n): strings are spread across every screen;
  needs a dedicated refactor with its own test pass.
- Native file picker for import/export on Android: Kivy's FileChooser
  plus scoped storage is fragile; the clipboard dialogs work everywhere.
- Release automation (signed APK/desktop builds in CI): needs store
  credentials and long Buildozer runs; local builds remain the path.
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
