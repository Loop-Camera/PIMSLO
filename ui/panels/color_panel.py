"""Color settings panel - Saturation, Contrast, Sharpness controls.

The camera preview stays visible so adjustments are seen in real-time.
Controls are shown in the side panel only (no preview area takeover).
"""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel,
    QPushButton, QSlider, QCheckBox
)
from PyQt5.QtCore import Qt, pyqtSignal


class ColorPanel(QWidget):
    """Panel for adjusting color settings. Camera preview stays visible."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel("COLOR")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # --- Saturation ---
        self.sat_check = QCheckBox("Sat")
        self.sat_check.setStyleSheet("font-size: 14px;")
        self.sat_check.stateChanged.connect(self._toggle_saturation)
        layout.addWidget(self.sat_check)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setRange(0, 32)
        self.sat_slider.setValue(int(getattr(self.pimslo, '_saturation_val', 10)))
        self.sat_slider.setFixedHeight(30)
        self.sat_slider.setEnabled(False)
        self.sat_slider.valueChanged.connect(self._on_saturation_changed)
        layout.addWidget(self.sat_slider)

        # --- Contrast ---
        self.con_check = QCheckBox("Con")
        self.con_check.setStyleSheet("font-size: 14px;")
        self.con_check.stateChanged.connect(self._toggle_contrast)
        layout.addWidget(self.con_check)

        self.con_slider = QSlider(Qt.Horizontal)
        self.con_slider.setRange(0, 32)
        self.con_slider.setValue(int(getattr(self.pimslo, '_contrast_val', 10)))
        self.con_slider.setFixedHeight(30)
        self.con_slider.setEnabled(False)
        self.con_slider.valueChanged.connect(self._on_contrast_changed)
        layout.addWidget(self.con_slider)

        # --- Sharpness ---
        self.sharp_check = QCheckBox("Sharp")
        self.sharp_check.setStyleSheet("font-size: 14px;")
        self.sharp_check.stateChanged.connect(self._toggle_sharpness)
        layout.addWidget(self.sharp_check)

        self.sharp_slider = QSlider(Qt.Horizontal)
        self.sharp_slider.setRange(0, 16)
        self.sharp_slider.setValue(int(getattr(self.pimslo, '_sharpness_val', 10)))
        self.sharp_slider.setFixedHeight(30)
        self.sharp_slider.setEnabled(False)
        self.sharp_slider.valueChanged.connect(self._on_sharpness_changed)
        layout.addWidget(self.sharp_slider)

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

    def _close(self):
        self.closed.emit()
