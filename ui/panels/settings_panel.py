"""Settings panel - About, Reset, Restart, WiFi."""
import sys
import subprocess
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QPushButton, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal

from ui.styles import ACCENT_BRIGHT, TEXT_SECONDARY


class SettingsPanel(QWidget):
    """Panel for system settings."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self.main_window = parent
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        title = QLabel("SETTINGS")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        about_btn = QPushButton("About")
        about_btn.setObjectName("panelButton")
        about_btn.clicked.connect(self._show_about)
        layout.addWidget(about_btn)

        reset_btn = QPushButton("Reset Config")
        reset_btn.setObjectName("dangerButton")
        reset_btn.clicked.connect(self._reset_config)
        layout.addWidget(reset_btn)

        restart_btn = QPushButton("Restart")
        restart_btn.setObjectName("dangerButton")
        restart_btn.clicked.connect(self._restart)
        layout.addWidget(restart_btn)

        wifi_btn = QPushButton("Wi-Fi")
        wifi_btn.setObjectName("panelButton")
        wifi_btn.clicked.connect(self._show_wifi)
        layout.addWidget(wifi_btn)

        layout.addStretch(1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

    def populate_preview(self, preview_layout):
        """Show settings info in the preview area."""
        self._preview_layout = preview_layout

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignCenter)
        layout.setContentsMargins(40, 40, 40, 40)

        title = QLabel("PIMSLO")
        title.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 36px; font-weight: bold;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Nimslo, but a Pi")
        subtitle.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 16px;")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        hostname = self.pimslo.hostname if hasattr(self.pimslo, 'hostname') else "PIMSLO"
        info_text = (
            f"\nHostname: {hostname}"
            f"\nResolution: {self.pimslo.config.get('resolution', [1920,1080])}"
            f"\nFormat: {self.pimslo.config.get('format', 'gif')}"
            f"\nAuto Upload: {self.pimslo.config.get('auto_upload', 'ON')}"
        )
        info = QLabel(info_text)
        info.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 14px;")
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)

        preview_layout.addWidget(w)

    def _show_about(self):
        QMessageBox.about(self, "About PIMSLO",
            "PIMSLO (Pi Powered Nimslo)\n\n"
            "A stereoscopic camera that creates 3D GIFs\n"
            "using 4 camera lenses on a Raspberry Pi.\n\n"
            "github.com/NickEngmann/PIMSLO")

    def _reset_config(self):
        reply = QMessageBox.question(
            self, "Reset Config",
            "Reset all settings to defaults?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes and hasattr(self.pimslo, 'reset_config'):
            self.pimslo.reset_config()

    def _restart(self):
        reply = QMessageBox.question(
            self, "Restart",
            "Restart PIMSLO application?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply == QMessageBox.Yes:
            if hasattr(self.pimslo, 'restart_app'):
                self.pimslo.restart_app()

    def _show_wifi(self):
        hostname = self.pimslo.hostname.lower() if hasattr(self.pimslo, 'hostname') else "pimslo"
        QMessageBox.information(self, "WiFi Setup",
            f"1. Connect to 'Pimslo' WiFi\n"
            f"   Password: pimslo123\n\n"
            f"2. Open http://{hostname}.local\n"
            f"   User: admin\n"
            f"   Password: pimslo\n\n"
            f"3. Plug in WiFi adapter for internet")

    def _close(self):
        self.closed.emit()
