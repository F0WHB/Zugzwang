"""
ZUGZWANG - Keyboard Shortcut Help Dialog
Displays all global shortcuts in a premium macOS-style modal.
"""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QPushButton, QVBoxLayout, QWidget, QScrollArea
)
from .theme import Theme


_SHORTCUTS = {
    "Navigation": [
        ("Ctrl+1", "Dashboard"),
        ("Ctrl+2", "Search"),
        ("Ctrl+3", "Results"),
        ("Ctrl+4", "Letters"),
        ("Alt+1…9", "Switch profile in Letters"),
        ("Ctrl+5", "Monitor"),
        ("Ctrl+6", "Send Messages"),
        ("Ctrl+7", "Settings"),
        ("Ctrl+8", "Logs"),
        ("Ctrl+,", "Settings (quick)"),
    ],
    "Actions": [
        ("Ctrl+N", "Open search and focus the query"),
        ("Ctrl+E", "Export results"),
        ("Ctrl+R", "Re-run last search"),
        ("Esc", "Stop active job"),
    ],
    "Search": [
        ("Ctrl+F", "Focus search bar"),
        ("?", "Show this help dialog"),
    ],
}


class ShortcutHelpDialog(QDialog):
    """Premium macOS-style keyboard shortcuts help modal."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedWidth(480)
        self._drag_pos = None

        container = QFrame(self)
        container.setObjectName("ShortcutContainer")
        container.setStyleSheet(f"""
            QFrame#ShortcutContainer {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 16px;
            }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.addWidget(container)

        layout = QVBoxLayout(container)
        layout.setContentsMargins(28, 28, 28, 24)
        layout.setSpacing(0)

        # Title
        title = QLabel("Keyboard Shortcuts")
        title.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 22px; font-weight: 700; background: transparent; border: none;"
        )
        layout.addWidget(title)
        layout.addSpacing(20)

        # Sections
        for idx, (section, items) in enumerate(_SHORTCUTS.items()):
            if idx > 0:
                div = QFrame()
                div.setFixedHeight(1)
                div.setStyleSheet(f"background: {Theme.BORDER_LIGHT}; border: none;")
                layout.addWidget(div)
                layout.addSpacing(14)

            sec_lbl = QLabel(section.upper())
            sec_lbl.setStyleSheet(
                f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; "
                "font-size: 10px; font-weight: 600; letter-spacing: 1.5px; "
                "background: transparent; border: none;"
            )
            layout.addWidget(sec_lbl)
            layout.addSpacing(8)

            grid = QGridLayout()
            grid.setSpacing(8)
            grid.setColumnStretch(2, 1)
            for row_i, (key, desc) in enumerate(items):
                key_pill = QLabel(key)
                key_pill.setFixedHeight(24)
                key_pill.setStyleSheet(f"""
                    QLabel {{
                        background: {Theme.ACCENT_SOFT};
                        border: 1px solid {Theme.ACCENT_BORDER};
                        border-radius: 6px;
                        color: {Theme.ACCENT_ACTIVE_TEXT}; font-family: 'Menlo', 'Menlo', monospace;
                        font-size: 12px; font-weight: 600;
                        padding: 0 8px;
                    }}
                """)
                key_pill.setAlignment(Qt.AlignCenter)
                desc_lbl = QLabel(desc)
                desc_lbl.setStyleSheet(
                    f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
                    "font-size: 13px; background: transparent; border: none;"
                )
                grid.addWidget(key_pill, row_i, 0, Qt.AlignLeft)
                grid.addWidget(desc_lbl, row_i, 1, Qt.AlignLeft)
            layout.addLayout(grid)
            layout.addSpacing(14)

        # Close button
        close_btn = QPushButton("CLOSE")
        close_btn.setFixedHeight(36)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(Theme.zugzwang_button(radius=8))
        close_btn.clicked.connect(self.accept)
        layout.addWidget(close_btn)

        self.adjustSize()

        if parent:
            center = parent.geometry().center()
            self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.accept()
        else:
            super().keyPressEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()
            event.accept()

    def mouseMoveEvent(self, event):
        if event.buttons() == Qt.LeftButton and self._drag_pos is not None:
            self.move(event.globalPos() - self._drag_pos)
            event.accept()

# 1.5.3
