"""PIMSLO Main Window - PyQt5-based main application window."""
import os
import sys
import threading
import time

from PyQt5.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QApplication, QMessageBox,
    QStackedWidget, QSizePolicy
)
from PyQt5.QtCore import Qt, QTimer, pyqtSignal, QObject
from PyQt5.QtGui import QPixmap, QCursor

from ui.styles import STYLESHEET, ACCENT, ACCENT_BRIGHT, BG_DARK
from ui.widgets import StatusBar, SidePanel, SimPreviewWidget
from ui.panels.color_panel import ColorPanel
from ui.panels.gallery_panel import GalleryPanel
from ui.panels.sync_panel import SyncPanel
from ui.panels.image_config_panel import ImageConfigPanel
from ui.panels.settings_panel import SettingsPanel


class PimsloSignals(QObject):
    """Thread-safe signals for updating the GUI from background threads."""
    battery_updated = pyqtSignal(str)
    wifi_updated = pyqtSignal(str)
    mode_changed = pyqtSignal(bool)  # True = photo mode
    gain_updated = pyqtSignal(str)
    brightness_updated = pyqtSignal(str)
    processing_step = pyqtSignal(str)
    error_occurred = pyqtSignal(str)
    capture_complete = pyqtSignal()
    flash_requested = pyqtSignal()
    show_processing = pyqtSignal(str)
    hide_processing = pyqtSignal()
    encoder_moved = pyqtSignal(int)  # delta: positive=CW, negative=CCW


