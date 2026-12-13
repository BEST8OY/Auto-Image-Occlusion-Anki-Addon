# Repository Guidelines: Auto-Occlusion Anki Addon

## 1. Zero-Dependency Architecture Invariants
- **No External Binary Python Dependencies**: Do not reintroduce `Pillow`, `pytesseract`, `cv2`, bundled `liteparse`/`onnxruntime`, or dynamic wheel downloaders (`dependency_manager.py`).
- **Use Anki Bundled Qt / Standard Library**:
  - Read image dimensions and decode image formats using Anki's bundled `PyQt6.QtGui.QImage` (or `PyQt5`) or standard library `struct` binary header parsing.
  - Build the settings UI (`settings_dialog.py`) strictly with `aqt.qt` and `aqt.utils` (supporting both PyQt6 and PyQt5 conventions).
  - Invoke OCR via standard `subprocess` calls (with Windows `STARTUPINFO` suppression via `_windows_startupinfo()`) across macOS, Windows, and Linux:
    - Default backend: system `tesseract` executable with TSV output (`--psm 12`).
    - Optional backend: external LiteParse (`lit`) CLI (`ocria-nano`) configured via `ocr_backend` / `lit_cmd`.
- **Zero-Overhead Startup**: `__init__.py` and `addon.py` must remain lightweight (instant import, no network requests, subprocess probes, or background worker threads during initialization; lazy-import `settings_dialog.py` when opened).

## 2. OCR Parsing & Merging Rules
- **Mandatory `quoting=csv.QUOTE_NONE`**:
  When parsing Tesseract TSV stdout via Python's `csv.reader`, **always** pass `quoting=csv.QUOTE_NONE`:
  ```python
  csv.reader(tsv_text.strip().splitlines(), delimiter='\t', quoting=csv.QUOTE_NONE)
  ```
  *Rationale*: Tesseract OCR text from noisy diagrams often emits unescaped double quotes (e.g. `"y`). Default quote handling treats this as a multiline quoted field, silently swallowing all subsequent OCR rows.
- **LiteParse (`lit`) Binary Validation & Coordinate Scaling**:
  - Always validate `lit` executables via `_is_liteparse_cli()` (`--help` output) so unrelated `lit` binaries (such as LLVM's `/usr/bin/lit`) are never invoked.
  - LiteParse emits 72-DPI viewport coordinates (`page.width`, `page.height`); always scale boxes back to source image pixel dimensions before filtering and merging.
  - When `WordBox` data is available (`emit_word_boxes=True` via paired `liteparse` Python), split horizontally over-merged lines across wide gaps (`_split_ocria_item_by_gap`) before vertical merging.
- **Confidence & Syntax-Aware Merging**:
  - Read `min_confidence` from `config` rather than hardcoding thresholds in line filtering.
  - Guard lowercase-continuation merging (`_should_merge_lines`) against OCR misreading capital `I`/`l` as an unpaired leading `[` (e.g., `[nsertions` below `Origins`).

## 3. Settings UI & Cache Invalidation
- Register the native dialog in `addon.py` via `mw.addonManager.setConfigAction()` and `mw.form.menuTools`.
- Always pass the root package ID `(__package__ or __name__).split(".")[0]` (never bare `__name__` inside submodules) to `mw.addonManager.getConfig()` / `writeConfig()`, or Anki silently returns `None`.
- Preserve unknown config keys when saving, call `editor_integration.clear_cache()` after `writeConfig()`, and avoid triggering `subprocess` binary probes on every `textChanged` keystroke (use `editingFinished` or explicit **Check** / **Browse...** actions).

## 4. Packaging & Installation
- **`.ankiaddon` Format**: Standard ZIP containing addon source files directly at the archive root (e.g., `manifest.json`, `__init__.py`, `addon.py`, `ocr_engine.py`, `settings_dialog.py`). Exclude `.git`, `__pycache__`, `libs/`, and existing `.ankiaddon` files.
- **Local Anki Addon Directory**: When testing or updating installed addons, ensure files are synced directly to `~/.local/share/Anki2/addons21/1414192727/`.
