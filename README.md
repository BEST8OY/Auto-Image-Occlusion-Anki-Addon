# Auto Image Occlusion - Anki Addon

Automatically detect text regions in images and create Image Occlusion shapes with one click. Works with Anki's native Image Occlusion editor (25.09+).

![Anki Version](https://img.shields.io/badge/anki-25.09+-green)
![License](https://img.shields.io/badge/license-AGPL--3.0-orange)

**Inspired by** [logseq-anki-sync](https://github.com/debanjandhar12/logseq-anki-sync)

## Features

- One-click text detection via magic wand button in the IO toolbar
- **Dual OCR engines**: System **Tesseract OCR** (default) or optional **LiteParse (`ocria-nano`)** for dark/low-contrast images (X-rays) and dense diagrams
- **Native Anki Settings UI** (`Tools > Auto Image Occlusion Settings...` or Add-ons Config) with live binary status check and path browser
- Changeable **Merge Factor** split button (`0.00`–`1.50`) right next to the magic wand (presets, slider, or scroll wheel)
- Smart typographic multi-line merging (plus aligned **Title-Case** merging when Merge Factor `> 1.00`)
- Line-aware vertical overlap resolution so stacked labels stay separate without clipping diagonal boxes
- Keyboard shortcut: `Ctrl+Shift+X`
- Skips existing occlusions (collision detection)
- Works with 100+ Tesseract languages
- Zero Python dependencies (no Pillow, no pytesseract, no pip downloads)

## Installation

### Prerequisites: Tesseract OCR

**Linux:**
```bash
sudo apt-get install tesseract-ocr
```

**macOS:**
```bash
brew install tesseract
```

**Windows:** Download from [GitHub releases](https://github.com/UB-Mannheim/tesseract/wiki), add `C:\Program Files\Tesseract-OCR` to PATH.

**Additional languages:** Install via package manager (e.g. `sudo apt-get install tesseract-ocr-spa`) or download `.traineddata` files from [tessdata](https://github.com/tesseract-ocr/tessdata) into Tesseract's tessdata directory.

### Optional Backend: LiteParse (`ocria-nano`)

For dense or noisy diagrams, you can optionally install [LiteParse](https://github.com/run-llama/liteparse) (`lit`) with `ocria-nano` alongside Tesseract. Pulling `ocria-nano` downloads ~90 MB (ONNX weights + ONNX Runtime) to your local LiteParse cache (`~/.cache/liteparse/models/ocria-nano` on Linux/macOS, `%LOCALAPPDATA%\liteparse\models\ocria-nano` on Windows).

**Linux & macOS (recommended — avoids system Python PEP 668 errors):**
```bash
# Using uv (recommended) or pipx:
uv tool install liteparse
# or: pipx install liteparse

lit models pull ocria-nano
```

**Windows (PowerShell / Command Prompt):**
```powershell
py -m pip install liteparse
lit models pull ocria-nano
```
*(If `lit` isn't recognized after installing, use `py -m liteparse.cli models pull ocria-nano` or check `%LOCALAPPDATA%\Programs\Python\Python*\Scripts\lit.exe`.)*

**Alternative (Node.js / npm on any OS):**
```bash
npm install -g @llamaindex/liteparse
lit models pull ocria-nano
```

**Enable in Anki:**
1. Open **Tools > Auto Image Occlusion Settings...**
2. Set **OCR Backend** to `OCRia-nano (LiteParse CLI)` (or `Auto`)
3. Click **Check** — if Anki shows `Not installed`, click **Browse...** next to **LiteParse (lit) Path** and select your `lit` executable (for example `~/.local/bin/lit` on Linux/macOS or `%USERPROFILE%\.local\bin\lit.exe` on Windows)
4. Click **Save**

### Install Addon

**AnkiWeb:** Tools > Add-ons > Get Add-ons > code `1414192727`

**Manual:** Copy this folder to your Anki addons directory:
- Windows: `%APPDATA%\Anki2\addons21\`
- macOS: `~/Library/Application Support/Anki2/addons21/`
- Linux: `~/.local/share/Anki2/addons21/`

Restart Anki. The addon is ready to use immediately with zero setup.

## Usage

1. Open **Add** cards, select Image Occlusion note type
2. Load your image
3. Click the magic wand button or press `Ctrl+Shift+X`
4. Wait 2-10 seconds for OCR processing
5. Adjust the generated occlusion boxes as needed
6. Click **Add** to create your cards

## Configuration

Open **Tools > Auto Image Occlusion Settings...** or **Tools > Add-ons > Auto Image Occlusion > Config** to edit settings in the native UI (including backend selection, binary path browsing, live detection status, thresholds, and shortcut).

Default configuration values (`config.json`):

```json
{
    "ocr_backend": "tesseract",
    "tesseract_lang": "eng",
    "tesseract_cmd": "",
    "lit_cmd": "",
    "min_confidence": 48,
    "min_width": 4,
    "min_height": 4,
    "min_area_percent": 0.0001,
    "vertical_merge_factor": 0.8,
    "box_padding": 4,
    "button_shortcut": "Ctrl+Shift+X"
}
```

| Option | Default | Description |
|--------|---------|-------------|
| `ocr_backend` | `"tesseract"` | `"tesseract"`, `"ocria-nano"` (via LiteParse `lit`), or `"auto"` |
| `tesseract_lang` | `"eng"` | Language code. Use `"eng+fra"` for multiple |
| `tesseract_cmd` | `""` | Path to tesseract binary. Auto-detects if empty |
| `lit_cmd` | `""` | Path to LiteParse `lit` binary. Auto-detects if empty |
| `min_confidence` | `48` | OCR confidence threshold (0-100). Lower = more detections |
| `min_width` | `4` | Minimum box width in pixels |
| `min_height` | `4` | Minimum box height in pixels |
| `min_area_percent` | `0.0001` | Minimum box area as fraction of image |
| `vertical_merge_factor` | `0.8` | Max vertical gap as multiple of line height. `0` to disable |
| `box_padding` | `4` | Symmetric padding in pixels around detected text boxes |
| `button_shortcut` | `"Ctrl+Shift+X"` | Keyboard shortcut (modifiers + key) |

See [config.md](config.md) for detailed examples.

## How It Works

1. User clicks the toolbar button (or presses the shortcut), JS captures the image as PNG
2. Image is sent to Python via `pycmd()`
3. Selected OCR backend runs via subprocess (`tesseract` PSM 12 TSV or `lit` `ocria-nano` JSON)
4. Lines are cleaned of leader-line artifacts, split across wide horizontal gaps (when word boxes are available), and filtered by confidence/size
5. Multi-line labels are merged using typographic continuation rules (plus aligned Title-Case merging when Merge Factor `> 1.0`)
6. Line-aware vertical overlap resolution and existing-shape collision checks run
7. Results are sent back to JS, which creates normalized `Rectangle` shapes on the Anki canvas

## Troubleshooting

**"TesseractNotFoundError":** Tesseract isn't installed or not on PATH. Run `tesseract --version` to verify. On macOS with Homebrew, set `tesseract_cmd` in Settings (e.g. `"/opt/homebrew/bin/tesseract"`).

**LiteParse (`lit`) not found / LLVM `lit` conflict:** If you have LLVM installed, `/usr/bin/lit` is LLVM's test runner rather than LiteParse. The add-on skips non-LiteParse binaries automatically—if auto-detection doesn't find your LiteParse `lit`, set **LiteParse (lit) Path** in **Tools > Auto Image Occlusion Settings...** (e.g., `~/.local/bin/lit` on Linux/macOS or `%APPDATA%\Python\Python312\Scripts\lit.exe` on Windows) and click **Check**. On macOS/Linux, avoid bare `pip install` into system Python if you see `externally-managed-environment`; use `uv tool install liteparse` or `pipx install liteparse` instead.

**"No text detected" or missed dark-background labels (e.g. X-rays):** Lower `min_confidence` (try `35`) and `min_area_percent` (try `0.00005`), or switch **OCR Backend** to `OCRia-nano (LiteParse CLI)` in **Tools > Auto Image Occlusion Settings...**.

**Multi-line Title-Case labels not merging?** Raise the toolbar **Merge Factor** above `1.00` (e.g., `1.20 Wide Spacing`).

**"OCR timeout":** Image too large. Downscale images exceeding ~3000px width for optimal OCR speed.

**Poor accuracy:** Adjust `min_confidence` up (fewer false positives) or down (catch more text).

## Architecture

```
__init__.py             # Addon entry point
addon.py                # Hook and settings menu/config registration
editor_integration.py   # JS injection via editor_mask_editor_did_load_image hook
js_builder.py           # Generates injected JavaScript (button, OCR flow, canvas interaction)
message_handler.py      # pycmd() message routing (JS <-> Python)
ocr_engine.py           # OCR runner (Tesseract CLI or optional LiteParse ocria-nano CLI)
settings_dialog.py      # Native Qt settings dialog (aqt.qt)
```

## Credits

- [logseq-anki-sync](https://github.com/debanjandhar12/logseq-anki-sync) - Original auto-detection concept
- [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) - Default text detection engine
- [LiteParse / OCRia-nano](https://github.com/run-llama/liteparse) - Optional neural CPU OCR backend
- Magic wand icon: [Material Design Icons](https://materialdesignicons.com/) (mdiAutoFix)

## License

GNU AGPL v3+ (same as Anki)
