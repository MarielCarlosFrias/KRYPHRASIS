![KRYPHRASIS](assets/branding/banner.png)

# KRYPHRASIS

**KRYPHRASIS** (*Kryptos* + *Phrasis*) is a cross-platform substitution cipher and cryptanalysis application built with **Python + Kivy**. It runs natively on **Linux**, **Windows**, and **Android** from a single codebase, storing all alphabets locally with no external servers.

> **Security model — read this:** substitution ciphers are puzzles, not secure cryptography. Anyone with the ciphertext and some time can break them by frequency analysis (this app's Mode B does exactly that, including an automatic trigram solver, now running in the background). Alphabets are stored in the local data file — in plaintext by default, but the Vault can encrypt the whole store at rest with a master passphrase (*Vault → Master Passphrase*) — and characters without a mapping are emitted as reversible `␟XX` escapes. For real secrets, use the **sealed mode** instead: *Encrypt → Seal with Passphrase* and *Decrypt Mode C* provide passphrase-based authenticated encryption (``KRYPH2:`` ChaCha20-Poly1305 AEAD, PBKDF2-HMAC-SHA256 600k iterations, stdlib only; legacy ``KRYPH1:`` seals still open) whose security depends only on passphrase strength — pick a long, unique passphrase and store it separately from the message.

---

## Features

- **Obsidian & Emerald Design System**: Dark, high-contrast interface (`#0D1117`) with elevated surfaces, emerald accents (`#10B981`), custom vector PNG icons, and non-blocking toast notifications.
- **Alphabet Editor**:
  - Responsive 1-to-4 column keycap grid with instant search/filtering.
  - **Classic & Random Presets**: Generate random symbol alphabets, **Caesar (+3)**, **ROT-13 (+13)**, **Atbash (A↔Z)**, **Normal (A→A)**, or **Invert** existing mappings.
  - **Custom Symbols**: Add any Unicode character or multi-character sequence with collision detection and conflict highlighting.
- **Smart Encryption**:
  - Debounced real-time encryption with optional accent normalization (`Á→A, Ç→C`, **off by default** so no information is ever lost silently).
  - Preserves mixed case and Unicode normalization forms (NFC/NFD) across round-trips.
  - **No plaintext leakage**: characters without a mapping (accents, emoji, unmapped punctuation, spaces) are emitted as the reserved `␟XX` escape instead of appearing in clear.
  - One-tap **Paste**, **Clear**, **Copy**, and **Send to Decrypt**.
- **Decryption & Cryptanalysis**:
  - **Mode A (Active Alphabet)**: Instant decryption using any saved or active alphabet.
  - **Mode B (Frequency Analysis & Guesses)**: Counts and sorts unique cipher tokens by frequency, with paginated guess inputs, frequency-based suggestions, and an **automatic solver** (trigram hill-climbing over a built-in Portuguese corpus) that respects manual guesses as locked.
- **Keyboard & Back Navigation**: `Ctrl+1`–`Ctrl+4` switch tabs, `Ctrl+S` saves immediately, and on Android the **Back** button first returns to the Alphabet tab instead of closing the mid-flow (dialogs keep full priority).

- **Classic ciphers tab**: Vigenère and Playfair with a keyword (Playfair shows its 5×5 square), plus new alphabet presets — custom Caesar shift, keyword-derived mixed alphabet, and Affine cipher.
- **Sealed crypto v2**: new seals are ``KRYPH2:`` (ChaCha20-Poly1305 AEAD, RFC 8439, pure Python/std-lib); ``KRYPH1:`` seals still decrypt. Passphrase dialogs are masked with show/hide, confirmation and a strength meter; Mode C key derivation runs in the background.
- **Encrypted vault at rest (optional)**: set a master passphrase in the Vault and the whole local store is written as a sealed envelope; on startup it asks to unlock and never overwrites the locked file.
- **Vault management**: search/filter alphabet cards, duplicate an alphabet, preview its full mapping, creation/modified dates, a QR code of the active alphabet (via `segno`), and QR **reading from image files** (PNG/JPG, via `zxing-cpp` on desktop/CLI — live camera scanning is formally out of scope: there is no p4a recipe for the native decoder on Android, where import remains file/clipboard based).
- **Files & sharing**: open/save `.txt` directly in Encrypt/Decrypt/Classics, and on Android text shared to the app (`ACTION_SEND`) opens in Decrypt.
- **Smarter solver**: English or Portuguese trigram models (chosen by the UI language), random-restart “kicks” plus exhaustive pair polishing (escapes cyclic local optima), per-token confidence in Mode B, a cancel button, and known-plaintext guesses.
- **Optional history & drafts**: opt-in (off by default) recording of copied/sent messages in the Vault, with reuse and clear; Encrypt/Decrypt drafts can likewise be persisted across restarts — and are stored **sealed inside the encrypted vault** automatically when a master passphrase is active.
- **Appearance prefs**: dark/light theme and font size (applied on restart).
- **Headless CLI**: `kryphrasis encrypt/decrypt/caesar/keyword/affine/vigenere/playfair/seal/open/solve/validate/list` (`cli.py`) for scripting.
- **Language (PT/EN)**: in-app toggle (Vault → Language) backed by a persisted preference; static UI strings translate via a central catalog and dynamic sentences via regex patterns (unmatched text falls back to the base language).
- **File import/export**: pick `.json`/`.txt` files (alphabet, full backup, or sealed backup) and export sealed backups directly to a folder, in addition to the clipboard dialogs.
- **Local Vault & Portability**:
  - Save, load, rename, and delete named alphabets with atomic JSON persistence.
  - Export/import individual alphabets or full collection backups (`Backup Geral`).
  - **Import validation feedback**: invalid JSON or invalid backups keep the dialog open and show exactly what was rejected — nothing is applied silently.
  - Local preferences (such as accent removal) persist between sessions.

---

## Project Structure

```text
KRYPHRASIS/
├── main.py                       # App entry point, ScreenManager & controller
├── cli.py                        # Headless CLI (kryphrasis …)
├── intent_filters.xml            # Android ACTION_SEND filter (shared text → Decrypt)
├── buildozer.spec                # Android APK packaging configuration
├── .github/workflows/ci.yml      # Continuous integration (lint + tests)
├── pyproject.toml                # Project metadata & tooling config
├── requirements.txt              # Runtime dependencies (Kivy)
├── requirements-dev.txt          # Development & test dependencies
├── assets/
│   ├── branding/                 # App icon, transparent logo, banner & pattern
│   ├── fonts/                    # Bundled Symbola font for Unicode glyphs
│   ├── icons/                    # Custom PNG icon pairs (light & dark)
│   ├── generate_icons.py         # Pillow script to regenerate PNG icons
│   └── generate_adaptive_icons.py # Android adaptive icon assets
├── core/
│   ├── cipher.py                 # Substitution, Caesar, Atbash, keyword, Affine, frequency & Unicode
│   ├── classical.py              # Vigenère & Playfair (pure functions)
│   ├── constants.py              # Base characters, symbol pool & security notice
│   ├── secure_cipher.py          # KRYPH2 ChaCha20-Poly1305 seals (+ legacy KRYPH1 reader, stdlib only)
│   ├── solver.py                 # Automatic cryptanalysis (trigram hill-climbing + kicks, PT/EN)
│   └── validator.py              # Mapping validation & conflict detection
├── storage/
│   ├── alphabet_repository.py    # Atomic JSON persistence, import/export & backups
│   ├── app_state.py              # Pure state snapshots & alphabet naming helpers
│   └── autosave_coordinator.py   # Background autosave state, debounce & retry backoff
├── ui/
│   ├── theme.py                  # Color palette, surface helpers & typography
│   ├── components/               # AppButton, AppTextInput, AppPopup, Toast & dialogs
│   └── screens/                  # Editor, Encrypt, Decrypt & Vault screens
└── tests/                        # Unit & Kivy UI integration test suite (238 tests)
```

---

## Quick Start

### 1. Run on Desktop (Linux / Windows)

```bash
python3 -m venv .kivyenv
source .kivyenv/bin/activate        # On Windows: .kivyenv\Scripts\activate
pip install -r requirements.txt
python main.py
```

### 2. Run Tests

```bash
# Core & storage unit tests
python -m pytest tests -q

# Lint
ruff check . --exclude venv,.kivyenv,refapp,.runtime-data

# Types (whole codebase; missing Kivy stubs are ignored)
mypy core storage ui main.py

# Full suite including Kivy UI integration tests (needs a display)
FRASES_TEST_UI=1 python -m pytest tests -q
```

On a headless machine (CI, servers), wrap the UI tests in a virtual framebuffer:

```bash
FRASES_TEST_UI=1 xvfb-run -a python -m pytest tests -q
```

### 3. Build for Android (Buildozer)

```bash
# Regenerate the adaptive icon assets (optional)
python assets/generate_adaptive_icons.py

buildozer -v android debug
```

Pushing a `v*` tag runs the **Release** workflow (verify → Android APK + desktop PyInstaller builds → GitHub Release). See `RELEASING.md`.

---

## License

This project is licensed under the [MIT License](LICENSE).
