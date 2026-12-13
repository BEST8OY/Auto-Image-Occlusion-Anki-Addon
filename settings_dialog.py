"""
Settings Dialog Module
Provides a native Qt settings UI for Auto Image Occlusion inside Anki
(accessible via Tools > Add-ons > Config and Tools > Auto Image Occlusion Settings).
"""

import html
import os

from aqt import mw
from aqt.qt import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)
from aqt.utils import tooltip

from .editor_integration import clear_cache
from .ocr_engine import _get_lit_cmd, _get_tesseract_cmd, _has_ocria_nano_model

DEFAULT_CONFIG = {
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
    "button_shortcut": "Ctrl+Shift+X",
}

BACKEND_OPTIONS = [
    ("Tesseract (Default)", "tesseract"),
    ("OCRia-nano (LiteParse CLI)", "ocria-nano"),
    ("Auto (OCRia-nano if ready, else Tesseract)", "auto"),
]


class SettingsDialog(QDialog):
    """Modal configuration dialog for Auto Image Occlusion."""

    def __init__(self, addon_module: str, parent=None):
        super().__init__(parent)
        self._addon_module = addon_module
        self._base_config = self._load_config()

        self.setWindowTitle("Auto Image Occlusion — Settings")
        self.setMinimumWidth(560)

        self._build_ui()
        self._populate_fields(self._base_config)
        self._refresh_backend_status()

    def _load_config(self) -> dict:
        cfg = {}
        if mw and hasattr(mw, "addonManager") and mw.addonManager:
            try:
                cfg = mw.addonManager.getConfig(self._addon_module) or {}
            except Exception:
                cfg = {}
        return {**DEFAULT_CONFIG, **cfg}

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)

        # --- 1. OCR Engine Group ---
        engine_group = QGroupBox("OCR Engine")
        engine_form = QFormLayout(engine_group)

        self.backend_combo = QComboBox()
        for label, value in BACKEND_OPTIONS:
            self.backend_combo.addItem(label, value)
        self.backend_combo.currentIndexChanged.connect(self._on_backend_changed)
        engine_form.addRow("OCR Backend:", self.backend_combo)

        self.lang_edit = QLineEdit()
        self.lang_edit.setPlaceholderText("eng (or eng+fra+spa)")
        self.lang_edit.setToolTip("Tesseract language code(s) separated by '+'.")
        engine_form.addRow("Tesseract Language(s):", self.lang_edit)

        self.tess_cmd_edit = QLineEdit()
        self.tess_cmd_edit.setPlaceholderText("Auto-detect from PATH / standard paths")
        self.tess_cmd_edit.editingFinished.connect(self._refresh_backend_status)
        tess_row, self.tess_browse_btn = self._make_browse_row(self.tess_cmd_edit, "Select Tesseract Executable")
        engine_form.addRow("Tesseract Path:", tess_row)

        self.lit_cmd_edit = QLineEdit()
        self.lit_cmd_edit.setPlaceholderText("Auto-detect LiteParse 'lit' (optional)")
        self.lit_cmd_edit.editingFinished.connect(self._refresh_backend_status)
        lit_row, self.lit_browse_btn = self._make_browse_row(self.lit_cmd_edit, "Select LiteParse (lit) Executable")
        engine_form.addRow("LiteParse (lit) Path:", lit_row)

        status_row = QHBoxLayout()
        self.status_label = QLabel()
        self.status_label.setWordWrap(True)
        self.refresh_btn = QPushButton("Check")
        self.refresh_btn.setFixedWidth(70)
        self.refresh_btn.clicked.connect(self._refresh_backend_status)
        status_row.addWidget(self.status_label, 1)
        status_row.addWidget(self.refresh_btn)
        engine_form.addRow("Detected Status:", status_row)

        root.addWidget(engine_group)

        # --- 2. Detection & Filtering Group ---
        filter_group = QGroupBox("Detection && Filtering")
        filter_form = QFormLayout(filter_group)

        self.min_conf_spin = QSpinBox()
        self.min_conf_spin.setRange(0, 100)
        self.min_conf_spin.setFixedWidth(130)
        self.min_conf_spin.setToolTip("Minimum OCR confidence (0-100). Lower catches more text; higher reduces noise.")
        filter_form.addRow("Min Confidence (0–100):", self.min_conf_spin)

        self.min_w_spin = QSpinBox()
        self.min_w_spin.setRange(1, 500)
        self.min_w_spin.setFixedWidth(130)
        self.min_w_spin.setSuffix(" px")
        filter_form.addRow("Min Box Width:", self.min_w_spin)

        self.min_h_spin = QSpinBox()
        self.min_h_spin.setRange(1, 500)
        self.min_h_spin.setFixedWidth(130)
        self.min_h_spin.setSuffix(" px")
        filter_form.addRow("Min Box Height:", self.min_h_spin)

        self.min_area_spin = QDoubleSpinBox()
        self.min_area_spin.setRange(0.0, 10.0)
        self.min_area_spin.setDecimals(4)
        self.min_area_spin.setSingleStep(0.005)
        self.min_area_spin.setFixedWidth(130)
        self.min_area_spin.setSuffix(" %")
        self.min_area_spin.setToolTip("Minimum box area as a percentage of total image area (0.0100% = 0.0001).")
        filter_form.addRow("Min Area (% of image):", self.min_area_spin)

        root.addWidget(filter_group)

        # --- 3. Merging & Editor UI Group ---
        ui_group = QGroupBox("Box Merging && Shortcut")
        ui_form = QFormLayout(ui_group)

        self.merge_factor_spin = QDoubleSpinBox()
        self.merge_factor_spin.setRange(0.0, 1.5)
        self.merge_factor_spin.setDecimals(2)
        self.merge_factor_spin.setSingleStep(0.05)
        self.merge_factor_spin.setFixedWidth(130)
        self.merge_factor_spin.setToolTip(
            "Max vertical gap between stacked lines as a multiple of line height (0 disables merging; >1.0 merges Title Case)."
        )
        ui_form.addRow("Vertical Merge Factor:", self.merge_factor_spin)

        self.padding_spin = QSpinBox()
        self.padding_spin.setRange(0, 50)
        self.padding_spin.setFixedWidth(130)
        self.padding_spin.setSuffix(" px")
        self.padding_spin.setToolTip("Symmetric padding around each detected box.")
        ui_form.addRow("Box Padding:", self.padding_spin)

        self.shortcut_edit = QLineEdit()
        self.shortcut_edit.setFixedWidth(180)
        self.shortcut_edit.setPlaceholderText("Ctrl+Shift+X")
        self.shortcut_edit.setToolTip("Modifiers (Ctrl, Shift, Alt, Cmd/Meta) + key, e.g. Ctrl+Shift+X or Cmd+Alt+D.")
        ui_form.addRow("Keyboard Shortcut:", self.shortcut_edit)

        root.addWidget(ui_group)

        # --- Dialog Buttons ---
        std_buttons = getattr(QDialogButtonBox, "StandardButton", QDialogButtonBox)
        button_box = QDialogButtonBox(
            std_buttons.RestoreDefaults | std_buttons.Cancel | std_buttons.Save
        )
        restore_btn = button_box.button(std_buttons.RestoreDefaults)
        if restore_btn:
            restore_btn.clicked.connect(self._restore_defaults)
        button_box.accepted.connect(self._save_and_close)
        button_box.rejected.connect(self.reject)
        root.addWidget(button_box)

    def _make_browse_row(self, line_edit: QLineEdit, title: str):
        row = QHBoxLayout()
        browse_btn = QPushButton("Browse...")
        browse_btn.setFixedWidth(85)
        browse_btn.clicked.connect(lambda: self._browse_file(line_edit, title))
        row.addWidget(line_edit, 1)
        row.addWidget(browse_btn)
        return row, browse_btn

    def _browse_file(self, line_edit: QLineEdit, title: str) -> None:
        raw_text = line_edit.text().strip()
        start_dir = os.path.dirname(os.path.expandvars(os.path.expanduser(raw_text))) if raw_text else ""
        path, _ = QFileDialog.getOpenFileName(self, title, start_dir)
        if path:
            line_edit.setText(path)
            self._refresh_backend_status()

    @staticmethod
    def _cfg_val(cfg: dict, key: str, default):
        val = cfg.get(key)
        return default if val is None else val

    def _populate_fields(self, cfg: dict) -> None:
        backend = str(self._cfg_val(cfg, "ocr_backend", "tesseract")).strip().lower()
        if backend == "liteparse":
            backend = "ocria-nano"
        idx = self.backend_combo.findData(backend)
        self.backend_combo.setCurrentIndex(idx if idx >= 0 else 0)

        self.lang_edit.setText(str(self._cfg_val(cfg, "tesseract_lang", "eng")))
        self.tess_cmd_edit.setText(str(self._cfg_val(cfg, "tesseract_cmd", "")))
        self.lit_cmd_edit.setText(str(self._cfg_val(cfg, "lit_cmd", "")))

        self.min_conf_spin.setValue(int(self._cfg_val(cfg, "min_confidence", 48)))
        self.min_w_spin.setValue(int(self._cfg_val(cfg, "min_width", 4)))
        self.min_h_spin.setValue(int(self._cfg_val(cfg, "min_height", 4)))
        self.min_area_spin.setValue(float(self._cfg_val(cfg, "min_area_percent", 0.0001)) * 100.0)

        self.merge_factor_spin.setValue(float(self._cfg_val(cfg, "vertical_merge_factor", 0.8)))
        self.padding_spin.setValue(int(self._cfg_val(cfg, "box_padding", 4)))
        self.shortcut_edit.setText(str(self._cfg_val(cfg, "button_shortcut", "Ctrl+Shift+X")))
        self._on_backend_changed()

    def _on_backend_changed(self) -> None:
        backend = self.backend_combo.currentData()
        uses_tess = backend in ("tesseract", "auto")
        uses_lit = backend in ("ocria-nano", "auto")
        self.lang_edit.setEnabled(uses_tess)
        self.tess_cmd_edit.setEnabled(uses_tess)
        self.tess_browse_btn.setEnabled(uses_tess)
        self.lit_cmd_edit.setEnabled(uses_lit)
        self.lit_browse_btn.setEnabled(uses_lit)

    def _refresh_backend_status(self) -> None:
        probe_cfg = {
            "tesseract_cmd": self.tess_cmd_edit.text().strip(),
            "lit_cmd": self.lit_cmd_edit.text().strip(),
        }
        tess = _get_tesseract_cmd(probe_cfg)
        lit = _get_lit_cmd(probe_cfg)

        if tess:
            tess_status = f"<span style='color:#34c759;'>●</span> Tesseract: Ready ({html.escape(tess)})"
        else:
            tess_status = "<span style='color:#ff6961;'>●</span> Tesseract: Not found"

        if lit:
            has_model = _has_ocria_nano_model(lit)
            if has_model:
                lit_status = f"<span style='color:#34c759;'>●</span> OCRia-nano: Ready ({html.escape(lit)})"
            else:
                lit_status = (
                    f"<span style='color:#ff9f0a;'>●</span> OCRia-nano: 'lit' found ({html.escape(lit)}), "
                    "run 'lit models pull ocria-nano'"
                )
        else:
            lit_status = "<span style='color:#8e8e93;'>●</span> OCRia-nano: Not installed (optional)"

        self.status_label.setText(f"{tess_status}<br>{lit_status}")

    def _restore_defaults(self) -> None:
        self._populate_fields(DEFAULT_CONFIG)

    def _collect_config(self) -> dict:
        new_cfg = dict(self._base_config)
        new_cfg.update({
            "ocr_backend": self.backend_combo.currentData() or "tesseract",
            "tesseract_lang": self.lang_edit.text().strip() or "eng",
            "tesseract_cmd": self.tess_cmd_edit.text().strip(),
            "lit_cmd": self.lit_cmd_edit.text().strip(),
            "min_confidence": int(self.min_conf_spin.value()),
            "min_width": int(self.min_w_spin.value()),
            "min_height": int(self.min_h_spin.value()),
            "min_area_percent": round(float(self.min_area_spin.value()) / 100.0, 6),
            "vertical_merge_factor": round(float(self.merge_factor_spin.value()), 2),
            "box_padding": int(self.padding_spin.value()),
            "button_shortcut": self.shortcut_edit.text().strip() or "Ctrl+Shift+X",
        })
        return new_cfg

    def _save_and_close(self) -> None:
        new_cfg = self._collect_config()
        if mw and hasattr(mw, "addonManager") and mw.addonManager:
            mw.addonManager.writeConfig(self._addon_module, new_cfg)
        clear_cache()
        tooltip("Auto Image Occlusion settings saved")
        self.accept()


def show_settings_dialog() -> None:
    """Open the Auto Image Occlusion settings dialog."""
    addon_module = __package__ or __name__
    dialog = SettingsDialog(addon_module=addon_module, parent=mw)
    exec_fn = getattr(dialog, "exec", None) or getattr(dialog, "exec_", None)
    if exec_fn:
        exec_fn()
