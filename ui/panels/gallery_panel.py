"""Gallery panel - browse and manage captured GIFs."""
import os
import re
import shutil
from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QListWidget, QListWidgetItem, QMessageBox
)
from PyQt5.QtCore import Qt, pyqtSignal, QTimer
from PyQt5.QtGui import QPixmap, QMovie

from ui.styles import ACCENT_BRIGHT, TEXT_SECONDARY


def extract_number(file):
    match = re.search(r'\d+', file)
    return int(match.group()) if match else 0


class GalleryPanel(QWidget):
    """Panel for browsing and managing captured media."""
    closed = pyqtSignal()

    def __init__(self, pimslo, parent=None):
        super().__init__(parent)
        self.pimslo = pimslo
        self.main_window = parent
        self.video_final_dir = pimslo.video_final_dir
        self.files = []
        self.preview_label = None
        self._setup_ui()

    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(6)

        title = QLabel("GALLERY")
        title.setObjectName("panelTitle")
        layout.addWidget(title)

        # Navigation buttons — tall touch targets
        NAV_STYLE = "min-height: 54px; font-size: 16px;"
        ACT_STYLE = "min-height: 44px; font-size: 14px;"

        self.prev_btn = QPushButton("◀ Prev")
        self.prev_btn.setObjectName("panelButton")
        self.prev_btn.setStyleSheet(NAV_STYLE)
        self.prev_btn.clicked.connect(self._prev_file)
        layout.addWidget(self.prev_btn)

        self.next_btn = QPushButton("Next ▶")
        self.next_btn.setObjectName("panelButton")
        self.next_btn.setStyleSheet(NAV_STYLE)
        self.next_btn.clicked.connect(self._next_file)
        layout.addWidget(self.next_btn)

        layout.addStretch(1)

        self.delete_btn = QPushButton("Delete")
        self.delete_btn.setObjectName("dangerButton")
        self.delete_btn.setStyleSheet(ACT_STYLE)
        self.delete_btn.clicked.connect(self._delete_file)
        layout.addWidget(self.delete_btn)

        self.delete_all_btn = QPushButton("Delete All")
        self.delete_all_btn.setObjectName("dangerButton")
        self.delete_all_btn.setStyleSheet(ACT_STYLE)
        self.delete_all_btn.clicked.connect(self._delete_all)
        layout.addWidget(self.delete_all_btn)

        close_btn = QPushButton("Close")
        close_btn.setObjectName("closeButton")
        close_btn.setStyleSheet(ACT_STYLE)
        close_btn.clicked.connect(self._close)
        layout.addWidget(close_btn)

    def populate_preview(self, preview_layout):
        """Populate the preview area with the file list and preview image."""
        self.preview_layout_ref = preview_layout

        container = QWidget()
        h_layout = QHBoxLayout(container)
        h_layout.setContentsMargins(0, 0, 0, 0)
        h_layout.setSpacing(10)

        # File list
        self.file_list = QListWidget()
        self.file_list.setFixedWidth(200)
        self.file_list.currentItemChanged.connect(self._on_selection_changed)

        # Load files
        self._load_files()

        h_layout.addWidget(self.file_list)

        # Preview area
        self.preview_label = QLabel()
        self.preview_label.setAlignment(Qt.AlignCenter)
        self.preview_label.setMinimumSize(400, 300)
        self.preview_label.setStyleSheet(f"background: #111; border-radius: 4px;")
        h_layout.addWidget(self.preview_label, stretch=1)

        preview_layout.addWidget(container)

        # Select first item
        if self.file_list.count() > 0:
            self.file_list.setCurrentRow(0)

        # Auto-refresh every 3 seconds to pick up new files / completed GIFs
        self._refresh_timer = QTimer()
        self._refresh_timer.timeout.connect(self._auto_refresh)
        self._refresh_timer.start(3000)

    def _load_files(self):
        """Load GIF files from the video final directory."""
        self.file_list.clear()
        self.files = []

        if not os.path.exists(self.video_final_dir):
            return

        # List GIF files, plus PNG-only files (grid previews from captures in progress)
        gif_files = set()
        png_files = set()
        for f in os.listdir(self.video_final_dir):
            full = os.path.join(self.video_final_dir, f)
            if not os.path.isfile(full):
                continue
            name = os.path.splitext(f)[0]
            if f.lower().endswith('.gif'):
                gif_files.add(name)
            elif f.lower().endswith('.png'):
                png_files.add(name)

        # In simulation mode, generate sample data if gallery is empty
        if not (gif_files or png_files):
            try:
                from simulation import generate_sample_gallery
                generated = generate_sample_gallery(
                    self.video_final_dir,
                    count=10,
                    quality=90
                )
                # Refresh file lists after generating samples
                gif_files = set()
                png_files = set()
                for f in os.listdir(self.video_final_dir):
                    full = os.path.join(self.video_final_dir, f)
                    if not os.path.isfile(full):
                        continue
                    name = os.path.splitext(f)[0]
                    if f.lower().endswith('.gif'):
                        gif_files.add(name)
                    elif f.lower().endswith('.png'):
                        png_files.add(name)
            except Exception:
                pass  # Silently fail if simulation module not available

        # Show all names that have either a GIF or a PNG
        all_names = sorted(gif_files | png_files, key=extract_number, reverse=True)

        for name in all_names:
            self.files.append(name)
            # Mark in-progress items (PNG only, no GIF yet)
            if name in png_files and name not in gif_files:
                self.file_list.addItem(f"{name} ⏳")
            else:
                self.file_list.addItem(name)

        if not self.files:
            empty_label = QLabel("No files found")
            empty_label.setAlignment(Qt.AlignCenter)
            empty_label.setStyleSheet(f"color: {TEXT_SECONDARY}; font-size: 16px;")
            if self.preview_label:
                self.preview_label.setText("No files found")

    def _auto_refresh(self):
        """Poll for new/changed files and update the list."""
        if not os.path.exists(self.video_final_dir):
            return

        # Scan disk for all gif and png files
        gif_names = set()
        png_names = set()
        for f in os.listdir(self.video_final_dir):
            full = os.path.join(self.video_final_dir, f)
            if not os.path.isfile(full) or os.path.getsize(full) == 0:
                continue
            name = os.path.splitext(f)[0]
            if f.lower().endswith('.gif'):
                gif_names.add(name)
            elif f.lower().endswith('.png'):
                png_names.add(name)

        current_names = set(self.files)
        new_names = (gif_names | png_names) - current_names

        if new_names:
            # Add new items and auto-select the newest one
            for name in sorted(new_names, key=extract_number, reverse=True):
                self.files.insert(0, name)
                if name in png_names and name not in gif_names:
                    self.file_list.insertItem(0, f"{name} ⏳")
                else:
                    self.file_list.insertItem(0, name)
            # Auto-select the newest item so user sees it immediately
            self.file_list.setCurrentRow(0)

        # Update ⏳ items that now have GIFs
        for i in range(self.file_list.count()):
            item = self.file_list.item(i)
            if not item:
                continue
            if "⏳" in item.text():
                name = item.text().replace(" ⏳", "")
                if name in gif_names:
                    item.setText(name)
                    if self.file_list.currentItem() == item:
                        self._show_preview(name)

        # Re-check currently selected item — if showing PNG but GIF now exists, update
        current = self.file_list.currentItem()
        if current and self.preview_label:
            name = current.text().replace(" ⏳", "")
            gif_path = os.path.join(self.video_final_dir, f"{name}.gif")
            is_showing_movie = self.preview_label.movie() is not None
            if not is_showing_movie and name in gif_names and os.path.exists(gif_path):
                self._show_preview(name)

    def _on_selection_changed(self, current, previous):
        if current:
            # Strip the ⏳ processing indicator if present
            name = current.text().replace(" ⏳", "")
            self._show_preview(name)

    def _show_preview(self, name):
        """Show preview for the selected file."""
        if not self.preview_label:
            return

        # Stop any existing movie
        if hasattr(self, '_current_movie') and self._current_movie:
            self._current_movie.stop()
            self._current_movie = None

        import time as _time

        # Try GIF preview first, then PNG
        gif_path = os.path.join(self.video_final_dir, f"{name}.gif")
        png_path = os.path.join(self.video_final_dir, f"{name}.png")

        preview_path = None
        if os.path.exists(gif_path) and os.path.getsize(gif_path) > 0:
            # Make sure GIF is fully written (not actively being created by ffmpeg)
            try:
                age = _time.time() - os.path.getmtime(gif_path)
                if age > 1:
                    preview_path = gif_path
            except OSError:
                pass
        if not preview_path and os.path.exists(png_path) and os.path.getsize(png_path) > 0:
            try:
                age = _time.time() - os.path.getmtime(png_path)
                if age > 1:
                    preview_path = png_path
            except OSError:
                pass

        if preview_path:
            if preview_path.lower().endswith('.gif'):
                movie = QMovie(preview_path)
                if movie.isValid():
                    movie.setScaledSize(self.preview_label.size())
                    self.preview_label.setMovie(movie)
                    movie.start()
                    self._current_movie = movie
                else:
                    self.preview_label.setText("Loading GIF...")
            else:
                pixmap = QPixmap(preview_path)
                if not pixmap.isNull():
                    self.preview_label.setPixmap(pixmap.scaled(
                        450, 350, Qt.KeepAspectRatio, Qt.SmoothTransformation
                    ))
                else:
                    self.preview_label.setText("Loading...")
        else:
            # File exists but too fresh — show processing message
            if os.path.exists(gif_path) or os.path.exists(png_path):
                self.preview_label.setText("Processing...")
            else:
                self.preview_label.setText("No preview available")

    def on_encoder_moved(self, delta):
        """Handle rotary encoder movement — navigate the file list with debounce."""
        if not self.file_list or self.file_list.count() == 0:
            return

        # Accumulate small deltas and only navigate when threshold crossed
        if not hasattr(self, '_encoder_accum'):
            self._encoder_accum = 0
        self._encoder_accum += delta

        # Navigate when accumulated movement crosses threshold (2 steps)
        if abs(self._encoder_accum) >= 2:
            row = self.file_list.currentRow()
            if self._encoder_accum > 0:
                if row < self.file_list.count() - 1:
                    self.file_list.setCurrentRow(row + 1)
            else:
                if row > 0:
                    self.file_list.setCurrentRow(row - 1)
            self._encoder_accum = 0

    def _prev_file(self):
        row = self.file_list.currentRow()
        if row > 0:
            self.file_list.setCurrentRow(row - 1)

    def _next_file(self):
        row = self.file_list.currentRow()
        if row < self.file_list.count() - 1:
            self.file_list.setCurrentRow(row + 1)

    def _delete_file(self):
        current = self.file_list.currentItem()
        if not current:
            return

        reply = QMessageBox.question(
            self, "Confirm Delete",
            f"Delete {current.text()} and all associated files?",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        name = current.text().replace(" ⏳", "")
        # Delete all associated files
        for ext in ['.gif', '.mp4', '.png']:
            path = os.path.join(self.video_final_dir, f"{name}{ext}")
            if os.path.exists(path):
                os.remove(path)

        # Delete raw/originals folders
        for base_dir in ['/home/pi/Pictures/raw', '/home/pi/Pictures/originals',
                         '/home/pi/Videos/raw']:
            folder = os.path.join(base_dir, name)
            if os.path.exists(folder):
                shutil.rmtree(folder, ignore_errors=True)

        row = self.file_list.currentRow()
        self.file_list.takeItem(row)
        if name in self.files:
            self.files.remove(name)
        else:
            self.files = [self.file_list.item(i).text().replace(" ⏳", "")
                          for i in range(self.file_list.count())]

        if self.file_list.count() > 0:
            self.file_list.setCurrentRow(min(row, self.file_list.count() - 1))
        else:
            self.preview_label.setText("No files found")

    def _delete_all(self):
        reply = QMessageBox.question(
            self, "Delete All",
            "Delete ALL captured files? This cannot be undone.",
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        if reply != QMessageBox.Yes:
            return

        import subprocess
        subprocess.run(f"rm -rf {self.video_final_dir}/*", shell=True)
        self._load_files()
        if self.preview_label:
            self.preview_label.setText("All files deleted")

    def _close(self):
        if hasattr(self, '_refresh_timer'):
            self._refresh_timer.stop()
        if hasattr(self, '_current_movie') and self._current_movie:
            self._current_movie.stop()
        self.closed.emit()
