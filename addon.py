"""
Auto Image Occlusion Addon for Anki
====================================

Adds automatic text detection to Anki's native Image Occlusion feature.
Uses pytesseract OCR to detect text regions and automatically creates occlusion shapes.

Features:
- 🤖 Button in Image Occlusion editor toolbar
- Automatic text detection using Tesseract OCR
- Configurable confidence thresholds and filters
- Handles image scaling and coordinate normalization
- Filters overlapping regions
- Keyboard shortcut: Ctrl+Shift+A

Architecture:
- Python backend: Runs OCR using pytesseract
- JavaScript frontend: Injects button and handles UI
- Communication: pycmd() for Python ↔ JavaScript messaging
- Coordinate system: Normalized (0-1 range) relative to bounding box
- Hook: editor_mask_editor_did_load_image (precise IO editor timing)

Author: Inspired by logseq-anki-sync
License: GNU AGPL v3+
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction

from .editor_integration import on_mask_editor_image_loaded
from .message_handler import handle_messages


def _open_settings() -> None:
    """Lazily import and open the native settings dialog."""
    from .settings_dialog import show_settings_dialog
    show_settings_dialog()


def init():
    """Initialize the addon by registering hooks and settings UI."""
    gui_hooks.editor_mask_editor_did_load_image.append(on_mask_editor_image_loaded)
    gui_hooks.webview_did_receive_js_message.append(handle_messages)

    if mw:
        addon_module = __package__ or __name__
        if hasattr(mw, "addonManager") and mw.addonManager:
            mw.addonManager.setConfigAction(addon_module, _open_settings)
        if hasattr(mw, "form") and hasattr(mw.form, "menuTools"):
            action = QAction("Auto Image Occlusion Settings...", mw)
            action.triggered.connect(_open_settings)
            mw.form.menuTools.addAction(action)
