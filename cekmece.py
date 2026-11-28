import json
import os
import platform
import shutil
import subprocess
import sys
import time
import traceback
from pathlib import Path

from PyQt6.QtCore import (
    QEasingCurve,
    QFileInfo,
    QMimeData,
    QPoint,
    QPropertyAnimation,
    Qt,
    QTimer,
    QUrl,
)
from PyQt6.QtGui import (
    QAction,
    QCursor,
    QDrag,
    QDragEnterEvent,
    QDropEvent,
    QIcon,
    QKeyEvent,
    QKeySequence,
    QShortcut,
)
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QComboBox,
    QDialog,
    QFileDialog,
    QFileIconProvider,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

DEFAULT_CONFIG = {
    "theme": "auto",  # "auto" | "light" | "dark"
    "hover_delay_ms": 2000,
    "drag_hover_delay_ms": 300,
    "hot_corner_size_px": 6,
    "drawer_width": 350,
    "drawer_height": 450,
    "anim_duration_ms": 140,
    "watch_dirs": ["~/Desktop"],
    "filters": {
        "Tümü": [],
        "Belgeler": [".pdf", ".doc", ".docx", ".odt", ".txt", ".md", ".xls", ".xlsx", ".csv", ".ppt", ".pptx"],
        "Müzik": [".mp3", ".flac", ".wav", ".ogg", ".m4a", ".aac"],
        "Kısayollar": [".desktop", ".lnk", ".url", ".webloc", ".app"],
    },
}

CONFIG_PATH = Path.home() / ".config" / "yinegelos" / "desktop_drawer.json"

GNOME_LIGHT_QSS = """
QWidget#DrawerRoot {
    background-color: #f6f5f4;
    color: #241f31;
    border: 1px solid #dcdad5;
    border-top-right-radius: 14px;
    border-bottom-right-radius: 14px;
}
QLabel#DrawerTitle {
    font-size: 14px;
    font-weight: 700;
    color: #241f31;
    padding: 2px 4px;
}
QLabel#HintLabel {
    color: #6f6c78;
    font-size: 11px;
}
QPushButton {
    background-color: #ffffff;
    color: #241f31;
    border: 1px solid #deddda;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #ebebea;
}
QPushButton:checked {
    background-color: #3584e4;
    color: #ffffff;
    border: 1px solid #2b74d1;
    font-weight: 600;
}
QPushButton#CloseBtn {
    padding: 0px;
    font-size: 15px;
    font-weight: 700;
}
QPushButton#CloseBtn:hover {
    background-color: #e01b24;
    color: #ffffff;
    border: 1px solid #e01b24;
}
QListWidget {
    background-color: #ffffff;
    color: #241f31;
    border: 1px solid #e1dfdb;
    border-radius: 10px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 7px 8px;
    border-radius: 7px;
    margin: 1px 0px;
}
QListWidget::item:hover {
    background-color: #f1f0ee;
}
QListWidget::item:selected {
    background-color: #dbeafe;
    color: #1d4ed8;
}
QMenu {
    background-color: #ffffff;
    color: #241f31;
    border: 1px solid #dcdad5;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #3584e4;
    color: #ffffff;
}
"""

