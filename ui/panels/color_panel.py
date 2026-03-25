"""Color & Focus settings panel - Saturation, Contrast, Sharpness, Focus.

The camera preview stays visible so adjustments are seen in real-time.
Controls are shown in the side panel only (no preview area takeover).
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel,
    QPushButton, QSlider, QCheckBox, QRadioButton, QButtonGroup
)
from PyQt5.QtCore import Qt, pyqtSignal


class ColorPanel(QWidget):
    """Panel for adjusting color and focus settings. Camera preview stays visible."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(3)

        title = QLabel("COLOR")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # --- Saturation ---
        self.sat_check = QCheckBox("Sat")
        self.sat_check.setStyleSheet("font-size: 13px;")
        self.sat_check.stateChanged.connect(self._toggle_saturation)
        layout.addWidget(self.sat_check)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setRange(0, 32)
        self.sat_slider.setValue(int(getattr(self.pimslo, '_saturation_val', 10)))
        self.sat_slider.setFixedHeight(26)
        self.sat_slider.setEnabled(False)
        self.sat_slider.valueChanged.connect(self._on_saturation_changed)
        layout.addWidget(self.sat_slider)

        # --- Contrast ---
        self.con_check = QCheckBox("Con")
        self.con_check.setStyleSheet("font-size: 13px;")
        self.con_check.stateChanged.connect(self._toggle_contrast)
        layout.addWidget(self.con_check)

        self.con_slider = QSlider(Qt.Horizontal)
        self.con_slider.setRange(0, 32)
        self.con_slider.setValue(int(getattr(self.pimslo, '_contrast_val', 10)))
        self.con_slider.setFixedHeight(26)
        self.con_slider.setEnabled(False)
        self.con_slider.valueChanged.connect(self._on_contrast_changed)
        layout.addWidget(self.con_slider)

        # --- Sharpness ---
        self.sharp_check = QCheckBox("Sharp")
        self.sharp_check.setStyleSheet("font-size: 13px;")
        self.sharp_check.stateChanged.connect(self._toggle_sharpness)
        layout.addWidget(self.sharp_check)

        self.sharp_slider = QSlider(Qt.Horizontal)
        self.sharp_slider.setRange(0, 16)
        self.sharp_slider.setValue(int(getattr(self.pimslo, '_sharpness_val', 10)))
        self.sharp_slider.setFixedHeight(26)
        self.sharp_slider.setEnabled(False)
        self.sharp_slider.valueChanged.connect(self._on_sharpness_changed)
        layout.addWidget(self.sharp_slider)

        # --- Focus Mode ---
        sep = QLabel("FOCUS")
        sep.setObjectName("panelTitle")
        sep.setStyleSheet("font-size: 12px; padding-top: 4px;")
        layout.addWidget(sep)

        self.focus_group = QButtonGroup(self)
        self.focus_auto = QRadioButton("Auto")
        self.focus_auto.setStyleSheet("font-size: 12px;")
        self.focus_manual = QRadioButton("Manual")
        self.focus_manual.setStyleSheet("font-size: 12px;")
        self.focus_group.addButton(self.focus_auto)
        self.focus_group.addButton(self.focus_manual)
        layout.addWidget(self.focus_auto)
        layout.addWidget(self.focus_manual)

        current_mode = getattr(self.pimslo, '_focus_mode', 'continuous')
        if current_mode == 'manual':
            self.focus_manual.setChecked(True)
        else:
            self.focus_auto.setChecked(True)

        self.focus_auto.toggled.connect(self._on_focus_mode_changed)

        # Lens position slider (for manual mode)
        self.lens_slider = QSlider(Qt.Horizontal)
        self.lens_slider.setRange(0, 100)  # 0.0 to 10.0 mapped
        self.lens_slider.setValue(int(getattr(self.pimslo, '_lens_position', 0) * 10))
        self.lens_slider.setFixedHeight(26)
        self.lens_slider.setEnabled(current_mode == 'manual')
        self.lens_slider.valueChanged.connect(self._on_lens_position_changed)
        layout.addWidget(self.lens_slider)

        layout.addStretch(1)

        # Close button
        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

        # Restore state
        if getattr(self.pimslo, 'saturation_state', False):
            self.sat_check.setChecked(True)
        if getattr(self.pimslo, 'contrast_state', False):
            self.con_check.setChecked(True)
        if getattr(self.pimslo, 'sharpness_state', False):
            self.sharp_check.setChecked(True)

    def _on_saturation_changed(self, v):
        self.pimslo._saturation_val = v

    def _on_contrast_changed(self, v):
        self.pimslo._contrast_val = v

    def _on_sharpness_changed(self, v):
        self.pimslo._sharpness_val = v

    def _toggle_saturation(self, state):
        self.pimslo.saturation_state = bool(state)
        self.sat_slider.setEnabled(bool(state))

    def _toggle_contrast(self, state):
        self.pimslo.contrast_state = bool(state)
        self.con_slider.setEnabled(bool(state))

    def _toggle_sharpness(self, state):
        self.pimslo.sharpness_state = bool(state)
        self.sharp_slider.setEnabled(bool(state))

    def _on_focus_mode_changed(self, auto_checked):
        if auto_checked:
            self.pimslo._focus_mode = 'continuous'
            self.lens_slider.setEnabled(False)
        else:
            self.pimslo._focus_mode = 'manual'
            self.lens_slider.setEnabled(True)

    def _on_lens_position_changed(self, v):
        self.pimslo._lens_position = v / 10.0  # 0-100 -> 0.0-10.0

    def _close(self):
        self.closed.emit()