class PimsloMainWindow(QMainWindow):
    """Main PIMSLO application window."""

    def __init__(self, pimslo_app):
        super().__init__()
        self.pimslo = pimslo_app
        self.simulate = getattr(pimslo_app, '_simulate', False)

        self.setWindowTitle("PIMSLO")
        self.setStyleSheet(STYLESHEET)

        if not self.simulate:
            self.resize(800, 480)
            self.showFullScreen()
            self.setCursor(QCursor(Qt.BlankCursor))
        else:
            # Fit to available screen in simulation
            screen = QApplication.primaryScreen()
            if screen:
                avail = screen.availableSize()
                w = min(1280, avail.width())
                h = min(960, avail.height())
            else:
                w, h = 800, 480
            self.resize(w, h)

        # Signals for thread-safe updates
        self.signals = PimsloSignals()
        self.signals.battery_updated.connect(self._on_battery_updated)
        self.signals.wifi_updated.connect(self._on_wifi_updated)
        self.signals.mode_changed.connect(self._on_mode_changed)
        self.signals.gain_updated.connect(self._on_gain_updated)
        self.signals.brightness_updated.connect(self._on_brightness_updated)
        self.signals.flash_requested.connect(self.show_capture_flash)
        self.signals.show_processing.connect(self.show_processing_indicator)
        self.signals.hide_processing.connect(self.hide_processing_indicator)
        self.signals.encoder_moved.connect(self._on_encoder_moved)

        self._setup_ui()
        self._active_panel = None

    def _setup_ui(self):
        """Build the main window layout."""
        central = QWidget()
        central.setObjectName("centralWidget")
        self.setCentralWidget(central)

        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Status bar at top
        self.status_bar = StatusBar()
        self.status_bar.gain_btn.clicked.connect(self._on_gain_toggle)
        self.status_bar.brightness_btn.clicked.connect(self._on_brightness_toggle)
        main_layout.addWidget(self.status_bar)

        # Content area: preview + side panel
        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)

        # Preview container (left side)
        self.preview_container = QWidget()
        self.preview_container.setObjectName("previewContainer")
        self.preview_container.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.preview_layout = QVBoxLayout(self.preview_container)
        self.preview_layout.setContentsMargins(10, 10, 10, 10)

        # Stacked widget for preview area content
        self.preview_stack = QStackedWidget()
        self.preview_layout.addWidget(self.preview_stack)

        # Default preview page (camera or simulation)
        self.default_preview = QWidget()
        self.default_preview_layout = QVBoxLayout(self.default_preview)
        self.default_preview_layout.setContentsMargins(0, 0, 0, 0)
        self.preview_stack.addWidget(self.default_preview)

        # Panel overlay page (for gallery, sync, etc.)
        self.panel_preview = QWidget()
        self.panel_preview_layout = QVBoxLayout(self.panel_preview)
        self.panel_preview_layout.setContentsMargins(0, 0, 0, 0)
        self.preview_stack.addWidget(self.panel_preview)

        self.preview_stack.setCurrentWidget(self.default_preview)

        content_layout.addWidget(self.preview_container, stretch=1)

        # Side panel (right side)
        self.side_panel = QWidget()
        self.side_panel.setObjectName("sidePanel")
        self.side_panel.setFixedWidth(130)
        self.side_layout = QVBoxLayout(self.side_panel)
        self.side_layout.setContentsMargins(4, 4, 4, 4)
        self.side_layout.setSpacing(4)

        self._create_side_buttons()
        content_layout.addWidget(self.side_panel)

        main_layout.addWidget(content, stretch=1)

    def _create_side_buttons(self):
        """Create the main side panel buttons."""
        self.shutter_btn = QPushButton()
        self.shutter_btn.setObjectName("shutterButton")
        self.shutter_btn.setFixedSize(50, 50)
        self.shutter_btn.clicked.connect(self._on_shutter)

        shutter_container = QWidget()
        shutter_layout = QHBoxLayout(shutter_container)
        shutter_layout.setContentsMargins(0, 4, 0, 4)
        shutter_layout.addStretch()
        shutter_layout.addWidget(self.shutter_btn)
        shutter_layout.addStretch()

        self.color_btn = QPushButton("Color")
        self.color_btn.setObjectName("panelButton")
        self.color_btn.clicked.connect(self._show_color_panel)

        self.gallery_btn = QPushButton("Gallery")
        self.gallery_btn.setObjectName("panelButton")
        self.gallery_btn.clicked.connect(self._show_gallery_panel)

        self.sync_btn = QPushButton("Sync")
        self.sync_btn.setObjectName("panelButton")
        self.sync_btn.clicked.connect(self._show_sync_panel)

        self.config_btn = QPushButton("Image Config")
        self.config_btn.setObjectName("panelButton")
        self.config_btn.clicked.connect(self._show_config_panel)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.setObjectName("panelButton")
        self.settings_btn.clicked.connect(self._show_settings_panel)

        self._main_buttons = [
            shutter_container, self.color_btn, self.gallery_btn,
            self.sync_btn, self.config_btn, self.settings_btn
        ]

        for btn in self._main_buttons:
            self.side_layout.addWidget(btn)
        self.side_layout.addStretch(1)

    def _hide_main_buttons(self):
        for btn in self._main_buttons:
            btn.hide()

    def _show_main_buttons(self):
        for btn in self._main_buttons:
            btn.show()

    def _clear_side_layout(self):
        """Remove panel widgets from side layout, keep main buttons."""
        if self._active_panel:
            self.side_layout.removeWidget(self._active_panel)
            self._active_panel.setParent(None)
            self._active_panel = None

    # --- Panel switching ---

    def _show_panel(self, panel_widget, uses_preview=False):
        """Show a panel, hiding main buttons and optionally using the preview area."""
        if uses_preview:
            self.pimslo.interrupt = True
        self._hide_main_buttons()
        self._clear_side_layout()
        self.status_bar.hide()

        self._active_panel = panel_widget
        self.side_layout.insertWidget(0, panel_widget)
        panel_widget.show()

        if uses_preview:
            # Clear panel preview area
            while self.panel_preview_layout.count():
                item = self.panel_preview_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)
            panel_widget.populate_preview(self.panel_preview_layout)
            self.preview_stack.setCurrentWidget(self.panel_preview)

    def close_panel(self):
        """Close current panel and restore main view."""
        self._clear_side_layout()
        self._show_main_buttons()
        self.status_bar.show()
        self.preview_stack.setCurrentWidget(self.default_preview)
        self.pimslo.interrupt = False

    def _show_color_panel(self):
        panel = ColorPanel(self.pimslo, self)
        panel.closed.connect(self.close_panel)
        self._show_panel(panel, uses_preview=False)  # Camera stays visible

    def _show_gallery_panel(self):
        panel = GalleryPanel(self.pimslo, self)
        panel.closed.connect(self.close_panel)
        self._show_panel(panel, uses_preview=True)

    def _show_sync_panel(self):
        panel = SyncPanel(self.pimslo, self)
        panel.closed.connect(self.close_panel)
        self._show_panel(panel, uses_preview=True)

    def _show_config_panel(self):
        panel = ImageConfigPanel(self.pimslo, self)
        panel.closed.connect(self.close_panel)
        self._show_panel(panel, uses_preview=True)

    def _show_settings_panel(self):
        panel = SettingsPanel(self.pimslo, self)
        panel.closed.connect(self.close_panel)
        self._show_panel(panel, uses_preview=True)

    # --- Signal handlers ---

    def _on_battery_updated(self, text):
        self.status_bar.set_battery(text)

    def _on_wifi_updated(self, text):
        self.status_bar.set_wifi(text)

    def _on_mode_changed(self, is_photo):
        self.status_bar.set_photo_mode(is_photo)

    def _on_gain_updated(self, text):
        self.status_bar.set_gain(text)

    def _on_brightness_updated(self, text):
        self.status_bar.set_brightness(text)

    def _on_encoder_moved(self, delta):
        """Forward encoder movement to the active panel if it supports it."""
        if self._active_panel and hasattr(self._active_panel, 'on_encoder_moved'):
            self._active_panel.on_encoder_moved(delta)

    def _on_gain_toggle(self):
        if hasattr(self.pimslo, 'analog_ctrl'):
            self.pimslo.analog_ctrl()

    def _on_brightness_toggle(self):
        if hasattr(self.pimslo, 'brightness_ctrl'):
            self.pimslo.brightness_ctrl()

    def _on_shutter(self):
        """Handle shutter button press."""
        self.pimslo.shutter = True

    # --- Camera preview ---

    def setup_camera_preview(self):
        """Set up the camera preview widget (real or simulated)."""
        if self.simulate:
            self.sim_preview = SimPreviewWidget()
            self.default_preview_layout.addWidget(self.sim_preview)
        else:
            self._start_real_preview()

    def _start_real_preview(self):
        """Start the real camera preview using QGlPicamera2."""
        try:
            import libcamera
            from picamera2 import Picamera2
            from picamera2.previews.qt import QGlPicamera2

            self.pimslo.picam2 = Picamera2()
            preview_config = self.pimslo.picam2.create_preview_configuration(
                main={"size": (1920, 1080), "format": "YUV420"},
                queue=False
            )
            preview_config["transform"] = libcamera.Transform(hflip=1, vflip=1)
            self.pimslo.picam2.configure(preview_config)

            self.camera_widget = QGlPicamera2(
                self.pimslo.picam2,
                parent=self.default_preview,
                width=630, height=350
            )
            self.default_preview_layout.addWidget(self.camera_widget)
            self.pimslo.picam2.start()
            print("(main_window) Camera preview embedded successfully")
        except Exception as e:
            print(f"(main_window) Camera preview failed: {e}")
            fallback = QLabel("Camera not available")
            fallback.setAlignment(Qt.AlignCenter)
            fallback.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 18px;")
            self.default_preview_layout.addWidget(fallback)

    def show_capture_flash(self):
        """Quick full-screen white flash to indicate a photo was taken."""
        flash = QWidget(self)
        flash.setStyleSheet("background-color: rgba(255,255,255,240);")
        flash.setGeometry(self.rect())
        flash.raise_()
        flash.show()
        QTimer.singleShot(80, lambda: flash.setStyleSheet("background-color: rgba(255,255,255,60);"))
        QTimer.singleShot(150, flash.deleteLater)

    def show_processing_indicator(self, text="Processing..."):
        """Show a processing overlay on the preview area."""
        if hasattr(self, '_processing_label'):
            self._processing_label.deleteLater()
        self._processing_label = QLabel(text)
        self._processing_label.setAlignment(Qt.AlignCenter)
        self._processing_label.setStyleSheet(
            f"color: {ACCENT_BRIGHT}; font-size: 20px; font-weight: bold; "
            f"background: rgba(10,10,10,180); padding: 20px; border-radius: 8px;"
        )
        self._processing_label.setParent(self.preview_container)
        self._processing_label.setGeometry(
            self.preview_container.width() // 2 - 150,
            self.preview_container.height() // 2 - 30,
            300, 60
        )
        self._processing_label.show()
        self._processing_label.raise_()

    def hide_processing_indicator(self):
        """Remove the processing overlay."""
        if hasattr(self, '_processing_label'):
            self._processing_label.deleteLater()
            del self._processing_label

    def show_gif_preview(self, gif_path):
        """Show a captured GIF in the preview area."""
        if os.path.exists(gif_path):
            label = QLabel()
            pixmap = QPixmap(gif_path)
            if not pixmap.isNull():
                label.setPixmap(pixmap.scaled(
                    450, 300, Qt.KeepAspectRatio, Qt.SmoothTransformation
                ))
            label.setAlignment(Qt.AlignCenter)
            self.panel_preview_layout.addWidget(label)
            self.preview_stack.setCurrentWidget(self.panel_preview)