GNOME_DARK_QSS = """
QWidget#DrawerRoot {
    background-color: #242424;
    color: #ffffff;
    border: 1px solid #3c3c3c;
    border-top-right-radius: 14px;
    border-bottom-right-radius: 14px;
}
QLabel#DrawerTitle {
    font-size: 14px;
    font-weight: 700;
    color: #ffffff;
    padding: 2px 4px;
}
QLabel#HintLabel {
    color: #9a9996;
    font-size: 11px;
}
QPushButton {
    background-color: #303030;
    color: #ffffff;
    border: 1px solid #424242;
    border-radius: 8px;
    padding: 5px 10px;
    font-size: 12px;
}
QPushButton:hover {
    background-color: #3b3b3b;
}
QPushButton:checked {
    background-color: #3584e4;
    color: #ffffff;
    border: 1px solid #4a95f0;
    font-weight: 600;
}
QPushButton#CloseBtn {
    padding: 0px;
    font-size: 15px;
    font-weight: 700;
}
QPushButton#CloseBtn:hover {
    background-color: #c01c28;
    color: #ffffff;
    border: 1px solid #c01c28;
}
QListWidget {
    background-color: #1e1e1e;
    color: #f6f5f4;
    border: 1px solid #363636;
    border-radius: 10px;
    padding: 4px;
    outline: none;
}
QListWidget::item {
    padding: 7px 8px;
    border-radius: 7px;
    margin: 1px 0px;
}
QListWidget::item:hover {
    background-color: #2b2b2b;
}
QListWidget::item:selected {
    background-color: #1c3d6e;
    color: #9ec5ff;
}
QMenu {
    background-color: #2d2d2d;
    color: #ffffff;
    border: 1px solid #424242;
    border-radius: 8px;
    padding: 4px;
}
QMenu::item {
    padding: 6px 14px;
    border-radius: 6px;
}
QMenu::item:selected {
    background-color: #3584e4;
    color: #ffffff;
}
"""


def _run_cmd(args: list[str]) -> str:
    try:
        res = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=1.5,
            check=False,
        )
        if res.returncode == 0:
            return res.stdout.strip()
    except Exception:
        pass
    return ""


def detect_system_theme() -> str:
    """Sistemin aktif temasını 'dark' veya 'light' olarak döndürür."""
    system = platform.system().lower()

    if system == "linux":
        scheme = _run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "color-scheme"]).strip("'\"")
        if "dark" in scheme.lower():
            return "dark"
        if "light" in scheme.lower():
            return "light"

        gtk_theme = _run_cmd(["gsettings", "get", "org.gnome.desktop.interface", "gtk-theme"]).strip("'\"")
        if not gtk_theme:
            gtk_theme = _run_cmd(["xfconf-query", "-c", "xsettings", "-p", "/Net/ThemeName"])
        if not gtk_theme:
            gtk_theme = os.environ.get("GTK_THEME", "")

        if "dark" in gtk_theme.lower():
            return "dark"
        if gtk_theme:
            return "light"

    elif system == "windows":
        try:
            import winreg  # type: ignore[import-not-found]

            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
            )
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            winreg.CloseKey(key)
            return "light" if int(val) != 0 else "dark"
        except Exception:
            pass

    elif system == "darwin":
        style = _run_cmd(["defaults", "read", "-g", "AppleInterfaceStyle"])
        if "dark" in style.lower():
            return "dark"
        return "light"

    return "light"


def resolve_theme(cfg_theme: str) -> str:
    mode = (cfg_theme or "auto").strip().lower()
    if mode in ("light", "dark"):
        return mode
    return detect_system_theme()


def load_config() -> dict:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if not CONFIG_PATH.exists():
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, indent=2, ensure_ascii=False), encoding="utf-8")
        return json.loads(json.dumps(DEFAULT_CONFIG))
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        merged = json.loads(json.dumps(DEFAULT_CONFIG))
        merged.update(data)
        if "filters" in data and isinstance(data["filters"], dict):
            merged["filters"] = data["filters"]
        return merged
    except Exception:
        return json.loads(json.dumps(DEFAULT_CONFIG))


def save_config(cfg: dict) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def open_path(target: Path) -> None:
    system = platform.system().lower()
    if system == "windows":
        os.startfile(str(target))  # type: ignore[attr-defined]
    elif system == "darwin":
        subprocess.Popen(["open", str(target)])
    else:
        subprocess.Popen(["xdg-open", str(target)])


def _unique_dest(dest: Path) -> Path:
    if not dest.exists():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    parent = dest.parent
    counter = 1
    while True:
        candidate = parent / f"{stem}_kopya{counter}{suffix}"
        if not candidate.exists():
            return candidate
        counter += 1


def copy_entry_safely(src: Path, dest_dir: Path) -> None:
    if not src.exists():
        return
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = _unique_dest(dest_dir / src.name)
    if src.resolve() == dest.resolve():
        return
    if src.is_dir():
        shutil.copytree(src, dest)
    else:
        shutil.copy2(src, dest)


