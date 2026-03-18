"""
LuminaPlayer Main Window — Full SRS Section 6 UI.
Implements: Title Bar, Menu Bar, Video Area, Control Bar, Playlist Sidebar, OSD, Keyboard Shortcuts.
"""
import os
import time as time_module
from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QSlider, QLabel, QListWidget, QFrame, QFileDialog, QComboBox,
    QMenuBar, QMenu, QSplitter, QSizePolicy, QApplication,
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot, QSize
from PyQt6.QtGui import QAction, QKeySequence, QShortcut
from core.renderer import VideoRenderer
from core.decoder import VideoDecoder


class OSDLabel(QLabel):
    """On-Screen Display overlay (SRS Section 6.7)."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet(
            "background-color: rgba(0, 0, 0, 0.7);"
            "color: white;"
            "border-radius: 8px;"
            "padding: 8px 16px;"
            "font-size: 15px;"
            "font-weight: bold;"
        )
        self.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self.hide()
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.hide)

    def show_message(self, text, duration=2000):
        self.setText(text)
        self.adjustSize()
        self.move(20, 20)
        self.show()
        self.raise_()
        self._timer.start(duration)


class MainWindow(QMainWindow):
    """Main application window following SRS Section 6."""

    def __init__(self, media_path=None):
        super().__init__()
        self.setWindowTitle("LuminaPlayer")
        self.setMinimumSize(640, 480)  # SRS Section 6.9
        self.resize(1200, 800)

        self.decoder = None
        self.current_playlist = []
        self.current_index = -1
        self.current_pts = 0.0
        self.current_duration = 0.0
        self._chrome_timer = QTimer(self)
        self._chrome_timer.setSingleShot(True)
        self._chrome_timer.timeout.connect(self._hide_chrome)

        self._build_menu_bar()
        self._build_ui()
        self._setup_shortcuts()

        if media_path:
            self.add_to_playlist(media_path)
            self.load_media(media_path)

    # ----------------------------------------------------------------
    # Menu Bar (SRS Section 6.3)
    # ----------------------------------------------------------------
    def _build_menu_bar(self):
        mb = self.menuBar()

        # File menu
        file_menu = mb.addMenu("&File")
        file_menu.addAction(QAction("Open File", self, shortcut="Ctrl+O", triggered=self._open_file))
        file_menu.addAction(QAction("Open Folder", self, triggered=self._open_folder))
        file_menu.addSeparator()
        file_menu.addAction(QAction("Exit", self, shortcut="Ctrl+Q", triggered=self.close))

        # View menu
        view_menu = mb.addMenu("&View")
        self._playlist_action = QAction("Toggle Playlist", self, shortcut="P", triggered=self._toggle_playlist)
        view_menu.addAction(self._playlist_action)
        view_menu.addAction(QAction("Fullscreen", self, shortcut="F", triggered=self._toggle_fullscreen))
        aspect_menu = view_menu.addMenu("Aspect Ratio")
        for label, mode in [("Original", "original"), ("16:9", "16:9"), ("4:3", "4:3"),
                            ("21:9", "21:9"), ("Stretch", "stretch")]:
            aspect_menu.addAction(QAction(label, self, triggered=lambda checked, m=mode: self._set_aspect(m)))

        # Playback menu
        play_menu = mb.addMenu("&Playback")
        play_menu.addAction(QAction("Play / Pause", self, shortcut="Space", triggered=self._toggle_play))
        play_menu.addAction(QAction("Stop", self, triggered=self._stop))
        play_menu.addSeparator()
        speed_menu = play_menu.addMenu("Speed")
        for s in ["0.25x", "0.5x", "1.0x", "1.5x", "2.0x", "4.0x"]:
            speed_menu.addAction(QAction(s, self, triggered=lambda checked, sp=s: self._set_speed_text(sp)))
        play_menu.addSeparator()
        play_menu.addAction(QAction("Set A Point", self, shortcut="[", triggered=self._set_loop_a))
        play_menu.addAction(QAction("Set B Point", self, shortcut="]", triggered=self._set_loop_b))
        play_menu.addAction(QAction("Clear A-B", self, triggered=self._clear_loop))

        # Audio menu
        audio_menu = mb.addMenu("&Audio")
        audio_menu.addAction(QAction("Mute", self, shortcut="M", triggered=self._toggle_mute))

        # Subtitle menu
        sub_menu = mb.addMenu("&Subtitle")
        sub_menu.addAction(QAction("Load Subtitle...", self, triggered=self._load_subtitle))

        # Tools menu
        tools_menu = mb.addMenu("&Tools")
        tools_menu.addAction(QAction("Media Info", self, shortcut="Ctrl+I", triggered=self._show_media_info))
        tools_menu.addAction(QAction("Screenshot", self, shortcut="Ctrl+S", triggered=self._take_screenshot))

        # Help menu
        help_menu = mb.addMenu("&Help")
        help_menu.addAction(QAction("About", self, triggered=self._show_about))

    # ----------------------------------------------------------------
    # UI Layout (SRS Section 6.1)
    # ----------------------------------------------------------------
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # Splitter: Video Area + Playlist Sidebar
        self.splitter = QSplitter(Qt.Orientation.Horizontal)

        # Video container
        self.video_container = QWidget()
        self.video_container.setStyleSheet("background-color: black;")
        video_layout = QVBoxLayout(self.video_container)
        video_layout.setContentsMargins(0, 0, 0, 0)

        self.renderer = VideoRenderer()
        video_layout.addWidget(self.renderer)

        # OSD overlay (SRS Section 6.7)
        self.osd = OSDLabel(self.renderer)

        self.splitter.addWidget(self.video_container)

        # Playlist Sidebar (SRS Section 6.8)
        self.playlist_panel = QFrame()
        self.playlist_panel.setObjectName("playlistPanel")
        self.playlist_panel.setMinimumWidth(200)
        self.playlist_panel.setMaximumWidth(350)
        pl_layout = QVBoxLayout(self.playlist_panel)

        pl_header = QHBoxLayout()
        pl_label = QLabel("PLAYLIST")
        pl_label.setStyleSheet("font-weight: bold; font-size: 13px;")
        pl_header.addWidget(pl_label)
        pl_header.addStretch()
        pl_layout.addLayout(pl_header)

        self.playlist_list = QListWidget()
        self.playlist_list.itemDoubleClicked.connect(self._on_playlist_double_click)
        pl_layout.addWidget(self.playlist_list)

        pl_btns = QHBoxLayout()
        btn_add = QPushButton("Add File")
        btn_add.setToolTip("Add a media file to the playlist")
        btn_add.clicked.connect(self._open_file)
        pl_btns.addWidget(btn_add)
        btn_clear = QPushButton("Clear")
        btn_clear.setToolTip("Clear the playlist")
        btn_clear.clicked.connect(self._clear_playlist)
        pl_btns.addWidget(btn_clear)
        pl_layout.addLayout(pl_btns)

        self.splitter.addWidget(self.playlist_panel)
        self.splitter.setSizes([900, 280])

        layout.addWidget(self.splitter, 1)

        # Control Bar (SRS Section 6.6)
        self.control_bar = QFrame()
        self.control_bar.setObjectName("controlBar")
        self.control_bar.setFixedHeight(90)
        ctrl_layout = QVBoxLayout(self.control_bar)
        ctrl_layout.setContentsMargins(12, 4, 12, 8)
        ctrl_layout.setSpacing(4)

        # Seek bar
        self.seek_slider = QSlider(Qt.Orientation.Horizontal)
        self.seek_slider.setRange(0, 10000)
        self.seek_slider.setToolTip("Seek")
        self.seek_slider.sliderReleased.connect(self._on_seek)
        self.seek_slider.sliderPressed.connect(self._on_seek_start)
        self._seeking = False
        ctrl_layout.addWidget(self.seek_slider)

        # Button row
        btn_row = QHBoxLayout()
        btn_row.setSpacing(6)

        self.btn_prev = QPushButton("⏮")
        self.btn_prev.setToolTip("Previous")
        self.btn_prev.setFixedSize(36, 36)
        self.btn_prev.clicked.connect(self._prev_track)
        btn_row.addWidget(self.btn_prev)

        self.btn_play = QPushButton("▶")
        self.btn_play.setObjectName("playPauseButton")
        self.btn_play.setToolTip("Play / Pause (Space)")
        self.btn_play.setFixedSize(50, 36)
        self.btn_play.clicked.connect(self._toggle_play)
        btn_row.addWidget(self.btn_play)

        self.btn_stop = QPushButton("⏹")
        self.btn_stop.setToolTip("Stop")
        self.btn_stop.setFixedSize(36, 36)
        self.btn_stop.clicked.connect(self._stop)
        btn_row.addWidget(self.btn_stop)

        self.btn_next = QPushButton("⏭")
        self.btn_next.setToolTip("Next")
        self.btn_next.setFixedSize(36, 36)
        self.btn_next.clicked.connect(self._next_track)
        btn_row.addWidget(self.btn_next)

        btn_row.addSpacing(12)

        # Time label
        self.time_label = QLabel("00:00 / 00:00")
        self.time_label.setObjectName("secondaryLabel")
        self.time_label.setFixedWidth(120)
        btn_row.addWidget(self.time_label)

        btn_row.addStretch()

        # Volume (SRS FR-029)
        self.btn_mute = QPushButton("🔊")
        self.btn_mute.setToolTip("Mute (M)")
        self.btn_mute.setFixedSize(36, 36)
        self.btn_mute.clicked.connect(self._toggle_mute)
        btn_row.addWidget(self.btn_mute)

        self.vol_slider = QSlider(Qt.Orientation.Horizontal)
        self.vol_slider.setRange(0, 200)
        self.vol_slider.setValue(100)
        self.vol_slider.setFixedWidth(100)
        self.vol_slider.setToolTip("Volume (Up/Down arrow)")
        btn_row.addWidget(self.vol_slider)

        btn_row.addSpacing(8)

        # Speed selector (SRS FR-007)
        self.speed_combo = QComboBox()
        self.speed_combo.addItems(["0.25x", "0.5x", "0.75x", "1.0x", "1.25x", "1.5x", "2.0x", "4.0x", "8.0x", "16.0x"])
        self.speed_combo.setCurrentText("1.0x")
        self.speed_combo.setToolTip("Playback Speed (+/-)")
        self.speed_combo.currentTextChanged.connect(self._on_speed_changed)
        btn_row.addWidget(self.speed_combo)

        btn_row.addSpacing(8)

        # Screenshot (SRS FR-039)
        self.btn_screenshot = QPushButton("📷")
        self.btn_screenshot.setToolTip("Screenshot (Ctrl+S)")
        self.btn_screenshot.setFixedSize(36, 36)
        self.btn_screenshot.clicked.connect(self._take_screenshot)
        btn_row.addWidget(self.btn_screenshot)

        # Fullscreen (SRS Section 6.9)
        self.btn_fullscreen = QPushButton("⛶")
        self.btn_fullscreen.setToolTip("Fullscreen (F)")
        self.btn_fullscreen.setFixedSize(36, 36)
        self.btn_fullscreen.clicked.connect(self._toggle_fullscreen)
        btn_row.addWidget(self.btn_fullscreen)

        ctrl_layout.addLayout(btn_row)
        layout.addWidget(self.control_bar)

    # ----------------------------------------------------------------
    # Keyboard Shortcuts (SRS Section 6.12)
    # ----------------------------------------------------------------
    def _setup_shortcuts(self):
        QShortcut(QKeySequence(Qt.Key.Key_Right), self).activated.connect(lambda: self._seek_relative(5))
        QShortcut(QKeySequence(Qt.Key.Key_Left), self).activated.connect(lambda: self._seek_relative(-5))
        QShortcut(QKeySequence("Shift+Right"), self).activated.connect(lambda: self._seek_relative(30))
        QShortcut(QKeySequence("Shift+Left"), self).activated.connect(lambda: self._seek_relative(-30))
        QShortcut(QKeySequence(Qt.Key.Key_Up), self).activated.connect(lambda: self._change_volume(5))
        QShortcut(QKeySequence(Qt.Key.Key_Down), self).activated.connect(lambda: self._change_volume(-5))
        QShortcut(QKeySequence(Qt.Key.Key_Plus), self).activated.connect(self._speed_up)
        QShortcut(QKeySequence(Qt.Key.Key_Minus), self).activated.connect(self._speed_down)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self).activated.connect(self._exit_fullscreen)

    # ----------------------------------------------------------------
    # Playback controls
    # ----------------------------------------------------------------
    def add_to_playlist(self, path):
        self.current_playlist.append(path)
        self.playlist_list.addItem(os.path.basename(path))

    def load_media(self, path):
        if self.decoder:
            self.decoder.stop()
            self.decoder = None

        self.setWindowTitle(f"LuminaPlayer — {os.path.basename(path)}")
        self.decoder = VideoDecoder(path)
        self.decoder.frame_ready.connect(self.renderer.on_frame_ready)
        self.decoder.progress.connect(self._on_progress)
        self.decoder.media_info.connect(self._on_media_info)
        self.decoder.finished.connect(self._on_playback_finished)
        self.decoder.error.connect(self._on_error)
        self.decoder.start()
        self.btn_play.setText("⏸")
        self.osd.show_message(f"Playing: {os.path.basename(path)}")

    @pyqtSlot(float, float)
    def _on_progress(self, current, total):
        self.current_pts = current
        self.current_duration = total
        if not self._seeking and total > 0:
            self.seek_slider.setValue(int((current / total) * 10000))
        self.time_label.setText(f"{self._fmt(current)} / {self._fmt(total)}")

    @pyqtSlot(dict)
    def _on_media_info(self, info):
        self._media_info = info

    @pyqtSlot()
    def _on_playback_finished(self):
        # Auto-play next (SRS FR-017)
        if self.current_index < len(self.current_playlist) - 1:
            self._next_track()
        else:
            self.btn_play.setText("▶")
            self.osd.show_message("Playback finished.")

    @pyqtSlot(str)
    def _on_error(self, msg):
        self.osd.show_message(f"Error: {msg}", 4000)

    def _toggle_play(self):
        if not self.decoder:
            return
        is_paused = not self.decoder.paused
        self.decoder.set_paused(is_paused)
        self.btn_play.setText("▶" if is_paused else "⏸")
        self.osd.show_message("Paused" if is_paused else "Playing")

    def _stop(self):
        if self.decoder:
            self.decoder.stop()
            self.decoder = None
            self.btn_play.setText("▶")
            self.setWindowTitle("LuminaPlayer")
            self.osd.show_message("Stopped")

    def _on_seek_start(self):
        self._seeking = True

    def _on_seek(self):
        self._seeking = False
        if self.decoder and self.current_duration > 0:
            target = (self.seek_slider.value() / 10000) * self.current_duration
            self.decoder.seek(target)
            self.osd.show_message(f"Seek: {self._fmt(target)}")

    def _seek_relative(self, seconds):
        if self.decoder:
            target = max(0, self.current_pts + seconds)
            self.decoder.seek(target)
            self.osd.show_message(f"Seek: {'+' if seconds > 0 else ''}{seconds}s")

    def _next_track(self):
        if self.current_index < len(self.current_playlist) - 1:
            self.current_index += 1
            self.load_media(self.current_playlist[self.current_index])
            self.playlist_list.setCurrentRow(self.current_index)

    def _prev_track(self):
        if self.current_index > 0:
            self.current_index -= 1
            self.load_media(self.current_playlist[self.current_index])
            self.playlist_list.setCurrentRow(self.current_index)

    # ----------------------------------------------------------------
    # Speed controls (SRS FR-007)
    # ----------------------------------------------------------------
    def _on_speed_changed(self, text):
        if self.decoder:
            speed = float(text.replace("x", ""))
            self.decoder.set_speed(speed)
            self.osd.show_message(f"Speed: {text}")

    def _set_speed_text(self, text):
        self.speed_combo.setCurrentText(text)

    def _speed_up(self):
        idx = self.speed_combo.currentIndex()
        if idx < self.speed_combo.count() - 1:
            self.speed_combo.setCurrentIndex(idx + 1)

    def _speed_down(self):
        idx = self.speed_combo.currentIndex()
        if idx > 0:
            self.speed_combo.setCurrentIndex(idx - 1)

    # ----------------------------------------------------------------
    # Volume (SRS FR-029)
    # ----------------------------------------------------------------
    def _change_volume(self, delta):
        new_val = max(0, min(200, self.vol_slider.value() + delta))
        self.vol_slider.setValue(new_val)
        self.osd.show_message(f"Volume: {new_val}%")

    def _toggle_mute(self):
        if self.vol_slider.value() > 0:
            self._saved_volume = self.vol_slider.value()
            self.vol_slider.setValue(0)
            self.btn_mute.setText("🔇")
            self.osd.show_message("Muted")
        else:
            self.vol_slider.setValue(getattr(self, '_saved_volume', 100))
            self.btn_mute.setText("🔊")
            self.osd.show_message(f"Volume: {self.vol_slider.value()}%")

    # ----------------------------------------------------------------
    # A-B Repeat (SRS FR-009)
    # ----------------------------------------------------------------
    def _set_loop_a(self):
        if self.decoder:
            self.decoder.set_loop_a(self.current_pts)
            self.osd.show_message(f"A-B: A set at {self._fmt(self.current_pts)}")

    def _set_loop_b(self):
        if self.decoder:
            self.decoder.set_loop_b(self.current_pts)
            self.osd.show_message(f"A-B: B set at {self._fmt(self.current_pts)}")

    def _clear_loop(self):
        if self.decoder:
            self.decoder.clear_loop()
            self.osd.show_message("A-B: Loop Cleared")

    # ----------------------------------------------------------------
    # Aspect Ratio (SRS FR-040)
    # ----------------------------------------------------------------
    def _set_aspect(self, mode):
        self.renderer.set_aspect_ratio(mode)
        self.osd.show_message(f"Aspect: {mode}")

    # ----------------------------------------------------------------
    # Fullscreen (SRS Section 6.9)
    # ----------------------------------------------------------------
    def _toggle_fullscreen(self):
        if self.isFullScreen():
            self.showNormal()
            self.menuBar().show()
            self.control_bar.show()
            self.playlist_panel.show()
        else:
            self.showFullScreen()
            self.menuBar().hide()

    def _exit_fullscreen(self):
        if self.isFullScreen():
            self._toggle_fullscreen()

    # ----------------------------------------------------------------
    # Playlist (SRS Section 6.8)
    # ----------------------------------------------------------------
    def _toggle_playlist(self):
        visible = not self.playlist_panel.isVisible()
        self.playlist_panel.setVisible(visible)
        self.osd.show_message("Playlist: On" if visible else "Playlist: Off")

    def _on_playlist_double_click(self, item):
        index = self.playlist_list.row(item)
        self.current_index = index
        self.load_media(self.current_playlist[index])

    def _clear_playlist(self):
        self._stop()
        self.current_playlist.clear()
        self.playlist_list.clear()
        self.current_index = -1

    # ----------------------------------------------------------------
    # File dialogs (SRS FR-001, FR-014)
    # ----------------------------------------------------------------
    def _open_file(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "Open Media",  "",
            "Media Files (*.mp4 *.mkv *.avi *.mov *.flv *.wmv *.webm *.ts *.m2ts *.mp3 *.wav *.ogg *.flac)"
        )
        for p in paths:
            self.add_to_playlist(p)
        if paths and not self.decoder:
            self.current_index = len(self.current_playlist) - len(paths)
            self.load_media(self.current_playlist[self.current_index])

    def _open_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Open Folder")
        if folder:
            exts = ('.mp4', '.mkv', '.avi', '.mov', '.flv', '.wmv', '.webm', '.ts', '.m2ts')
            for f in sorted(os.listdir(folder)):
                if f.lower().endswith(exts):
                    self.add_to_playlist(os.path.join(folder, f))
            if self.current_playlist and not self.decoder:
                self.current_index = 0
                self.load_media(self.current_playlist[0])

    # ----------------------------------------------------------------
    # Screenshot (SRS FR-039)
    # ----------------------------------------------------------------
    def _take_screenshot(self):
        img = self.renderer.capture_screenshot()
        if not img.isNull():
            path = f"screenshot_{int(time_module.time())}.png"
            img.save(path)
            self.osd.show_message(f"Screenshot saved: {path}")

    # ----------------------------------------------------------------
    # Stubs for future phases
    # ----------------------------------------------------------------
    def _load_subtitle(self):
        self.osd.show_message("Subtitles: Phase 3")

    def _show_media_info(self):
        self.osd.show_message("Media Info: Phase 5")

    def _show_about(self):
        self.osd.show_message("LuminaPlayer v0.1 — Phase 1")

    def _hide_chrome(self):
        if self.isFullScreen():
            self.control_bar.hide()

    # ----------------------------------------------------------------
    # Mouse events for auto-hide chrome (SRS Section 6.6)
    # ----------------------------------------------------------------
    def mouseMoveEvent(self, event):
        super().mouseMoveEvent(event)
        self.control_bar.show()
        self._chrome_timer.start(3000)

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._toggle_fullscreen()

    # ----------------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------------
    @staticmethod
    def _fmt(seconds):
        s = int(max(0, seconds))
        h, s = divmod(s, 3600)
        m, s = divmod(s, 60)
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"
