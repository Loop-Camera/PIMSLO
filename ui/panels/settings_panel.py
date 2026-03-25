"""Settings panel - About, Reset, Restart, WiFi, Screen Timeout, Encoder Sensitivity."""
import os
import sys
import subprocess
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QMessageBox, QSlider, QComboBox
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
        layout.setSpacing(4)

        title = QLabel("SETTINGS")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        about_btn = QPushButton("About")
        about_btn.setObjectName("panelButton")
        about_btn.clicked.connect(self._show_about)
        layout.addWidget(about_btn)

        # Screen timeout
        sleep_btn = QPushButton("Sleep Timer")
        sleep_btn.setObjectName("panelButton")
        sleep_btn.clicked.connect(self._show_sleep)
        layout.addWidget(sleep_btn)

        # Encoder sensitivity
        enc_btn = QPushButton("Crank Sens.")
        enc_btn.setObjectName("panelButton")
        enc_btn.clicked.connect(self._show_encoder)
        layout.addWidget(enc_btn)

        wifi_btn = QPushButton("Wi-Fi")
        wifi_btn.setObjectName("panelButton")
        wifi_btn.clicked.connect(self._show_wifi)
        layout.addWidget(wifi_btn)

        reset_btn = QPushButton("Reset")
        reset_btn.setObjectName("dangerButton")
        reset_btn.clicked.connect(self._reset_config)
        layout.addWidget(reset_btn)

        restart_btn = QPushButton("Restart")
        restart_btn.setObjectName("dangerButton")
        restart_btn.clicked.connect(self._restart)
        layout.addWidget(restart_btn)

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
        layout.setContentsMargins(40, 30, 40, 30)

        title = QLabel("PIMSLO")
        title.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 36px; font-weight: bold;")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Nimslo, but a Pi")
        subtitle.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 16px;")
        subtitle.setAlignment(Qt.AlignCenter)
        layout.addWidget(subtitle)

        hostname = self.pimslo.hostname if hasattr(self.pimslo, 'hostname') else "PIMSLO"
        timeout = self.pimslo.config.get('screen_timeout', 90)
        sensitivity = self.pimslo.config.get('encoder_sensitivity', 10)
        focus = self.pimslo.config.get('focus_mode', 'continuous')
        info_text = (
            f"\nHostname: {hostname}"
            f"\nResolution: {self.pimslo.config.get('resolution', [1920,1080])}"
            f"\nFormat: {self.pimslo.config.get('format', 'gif')}"
            f"\nAuto Upload: {self.pimslo.config.get('auto_upload', 'ON')}"
            f"\nScreen Timeout: {timeout}s"
            f"\nEncoder Sensitivity: {sensitivity}"
            f"\nFocus Mode: {focus}"
        )
        info = QLabel(info_text)
        info.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 14px;")
        info.setAlignment(Qt.AlignCenter)
        layout.addWidget(info)

        # Container for sub-setting panels
        self._settings_content = QWidget()
        self._settings_layout = QVBoxLayout(self._settings_content)
        self._settings_layout.setContentsMargins(20, 10, 20, 10)
        layout.addWidget(self._settings_content)

        preview_layout.addWidget(w)

    def _clear_settings_content(self):
        if hasattr(self, '_settings_layout'):
            while self._settings_layout.count():
                item = self._settings_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)

    def _show_sleep(self):
        """Show screen timeout selector in preview area."""
        self._clear_settings_content()
        label = QLabel("Screen Sleep Timeout")
        label.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 18px; font-weight: bold;")
        self._settings_layout.addWidget(label)

        current = self.pimslo.config.get('screen_timeout', 90)
        self._sleep_label = QLabel(f"{current} seconds")
        self._sleep_label.setObjectName("valueLabel")
        self._settings_layout.addWidget(self._sleep_label)

        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 5)  # Index into options
        options = [30, 60, 90, 120, 180, 300]
        current_idx = options.index(current) if current in options else 2
        slider.setValue(current_idx)
        slider.setFixedHeight(40)

        def on_change(idx):
            val = options[idx]
            self._sleep_label.setText(f"{val} seconds")
            self.pimslo.config['screen_timeout'] = val
            self.pimslo.encoder_threshold = self.pimslo.config.get('encoder_sensitivity', 10)
            # Apply immediately
            if not SIMULATE:
                os.popen(f"DISPLAY=:0 xset dpms {val} {val} {val}").read()
            from pimslo import save_file, PIMSLO_CONFIG_FILE, config, SIMULATE
            config.update(self.pimslo.config)
            save_file(PIMSLO_CONFIG_FILE, config)

        slider.valueChanged.connect(on_change)
        self._settings_layout.addWidget(slider)

        hint = QLabel("30s / 60s / 90s / 120s / 180s / 300s")
        hint.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 11px;")
        self._settings_layout.addWidget(hint)

    def _show_encoder(self):
        """Show encoder sensitivity selector in preview area."""
        self._clear_settings_content()
        label = QLabel("Crank Sensitivity")
        label.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 18px; font-weight: bold;")
        self._settings_layout.addWidget(label)

        current = self.pimslo.config.get('encoder_sensitivity', 10)
        desc = QLabel("Lower = more sensitive (easier to trigger)\nHigher = less sensitive (requires more rotation)")
        desc.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 12px;")
        desc.setWordWrap(True)
        self._settings_layout.addWidget(desc)

        self._enc_label = QLabel(f"Threshold: {current} steps")
        self._enc_label.setObjectName("valueLabel")
        self._settings_layout.addWidget(self._enc_label)

        slider = QSlider(Qt.Horizontal)
        slider.setRange(5, 25)
        slider.setValue(current)
        slider.setFixedHeight(40)

        def on_change(val):
            self._enc_label.setText(f"Threshold: {val} steps")
            self.pimslo.config['encoder_sensitivity'] = val
            self.pimslo.encoder_threshold = val
            from pimslo import save_file, PIMSLO_CONFIG_FILE, config
            config.update(self.pimslo.config)
            save_file(PIMSLO_CONFIG_FILE, config)

        slider.valueChanged.connect(on_change)
        self._settings_layout.addWidget(slider)

    def _show_about(self):
        self._clear_settings_content()
        label = QLabel("About PIMSLO")
        label.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 18px; font-weight: bold;")
        self._settings_layout.addWidget(label)
        about = QLabel(
            "PIMSLO (Pi Powered Nimslo)\n\n"
            "A stereoscopic camera that creates 3D GIFs\n"
            "using 4 camera lenses on a Raspberry Pi.\n\n"
            "github.com/NickEngmann/PIMSLO"
        )
        about.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 14px;")
        about.setWordWrap(True)
        self._settings_layout.addWidget(about)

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
        self._clear_settings_content()
        hostname = self.pimslo.hostname.lower() if hasattr(self.pimslo, 'hostname') else "pimslo"
        label = QLabel("Wi-Fi Setup")
        label.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 18px; font-weight: bold;")
        self._settings_layout.addWidget(label)
        info = QLabel(
            f"1. Connect to 'Pimslo' WiFi\n"
            f"   Password: pimslo123\n\n"
            f"2. Open http://{hostname}.local\n"
            f"   User: admin / Password: pimslo\n\n"
            f"3. Plug in WiFi adapter for internet"
        )
        info.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 13px;")
        info.setWordWrap(True)
        self._settings_layout.addWidget(info)

    def _close(self):
        self.closed.emit()