def remove_entry_safely(target: Path) -> None:
    if not target.exists() and not target.is_symlink():
        return
    if target.is_symlink() or target.is_file():
        target.unlink(missing_ok=True)
    elif target.is_dir():
        shutil.rmtree(target, ignore_errors=True)


def mv_in_background(src: Path, dest: Path, on_done=None) -> None:
    """Sistemin 'mv' komutunu arayüzü kilitlemeden arka planda çalıştırır."""
    if not src.exists() or dest.exists() or src.resolve() == dest.resolve():
        if on_done:
            QTimer.singleShot(0, on_done)
        return

    dest.parent.mkdir(parents=True, exist_ok=True)

    if platform.system().lower() == "windows":
        try:
            shutil.move(str(src), str(dest))
        except Exception as err:
            print(f"Taşıma hatası ({src} -> {dest}): {err}", file=sys.stderr, flush=True)
        if on_done:
            on_done()
        return

    proc = subprocess.Popen(
        ["mv", "-n", str(src), str(dest)],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )

    def _watch():
        ret = proc.poll()
        if ret is None:
            QTimer.singleShot(80, _watch)
            return
        if ret != 0:
            err = (proc.stderr.read() if proc.stderr else "").strip()
            print(f"mv hatası ({src} -> {dest}): {err}", file=sys.stderr, flush=True)
        if on_done:
            on_done()

    QTimer.singleShot(80, _watch)


