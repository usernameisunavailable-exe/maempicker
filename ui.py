import os
import sys
from PySide6.QtCore import Qt, QSize, QTimer
from PySide6.QtGui import QImageReader, QPainter, QPainterPath, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

COL_WIDTH = 176
IMG_WIDTH = 164
MAX_TILE_HEIGHT = 340
TILE_RADIUS = 6
COL_GAP = 8

DEFAULT_STYLE = {
    "window": {
        "bg": "#222222",
        "radius": "14px",
        "border": "1px solid",
        "border-color": "#333333",
    },
    "search": {
        "bg": "#666666",
        "focus-bg": "#707070",
        "color": "#f0f0f0",
        "border": "none",
        "radius": "8px",
        "padding": "10px 14px",
        "font-size": "16px",
    },
    "grid": {
        "bg": "#555555",
        "color": "#f0f0f0",
        "border": "none",
        "radius": "8px",
        "padding": "8px",
        "outline": "0",
    },
    "item": {
        "radius": "8px",
        "padding": "4px",
        "hover-bg": "#6a6a6a",
        "selected-bg": "#7a7a7a",
        "selected-border": "2px solid",
        "selected-border-color": "#d0d0d0",
    },
}


class MemeTile(QLabel):
    def __init__(self, path, pixmap, on_click):
        super().__init__()
        self.path = path
        self._on_click = on_click

        self.setObjectName("memeTile")
        self.setProperty("selected", False)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setToolTip(os.path.basename(path))
        self.setFixedWidth(COL_WIDTH)

        if pixmap is not None:
            self.setPixmap(pixmap)
        else:
            self.setText(f"🎬\n{os.path.basename(path)}")
            self.setWordWrap(True)
            self.setMinimumHeight(80)

    def set_selected(self, selected):
        self.setProperty("selected", selected)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click(self.path)


