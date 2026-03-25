"""Color settings panel - Saturation, Contrast, Sharpness controls."""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QCheckBox, QSizePolicy, QScrollArea
)
from PyQt5.QtCore import Qt, pyqtSignal

# Large touch-friendly sizes
CHECKBOX_STYLE = """
QCheckBox {
    font-size: 16px;
    spacing: 12px;
    padding: 8px 4px;
    min-height: 40px;
}
QCheckBox::indicator {
    width: 28px;
    height: 28px;
    border-radius: 4px;
}
"""

SLIDER_STYLE = """
QSlider {
    min-height: 48px;
}
QSlider::groove:horizontal {
    height: 14px;
    border-radius: 7px;
}
QSlider::handle:horizontal {
    width: 32px;
    height: 32px;
    margin: -10px 0;
    border-radius: 16px;
}
"""


class ColorPanel(QWidget):
    """Panel for adjusting color settings (saturation, contrast, sharpness)."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self._setup_ui()

    def _setup_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        # Close button at top so it's always reachable
        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        outer.addWidget(close_btn)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea { border: none; background: #0a0a0a; } QScrollArea > QWidget > QWidget { background: #0a0a0a; }")
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        title = QLabel("COLOR")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # Saturation
        self.sat_check = QCheckBox("Saturation")
        self.sat_check.setStyleSheet(CHECKBOX_STYLE)
        self.sat_check.stateChanged.connect(self._toggle_saturation)
        layout.addWidget(self.sat_check)

        self.sat_slider = QSlider(Qt.Horizontal)
        self.sat_slider.setStyleSheet(SLIDER_STYLE)
        self.sat_slider.setRange(0, 32)
        self.sat_slider.setValue(10)
        self.sat_slider.hide()
        layout.addWidget(self.sat_slider)

        self.sat_value = QLabel("10")
        self.sat_value.setObjectName("valueLabel")
        self.sat_value.hide()
        layout.addWidget(self.sat_value)

        # Contrast
        self.con_check = QCheckBox("Contrast")
        self.con_check.setStyleSheet(CHECKBOX_STYLE)
        self.con_check.stateChanged.connect(self._toggle_contrast)
        layout.addWidget(self.con_check)

        self.con_slider = QSlider(Qt.Horizontal)
        self.con_slider.setStyleSheet(SLIDER_STYLE)
        self.con_slider.setRange(0, 32)
        self.con_slider.setValue(10)
        self.con_slider.hide()
        layout.addWidget(self.con_slider)

        self.con_value = QLabel("10")
        self.con_value.setObjectName("valueLabel")
        self.con_value.hide()
        layout.addWidget(self.con_value)

        # Sharpness
        self.sharp_check = QCheckBox("Sharpness")
        self.sharp_check.setStyleSheet(CHECKBOX_STYLE)
        self.sharp_check.stateChanged.connect(self._toggle_sharpness)
        layout.addWidget(self.sharp_check)

        self.sharp_slider = QSlider(Qt.Horizontal)
        self.sharp_slider.setStyleSheet(SLIDER_STYLE)
        self.sharp_slider.setRange(0, 16)
        self.sharp_slider.setValue(10)
        self.sharp_slider.hide()
        layout.addWidget(self.sharp_slider)

        self.sharp_value = QLabel("10")
        self.sharp_value.setObjectName("valueLabel")
        self.sharp_value.hide()
        layout.addWidget(self.sharp_value)

        # Connect slider value changes — update BOTH display AND pimslo attributes
        self.sat_slider.valueChanged.connect(self._on_saturation_changed)
        self.con_slider.valueChanged.connect(self._on_contrast_changed)
        self.sharp_slider.valueChanged.connect(self._on_sharpness_changed)

        layout.addStretch(1)
        scroll.setWidget(content)
        outer.addWidget(scroll)

        # Restore state from pimslo
        if getattr(self.pimslo, 'saturation_state', False):
            self.sat_check.setChecked(True)
            self.sat_slider.setValue(int(getattr(self.pimslo, '_saturation_val', 10)))
        if getattr(self.pimslo, 'contrast_state', False):
            self.con_check.setChecked(True)
            self.con_slider.setValue(int(getattr(self.pimslo, '_contrast_val', 10)))
        if getattr(self.pimslo, 'sharpness_state', False):
            self.sharp_check.setChecked(True)
            self.sharp_slider.setValue(int(getattr(self.pimslo, '_sharpness_val', 10)))

    def _on_saturation_changed(self, v):
        self.sat_value.setText(str(v))
        self.pimslo._saturation_val = v

    def _on_contrast_changed(self, v):
        self.con_value.setText(str(v))
        self.pimslo._contrast_val = v

    def _on_sharpness_changed(self, v):
        self.sharp_value.setText(str(v))
        self.pimslo._sharpness_val = v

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

    def _close(self):
        self.closed.emit()
