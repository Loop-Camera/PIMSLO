"""Sync panel - USB and cloud sync options."""
import os
import glob
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton
)
from PyQt5.QtCore import Qt, pyqtSignal

from ui.styles import ACCENT_BRIGHT, TEXT_SECONDARY


class SyncPanel(QWidget):
    """Panel for syncing files to USB or cloud."""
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

        title = QLabel("SYNC")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # Count files
        gif_count = len(glob.glob(os.path.join(
            self.pimslo.video_final_dir, "**", "*.gif"), recursive=True))
        mp4_count = len(glob.glob(os.path.join(
            self.pimslo.video_final_dir, "**", "*.mp4"), recursive=True))
        total = gif_count + mp4_count

        self.usb_btn = QPushButton("USB Sync")
        self.usb_btn.setObjectName("panelButton")
        self.usb_btn.clicked.connect(self._sync_usb)

        self.rclone_btn = QPushButton("Cloud Sync")
        self.rclone_btn.setObjectName("panelButton")
        self.rclone_btn.clicked.connect(self._sync_rclone)

        self.format_btn = QPushButton("MP4 + GIF")
        self.format_btn.setObjectName("panelButton")
        self.format_btn.clicked.connect(self._format_exports)

        if total == 0:
            self.usb_btn.setEnabled(False)
            self.rclone_btn.setEnabled(False)
            self.format_btn.setEnabled(False)

        layout.addWidget(self.usb_btn)
        layout.addWidget(self.rclone_btn)
        layout.addWidget(self.format_btn)

        layout.addStretch(1)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

        self._file_count = total

    def populate_preview(self, preview_layout):
        """Show sync info in the preview area."""
        info = QWidget()
        info_layout = QVBoxLayout(info)
        info_layout.setAlignment(Qt.AlignCenter)

        count_label = QLabel(f"{self._file_count} files to sync")
        count_label.setObjectName("panelTitle")
        count_label.setAlignment(Qt.AlignCenter)
        info_layout.addWidget(count_label)

        desc_items = [
            ("USB Sync", "Copy GIFs and MP4s to connected USB drive"),
            ("Cloud Sync", "Upload to Google Drive via rclone"),
            ("MP4 + GIF", "Generate missing MP4s from GIFs and vice versa"),
        ]

        for name, desc in desc_items:
            row = QWidget()
            row_layout = QVBoxLayout(row)
            row_layout.setContentsMargins(20, 8, 20, 8)
            name_label = QLabel(name)
            name_label.setStyleSheet(f"color: {ACCENT_BRIGHT}; font-size: 16px; font-weight: bold;")
            desc_label = QLabel(desc)
            desc_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 13px;")
            desc_label.setWordWrap(True)
            row_layout.addWidget(name_label)
            row_layout.addWidget(desc_label)
            info_layout.addWidget(row)

        if self._file_count == 0:
            empty = QLabel("Take some photos first!")
            empty.setAlignment(Qt.AlignCenter)
            empty.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 16px; padding: 20px;")
            info_layout.addWidget(empty)

        preview_layout.addWidget(info)

    def _sync_usb(self):
        if hasattr(self.pimslo, 'sync_usb'):
            self.pimslo.sync_usb()

    def _sync_rclone(self):
        if hasattr(self.pimslo, 'sync_rclone'):
            self.pimslo.sync_rclone()

    def _format_exports(self):
        if hasattr(self.pimslo, 'format_exports'):
            self.pimslo.format_exports()

    def _close(self):
        self.closed.emit()
