"""PIMSLO UI widgets - reusable custom Qt widgets."""
import os
from PyQt5.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QPushButton, QLabel, QSizePolicy
)
from PyQt5.QtCore import Qt, pyqtSignal, QSize
from PyQt5.QtGui import QPixmap, QIcon

from ui.styles import (
    ACCENT, ACCENT_BRIGHT, TEXT_PRIMARY, TEXT_SECONDARY,
    BG_PANEL, SHUTTER_READY, SHUTTER_ACTIVE
)


class StatusBar(QWidget):
    """Top status bar with mode buttons and status indicators."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("statusBar")
        self.setFixedHeight(36)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(2, 2, 2, 2)
        layout.setSpacing(1)

        self.photo_btn = QPushButton("PHOTO")
        self.photo_btn.setObjectName("activeMode")

        self.video_btn = QPushButton("VIDEO")
        self.video_btn.setObjectName("statusButton")

        self.gain_btn = QPushButton("AG:OFF")
        self.gain_btn.setObjectName("statusButton")

        self.brightness_btn = QPushButton("BR:OFF")
        self.brightness_btn.setObjectName("statusButton")

        self.wifi_btn = QPushButton("WiFi")
        self.wifi_btn.setObjectName("statusButton")

        self.battery_btn = QPushButton("BAT:--%")
        self.battery_btn.setObjectName("statusButton")

        layout.addWidget(self.photo_btn, 1)
        layout.addWidget(self.video_btn, 1)
        layout.addWidget(self.gain_btn, 1)
        layout.addWidget(self.brightness_btn, 1)
        layout.addWidget(self.wifi_btn, 1)
        layout.addWidget(self.battery_btn, 1)

    def set_photo_mode(self, is_photo):
        if is_photo:
            self.photo_btn.setObjectName("activeMode")
            self.video_btn.setObjectName("statusButton")
        else:
            self.photo_btn.setObjectName("statusButton")
            self.video_btn.setObjectName("activeMode")
        # Force style refresh
        self.photo_btn.style().unpolish(self.photo_btn)
        self.photo_btn.style().polish(self.photo_btn)
        self.video_btn.style().unpolish(self.video_btn)
        self.video_btn.style().polish(self.video_btn)

    def set_battery(self, text):
        self.battery_btn.setText(text)

    def set_wifi(self, text):
        self.wifi_btn.setText(text)

    def set_gain(self, text):
        self.gain_btn.setText(text)

    def set_brightness(self, text):
        self.brightness_btn.setText(text)


class SidePanel(QWidget):
    """Right side panel that holds action buttons or panel content."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("sidePanel")
        self.setFixedWidth(150)

        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(4, 8, 4, 8)
        self._layout.setSpacing(6)

        self._buttons = []
        self._current_panel = None

    def set_main_buttons(self, buttons):
        """Set the main action buttons (Shutter, Color, Gallery, etc.)."""
        self._buttons = buttons
        self._rebuild()

    def _rebuild(self):
        # Clear layout
        while self._layout.count():
            item = self._layout.takeAt(0)
            if item.widget():
                item.widget().setParent(None)

        for btn in self._buttons:
            self._layout.addWidget(btn)
        self._layout.addStretch(1)

    def show_panel(self, panel_widget):
        """Replace buttons with a panel widget."""
        self._current_panel = panel_widget
        # Hide all main buttons
        for btn in self._buttons:
            btn.hide()
        self._layout.addWidget(panel_widget)
        panel_widget.show()

    def close_panel(self):
        """Remove panel widget and restore main buttons."""
        if self._current_panel:
            self._current_panel.hide()
            self._layout.removeWidget(self._current_panel)
            self._current_panel.setParent(None)
            self._current_panel = None
        for btn in self._buttons:
            btn.show()


class SimPreviewWidget(QWidget):
    """Simulation mode camera preview placeholder."""

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_label = QLabel()
        self.image_label.setAlignment(Qt.AlignCenter)

        preview_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            'assets', 'sim_preview.png'
        )
        if os.path.exists(preview_path):
            pixmap = QPixmap(preview_path)
            self.image_label.setPixmap(pixmap.scaled(
                630, 350, Qt.KeepAspectRatio, Qt.SmoothTransformation
            ))
        else:
            self.image_label.setText("SIMULATION MODE")
            self.image_label.setStyleSheet(
                f"color: {ACCENT_BRIGHT}; font-size: 24px; "
                f"font-family: 'Courier New'; background: #1a1a1a;"
            )

        layout.addWidget(self.image_label)
