"""Image config panel - Parallax, Resolution, Framerate, Loop, Format settings."""
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QRadioButton, QButtonGroup, QSlider
)
from PyQt5.QtCore import Qt, pyqtSignal

from ui.styles import ACCENT_BRIGHT, TEXT_SECONDARY, ACCENT, BG_BUTTON


class ImageConfigPanel(QWidget):
    """Panel for configuring image processing settings."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self.main_window = parent
        self.config = pimslo.config
        self._preview_widget = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        title = QLabel("CONFIG")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        self.parallax_btn = QPushButton("Parallax")
        self.parallax_btn.setObjectName("panelButton")
        self.parallax_btn.clicked.connect(self._show_parallax)

        self.resolution_btn = QPushButton("Resolution")
        self.resolution_btn.setObjectName("panelButton")
        self.resolution_btn.clicked.connect(self._show_resolution)

        self.framerate_btn = QPushButton("Framerate")
        self.framerate_btn.setObjectName("panelButton")
        self.framerate_btn.clicked.connect(self._show_framerate)

        self.loop_btn = QPushButton("Loop")
        self.loop_btn.setObjectName("panelButton")
        self.loop_btn.clicked.connect(self._show_loop)

        self.upload_btn = QPushButton("Auto Upload")
        self.upload_btn.setObjectName("panelButton")
        self.upload_btn.clicked.connect(self._show_upload)

        self._nav_buttons = [
            self.parallax_btn, self.resolution_btn,
            self.framerate_btn, self.loop_btn, self.upload_btn
        ]

        for btn in self._nav_buttons:
            layout.addWidget(btn)

        layout.addStretch(1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

    def _highlight_button(self, active_btn):
        for btn in self._nav_buttons:
            if btn == active_btn:
                btn.setStyleSheet(f"background-color: {ACCENT}; color: #0a0a0a; font-weight: bold;")
            else:
                btn.setStyleSheet("")

    def populate_preview(self, preview_layout):
        """Store reference to preview layout for sub-panel content."""
        self._preview_layout = preview_layout

    def _clear_preview(self):
        if hasattr(self, '_preview_layout'):
            while self._preview_layout.count():
                item = self._preview_layout.takeAt(0)
                if item.widget():
                    item.widget().setParent(None)

    def _show_parallax(self):
        self._highlight_button(self.parallax_btn)
        self._clear_preview()

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.setContentsMargins(20, 20, 20, 20)

        label = QLabel(f"Parallax Strength: {self.config.get('parralax_strength', 'Normal')}")
        label.setObjectName("panelTitle")
        layout.addWidget(label)

        group = QButtonGroup(w)
        row = QHBoxLayout()
        current = self.config.get("parralax_strength", "Normal")
        for opt in ["None", "Low", "Normal", "High"]:
            rb = QRadioButton(opt)
            rb.setChecked(opt == current)
            rb.toggled.connect(lambda checked, o=opt, lbl=label: self._set_parallax(o, lbl) if checked else None)
            group.addButton(rb)
            row.addWidget(rb)
        layout.addLayout(row)

        self._preview_layout.addWidget(w)

    def _set_parallax(self, value, label):
        self.config["parralax_strength"] = value
        label.setText(f"Parallax Strength: {value}")

    def _show_resolution(self):
        self._highlight_button(self.resolution_btn)
        self._clear_preview()

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.setContentsMargins(20, 20, 20, 20)

        current = self.config.get("resolution", [1920, 1080])
        current_str = "1080p" if current[1] == 1080 else "720p"
        label = QLabel(f"Resolution: {current_str}")
        label.setObjectName("panelTitle")
        layout.addWidget(label)

        group = QButtonGroup(w)
        row = QHBoxLayout()
        for opt, val in [("1080p", [1920, 1080]), ("720p", [1280, 720])]:
            rb = QRadioButton(opt)
            rb.setChecked(opt == current_str)
            rb.toggled.connect(lambda checked, v=val, o=opt, lbl=label: self._set_resolution(v, o, lbl) if checked else None)
            group.addButton(rb)
            row.addWidget(rb)
        layout.addLayout(row)

        self._preview_layout.addWidget(w)

    def _set_resolution(self, value, name, label):
        self.config["resolution"] = value
        label.setText(f"Resolution: {name}")

    def _show_framerate(self):
        self._highlight_button(self.framerate_btn)
        self._clear_preview()

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.setContentsMargins(20, 20, 20, 20)

        current = self.config.get("gif_framerate", 6)
        self._fps_label = QLabel(f"GIF Framerate: {current} fps")
        self._fps_label.setObjectName("panelTitle")
        layout.addWidget(self._fps_label)

        slider = QSlider(Qt.Horizontal)
        slider.setRange(1, 30)
        slider.setValue(current)
        slider.setFixedWidth(400)
        slider.valueChanged.connect(self._set_framerate)
        layout.addWidget(slider)

        self._preview_layout.addWidget(w)

    def _set_framerate(self, value):
        self.config["gif_framerate"] = value
        self._fps_label.setText(f"GIF Framerate: {value} fps")

    def _show_loop(self):
        self._highlight_button(self.loop_btn)
        self._clear_preview()

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.setContentsMargins(20, 20, 20, 20)

        current = self.config.get("loop_count", 0)
        loop_text = "infinite" if current == 0 else str(current)
        self._loop_label = QLabel(f"Loop Count: {loop_text}")
        self._loop_label.setObjectName("panelTitle")
        layout.addWidget(self._loop_label)

        slider = QSlider(Qt.Horizontal)
        slider.setRange(0, 30)
        slider.setValue(current)
        slider.setFixedWidth(400)
        slider.valueChanged.connect(self._set_loop)
        layout.addWidget(slider)

        hint = QLabel("0 = infinite loop")
        hint.setObjectName("sectionLabel")
        layout.addWidget(hint)

        self._preview_layout.addWidget(w)

    def _set_loop(self, value):
        self.config["loop_count"] = value
        loop_text = "infinite" if value == 0 else str(value)
        self._loop_label.setText(f"Loop Count: {loop_text}")

    def _show_upload(self):
        self._highlight_button(self.upload_btn)
        self._clear_preview()

        w = QWidget()
        layout = QVBoxLayout(w)
        layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        layout.setContentsMargins(20, 20, 20, 20)

        current = self.config.get("auto_upload", "ON")
        label = QLabel(f"Auto Upload: {current}")
        label.setObjectName("panelTitle")
        layout.addWidget(label)

        group = QButtonGroup(w)
        row = QHBoxLayout()
        for opt in ["ON", "OFF"]:
            rb = QRadioButton(opt)
            rb.setChecked(opt == current)
            rb.toggled.connect(lambda checked, o=opt, lbl=label: self._set_upload(o, lbl) if checked else None)
            group.addButton(rb)
            row.addWidget(rb)
        layout.addLayout(row)

        self._preview_layout.addWidget(w)

    def _set_upload(self, value, label):
        self.config["auto_upload"] = value
        label.setText(f"Auto Upload: {value}")

    def _close(self):
        # Save config
        from pimslo import save_file, PIMSLO_CONFIG_FILE, config
        config.update(self.config)
        save_file(PIMSLO_CONFIG_FILE, config)
        self.closed.emit()