class DrawerFileList(QListWidget):
    """Çekmecedeki öğeleri dışarı sürüklemeyi ve dışarıdan bırakılan öğeleri yönetmeyi sağlar."""

    def __init__(self, on_drag_finished=None, on_drag_state_change=None, parent=None):
        super().__init__(parent)
        self.on_drag_finished = on_drag_finished
        self.on_drag_state_change = on_drag_state_change
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.CopyAction)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            if self.on_drag_state_change:
                self.on_drag_state_change(True)
            event.acceptProposedAction()
        else:
            super().dragEnterEvent(event)

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            if self.on_drag_state_change:
                self.on_drag_state_change(True)
            event.acceptProposedAction()
        else:
            super().dragMoveEvent(event)

    def dragLeaveEvent(self, event):
        if self.on_drag_state_change:
            self.on_drag_state_change(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        try:
            parent_drawer = self.window()
            if hasattr(parent_drawer, "handle_external_drop"):
                parent_drawer.handle_external_drop(event)
            else:
                super().dropEvent(event)
        finally:
            if self.on_drag_state_change:
                self.on_drag_state_change(False)

    def startDrag(self, supported_actions: Qt.DropAction):
        selected = self.selectedItems()
        if not selected:
            return

        urls: list[QUrl] = []
        primary_icon = QIcon()
        for item in selected:
            path_str = item.data(Qt.ItemDataRole.UserRole)
            if path_str:
                p = Path(path_str)
                if p.exists():
                    urls.append(QUrl.fromLocalFile(str(p.resolve())))
                    if primary_icon.isNull():
                        primary_icon = item.icon()

        if not urls:
            return

        mime = QMimeData()
        mime.setUrls(urls)

        drag = QDrag(self)
        drag.setMimeData(mime)
        if not primary_icon.isNull():
            pixmap = primary_icon.pixmap(32, 32)
            if not pixmap.isNull():
                drag.setPixmap(pixmap)
                drag.setHotSpot(QPoint(16, 16))

        if self.on_drag_state_change:
            self.on_drag_state_change(True)
        try:
            drag.exec(
                Qt.DropAction.CopyAction | Qt.DropAction.MoveAction,
                Qt.DropAction.CopyAction,
            )
        finally:
            if self.on_drag_state_change:
                self.on_drag_state_change(False)
            if self.on_drag_finished:
                self.on_drag_finished()


class SettingsDialog(QDialog):
    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Masaüstü Çekmecesi Ayarları")
        self.resize(350, 230)
        self.cfg = json.loads(json.dumps(cfg))

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Sistem (Otomatik)", "auto")
        self.theme_combo.addItem("Açık (Light)", "light")
        self.theme_combo.addItem("Koyu (Dark)", "dark")
        current_mode = str(self.cfg.get("theme", "auto")).lower()
        idx = self.theme_combo.findData(current_mode)
        if idx >= 0:
            self.theme_combo.setCurrentIndex(idx)

        self.hover_spin = QSpinBox()
        self.hover_spin.setRange(0, 10000)
        self.hover_spin.setSingleStep(100)
        self.hover_spin.setSuffix(" ms")
        self.hover_spin.setValue(int(self.cfg.get("hover_delay_ms", 2000)))

        self.drag_spin = QSpinBox()
        self.drag_spin.setRange(0, 5000)
        self.drag_spin.setSingleStep(50)
        self.drag_spin.setSuffix(" ms")
        self.drag_spin.setValue(int(self.cfg.get("drag_hover_delay_ms", 300)))

        self.corner_spin = QSpinBox()
        self.corner_spin.setRange(2, 32)
        self.corner_spin.setSuffix(" px")
        self.corner_spin.setValue(int(self.cfg.get("hot_corner_size_px", 6)))

        form.addRow("Tema:", self.theme_combo)
        form.addRow("Köşe bekleme süresi:", self.hover_spin)
        form.addRow("Sürükleme beklemesi:", self.drag_spin)
        form.addRow("Sol üst tetik alanı:", self.corner_spin)
        layout.addLayout(form)

        info = QLabel(f"Config dosyası:\n{CONFIG_PATH}")
        info.setStyleSheet("color: #777; font-size: 11px;")
        layout.addWidget(info)

        btn_row = QHBoxLayout()
        save_btn = QPushButton("Kaydet")
        cancel_btn = QPushButton("İptal")
        save_btn.clicked.connect(self.accept_changes)
        cancel_btn.clicked.connect(self.reject)
        btn_row.addStretch()
        btn_row.addWidget(save_btn)
        btn_row.addWidget(cancel_btn)
        layout.addLayout(btn_row)

    def accept_changes(self):
        self.cfg["theme"] = self.theme_combo.currentData()
        self.cfg["hover_delay_ms"] = self.hover_spin.value()
        self.cfg["drag_hover_delay_ms"] = self.drag_spin.value()
        self.cfg["hot_corner_size_px"] = self.corner_spin.value()
        save_config(self.cfg)
        self.accept()


class DesktopDrawer(QMainWindow):
    def __init__(self):
        super().__init__()
        self.cfg = load_config()
        self.active_filter = "Tümü"
        self.current_theme = ""
        self.is_open = False
        self.pinned = False
        self.dragging_out = False
        self.dragging_in = False
        self.drop_grace_until = 0.0
        self.clipboard_paths: list[Path] = []
        self.clipboard_cut: bool = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAcceptDrops(True)

        w = int(self.cfg.get("drawer_width", 350))
        h = int(self.cfg.get("drawer_height", 450))
        self.resize(w, h)
        self.move(-w, 0)

        self.icon_provider = QFileIconProvider()
        self._build_ui()
        self.apply_theme(force=True)

        self.esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.esc_shortcut.activated.connect(self.on_escape_pressed)

        self.anim = QPropertyAnimation(self, b"pos")
        self.anim.setDuration(int(self.cfg.get("anim_duration_ms", 140)))
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.finished.connect(self._on_anim_finished)

        self.hover_timer = QTimer(self)
        self.hover_timer.setSingleShot(True)
        self.hover_timer.timeout.connect(self.open_drawer)

        self.poll_timer = QTimer(self)
        self.poll_timer.timeout.connect(self.check_hot_corner)
        self.poll_timer.start(120)

        self.theme_timer = QTimer(self)
        self.theme_timer.timeout.connect(self.apply_theme)
        self.theme_timer.start(5000)

        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.setInterval(350)
        self.hide_timer.timeout.connect(self.maybe_close_drawer)

        self.refresh_items()

    def _primary_target_dir(self) -> Path:
        dirs = self.cfg.get("watch_dirs", ["~/Desktop"])
        first = dirs[0] if dirs else "~/Desktop"
        target = Path(os.path.expanduser(first))
        target.mkdir(parents=True, exist_ok=True)
        return target

    def apply_theme(self, force: bool = False):
        target = resolve_theme(str(self.cfg.get("theme", "auto")))
        if not force and target == self.current_theme:
            return
        self.current_theme = target
        self.setStyleSheet(GNOME_DARK_QSS if target == "dark" else GNOME_LIGHT_QSS)

    def _build_ui(self):
        central = QWidget()
        central.setObjectName("DrawerRoot")
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        main_layout.setContentsMargins(12, 12, 12, 12)
        main_layout.setSpacing(8)

        top_bar = QHBoxLayout()
        title = QLabel("Çekmece")
        title.setObjectName("DrawerTitle")
        top_bar.addWidget(title)
        top_bar.addStretch()

        self.pin_btn = QPushButton("Sabitle")
        self.pin_btn.setCheckable(True)
        self.pin_btn.clicked.connect(self.toggle_pin)

        settings_btn = QPushButton("Ayarlar")
        settings_btn.clicked.connect(self.open_settings)

        close_btn = QPushButton("×")
        close_btn.setObjectName("CloseBtn")
        close_btn.setFixedSize(30, 30)
        close_btn.setToolTip("Kapat (Esc)")
        close_btn.clicked.connect(self.close_drawer)

        top_bar.addWidget(self.pin_btn)
        top_bar.addWidget(settings_btn)
        top_bar.addWidget(close_btn)
        main_layout.addLayout(top_bar)

        self.filter_layout = QHBoxLayout()
        self.filter_layout.setSpacing(5)
        self.filter_buttons = {}
        for name in self.cfg.get("filters", {}).keys():
            btn = QPushButton(name)
            btn.setCheckable(True)
            btn.setChecked(name == self.active_filter)
            btn.clicked.connect(lambda checked, n=name: self.set_filter(n))
            self.filter_layout.addWidget(btn)
            self.filter_buttons[name] = btn
        main_layout.addLayout(self.filter_layout)

        self.list_widget = DrawerFileList(
            on_drag_finished=self.refresh_items,
            on_drag_state_change=self._set_dragging_out,
            parent=self,
        )
        self.list_widget.itemDoubleClicked.connect(self.on_item_activated)
        self.list_widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.list_widget.customContextMenuRequested.connect(self.on_context_menu)
        main_layout.addWidget(self.list_widget)

        hint = QLabel("İçeri bırak/kes-yapıştır arka planda mv ile çalışır.")
        hint.setObjectName("HintLabel")
        main_layout.addWidget(hint)

    def _is_any_drag_active(self) -> bool:
        mouse_down = bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)
        grace_active = time.monotonic() < self.drop_grace_until
        return self.dragging_out or self.dragging_in or mouse_down or grace_active

    def _set_dragging_out(self, active: bool):
        self.dragging_out = active
        if active:
            self.drop_grace_until = time.monotonic() + 1.5
            self.hide_timer.stop()
        else:
            self.drop_grace_until = time.monotonic() + 1.0

    def _set_dragging_in(self, active: bool):
        self.dragging_in = active
        if active:
            self.drop_grace_until = time.monotonic() + 1.5
            self.hide_timer.stop()
        else:
            self.drop_grace_until = time.monotonic() + 1.0

    def _on_anim_finished(self):
        if not self.is_open:
            self.hide()

    def on_escape_pressed(self):
        if self.is_open:
            self.close_drawer()

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() == Qt.Key.Key_Escape and self.is_open:
            self.close_drawer()
            event.accept()
            return
        super().keyPressEvent(event)

    def check_hot_corner(self):
        pos: QPoint = QCursor.pos()
        screen = QApplication.primaryScreen()
        if not screen:
            return
        geo = screen.geometry()
        hot_px = int(self.cfg.get("hot_corner_size_px", 6))

        in_corner = (
            geo.x() <= pos.x() <= geo.x() + hot_px
            and geo.y() <= pos.y() <= geo.y() + hot_px
        )

        if in_corner and not self.is_open:
            if not self.hover_timer.isActive():
                dragging = bool(QApplication.mouseButtons() & Qt.MouseButton.LeftButton)
                delay = (
                    int(self.cfg.get("drag_hover_delay_ms", 300))
                    if dragging
                    else int(self.cfg.get("hover_delay_ms", 2000))
                )
                self.hover_timer.start(delay)
        elif not in_corner and not self.is_open:
            if self.hover_timer.isActive():
                self.hover_timer.stop()

        if self.hide_timer.isActive():
            self.hide_timer.stop()

    def open_drawer(self):
        if self.is_open:
            return
        self.apply_theme()
        self.refresh_items()
        screen = QApplication.primaryScreen()
        top_y = screen.geometry().y() if screen else 0
        left_x = screen.geometry().x() if screen else 0

        self.show()
        self.raise_()
        self.activateWindow()
        self.setFocus()
        self.anim.stop()
        self.anim.setStartValue(QPoint(-self.width(), top_y))
        self.anim.setEndValue(QPoint(left_x, top_y))
        self.anim.start()
        self.is_open = True

    def close_drawer(self):
        if not self.is_open:
            return
        self.hide_timer.stop()
        screen = QApplication.primaryScreen()
        top_y = screen.geometry().y() if screen else 0

        self.anim.stop()
        self.anim.setStartValue(self.pos())
        self.anim.setEndValue(QPoint(-self.width(), top_y))
        self.anim.start()
        self.is_open = False

    def maybe_close_drawer(self):
        return

    def toggle_pin(self, checked: bool):
        self.pinned = checked

    def set_filter(self, name: str):
        self.active_filter = name
        for key, btn in self.filter_buttons.items():
            btn.setChecked(key == name)
        self.refresh_items()

    def refresh_items(self):
        self.list_widget.clear()
        exts = [e.lower() for e in self.cfg.get("filters", {}).get(self.active_filter, [])]
        watch_dirs = [Path(os.path.expanduser(d)) for d in self.cfg.get("watch_dirs", ["~/Desktop"])]

        for folder in watch_dirs:
            if not folder.exists() or not folder.is_dir():
                continue
            for entry in sorted(folder.iterdir(), key=lambda p: p.name.lower()):
                if entry.name.startswith("."):
                    continue
                if self.active_filter != "Tümü":
                    if entry.is_dir() and self.active_filter != "Kısayollar":
                        continue
                    if entry.is_file() and entry.suffix.lower() not in exts:
                        continue

                icon: QIcon = self.icon_provider.icon(QFileInfo(str(entry)))
                item = QListWidgetItem(icon, entry.name)
                item.setData(Qt.ItemDataRole.UserRole, str(entry))
                item.setToolTip(str(entry))
                self.list_widget.addItem(item)

    def _selected_paths(self) -> list[Path]:
        paths: list[Path] = []
        for item in self.list_widget.selectedItems():
            p_str = item.data(Qt.ItemDataRole.UserRole)
            if p_str:
                p = Path(p_str)
                if p.exists():
                    paths.append(p)
        return paths

    def _sync_system_clipboard_urls(self, paths: list[Path]):
        cb = QApplication.clipboard()
        if not cb:
            return
        mime = QMimeData()
        mime.setUrls([QUrl.fromLocalFile(str(p.resolve())) for p in paths])
        cb.setMimeData(mime)

    def action_cut_selected(self):
        paths = self._selected_paths()
        if not paths:
            return
        self.clipboard_paths = paths
        self.clipboard_cut = True
        self._sync_system_clipboard_urls(paths)

    def action_copy_selected(self):
        paths = self._selected_paths()
        if not paths:
            return
        self.clipboard_paths = paths
        self.clipboard_cut = False
        self._sync_system_clipboard_urls(paths)

    def _paths_to_paste(self) -> list[Path]:
        if self.clipboard_paths:
            return [p for p in self.clipboard_paths if p.exists()]
        cb = QApplication.clipboard()
        if cb and cb.mimeData() and cb.mimeData().hasUrls():
            urls = cb.mimeData().urls()
            return [Path(u.toLocalFile()) for u in urls if u.isLocalFile() and Path(u.toLocalFile()).exists()]
        return []

    def action_paste_into_drawer(self):
        sources = self._paths_to_paste()
        if not sources:
            return
        target_dir = self._primary_target_dir()
        for src in sources:
            dest = _unique_dest(target_dir / src.name)
            if self.clipboard_cut:
                mv_in_background(src, dest, on_done=self.refresh_items)
            else:
                copy_entry_safely(src, target_dir)
                self.refresh_items()
        if self.clipboard_cut:
            self.clipboard_paths.clear()
            self.clipboard_cut = False

    def action_add_files(self):
        was_pinned = self.pinned
        self.pinned = True
        try:
            start_dir = str(self._primary_target_dir())
            files, _ = QFileDialog.getOpenFileNames(
                self,
                "Çekmeceye Dosya Ekle",
                start_dir,
            )
            if not files:
                return
            target_dir = self._primary_target_dir()
            for f in files:
                src = Path(f)
                if src.exists():
                    copy_entry_safely(src, target_dir)
            self.refresh_items()
        finally:
            self.pinned = was_pinned

    def action_delete_selected(self):
        paths = self._selected_paths()
        if not paths:
            return
        for p in paths:
            remove_entry_safely(p)
        self.refresh_items()

    def on_item_activated(self, item: QListWidgetItem):
        path_str = item.data(Qt.ItemDataRole.UserRole)
        if path_str:
            open_path(Path(path_str))

    def on_context_menu(self, pos: QPoint):
        item = self.list_widget.itemAt(pos)
        if item and not item.isSelected():
            self.list_widget.clearSelection()
            item.setSelected(True)

        has_selection = bool(self._selected_paths())
        has_paste_items = bool(self._paths_to_paste())

        menu = QMenu(self)

        act_open = QAction("Aç", self)
        act_open.setEnabled(has_selection)
        if item:
            path_str = item.data(Qt.ItemDataRole.UserRole)
            if path_str:
                act_open.triggered.connect(lambda: open_path(Path(path_str)))
        menu.addAction(act_open)

        menu.addSeparator()

        act_cut = QAction("Kes", self)
        act_cut.setEnabled(has_selection)
        act_cut.triggered.connect(self.action_cut_selected)
        menu.addAction(act_cut)

        act_copy = QAction("Kopyala", self)
        act_copy.setEnabled(has_selection)
        act_copy.triggered.connect(self.action_copy_selected)
        menu.addAction(act_copy)

        act_paste = QAction("Yapıştır", self)
        act_paste.setEnabled(has_paste_items)
        act_paste.triggered.connect(self.action_paste_into_drawer)
        menu.addAction(act_paste)

        menu.addSeparator()

        act_add = QAction("Ekle", self)
        act_add.triggered.connect(self.action_add_files)
        menu.addAction(act_add)

        act_delete = QAction("Sil", self)
        act_delete.setEnabled(has_selection)
        act_delete.triggered.connect(self.action_delete_selected)
        menu.addAction(act_delete)

        menu.exec(self.list_widget.mapToGlobal(pos))

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            self._set_dragging_in(True)
            event.acceptProposedAction()

    def dragMoveEvent(self, event):
        if event.mimeData().hasUrls():
            self._set_dragging_in(True)
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self._set_dragging_in(False)
        super().dragLeaveEvent(event)

    def handle_external_drop(self, event: QDropEvent):
        try:
            target_dir = self._primary_target_dir()
            for url in event.mimeData().urls():
                src = Path(url.toLocalFile())
                if src.exists():
                    dest = _unique_dest(target_dir / src.name)
                    mv_in_background(src, dest, on_done=self.refresh_items)
            event.acceptProposedAction()
        finally:
            self._set_dragging_in(False)

    def dropEvent(self, event: QDropEvent):
        self.handle_external_drop(event)

    def open_settings(self):
        was_pinned = self.pinned
        self.pinned = True
        dlg = SettingsDialog(self.cfg, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.cfg = load_config()
            self.apply_theme(force=True)
        self.pinned = was_pinned


def main():
    try:
        app = QApplication(sys.argv)
        app.setQuitOnLastWindowClosed(False)
        drawer = DesktopDrawer()
        sys.exit(app.exec())
    except Exception as e:
        print(f"HATA: {e}", file=sys.stderr, flush=True)
        traceback.print_exc(file=sys.stderr)
        sys.stderr.flush()
        sys.exit(1)


if __name__ == "__main__":
    main()