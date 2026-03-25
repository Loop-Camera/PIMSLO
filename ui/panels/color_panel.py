"""Color settings panel - Saturation, Contrast, Sharpness controls."""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QCheckBox
)
from PyQt5.QtCore import Qt, pyqtSignal


class ColorPanel(QWidget):
    """Panel for adjusting color settings (saturation, contrast, sharpness)."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(8)

        title = QLabel("COLOR")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # Saturation
        self.sat_check = QCheckBox("Saturation")
        self.sat_check.stateChanged.connect(self._toggle_saturation)
        layout.addWidget(self.sat_check)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setRange(0, 32)
        self.sat_slider.setValue(10)
        self.sat_slider.hide()
        layout.addWidget(self.sat_slider)

        self.sat_value = QLabel("1.0")
        self.sat_value.setObjectName("valueLabel")
        self.sat_value.hide()
        layout.addWidget(self.sat_value)

        # Contrast
        self.con_check = QCheckBox("Contrast")
        self.con_check.stateChanged.connect(self._toggle_contrast)
        layout.addWidget(self.con_check)

        self.con_slider = QSlider(Qt.Horizontal)
        self.con_slider.setRange(0, 32)
        self.con_slider.setValue(10)
        self.con_slider.hide()
        layout.addWidget(self.con_slider)

        self.con_value = QLabel("1.0")
        self.con_value.setObjectName("valueLabel")
        self.con_value.hide()
        layout.addWidget(self.con_value)

        # Sharpness
        self.sharp_check = QCheckBox("Sharpness")
        self.sharp_check.stateChanged.connect(self._toggle_sharpness)
        layout.addWidget(self.sharp_check)

        self.sharp_slider = QSlider(Qt.Horizontal)
        self.sharp_slider.setRange(0, 16)
        self.sharp_slider.setValue(10)
        self.sharp_slider.hide()
        layout.addWidget(self.sharp_slider)

        self.sharp_value = QLabel("1.0")
        self.sharp_value.setObjectName("valueLabel")
        self.sharp_value.hide()
        layout.addWidget(self.sharp_value)

        layout.addStretch(1)

        # Connect slider value changes
        self.sat_slider.valueChanged.connect(
            lambda v: self.sat_value.setText(str(v)))
        self.con_slider.valueChanged.connect(
            lambda v: self.con_value.setText(str(v)))
        self.sharp_slider.valueChanged.connect(
            lambda v: self.sharp_value.setText(str(v)))

        # Close button
        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

        # Restore state from pimslo
        if getattr(self.pimslo, 'saturation_state', False):
            self.sat_check.setChecked(True)
        if getattr(self.pimslo, 'contrast_state', False):
            self.con_check.setChecked(True)
        if getattr(self.pimslo, 'sharpness_state', False):
            self.sharp_check.setChecked(True)

    def _toggle_saturation(self, state):
        self.pimslo.saturation_state = bool(state)
        self.sat_slider.setVisible(bool(state))
        self.sat_value.setVisible(bool(state))

    def _toggle_contrast(self, state):
        self.pimslo.contrast_state = bool(state)
        self.con_slider.setVisible(bool(state))
        self.con_value.setVisible(bool(state))

    def _toggle_sharpness(self, state):
        self.pimslo.sharpness_state = bool(state)
        self.sharp_slider.setVisible(bool(state))
        self.sharp_value.setVisible(bool(state))

    def get_saturation(self):
        return self.sat_slider.value() if self.pimslo.saturation_state else None

    def get_contrast(self):
        return self.con_slider.value() if self.pimslo.contrast_state else None

    def get_sharpness(self):
        return self.sharp_slider.value() if self.pimslo.sharpness_state else None

    def _close(self):
        self.closed.emit()