class MemePickerWindow(QWidget):
    def __init__(self, all_memes, search_fn, on_select, style=None):
        super().__init__()
        self.all_memes = all_memes
        self.search_fn = search_fn
        self.on_select = on_select
        self._pixmap_cache = {}
        self._current_paths = []
        self._columns = 3
        self._tiles = []
        self._selected_index = -1
        self._picked = False

        self.setWindowTitle("maempicker")
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setFixedSize(620, 480)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        container = QFrame()
        container.setObjectName("container")
        outer.addWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(14)

        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("search")
        self.search_input.textChanged.connect(self._on_search_changed)
        self.search_input.returnPressed.connect(self._pick_selected)
        layout.addWidget(self.search_input)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("gridScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout.addWidget(self.scroll)

        self._apply_style(style)
        self._populate(self.all_memes)
        self._center_on_screen()
        self.search_input.setFocus()
        QTimer.singleShot(50, self._unlock_size)

    def _apply_style(self, user_style):
        merged = {
            section: {**defaults, **(user_style or {}).get(section, {})}
            for section, defaults in DEFAULT_STYLE.items()
        }

        qss = """
            #container {
                background-color: @window.bg@;
                border-radius: @window.radius@;
                border: @window.border@ @window.border-color@;
            }
            QLineEdit {
                background-color: @search.bg@;
                color: @search.color@;
                border: @search.border@;
                border-radius: @search.radius@;
                padding: @search.padding@;
                font-size: @search.font-size@;
            }
            QLineEdit:focus {
                background-color: @search.focus-bg@;
            }
            #gridScroll {
                background-color: @grid.bg@;
                border: @grid.border@;
                border-radius: @grid.radius@;
                padding: @grid.padding@;
                outline: @grid.outline@;
            }
            #gridContent {
                background-color: transparent;
            }
            #memeTile {
                background-color: transparent; color: @grid.color@;
                border-radius: @item.radius@;
                padding: @item.padding@;
                border: 2px solid transparent;
            }
            #memeTile:hover {
                background-color: @item.hover-bg@;
            }
            #memeTile[selected="true"] {
                background-color: @item.selected-bg@;
                border: @item.selected-border@ @item.selected-border-color@;
            }
        """

        for section, values in merged.items():
            for key, val in values.items():
                qss = qss.replace(f"@{section}.{key}@", str(val))

        self.setStyleSheet(qss)

    def _unlock_size(self):
        self.setMinimumSize(300, 250)
        self.setMaximumSize(16777215, 16777215)

    def _center_on_screen(self):
        screen = QApplication.primaryScreen()
        if screen:
            geo = screen.availableGeometry()
            self.move(
                geo.center().x() - self.width() // 2,
                geo.center().y() - self.height() // 2,
            )

    def _calc_columns(self):
        avail = self.scroll.viewport().width()
        if avail <= 100:
            avail = self.width() - 48
        return max(1, (avail + COL_GAP) // (COL_WIDTH + COL_GAP))

    def _get_pixmap(self, path):
        if path in self._pixmap_cache:
            return self._pixmap_cache[path]

        reader = QImageReader(path)
        reader.setAutoTransform(True)
        size = reader.size()
        if size.isValid() and size.width() > 0:
            target_h = int(size.height() * (IMG_WIDTH / size.width()))
            if target_h > MAX_TILE_HEIGHT:
                scaled = size.scaled(
                    IMG_WIDTH, MAX_TILE_HEIGHT, Qt.AspectRatioMode.KeepAspectRatio
                )
            else:
                scaled = QSize(IMG_WIDTH, max(1, target_h))
            reader.setScaledSize(scaled)

        image = reader.read()
        if image.isNull():
            self._pixmap_cache[path] = None
            return None

        raw = QPixmap.fromImage(image)
        rounded = QPixmap(raw.size())
        rounded.fill(Qt.GlobalColor.transparent)

        painter = QPainter(rounded)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        clip = QPainterPath()
        clip.addRoundedRect(0, 0, raw.width(), raw.height(), TILE_RADIUS, TILE_RADIUS)
        painter.setClipPath(clip)
        painter.drawPixmap(0, 0, raw)
        painter.end()

        self._pixmap_cache[path] = rounded
        return rounded

    def _populate(self, paths):
        self._current_paths = paths
        self._columns = self._calc_columns()

        content = QWidget()
        content.setObjectName("gridContent")

        columns_layout = QHBoxLayout(content)
        columns_layout.setContentsMargins(0, 0, 0, 0)
        columns_layout.setSpacing(COL_GAP)
        columns_layout.setAlignment(
            Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignHCenter
        )

        col_layouts = []
        col_heights = [0] * self._columns
        for _ in range(self._columns):
            col = QVBoxLayout()
            col.setContentsMargins(0, 0, 0, 0)
            col.setSpacing(COL_GAP)
            col.setAlignment(Qt.AlignmentFlag.AlignTop)
            columns_layout.addLayout(col)
            col_layouts.append(col)

        self._tiles = []
        self._selected_index = -1

        for path in paths:
            pixmap = self._get_pixmap(path)
            tile = MemeTile(path, pixmap, self._pick_path)

            shortest = col_heights.index(min(col_heights))
            col_layouts[shortest].addWidget(tile)
            col_heights[shortest] += (pixmap.height() if pixmap else 80) + 16
            self._tiles.append(tile)

        for col in col_layouts:
            col.addStretch()

        self.scroll.setWidget(content)
        if self._tiles:
            self._select(0)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        new_cols = self._calc_columns()
        if new_cols != self._columns and self._current_paths:
            self._populate(self._current_paths)

    def _select(self, index):
        if not self._tiles:
            return
        if 0 <= self._selected_index < len(self._tiles):
            self._tiles[self._selected_index].set_selected(False)
        self._selected_index = max(0, min(index, len(self._tiles) - 1))
        tile = self._tiles[self._selected_index]
        tile.set_selected(True)
        self.scroll.ensureWidgetVisible(tile)

    def _on_search_changed(self, text):
        query = text.strip()
        matches = self.search_fn(query) if query else self.all_memes
        self._populate(matches)

    def _pick_selected(self):
        if 0 <= self._selected_index < len(self._tiles):
            self._pick_path(self._tiles[self._selected_index].path)

    def _pick_path(self, path):
        if self._picked:
            return
        self._picked = True
        self.on_select(path)
        self.close()

    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Escape:
            self.close()
        elif key == Qt.Key.Key_Down:
            self._select(self._selected_index + 1)
        elif key == Qt.Key.Key_Up:
            self._select(self._selected_index - 1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self._pick_selected()
        else:
            super().keyPressEvent(event)


def run_gui(all_memes, search_fn, on_select, style=None):
    app = QApplication(sys.argv)
    app.setApplicationName("maempicker")
    app.setDesktopFileName("maempicker")
    window = MemePickerWindow(all_memes, search_fn, on_select, style)
    window.show()
    app.exec()


if __name__ == "__main__":
    dummy = ["cat.png", "doge.gif", "bruh.mp4"]
    run_gui(
        dummy,
        lambda q: [m for m in dummy if q.lower() in m.lower()],
        lambda p: print("Picked:", p),
    )

