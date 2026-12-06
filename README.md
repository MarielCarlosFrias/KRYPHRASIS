![KRYPHRASIS](assets/branding/banner.png)

# KRYPHRASIS

**KRYPHRASIS** (*Kryptos* + *Phrasis*) is a cross-platform substitution cipher and cryptanalysis application built with **Python + Kivy**. It runs natively on **Linux**, **Windows**, and **Android** from a single codebase, storing all alphabets locally with no external servers.

---

## Features

- **Obsidian & Emerald Design System**: Dark, high-contrast interface (`#0D1117`) with elevated surfaces, emerald accents (`#10B981`), custom vector PNG icons, and non-blocking toast notifications.
- **Alphabet Editor**:
  - Responsive 1-to-4 column keycap grid with instant search/filtering.
  - **Classic & Random Presets**: Generate random symbol alphabets, **Caesar (+3)**, **ROT-13 (+13)**, **Atbash (A↔Z)**, **Normal (A→A)**, or **Invert** existing mappings.
  - **Custom Symbols**: Add any Unicode character or multi-character sequence with collision detection and conflict highlighting.
- **Smart Encryption**:
  - Debounced real-time encryption with optional accent normalization (`Á→A, Ç→C`).
  - Preserves mixed case and Unicode normalization forms (NFC/NFD) across round-trips.
  - One-tap **Paste**, **Clear**, **Copy**, and **Send to Decrypt**.
- **Decryption & Cryptanalysis**:
  - **Mode A (Active Alphabet)**: Instant decryption using any saved or active alphabet.
  - **Mode B (Frequency Analysis & Guesses)**: Counts and sorts unique cipher tokens by frequency, with paginated guess inputs and automated frequency-based suggestions.
- **Local Vault & Portability**:
  - Save, load, rename, and delete named alphabets with atomic JSON persistence.
  - Export/import individual alphabets or full collection backups (`Backup Geral`).

---

## Project Structure

```text
KRYPHRASIS/
├── main.py                       # App entry point, ScreenManager & controller
├── buildozer.spec                # Android APK packaging configuration
├── pyproject.toml                # Project metadata & tooling config
├── requirements.txt              # Runtime dependencies (Kivy)
├── requirements-dev.txt          # Development & test dependencies
├── assets/
│   ├── branding/                 # App icon, transparent logo, banner & pattern
│   ├── fonts/                    # Bundled Symbola font for Unicode glyphs
│   ├── icons/                    # Custom PNG icon pairs (light & dark)
│   └── generate_icons.py         # Pillow script to regenerate PNG icons
├── core/
│   ├── cipher.py                 # Substitution, Caesar, Atbash, frequency & Unicode logic
│   ├── constants.py              # Base characters & symbol pool
│   └── validator.py              # Mapping validation & conflict detection
├── storage/
│   └── alphabet_repository.py    # Atomic JSON persistence, import/export & backups
├── ui/
│   ├── theme.py                  # Color palette, surface helpers & typography
│   ├── components/               # AppButton, AppTextInput, AppPopup, Toast & dialogs
│   └── screens/                  # Editor, Encrypt, Decrypt & Vault screens
└── tests/                        # Unit & Kivy UI integration test suite (151 tests)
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
python -m unittest discover tests

# Full suite including Kivy UI integration tests
FRASES_TEST_UI=1 python -m unittest discover tests -v
```

### 3. Build for Android (Buildozer)

```bash
buildozer -v android debug
```

---

## License

This project is licensed under the [MIT License](LICENSE).
