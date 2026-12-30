"""
ZUGZWANG - Settings Page
Single continuous scrollable settings workspace with sticky section anchor navigation,
8/4 desktop grid (main preferences + system status rail), and conditional sticky save bar.
"""

from __future__ import annotations
import os
import re
import shutil
import zipfile
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QDoubleValidator, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QBoxLayout, QFileDialog, QFrame, QGridLayout, QHBoxLayout, QLabel,
    QPushButton as _QPBtn, QScrollArea, QSizePolicy, QStyleFactory,
    QVBoxLayout, QWidget,
)

from qfluentwidgets import FluentIcon, IconWidget, LineEdit, TextEdit
from .components import MacComboBox, MacSwitch, ZugzwangDialog
from .theme import Theme
from .toast_system import ToastNotification as InfoBar

from ..core.config import (
    APP_BUILD, APP_VERSION, config_manager, get_app_data_dir, get_memory_db_path,
)
from ..core.i18n import SUPPORTED_LANGUAGES, get_language, tr
from ..core.security import LicenseManager
from ..services.browser_installer import is_chromium_installed
from ..services.orchestrator import orchestrator


_PROXY_RE = re.compile(r"^(https?|socks5)://", re.IGNORECASE)


class SettingsPage(QWidget):
    """Single-page scrollable settings workspace with anchor links and status rail."""

    _DESKTOP_BREAKPOINT = 960
    _PHONE_BREAKPOINT = 620

    def __init__(self):
        super().__init__()
        self._dirty = False
        self._cache_cleanup_in_progress = False
        self._language = get_language(config_manager.settings.app_language)
        self._original_state: dict = {}
        self._pending_update = None

        self._anchor_widgets: list[QWidget] = []
        self._anchor_btns: list[_QPBtn] = []
        self._responsive_rows: list[QBoxLayout] = []
        self._rail_in_mobile_slot = False

        self._build_ui()
        self._load_values()
        self._connect_change_tracking()
        self._update_deep_scan_state()
        config_manager.cache_cleanup_finished.connect(self._on_cache_cleanup_finished)

    # ── Shared Styling & Layout Builders ─────────────────────────────────────

    def _style_combo(self, combo: QWidget) -> None:
        Theme.bind(combo, lambda: f"""
            QComboBox {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 500;
                padding: 0 10px;
            }}
            QComboBox:hover {{ border-color: {Theme.BORDER_STRONG}; background: {Theme.BG_SURFACE_2}; }}
            QComboBox:focus {{ border: 1px solid {Theme.ACCENT_PRIMARY}; }}
        """)

    def _style_input(self, widget: QWidget) -> None:
        if hasattr(widget, "setCustomFocusedBorderColor"):
            widget.setCustomFocusedBorderColor(QColor(0, 0, 0, 0), QColor(0, 0, 0, 0))
        Theme.bind(widget, lambda: f"""
            LineEdit, QLineEdit, TextEdit, QTextEdit {{
                background-color: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding: 6px 10px;
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 500;
            }}
            LineEdit:focus, QLineEdit:focus, TextEdit:focus, QTextEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                background-color: {Theme.BG_INPUT};
            }}
            LineEdit:disabled, QLineEdit:disabled, TextEdit:disabled, QTextEdit:disabled {{
                background-color: {Theme.BG_SURFACE_2};
                border-color: {Theme.BORDER_LIGHT};
                color: {Theme.TEXT_TERTIARY};
            }}
        """)

    def _style_secondary_btn(self, btn: _QPBtn, height: int = 34) -> None:
        btn.setFixedHeight(height)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyle(QStyleFactory.create("Fusion"))
        Theme.bind(btn, lambda: f"""
            QPushButton {{
                background-color: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BTN_SEC_BORDER};
                border-radius: 8px;
                color: {Theme.BTN_SEC_TEXT};
                font-family: 'Google Sans', sans-serif;
                font-size: 12px;
                font-weight: 600;
                padding: 0 14px;
            }}
            QPushButton:hover {{
                background-color: {Theme.BTN_SEC_HOVER};
                border-color: {Theme.BORDER_STRONG};
                color: {Theme.TEXT_PRIMARY};
            }}
            QPushButton:disabled {{
                color: {Theme.TEXT_TERTIARY};
                border-color: {Theme.BORDER_LIGHT};
            }}
        """)

    def _semantic_action_card(
        self,
        object_name: str,
        icon: FluentIcon,
        kind: str,
        title: str,
        desc: str,
        buttons: list[tuple[_QPBtn, str]],
    ) -> tuple[QFrame, QLabel, QLabel]:
        """Build a unified semantic banner card (amber/green/red) with matching button styling."""
        card = QFrame()
        card.setObjectName(object_name)
        hl = QHBoxLayout(card)
        hl.setContentsMargins(16, 13, 16, 13)
        hl.setSpacing(12)

        ic = IconWidget(icon)
        ic.setFixedSize(18, 18)
        hl.addWidget(ic)

        txt = QVBoxLayout()
        txt.setContentsMargins(0, 0, 0, 0)
        txt.setSpacing(2)
        t_lbl = QLabel(title)
        d_lbl = QLabel(desc)
        d_lbl.setWordWrap(True)
        txt.addWidget(t_lbl)
        txt.addWidget(d_lbl)
        hl.addLayout(txt, 1)

        def _tokens():
            dark = Theme.is_dark()
            if kind == "info":
                if dark:
                    return (
                        Theme.BG_SURFACE_2,
                        Theme.BORDER_STRONG,
                        Theme.TEXT_PRIMARY,
                        Theme.TEXT_PRIMARY,
                        "#D4D4D8",
                        "#101010",
                    )
                return (
                    Theme.ACCENT_SOFT,
                    Theme.ACCENT_BORDER,
                    Theme.ACCENT_PRIMARY,
                    Theme.ACCENT_PRIMARY,
                    Theme.ACCENT_HOVER,
                    "#FFFFFF",
                )
            if kind == "warning":
                return (
                    Theme.WARNING_SOFT,
                    "#5C4430" if dark else "#EBD19E",
                    Theme.WARNING,
                    Theme.WARNING,
                    Theme.WARNING_HOVER,
                    "#101010" if dark else "#FFFFFF",
                )
            if kind == "danger":
                return (
                    Theme.DANGER_SOFT,
                    Theme.DANGER_BORDER,
                    Theme.DANGER_TEXT,
                    Theme.DANGER,
                    Theme.DANGER_HOVER,
                    "#101010" if dark else "#FFFFFF",
                )
            return (
                Theme.SUCCESS_SOFT_HEX,
                Theme.SUCCESS_BORDER,
                Theme.SUCCESS,
                Theme.SUCCESS,
                Theme.SUCCESS_HOVER,
                "#101010" if dark else "#FFFFFF",
            )

        for btn, role in buttons:
            btn.setFixedHeight(34)
            btn.setMinimumWidth(136)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyle(QStyleFactory.create("Fusion"))
            if role == "secondary":
                self._style_secondary_btn(btn, height=34)
                btn.setMinimumWidth(136)
            else:
                def _btn_css(_b=btn):
                    _, _, _, fill, hover, ink = _tokens()
                    return f"""
                        QPushButton {{
                            background-color: {fill};
                            border: 1px solid {fill};
                            border-radius: 8px;
                            color: {ink};
                            font-family: 'Google Sans', sans-serif;
                            font-size: 12px;
                            font-weight: 600;
                            padding: 0 16px;
                        }}
                        QPushButton:hover {{ background-color: {hover}; border-color: {hover}; }}
                    """
                Theme.bind(btn, _btn_css)
            hl.addWidget(btn, 0, Qt.AlignVCenter)

        def _apply_card():
            bg, bd, fg, _, _, _ = _tokens()
            card.setStyleSheet(f"QFrame#{object_name} {{ background: {bg}; border: 1px solid {bd}; border-radius: 10px; }}")
            ic.setIcon(icon.icon(color=QColor(fg)))
            t_lbl.setStyleSheet(f"color: {fg}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;")
            d_lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; background: transparent; border: none;")

        Theme.bind(card, _apply_card)
        return card, t_lbl, d_lbl

    def _hairline(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        Theme.bind(line, lambda: f"background: {Theme.BORDER_SUBTLE}; border: none;")
        return line

    def _section_card(
        self,
        title: str,
        desc: str,
        parent_layout: QVBoxLayout,
        *,
        subdued: bool = False,
        danger: bool = False,
        register_anchor: bool = False,
    ) -> tuple[QWidget, QVBoxLayout]:
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        hdr = QVBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        hdr.setSpacing(3)

        t_lbl = QLabel(title)
        Theme.bind(t_lbl, lambda: (
            f"color: {Theme.DANGER_TEXT if danger else (Theme.TEXT_SECONDARY if subdued else Theme.TEXT_PRIMARY)}; "
            f"font-family: 'Google Sans', sans-serif; font-size: {'15.5px' if not subdued else '14.5px'}; "
            "font-weight: 600; background: transparent; border: none;"
        ))
        hdr.addWidget(t_lbl)

        if desc:
            d_lbl = QLabel(desc)
            d_lbl.setWordWrap(True)
            Theme.bind(d_lbl, lambda: (
                f"color: {Theme.TEXT_TERTIARY if subdued else Theme.TEXT_SECONDARY}; "
                "font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 400; "
                "background: transparent; border: none;"
            ))
            hdr.addWidget(d_lbl)
        outer.addLayout(hdr)

        card = QFrame()
        obj_name = "DangerCard" if danger else ("SubduedSectionCard" if subdued else "SectionCard")
        card.setObjectName(obj_name)

        def _card_css():
            bg = Theme.BG_INPUT_ALT if subdued else Theme.BG_ZINC
            bd = Theme.DANGER_BORDER if danger else Theme.BORDER_LIGHT
            return f"QFrame#{obj_name} {{ background: {bg}; border: 1px solid {bd}; border-radius: 12px; }}"

        Theme.bind(card, _card_css)
        card_vl = QVBoxLayout(card)
        card_vl.setContentsMargins(18, 16, 18, 16)
        card_vl.setSpacing(14)

        outer.addWidget(card)
        parent_layout.addWidget(wrap)

        if register_anchor:
            self._anchor_widgets.append(wrap)
        return wrap, card_vl

    def _sub_header(self, title: str, desc: str = "") -> QWidget:
        box = QWidget()
        box.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(box)
        vl.setContentsMargins(0, 6, 0, 2)
        vl.setSpacing(2)
        t_lbl = QLabel(title)
        Theme.bind(t_lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 12.5px; font-weight: 600; background: transparent; border: none;"
        ))
        vl.addWidget(t_lbl)
        if desc:
            d_lbl = QLabel(desc)
            d_lbl.setWordWrap(True)
            Theme.bind(d_lbl, lambda: (
                f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; "
                "font-size: 11.5px; font-weight: 400; background: transparent; border: none;"
            ))
            vl.addWidget(d_lbl)
        return box

    def _setting_row(
        self,
        title: str,
        widget: QWidget,
        description: str = "",
        *,
        subdued: bool = False,
        responsive_stack: bool = False,
    ) -> QFrame:
        row = QFrame()
        row.setStyleSheet("background: transparent; border: none;")
        widget.setAccessibleName(title)

        layout = QBoxLayout(QBoxLayout.LeftToRight, row)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        if responsive_stack:
            self._responsive_rows.append(layout)

        txt = QVBoxLayout()
        txt.setContentsMargins(0, 0, 0, 0)
        txt.setSpacing(2)
        t_lbl = QLabel(title)
        Theme.bind(t_lbl, lambda: (
            f"QLabel {{ color: {Theme.TEXT_SECONDARY if subdued else Theme.TEXT_PRIMARY}; "
            "font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 500; background: transparent; border: none; } "
            f"QLabel:disabled {{ color: {Theme.TEXT_TERTIARY}; }}"
        ))
        txt.addWidget(t_lbl)

        if description:
            d_lbl = QLabel(description)
            d_lbl.setWordWrap(True)
            Theme.bind(d_lbl, lambda: (
                f"color: {Theme.TEXT_TERTIARY if subdued else Theme.TEXT_SECONDARY}; "
                "font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 400; "
                "background: transparent; border: none;"
            ))
            txt.addWidget(d_lbl)

        layout.addLayout(txt, 1)
        layout.addWidget(widget, 0, Qt.AlignVCenter | Qt.AlignRight)
        return row

    def _field_col(self, label_text: str, widget: QWidget, hint: str = "") -> QVBoxLayout:
        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(5)
        lbl = QLabel(label_text)
        Theme.bind(lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 12px; font-weight: 600; background: transparent; border: none;"
        ))
        col.addWidget(lbl)
        col.addWidget(widget)
        if hint:
            h_lbl = QLabel(hint)
            h_lbl.setWordWrap(True)
            Theme.bind(h_lbl, lambda: (
                f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; "
                "font-size: 11px; background: transparent; border: none;"
            ))
            col.addWidget(h_lbl)
        return col

    def _list_field(self, title: str, help_text: str, editor: TextEdit, height: int) -> QWidget:
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(wrap)
        vl.setContentsMargins(0, 2, 0, 2)
        vl.setSpacing(5)

        t_lbl = QLabel(title)
        Theme.bind(t_lbl, lambda: (
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 12.5px; font-weight: 600; background: transparent; border: none;"
        ))
        vl.addWidget(t_lbl)

        h_lbl = QLabel(help_text)
        h_lbl.setWordWrap(True)
        Theme.bind(h_lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 11.5px; background: transparent; border: none;"
        ))
        vl.addWidget(h_lbl)

        editor.setFixedHeight(height)
        vl.addWidget(editor)
        return wrap

    # ── Page Construction ────────────────────────────────────────────────────

    def _build_ui(self):
        self.setObjectName("SettingsPage")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.ClickFocus)
        Theme.bind(self, lambda: f"QWidget#SettingsPage {{ background: {Theme.BG_OBSIDIAN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # Sticky Anchor Navigator (top bar — horizontally scrollable on narrow viewports)
        nav_bar = QFrame()
        nav_bar.setObjectName("SettingsAnchorBar")
        Theme.bind(nav_bar, lambda: (
            f"QFrame#SettingsAnchorBar {{ background: {Theme.HEADER_BG}; border-bottom: 1px solid {Theme.BORDER_LIGHT}; }}"
        ))
        nav_outer = QHBoxLayout(nav_bar)
        nav_outer.setContentsMargins(20, 8, 20, 8)
        nav_outer.setSpacing(12)

        nav_scroll = QScrollArea()
        nav_scroll.setWidgetResizable(True)
        nav_scroll.setFrameShape(QFrame.NoFrame)
        nav_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        nav_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        nav_scroll.setFixedHeight(36)
        nav_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")

        nav_inner = QWidget()
        nav_inner.setStyleSheet("background: transparent;")
        nav_hl = QHBoxLayout(nav_inner)
        nav_hl.setContentsMargins(0, 1, 0, 1)
        nav_hl.setSpacing(6)

        anchors = [
            tr("settings.cat.general", self._language),
            tr("settings.cat.search", self._language),
            tr("settings.cat.email", self._language),
            tr("settings.cat.data", self._language),
            tr("settings.cat.advanced", self._language),
        ]
        for idx, label in enumerate(anchors):
            btn = _QPBtn(label.replace("&", "&&"))
            btn.setCheckable(True)
            btn.setFixedHeight(32)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyle(QStyleFactory.create("Fusion"))
            self._bind_anchor_btn_style(btn)
            btn.clicked.connect(lambda _=False, i=idx: self._jump_to_section(i))
            self._anchor_btns.append(btn)
            nav_hl.addWidget(btn)
        nav_hl.addStretch(1)

        nav_scroll.setWidget(nav_inner)
        nav_outer.addWidget(nav_scroll, 1)
        root.addWidget(nav_bar)

        # Main 12-Column Desktop Grid: 8 cols scrollable settings + 4 cols sticky status rail
        self._body_host = QWidget()
        self._body_host.setStyleSheet("background: transparent;")
        self._body_grid = QHBoxLayout(self._body_host)
        self._body_grid.setContentsMargins(20, 0, 20, 0)
        self._body_grid.setSpacing(20)

        # Left 8 columns: Continuous Scrollable Settings
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        self._scroll.verticalScrollBar().valueChanged.connect(self._sync_active_anchor)

        self._scroll_content = QWidget()
        self._scroll_content.setStyleSheet("background: transparent;")
        main_vl = QVBoxLayout(self._scroll_content)
        main_vl.setContentsMargins(4, 20, 8, 32)
        main_vl.setSpacing(24)

        # Mobile inline slot for status rail (hidden on desktop)
        self._mobile_rail_slot = QWidget()
        self._mobile_rail_slot.setVisible(False)
        self._mobile_rail_slot.setStyleSheet("background: transparent;")
        self._mobile_rail_vl = QVBoxLayout(self._mobile_rail_slot)
        self._mobile_rail_vl.setContentsMargins(0, 0, 0, 0)
        main_vl.addWidget(self._mobile_rail_slot)

        self._build_section_general(main_vl)
        self._build_section_search(main_vl)
        self._build_section_email(main_vl)
        self._build_section_data(main_vl)
        self._build_section_advanced(main_vl)
        self._build_section_danger(main_vl)
        main_vl.addStretch(1)

        self._scroll.setWidget(self._scroll_content)
        self._body_grid.addWidget(self._scroll, 8)

        # Right 4 columns: Sticky System Status Rail (desktop)
        self._rail_host = QWidget()
        self._rail_host.setMinimumWidth(260)
        self._rail_host.setMaximumWidth(360)
        self._rail_host.setStyleSheet("background: transparent;")
        self._rail_host_vl = QVBoxLayout(self._rail_host)
        self._rail_host_vl.setContentsMargins(0, 20, 4, 20)
        self._rail_host_vl.setSpacing(0)

        self._status_rail = self._build_status_rail()
        self._rail_host_vl.addWidget(self._status_rail)
        self._rail_host_vl.addStretch(1)
        self._body_grid.addWidget(self._rail_host, 4)

        root.addWidget(self._body_host, 1)

        # Sticky Bottom Save Bar (visible ONLY when dirty == True)
        self._save_bar = QFrame()
        self._save_bar.setObjectName("SettingsStickySaveBar")
        self._save_bar.setVisible(False)
        Theme.bind(self._save_bar, lambda: (
            f"QFrame#SettingsStickySaveBar {{ background: {Theme.HEADER_BG}; border-top: 1px solid {Theme.BORDER_LIGHT}; }}"
        ))
        bar_hl = QHBoxLayout(self._save_bar)
        bar_hl.setContentsMargins(24, 10, 24, 10)
        bar_hl.setSpacing(12)

        dot = QFrame()
        dot.setFixedSize(8, 8)
        Theme.bind(dot, lambda: f"background: {Theme.WARNING}; border-radius: 4px; border: none;")
        bar_hl.addWidget(dot)

        self._unsaved_lbl = QLabel(tr("settings.save_bar.unsaved", self._language))
        Theme.bind(self._unsaved_lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 12.5px; font-weight: 500; background: transparent; border: none;"
        ))
        bar_hl.addWidget(self._unsaved_lbl)
        bar_hl.addStretch(1)

        self._reset_btn = _QPBtn(tr("settings.save_bar.reset", self._language))
        self._style_secondary_btn(self._reset_btn, height=36)
        self._reset_btn.clicked.connect(self._reset)
        bar_hl.addWidget(self._reset_btn)

        self._save_btn = _QPBtn(tr("settings.save_bar.save", self._language))
        self._save_btn.setFixedHeight(36)
        self._save_btn.setCursor(Qt.PointingHandCursor)
        self._save_btn.setStyle(QStyleFactory.create("Fusion"))
        Theme.bind(self._save_btn, lambda: f"""
            QPushButton {{
                background: {Theme.ACCENT_PRIMARY};
                border: 1px solid {Theme.ACCENT_PRIMARY};
                border-radius: 8px;
                color: {Theme.ACCENT_INK};
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 600;
                padding: 0 18px;
            }}
            QPushButton:hover {{ background: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background: {Theme.ACCENT_PRESSED}; border-color: {Theme.ACCENT_PRESSED}; }}
        """)
        self._save_btn.clicked.connect(self._save)
        bar_hl.addWidget(self._save_btn)

        root.addWidget(self._save_bar)

        self._set_active_anchor_button(0)

        save_sc = QShortcut(QKeySequence.StandardKey.Save, self, context=Qt.WidgetWithChildrenShortcut)
        save_sc.activated.connect(self._save)

    def _bind_anchor_btn_style(self, btn: _QPBtn) -> None:
        def _css():
            return f"""
                QPushButton {{
                    background: transparent;
                    border: 1px solid transparent;
                    border-radius: 7px;
                    color: {Theme.TEXT_SECONDARY};
                    font-family: 'Google Sans', sans-serif;
                    font-size: 12.5px;
                    font-weight: 600;
                    padding: 0 12px;
                }}
                QPushButton:hover {{
                    background: {Theme.HEADER_NAV_HOVER_BG};
                    color: {Theme.TEXT_PRIMARY};
                }}
                QPushButton:checked {{
                    background: {Theme.HEADER_NAV_ACTIVE_BG};
                    border-color: {Theme.HEADER_NAV_ACTIVE_BORDER};
                    color: {Theme.ACCENT_PRIMARY};
                }}
            """

        Theme.bind(btn, _css)
        btn.toggled.connect(lambda _c, fn=_css, b=btn: b.setStyleSheet(fn()))

    def _set_active_anchor_button(self, idx: int) -> None:
        for i, btn in enumerate(self._anchor_btns):
            btn.blockSignals(True)
            btn.setChecked(i == idx)
            btn.blockSignals(False)

    def _jump_to_section(self, idx: int) -> None:
        if 0 <= idx < len(self._anchor_widgets):
            target = self._anchor_widgets[idx]
            sb = self._scroll.verticalScrollBar()
            y = target.mapTo(self._scroll_content, target.rect().topLeft()).y()
            sb.setValue(max(0, y - 12))
            self._set_active_anchor_button(idx)

    def _sync_active_anchor(self, scroll_val: int) -> None:
        active = 0
        for i, w in enumerate(self._anchor_widgets):
            y = w.mapTo(self._scroll_content, w.rect().topLeft()).y()
            if y - 36 <= scroll_val:
                active = i
        self._set_active_anchor_button(active)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        w = event.size().width()
        is_narrow = w < self._DESKTOP_BREAKPOINT
        is_phone = w < self._PHONE_BREAKPOINT

        if is_narrow and not self._rail_in_mobile_slot:
            self._rail_host_vl.removeWidget(self._status_rail)
            self._mobile_rail_vl.addWidget(self._status_rail)
            self._mobile_rail_slot.setVisible(True)
            self._rail_host.setVisible(False)
            self._rail_in_mobile_slot = True
        elif not is_narrow and self._rail_in_mobile_slot:
            self._mobile_rail_vl.removeWidget(self._status_rail)
            self._rail_host_vl.insertWidget(0, self._status_rail)
            self._mobile_rail_slot.setVisible(False)
            self._rail_host.setVisible(True)
            self._rail_in_mobile_slot = False

        for box in self._responsive_rows:
            box.setDirection(QBoxLayout.TopToBottom if is_phone else QBoxLayout.LeftToRight)

        m_side = 12 if is_phone else 20
        self._body_grid.setContentsMargins(m_side, 0, m_side, 0)

    # ── System Status Rail (Right 4 Columns Desktop / Inline Mobile) ──────────

    def _build_status_rail(self) -> QWidget:
        rail = QWidget()
        rail.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(rail)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(12)

        def _rail_card(title: str) -> tuple[QFrame, QVBoxLayout]:
            card = QFrame()
            card.setObjectName("RailCard")
            Theme.bind(card, lambda: f"QFrame#RailCard {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 12px; }}")
            cvl = QVBoxLayout(card)
            cvl.setContentsMargins(14, 12, 14, 12)
            cvl.setSpacing(8)
            h = QLabel(title)
            Theme.bind(h, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 600; background: transparent; border: none;")
            cvl.addWidget(h)
            return card, cvl

        # 1. Workspace Status (read-only live status — never duplicates the bottom Save bar)
        ws_card, ws_vl = _rail_card("Workspace status")
        self._rail_save_status = QLabel("Synced")
        Theme.bind(self._rail_save_status, lambda: f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        ws_vl.addWidget(self._rail_save_status)

        self._rail_save_hint = QLabel("All settings match your saved configuration.")
        self._rail_save_hint.setWordWrap(True)
        Theme.bind(self._rail_save_hint, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; background: transparent; border: none;")
        ws_vl.addWidget(self._rail_save_hint)
        vl.addWidget(ws_card)

        # 2. Active Configuration Overview (live summary of key choices)
        cfg_card, cfg_vl = _rail_card("Active profile")
        self._rail_profile_summary = QLabel("—")
        self._rail_profile_summary.setWordWrap(True)
        Theme.bind(self._rail_profile_summary, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; line-height: 1.5; background: transparent; border: none;")
        cfg_vl.addWidget(self._rail_profile_summary)
        vl.addWidget(cfg_card)

        # 3. App version & Runtime
        rt_card, rt_vl = _rail_card("Version & runtime")
        ver_lbl = QLabel(f"Zugzwang v{APP_VERSION} · Build {APP_BUILD}")
        Theme.bind(ver_lbl, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 12.5px; font-weight: 600; background: transparent; border: none;")
        rt_vl.addWidget(ver_lbl)

        is_ready = is_chromium_installed()
        self._rail_runtime_lbl = QLabel(
            tr("settings.env.browser_ready", self._language) if is_ready else tr("settings.env.browser_missing", self._language)
        )
        Theme.bind(self._rail_runtime_lbl, lambda: (
            f"color: {Theme.SUCCESS if is_chromium_installed() else Theme.WARNING}; "
            "font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 500; background: transparent; border: none;"
        ))
        rt_vl.addWidget(self._rail_runtime_lbl)
        vl.addWidget(rt_card)

        # 4. License & Database Overview
        lic_card, l_vl = _rail_card(tr("settings.license.title", self._language))
        self._rail_lic_status = QLabel("Loading...")
        self._rail_lic_status.setWordWrap(True)
        l_vl.addWidget(self._rail_lic_status)

        db_path = get_memory_db_path()
        leads_count = len(orchestrator.get_app_memory_records())
        db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
        db_size_str = f"{db_bytes / (1024 * 1024):.1f} MB" if db_bytes >= 1024 * 1024 else f"{max(1, db_bytes // 1024) if db_bytes > 0 else 0} KB"
        self._rail_db_lbl = QLabel(f"{leads_count} saved leads · {db_size_str}")
        Theme.bind(self._rail_db_lbl, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 500; background: transparent; border: none;")
        l_vl.addWidget(self._rail_db_lbl)
        vl.addWidget(lic_card)

        # 5. Storage Locations (read-only compact paths)
        loc_card, loc_vl = _rail_card("Storage locations")
        cfg_short = str(get_app_data_dir()).replace(os.path.expanduser("~"), "~")
        loc_lbl = QLabel(f"Config: {cfg_short}\nDB: {Path(db_path).name}")
        loc_lbl.setWordWrap(True)
        loc_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        Theme.bind(loc_lbl, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 11px; background: transparent; border: none;")
        loc_vl.addWidget(loc_lbl)
        vl.addWidget(loc_card)

        # 6. Quick Actions & Shortcuts
        act_card, act_vl = _rail_card("Quick utilities")
        self._rail_update_btn = _QPBtn(tr("settings.update.button", self._language).capitalize())
        self._style_secondary_btn(self._rail_update_btn, height=32)
        self._rail_update_btn.clicked.connect(self._trigger_update_check)

        self._rail_backup_btn = _QPBtn(tr("settings.backup.download", self._language))
        self._style_secondary_btn(self._rail_backup_btn, height=32)
        self._rail_backup_btn.clicked.connect(self._download_backup)

        self._rail_folder_btn = _QPBtn("Open config folder")
        self._style_secondary_btn(self._rail_folder_btn, height=32)
        self._rail_folder_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(get_app_data_dir()))))

        act_vl.addWidget(self._rail_update_btn)
        act_vl.addWidget(self._rail_backup_btn)
        act_vl.addWidget(self._rail_folder_btn)

        sc_hint = QLabel("Tip: Press ⌘S / Ctrl+S anytime to save edits.")
        sc_hint.setWordWrap(True)
        Theme.bind(sc_hint, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
        act_vl.addWidget(sc_hint)
        vl.addWidget(act_card)

        return rail

    # ── Section 1: General ───────────────────────────────────────────────────

    def _build_section_general(self, parent_vl: QVBoxLayout) -> None:
        _, vl = self._section_card(
            tr("settings.cat.general", self._language),
            tr("settings.cat.general.desc", self._language),
            parent_vl,
            register_anchor=True,
        )

        self._language_combo = MacComboBox()
        self._language_combo.setFixedHeight(32)
        self._language_combo.setMinimumWidth(164)
        for code, label in SUPPORTED_LANGUAGES.items():
            self._language_combo.addItem(label, code)
        self._style_combo(self._language_combo)
        vl.addWidget(self._setting_row(
            tr("settings.language.title", self._language),
            self._language_combo,
            tr("settings.language.desc", self._language),
        ))

        self._theme_combo = MacComboBox()
        self._theme_combo.setFixedHeight(32)
        self._theme_combo.setMinimumWidth(164)
        self._style_combo(self._theme_combo)
        self._theme_combo.addItem(tr("settings.appearance.light", self._language), userData="light")
        self._theme_combo.addItem(tr("settings.appearance.dark", self._language), userData="dark")
        self._theme_combo.addItem(tr("settings.appearance.system", self._language), userData="system")
        self._theme_combo.currentIndexChanged.connect(self._on_theme_combo_changed)
        vl.addWidget(self._setting_row(
            tr("settings.appearance.title", self._language),
            self._theme_combo,
            "Switches immediately between Light, Dark, and System (PC).",
        ))

        self._chk_notify = MacSwitch()
        vl.addWidget(self._setting_row(
            tr("settings.syspref.notifications", self._language),
            self._chk_notify,
            tr("settings.syspref.notifications.desc", self._language),
        ))

        self._default_export_dir = LineEdit()
        self._default_export_dir.setFixedHeight(32)
        self._default_export_dir.setMinimumWidth(180)
        self._default_export_dir.setMaximumWidth(260)
        self._default_export_dir.setPlaceholderText("Default exports folder")
        self._default_export_dir.setReadOnly(True)
        self._default_export_dir.setFocusPolicy(Qt.NoFocus)
        self._default_export_dir.setCursor(Qt.PointingHandCursor)
        self._style_input(self._default_export_dir)

        def _browse_export_dir(_event):
            start_path = self._default_export_dir.text() or os.path.expanduser("~")
            path = QFileDialog.getExistingDirectory(self, "Select Export Directory", start_path)
            if path:
                self._default_export_dir.setText(path)

        self._default_export_dir.mousePressEvent = _browse_export_dir
        vl.addWidget(self._setting_row(
            tr("settings.syspref.export_dir", self._language),
            self._default_export_dir,
            tr("settings.syspref.export_dir.desc", self._language),
            responsive_stack=True,
        ))

    # ── Section 2: Search & Crawling ─────────────────────────────────────────

    def _build_section_search(self, parent_vl: QVBoxLayout) -> None:
        _, vl = self._section_card(
            tr("settings.cat.search", self._language),
            tr("settings.cat.search.desc", self._language),
            parent_vl,
            register_anchor=True,
        )

        self._engine_combo = MacComboBox()
        self._engine_combo.setFixedHeight(32)
        self._engine_combo.setMinimumWidth(176)
        for name, key in [
            ("Chromium (Bundled)", "chromium"),
            ("Google Chrome", "chrome"),
            ("Microsoft Edge", "msedge"),
            ("Apple Safari", "safari"),
            ("Mozilla Firefox", "firefox"),
            ("Brave Browser", "brave"),
            ("Arc Browser", "arc"),
        ]:
            self._engine_combo.addItem(name, key)
        self._style_combo(self._engine_combo)
        self._engine_combo.currentIndexChanged.connect(self._on_engine_changed)
        vl.addWidget(self._setting_row(
            tr("settings.scraping.browser_engine", self._language),
            self._engine_combo,
            tr("settings.scraping.browser_engine.desc", self._language),
        ))

        self._default_radius_combo = MacComboBox()
        self._default_radius_combo.setFixedHeight(32)
        self._default_radius_combo.setMinimumWidth(120)
        for r_km in (0, 10, 20, 25, 50, 100, 200):
            self._default_radius_combo.addItem(f"{r_km} km", r_km)
        self._style_combo(self._default_radius_combo)
        vl.addWidget(self._setting_row(
            tr("settings.radius.title", self._language),
            self._default_radius_combo,
            tr("settings.radius.desc", self._language),
        ))

        self._chk_headless = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.headless.title", self._language), self._chk_headless, tr("settings.headless.desc", self._language)))

        self._chk_robots = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.robots.title", self._language), self._chk_robots, tr("settings.robots.desc", self._language)))

        self._chk_bypass_cache = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.bypass_cache.title", self._language), self._chk_bypass_cache, tr("settings.bypass_cache.desc", self._language)))

        self._chk_extract_social = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.social.title", self._language), self._chk_extract_social, tr("settings.social.desc", self._language)))

        vl.addWidget(self._sub_header(tr("settings.limits.title", self._language).capitalize(), tr("settings.limits.desc", self._language)))
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(12)

        self._delay_min = LineEdit()
        self._delay_max = LineEdit()
        self._max_results = LineEdit()
        self._request_timeout = LineEdit()
        self._max_concurrent = LineEdit()

        dv = QDoubleValidator(0.5, 60.0, 1, self); dv.setNotation(QDoubleValidator.StandardNotation)
        iv = QDoubleValidator(5, 10000, 0, self); iv.setNotation(QDoubleValidator.StandardNotation)
        tv = QDoubleValidator(1, 300, 0, self); tv.setNotation(QDoubleValidator.StandardNotation)
        cv = QDoubleValidator(1, 20, 0, self); cv.setNotation(QDoubleValidator.StandardNotation)
        self._delay_min.setValidator(dv)
        self._delay_max.setValidator(dv)
        self._max_results.setValidator(iv)
        self._request_timeout.setValidator(tv)
        self._max_concurrent.setValidator(cv)

        for row_i, col_i, lbl_txt, w in [
            (0, 0, "Min delay (s)", self._delay_min),
            (0, 1, "Max delay (s)", self._delay_max),
            (0, 2, "Result limit", self._max_results),
            (1, 0, "Timeout (s)", self._request_timeout),
            (1, 1, "Concurrent jobs", self._max_concurrent),
        ]:
            w.setFixedHeight(32)
            self._style_input(w)
            grid.addLayout(self._field_col(lbl_txt, w), row_i, col_i)
        vl.addLayout(grid)

        vl.addWidget(self._sub_header("Discovery & domain filters", "Subpages inspected for emails and domain inclusion/exclusion lists."))
        self._discovery_paths_edit = TextEdit()
        self._discovery_paths_edit.setPlaceholderText("impressum, kontakt, karriere, stellenangebote...")
        self._style_input(self._discovery_paths_edit)
        vl.addWidget(self._list_field(
            tr("settings.discovery.paths", self._language),
            tr("settings.discovery.paths.desc", self._language),
            self._discovery_paths_edit,
            height=68,
        ))

        dom_pair = QBoxLayout(QBoxLayout.LeftToRight)
        dom_pair.setSpacing(14)
        self._responsive_rows.append(dom_pair)

        self._whitelist_edit = TextEdit()
        self._whitelist_edit.setPlaceholderText(tr("settings.whitelist.placeholder", self._language))
        self._style_input(self._whitelist_edit)
        dom_pair.addWidget(self._list_field(
            tr("settings.whitelist.title", self._language),
            tr("settings.whitelist.desc", self._language),
            self._whitelist_edit,
            height=58,
        ), 1)

        self._blacklist_edit = TextEdit()
        self._blacklist_edit.setPlaceholderText("indeed.de, stepstone.de, monster.de...")
        self._style_input(self._blacklist_edit)
        dom_pair.addWidget(self._list_field(
            tr("settings.blacklist.title", self._language),
            tr("settings.blacklist.desc", self._language),
            self._blacklist_edit,
            height=58,
        ), 1)
        vl.addLayout(dom_pair)

        # Advanced Subsections (expanded, visually subdued)
        adv_box = QFrame()
        adv_box.setObjectName("SubduedSubBox")
        Theme.bind(adv_box, lambda: f"QFrame#SubduedSubBox {{ background: {Theme.BG_INPUT_ALT}; border: 1px solid {Theme.BORDER_SUBTLE}; border-radius: 10px; }}")
        adv_vl = QVBoxLayout(adv_box)
        adv_vl.setContentsMargins(14, 12, 14, 12)
        adv_vl.setSpacing(12)
        adv_vl.addWidget(self._sub_header("Advanced network & identity", "Proxy routing and custom browser user-agent strings."))

        self._chk_proxy = MacSwitch()
        self._chk_proxy.toggled.connect(self._on_proxy_toggled)
        adv_vl.addWidget(self._setting_row(tr("settings.scraping.proxy", self._language), self._chk_proxy, tr("settings.scraping.proxy.desc", self._language), subdued=True))

        proxy_pair = QBoxLayout(QBoxLayout.LeftToRight)
        proxy_pair.setSpacing(12)
        self._responsive_rows.append(proxy_pair)
        self._proxy_url = LineEdit()
        self._proxy_url.setFixedHeight(32)
        self._proxy_url.setPlaceholderText("http://user:pass@proxy.com")
        self._proxy_port = LineEdit()
        self._proxy_port.setFixedHeight(32)
        self._proxy_port.setMinimumWidth(88)
        self._proxy_port.setMaximumWidth(120)
        self._proxy_port.setPlaceholderText("8080")
        self._style_input(self._proxy_url)
        self._style_input(self._proxy_port)
        proxy_pair.addLayout(self._field_col("Proxy URL", self._proxy_url), 1)
        proxy_pair.addLayout(self._field_col("Port", self._proxy_port), 0)
        adv_vl.addLayout(proxy_pair)

        self._ua_count_lbl = QLabel("0 agents")
        Theme.bind(self._ua_count_lbl, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'SF Mono', monospace; font-size: 11px; background: transparent; border: none;")
        self._user_agents = TextEdit()
        self._style_input(self._user_agents)
        adv_vl.addWidget(self._list_field(
            tr("settings.user_agents.title", self._language),
            tr("settings.ua.desc", self._language),
            self._user_agents,
            height=82,
        ))
        adv_vl.addWidget(self._ua_count_lbl)
        vl.addWidget(adv_box)

    # ── Section 3: Email Delivery ────────────────────────────────────────────

    def _build_section_email(self, parent_vl: QVBoxLayout) -> None:
        _, vl = self._section_card(
            tr("settings.cat.email", self._language),
            tr("settings.cat.email.desc", self._language),
            parent_vl,
            register_anchor=True,
        )

        r1 = QBoxLayout(QBoxLayout.LeftToRight)
        r1.setSpacing(12)
        self._responsive_rows.append(r1)
        self._smtp_host_cfg = LineEdit(); self._smtp_host_cfg.setFixedHeight(32); self._smtp_host_cfg.setPlaceholderText("smtp.gmail.com")
        self._smtp_port_cfg = LineEdit(); self._smtp_port_cfg.setFixedHeight(32); self._smtp_port_cfg.setMinimumWidth(88); self._smtp_port_cfg.setMaximumWidth(120); self._smtp_port_cfg.setPlaceholderText("587")
        self._style_input(self._smtp_host_cfg); self._style_input(self._smtp_port_cfg)
        r1.addLayout(self._field_col("SMTP host", self._smtp_host_cfg), 1)
        r1.addLayout(self._field_col("Port", self._smtp_port_cfg), 0)
        vl.addLayout(r1)

        r2 = QBoxLayout(QBoxLayout.LeftToRight)
        r2.setSpacing(12)
        self._responsive_rows.append(r2)
        self._email_from_name = LineEdit(); self._email_from_name.setFixedHeight(32); self._email_from_name.setPlaceholderText("Your Full Name")
        self._email_reply_to = LineEdit(); self._email_reply_to.setFixedHeight(32); self._email_reply_to.setPlaceholderText("you@example.com")
        self._style_input(self._email_from_name); self._style_input(self._email_reply_to)
        r2.addLayout(self._field_col("Sender name", self._email_from_name), 1)
        r2.addLayout(self._field_col("Reply-to address", self._email_reply_to), 1)
        vl.addLayout(r2)

        r3 = QBoxLayout(QBoxLayout.LeftToRight)
        r3.setSpacing(12)
        self._responsive_rows.append(r3)
        self._rotation_mode_combo = MacComboBox(); self._rotation_mode_combo.setFixedHeight(32)
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_pairs", self._language), "pairs")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_single", self._language), "single")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_batch5", self._language), "batch5")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_none", self._language), "none")
        self._style_combo(self._rotation_mode_combo)
        self._rotation_interval = LineEdit(); self._rotation_interval.setFixedHeight(32); self._rotation_interval.setMinimumWidth(88); self._rotation_interval.setMaximumWidth(120); self._rotation_interval.setPlaceholderText("35")
        rot_v = QDoubleValidator(5, 3600, 0, self); rot_v.setNotation(QDoubleValidator.StandardNotation)
        self._rotation_interval.setValidator(rot_v)
        self._style_input(self._rotation_interval)
        r3.addLayout(self._field_col("Sender rotation", self._rotation_mode_combo), 1)
        r3.addLayout(self._field_col("Delay (s)", self._rotation_interval), 0)
        vl.addLayout(r3)

        self._chk_smtp_auth = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.smtp.auth.title", self._language), self._chk_smtp_auth, tr("settings.smtp.auth.desc", self._language)))

        self._chk_smtp_tls = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.smtp.tls.title", self._language), self._chk_smtp_tls, tr("settings.smtp.tls.desc", self._language)))

        # Deep scan & debug output (visually secondary)
        sec_box = QFrame()
        sec_box.setObjectName("EmailSecondaryBox")
        Theme.bind(sec_box, lambda: f"QFrame#EmailSecondaryBox {{ background: {Theme.BG_INPUT_ALT}; border: 1px solid {Theme.BORDER_SUBTLE}; border-radius: 10px; }}")
        s_vl = QVBoxLayout(sec_box)
        s_vl.setContentsMargins(14, 12, 14, 12)
        s_vl.setSpacing(12)
        s_vl.addWidget(self._sub_header("Email discovery & diagnostics", "Secondary scraping behavior for contact enrichment and error capture."))

        self._chk_scrape_emails = MacSwitch()
        s_vl.addWidget(self._setting_row(tr("settings.discovery.deep_scan", self._language), self._chk_scrape_emails, tr("settings.discovery.deep_scan.desc", self._language), subdued=True))

        self._chk_debug_screenshots = MacSwitch()
        self._debug_out_frame = self._setting_row(tr("settings.discovery.debug_output", self._language), self._chk_debug_screenshots, tr("settings.discovery.debug_output.desc", self._language), subdued=True)
        s_vl.addWidget(self._debug_out_frame)
        vl.addWidget(sec_box)

    # ── Section 4: Data & Backup ─────────────────────────────────────────────

    def _build_section_data(self, parent_vl: QVBoxLayout) -> None:
        _, vl = self._section_card(
            tr("settings.cat.data", self._language),
            tr("settings.cat.data.desc", self._language),
            parent_vl,
            register_anchor=True,
        )

        self._chk_backup = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.protection.auto_backup", self._language), self._chk_backup, tr("settings.protection.auto_backup.desc", self._language)))

        self._backup_dir = LineEdit()
        self._backup_dir.setFixedHeight(32)
        self._backup_dir.setMinimumWidth(180)
        self._backup_dir.setMaximumWidth(260)
        self._backup_dir.setPlaceholderText("Default backup folder")
        self._backup_dir.setReadOnly(True)
        self._backup_dir.setFocusPolicy(Qt.NoFocus)
        self._backup_dir.setCursor(Qt.PointingHandCursor)
        self._style_input(self._backup_dir)

        def _browse_backup_dir(_event):
            start_path = self._backup_dir.text() or os.path.expanduser("~")
            path = QFileDialog.getExistingDirectory(self, "Select Backup Directory", start_path)
            if path:
                self._backup_dir.setText(path)

        self._backup_dir.mousePressEvent = _browse_backup_dir
        vl.addWidget(self._setting_row(tr("settings.protection.backup_location", self._language), self._backup_dir, tr("settings.protection.backup_location.desc", self._language), responsive_stack=True))

        # Download & Restore Backup row
        ba_wrap = QWidget(); ba_wrap.setStyleSheet("background: transparent;")
        ba_hl = QHBoxLayout(ba_wrap); ba_hl.setContentsMargins(0, 0, 0, 0); ba_hl.setSpacing(8)
        self._download_backup_btn = _QPBtn(tr("settings.backup.download", self._language))
        self._style_secondary_btn(self._download_backup_btn, height=34)
        self._download_backup_btn.clicked.connect(self._download_backup)
        self._restore_backup_btn = _QPBtn(tr("settings.backup.restore", self._language))
        self._style_secondary_btn(self._restore_backup_btn, height=34)
        self._restore_backup_btn.clicked.connect(self._restore_backup)
        ba_hl.addWidget(self._download_backup_btn)
        ba_hl.addWidget(self._restore_backup_btn)
        vl.addWidget(self._setting_row("Backup archive", ba_wrap, tr("settings.backup.download.desc", self._language), responsive_stack=True))

        self._chk_security_enabled = MacSwitch()
        self._chk_security_enabled.toggled.connect(self._on_security_toggled)
        vl.addWidget(self._setting_row(tr("settings.pin.title", self._language), self._chk_security_enabled, tr("settings.pin.desc", self._language)))

        self._chk_auto_update = MacSwitch()
        vl.addWidget(self._setting_row(tr("settings.autoupdate.title", self._language), self._chk_auto_update, tr("settings.autoupdate.desc", self._language)))

        self._check_update_btn = _QPBtn(tr("settings.update.button", self._language).capitalize())
        self._check_update_btn.clicked.connect(self._trigger_update_check)
        update_box, self._update_card_title, self._update_card_desc = self._semantic_action_card(
            "UpdateCard",
            FluentIcon.UPDATE,
            "info",
            tr("settings.update.title", self._language).capitalize(),
            tr("settings.update.desc", self._language),
            [(self._check_update_btn, "primary")],
        )
        vl.addWidget(update_box)

        # Clean cache (Caution amber semantic card)
        self._clean_cache_btn = _QPBtn("Clean cache")
        self._clean_cache_btn.clicked.connect(self._clear_cached_appdata)
        caution_box, _, _ = self._semantic_action_card(
            "CacheCautionBox",
            FluentIcon.SYNC,
            "warning",
            "Clean cached AppData",
            tr("settings.appdata.desc", self._language),
            [(self._clean_cache_btn, "primary")],
        )
        vl.addWidget(caution_box)

    # ── Section 5: Advanced & System ─────────────────────────────────────────

    def _build_section_advanced(self, parent_vl: QVBoxLayout) -> None:
        _, vl = self._section_card(
            tr("settings.cat.advanced", self._language),
            tr("settings.cat.advanced.desc", self._language),
            parent_vl,
            subdued=True,
            register_anchor=True,
        )

        # License card (unified green semantic card)
        self._btn_deactivate_card4 = _QPBtn(tr("settings.button.reset_trial", self._language).capitalize())
        self._btn_deactivate_card4.clicked.connect(self._reset_to_trial)

        self._btn_activate_card4 = _QPBtn(tr("settings.button.activate", self._language).capitalize())
        self._btn_activate_card4.clicked.connect(self._open_activation)

        lic_card, self._lic_title_lbl, self._lic_desc_card4 = self._semantic_action_card(
            "LicCard",
            FluentIcon.CERTIFICATE,
            "success",
            tr("settings.license.title", self._language),
            "Loading...",
            [(self._btn_deactivate_card4, "secondary"), (self._btn_activate_card4, "primary")],
        )
        self._lic_card = lic_card
        Theme.bind(lic_card, lambda: (self._update_license_display() if hasattr(self, "_btn_activate_card4") else None))
        vl.addWidget(lic_card)

        self._log_level_combo = MacComboBox()
        self._log_level_combo.setFixedHeight(32)
        self._log_level_combo.setMinimumWidth(140)
        for lvl_code, lvl_lbl in [("INFO", "INFO"), ("WARNING", "WARNING"), ("DEBUG", "DEBUG")]:
            self._log_level_combo.addItem(lvl_lbl, lvl_code)
        self._style_combo(self._log_level_combo)
        vl.addWidget(self._setting_row(tr("settings.log_level.title", self._language), self._log_level_combo, tr("settings.log_level.desc", self._language), subdued=True))

        vl.addWidget(self._sub_header(tr("settings.env.title", self._language).capitalize(), "Read-only file paths and runtime identifiers."))

        def _def_row(key: str, val: str, role: str = "default") -> tuple[QWidget, QLabel]:
            w = QWidget()
            w.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 3, 0, 3)
            hl.setSpacing(12)
            k = QLabel(key)
            k.setMinimumWidth(140)
            Theme.bind(k, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 500; background: transparent; border: none;")
            v = QLabel(val)
            v.setTextInteractionFlags(Qt.TextSelectableByMouse)

            def _val_style():
                c = Theme.SUCCESS if role == "success" else (Theme.WARNING if role == "warn" else Theme.TEXT_SECONDARY)
                return f"color: {c}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 11.5px; font-weight: 500; background: transparent; border: none;"

            Theme.bind(v, _val_style)
            hl.addWidget(k)
            hl.addStretch(1)
            hl.addWidget(v)
            return w, v

        cfg_short = str(get_app_data_dir()).replace(os.path.expanduser("~"), "~")
        db_path = get_memory_db_path()
        db_short = str(db_path).replace(os.path.expanduser("~"), "~")
        leads_count = len(orchestrator.get_app_memory_records())
        db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
        db_size_str = f"{db_bytes / (1024 * 1024):.1f} MB" if db_bytes >= 1024 * 1024 else f"{max(1, db_bytes // 1024) if db_bytes > 0 else 0} KB"

        rows = [
            _def_row(tr("settings.env.version", self._language), f"v{APP_VERSION} (Build {APP_BUILD})"),
            _def_row(
                tr("settings.env.browser", self._language),
                tr("settings.env.browser_ready", self._language) if is_chromium_installed() else tr("settings.env.browser_missing", self._language),
                "success" if is_chromium_installed() else "warn",
            ),
            _def_row(tr("settings.env.leads", self._language), tr("settings.env.records", self._language).format(count=leads_count)),
            _def_row(tr("settings.env.db_size", self._language), db_size_str),
            _def_row(tr("settings.env.config_dir", self._language), cfg_short),
            _def_row(tr("settings.env.db_file", self._language), db_short),
            _def_row(tr("settings.env.machine_id", self._language), LicenseManager.get_machine_id()),
        ]
        _, self._env_browser_lbl = rows[1]
        _, self._env_leads_lbl = rows[2]
        _, self._env_dbsize_lbl = rows[3]

        env_wrap = QVBoxLayout()
        env_wrap.setSpacing(4)
        for idx, (row_w, _) in enumerate(rows):
            if idx > 0:
                env_wrap.addWidget(self._hairline())
            env_wrap.addWidget(row_w)
        vl.addLayout(env_wrap)

    # ── Section 6: Danger Zone ───────────────────────────────────────────────

    def _build_section_danger(self, parent_vl: QVBoxLayout) -> None:
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent;")
        outer = QVBoxLayout(wrap)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(10)

        hdr = QVBoxLayout()
        hdr.setContentsMargins(2, 0, 2, 0)
        hdr.setSpacing(3)
        t_lbl = QLabel(tr("settings.danger.title", self._language))
        Theme.bind(t_lbl, lambda: (
            f"color: {Theme.DANGER_TEXT}; font-family: 'Google Sans', sans-serif; "
            "font-size: 15.5px; font-weight: 600; background: transparent; border: none;"
        ))
        hdr.addWidget(t_lbl)
        d_lbl = QLabel("Irreversible actions are isolated here from normal preferences.")
        d_lbl.setWordWrap(True)
        Theme.bind(d_lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
            "font-size: 12px; font-weight: 400; background: transparent; border: none;"
        ))
        hdr.addWidget(d_lbl)
        outer.addLayout(hdr)

        self._clear_btn = _QPBtn("Wipe data")
        self._clear_btn.clicked.connect(self._clear_saved_leads)
        danger_card, _, _ = self._semantic_action_card(
            "DangerActionCard",
            FluentIcon.DELETE,
            "danger",
            "Wipe saved leads database",
            tr("settings.db.desc", self._language),
            [(self._clear_btn, "primary")],
        )
        outer.addWidget(danger_card)
        parent_vl.addWidget(wrap)

    # ── Logic & State ────────────────────────────────────────────────────────

    def _on_security_toggled(self, enabled: bool):
        if enabled and not config_manager.settings.security_pin:
            if not self._prompt_pin():
                self._chk_security_enabled.setChecked(False)

    def _prompt_pin(self) -> bool:
        from PySide6.QtWidgets import QDialog
        pin_dialog = QDialog(self.window())
        pin_dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        pin_dialog.setFixedSize(320, 170)
        pin_dialog.setStyleSheet(f"QDialog {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 14px; }}")
        lay = QVBoxLayout(pin_dialog)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        lbl = QLabel(tr("settings.pin.prompt.title", self._language))
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-size: 15px; font-weight: 700;")
        lay.addWidget(lbl)
        pin_in = LineEdit()
        pin_in.setPlaceholderText(tr("settings.pin.prompt.placeholder", self._language))
        pin_in.setMaxLength(4)
        pin_in.setEchoMode(LineEdit.Password)
        pin_in.setAlignment(Qt.AlignCenter)
        pin_in.setFixedHeight(36)
        self._style_input(pin_in)
        lay.addWidget(pin_in)
        btns = QHBoxLayout()
        ok_b = _QPBtn(tr("settings.pin.prompt.save", self._language)); ok_b.setFixedHeight(34); ok_b.clicked.connect(pin_dialog.accept)
        cancel_b = _QPBtn(tr("settings.pin.prompt.cancel", self._language)); cancel_b.setFixedHeight(34); cancel_b.clicked.connect(pin_dialog.reject)
        btns.addWidget(cancel_b); btns.addWidget(ok_b)
        lay.addLayout(btns)
        if pin_dialog.exec():
            pin = pin_in.text().strip()
            if len(pin) == 4 and pin.isdigit():
                config_manager.update(security_pin=pin)
                InfoBar.success("PIN Updated", "Startup lock PIN saved.", duration=2000, parent=self.window())
                return True
            InfoBar.error("Invalid PIN", "PIN must be exactly 4 digits.", duration=3000, parent=self.window())
        return False

    def _on_engine_changed(self):
        self._mark_dirty()

    def _open_activation(self):
        if self.window().show_activation_dialog():
            self._update_license_display()

    def _reset_to_trial(self):
        msg = ZugzwangDialog(
            tr("settings.dialog.revert.title", self._language),
            tr("settings.dialog.revert.body", self._language),
            self.window(),
        )
        if msg.exec():
            config_manager.update(is_activated=False, license_key=None)
            self.window().refresh_license_state()
            InfoBar.success("Reverted", "Application is now in Trial mode.", duration=2000, parent=self.window())

    def _update_license_display(self):
        mid = LicenseManager.get_machine_id()
        is_active = LicenseManager.is_active()

        if is_active:
            status = tr("settings.license.status.activated", self._language)
            color = Theme.SUCCESS
            btn_text = tr("settings.button.change_license", self._language)
        else:
            status = tr("settings.license.status.trial", self._language)
            color = Theme.TEXT_SECONDARY
            btn_text = tr("settings.button.activate", self._language)

        mid_label = tr("settings.license.machine_id", self._language)
        self._lic_desc_card4.setText(
            f'<span style="color: {color}; font-size: 12px;">{status}</span>'
            f' <span style="color: {Theme.TEXT_TERTIARY}; font-size: 11.5px;">· {mid_label}: {mid}</span>'
        )
        if hasattr(self, "_rail_lic_status"):
            self._rail_lic_status.setText(status)
            self._rail_lic_status.setStyleSheet(
                f"color: {color}; font-family: 'Google Sans', sans-serif; font-size: 12.5px; font-weight: 600; background: transparent; border: none;"
            )
        self._btn_activate_card4.setText(btn_text.capitalize())
        self._btn_activate_card4.setVisible(not is_active)
        self._btn_deactivate_card4.setVisible(is_active)

    def sync_theme_selection(self, mode: str) -> None:
        if not hasattr(self, "_theme_combo"):
            return
        self._theme_combo.blockSignals(True)
        for idx in range(self._theme_combo.count()):
            if self._theme_combo.itemData(idx) == mode:
                self._theme_combo.setCurrentIndex(idx)
                break
        self._theme_combo.blockSignals(False)

    def _on_theme_combo_changed(self, idx: int) -> None:
        mode = self._theme_combo.itemData(idx)
        win = self.window()
        if mode and win and hasattr(win, "set_theme_mode") and mode != Theme.PREF:
            win.set_theme_mode(mode)

    def header_action_widgets(self) -> list[QWidget]:
        return []

    def _connect_change_tracking(self):
        for chk in [
            self._chk_headless, self._chk_robots, self._chk_bypass_cache,
            self._chk_extract_social, self._chk_proxy,
            self._chk_scrape_emails, self._chk_debug_screenshots,
            self._chk_smtp_auth, self._chk_smtp_tls, self._chk_notify, self._chk_backup,
            self._chk_auto_update, self._chk_security_enabled,
        ]:
            chk.toggled.connect(self._smart_mark_dirty)
        self._chk_scrape_emails.toggled.connect(self._update_deep_scan_state)

        for te in [
            self._user_agents, self._blacklist_edit, self._whitelist_edit, self._delay_min, self._delay_max,
            self._max_results, self._request_timeout, self._max_concurrent,
            self._discovery_paths_edit, self._smtp_host_cfg, self._smtp_port_cfg,
            self._email_from_name, self._email_reply_to, self._rotation_interval,
            self._default_export_dir, self._backup_dir,
            self._proxy_url, self._proxy_port,
        ]:
            te.textChanged.connect(self._smart_mark_dirty)
        self._user_agents.textChanged.connect(self._update_ua_count)

        for cb in [self._language_combo, self._engine_combo, self._default_radius_combo, self._rotation_mode_combo, self._log_level_combo]:
            cb.currentIndexChanged.connect(self._smart_mark_dirty)

    def _snapshot_state(self):
        self._original_state = self._get_current_state_dict()

    def _get_current_state_dict(self) -> dict:
        return dict(
            delay_min=self._delay_min.text(),
            delay_max=self._delay_max.text(),
            max_results=self._max_results.text(),
            timeout=self._request_timeout.text(),
            max_concurrent=self._max_concurrent.text(),
            headless=self._chk_headless.isChecked(),
            robots=self._chk_robots.isChecked(),
            bypass_cache=self._chk_bypass_cache.isChecked(),
            extract_social=self._chk_extract_social.isChecked(),
            scrape=self._chk_scrape_emails.isChecked(),
            debug=self._chk_debug_screenshots.isChecked(),
            paths=self._discovery_paths_edit.toPlainText(),
            blacklist=self._blacklist_edit.toPlainText(),
            whitelist=self._whitelist_edit.toPlainText(),
            proxy=self._chk_proxy.isChecked(),
            proxy_url=self._proxy_url.text(),
            proxy_port=self._proxy_port.text(),
            uas=self._user_agents.toPlainText(),
            lang=self._language_combo.currentData(),
            engine=self._engine_combo.currentData(),
            radius=self._default_radius_combo.currentData(),
            log_level=self._log_level_combo.currentData(),
            smtp_host=self._smtp_host_cfg.text(),
            smtp_port=self._smtp_port_cfg.text(),
            smtp_auth=self._chk_smtp_auth.isChecked(),
            smtp_tls=self._chk_smtp_tls.isChecked(),
            from_name=self._email_from_name.text(),
            reply_to=self._email_reply_to.text(),
            rot_mode=self._rotation_mode_combo.currentData(),
            rot_interval=self._rotation_interval.text(),
            notify=self._chk_notify.isChecked(),
            backup=self._chk_backup.isChecked(),
            auto_update=self._chk_auto_update.isChecked(),
            security=self._chk_security_enabled.isChecked(),
            export_dir=self._default_export_dir.text(),
            backup_dir=self._backup_dir.text(),
        )

    def _update_profile_summary(self) -> None:
        if not hasattr(self, "_rail_profile_summary"):
            return
        eng = self._engine_combo.currentText() or "Chromium"
        rad = self._default_radius_combo.currentText() or "10 km"
        smtp = self._smtp_host_cfg.text().strip() or "smtp.gmail.com"
        scan = "On" if self._chk_scrape_emails.isChecked() else "Off"
        bak = "On" if self._chk_backup.isChecked() else "Off"
        pin = "On" if self._chk_security_enabled.isChecked() else "Off"
        self._rail_profile_summary.setText(
            f"Browser: {eng} ({rad})\n"
            f"SMTP: {smtp}\n"
            f"Deep scan: {scan} · Backup: {bak} · PIN: {pin}"
        )

    def _sync_dirty_indicators(self, is_dirty: bool) -> None:
        self._save_bar.setVisible(is_dirty)
        if hasattr(self, "_rail_save_status"):
            if is_dirty:
                self._rail_save_status.setText("Pending edits")
                self._rail_save_status.setStyleSheet(
                    f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;"
                )
                self._rail_save_hint.setText("Use the bottom bar to save or reset.")
            else:
                self._rail_save_status.setText("Synced")
                self._rail_save_status.setStyleSheet(
                    f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;"
                )
                self._rail_save_hint.setText("All settings match your saved configuration.")

    def _smart_mark_dirty(self, *_args):
        self._update_profile_summary()
        current = self._get_current_state_dict()
        is_dirty = current != self._original_state
        if is_dirty != self._dirty:
            self._dirty = is_dirty
            self._sync_dirty_indicators(is_dirty)

    def _mark_dirty(self):
        self._smart_mark_dirty()

    def _mark_clean(self):
        self._dirty = False
        self._sync_dirty_indicators(False)

    def _update_ua_count(self):
        uas = [ua.strip() for ua in self._user_agents.toPlainText().splitlines() if ua.strip()]
        self._ua_count_lbl.setText(tr("settings.ua.agents_count", self._language).format(count=len(uas)))

    def _update_deep_scan_state(self):
        is_on = self._chk_scrape_emails.isChecked()
        self._discovery_paths_edit.setEnabled(is_on)
        self._debug_out_frame.setEnabled(is_on)

    def _on_proxy_toggled(self, enabled: bool):
        self._proxy_url.setEnabled(enabled)
        self._proxy_port.setEnabled(enabled)

    def _load_values(self):
        s = config_manager.settings
        self._delay_min.setText(str(s.default_delay_min))
        self._delay_max.setText(str(s.default_delay_max))
        self._max_results.setText(str(s.default_max_results))
        self._request_timeout.setText(str(getattr(s, "default_request_timeout", 30)))
        self._max_concurrent.setText(str(getattr(s, "max_concurrent_jobs", 5)))
        self._chk_headless.setChecked(s.default_headless)
        self._chk_robots.setChecked(s.default_respect_robots)
        self._chk_bypass_cache.setChecked(getattr(s, "default_bypass_cache", False))
        self._chk_extract_social.setChecked(getattr(s, "default_extract_social_profiles", False))
        self._chk_scrape_emails.setChecked(s.default_scrape_emails)
        self._chk_debug_screenshots.setChecked(s.debug_screenshots)
        self._discovery_paths_edit.setPlainText(", ".join(s.email_discovery_paths))
        self._blacklist_edit.setPlainText(", ".join(getattr(s, "blacklisted_domains", []) or []))
        self._whitelist_edit.setPlainText(", ".join(getattr(s, "whitelisted_domains", []) or []))

        self._chk_proxy.setChecked(s.proxy_enabled)
        main_proxy = s.proxies[0] if s.proxies else ""
        self._proxy_url.setText(main_proxy)
        self._proxy_url.setEnabled(s.proxy_enabled)
        self._proxy_port.setText(self._extract_proxy_port(main_proxy))
        self._proxy_port.setEnabled(s.proxy_enabled)
        self._user_agents.setPlainText("\n".join(s.user_agents))

        self._chk_notify.setChecked(getattr(s, "notify_job_completion", True))
        self._chk_backup.setChecked(getattr(s, "auto_backup", True))
        self._chk_auto_update.setChecked(getattr(s, "auto_update_enabled", True))
        self._chk_security_enabled.setChecked(getattr(s, "security_enabled", False))
        self._default_export_dir.setText(getattr(s, "default_export_dir", ""))
        self._backup_dir.setText(getattr(s, "backup_dir", ""))

        engine = getattr(s, "browser_engine", "chromium")
        for idx in range(self._engine_combo.count()):
            if self._engine_combo.itemData(idx) == engine:
                self._engine_combo.setCurrentIndex(idx)
                break

        target_language = get_language(getattr(s, "app_language", "en"))
        for idx in range(self._language_combo.count()):
            if self._language_combo.itemData(idx) == target_language:
                self._language_combo.setCurrentIndex(idx)
                break

        rot_mode = getattr(s, "email_rotation_mode", "pairs")
        for idx in range(self._rotation_mode_combo.count()):
            if self._rotation_mode_combo.itemData(idx) == rot_mode:
                self._rotation_mode_combo.setCurrentIndex(idx)
                break

        def_rad = int(s.last_search_radius if getattr(s, "last_search_radius", None) is not None else 200)
        for idx in range(self._default_radius_combo.count()):
            if self._default_radius_combo.itemData(idx) == def_rad:
                self._default_radius_combo.setCurrentIndex(idx)
                break

        lvl_val = str(getattr(s, "log_level", "INFO") or "INFO").upper()
        for idx in range(self._log_level_combo.count()):
            if self._log_level_combo.itemData(idx) == lvl_val:
                self._log_level_combo.setCurrentIndex(idx)
                break

        saved_theme = str(getattr(s, "theme", "light") or "light").lower()
        self.sync_theme_selection(saved_theme if saved_theme in ("light", "dark", "system") else "light")

        self._update_license_display()
        self._smtp_host_cfg.setText(getattr(s, "email_smtp_host", "smtp.gmail.com"))
        self._smtp_port_cfg.setText(getattr(s, "email_smtp_port", "587"))
        self._chk_smtp_auth.setChecked(getattr(s, "email_smtp_auth", True))
        self._chk_smtp_tls.setChecked(getattr(s, "email_smtp_tls", True))
        self._email_from_name.setText(getattr(s, "email_from_name", ""))
        self._email_reply_to.setText(getattr(s, "email_reply_to", ""))
        self._rotation_interval.setText(str(getattr(s, "email_rotation_interval", 35)))

        self._mark_clean()
        self._update_ua_count()
        self._update_profile_summary()
        self._snapshot_state()

    @staticmethod
    def _extract_proxy_port(proxy_url: str) -> str:
        if ":" not in proxy_url:
            return ""
        tail = proxy_url.rsplit(":", 1)[-1]
        return tail if tail.isdigit() else ""

    def _validate(self) -> bool:
        try:
            min_v = float(self._delay_min.text())
            max_v = float(self._delay_max.text())
        except ValueError:
            InfoBar.error("Validation Error", "Delays must be numbers", parent=self.window())
            return False

        if min_v >= max_v:
            InfoBar.error("Validation Error", "Min Delay must be less than Max Delay", parent=self.window())
            return False
        if self._chk_proxy.isChecked():
            url = self._proxy_url.text().strip()
            if not url:
                InfoBar.error("Validation Error", "Proxy URL is required", parent=self.window())
                return False
            if not _PROXY_RE.match(url):
                InfoBar.error("Validation Error", "URL must start with http://, https://, or socks5://", parent=self.window())
                return False
        return True

    def _save(self):
        if not self._validate():
            return
        paths = [p.strip().lower() for p in self._discovery_paths_edit.toPlainText().split(",") if p.strip()]
        blacklist = [
            d.strip().lower().lstrip("www.")
            for d in re.split(r"[,\n]+", self._blacklist_edit.toPlainText())
            if d.strip()
        ]
        whitelist = [
            d.strip().lower().lstrip("www.")
            for d in re.split(r"[,\n]+", self._whitelist_edit.toPlainText())
            if d.strip()
        ]
        user_agents = [ua.strip() for ua in self._user_agents.toPlainText().splitlines() if ua.strip()]

        previous_language = get_language(config_manager.settings.app_language)
        selected_language = get_language(self._language_combo.currentData() or "en")

        config_manager.update(
            default_delay_min=float(self._delay_min.text()),
            default_delay_max=float(self._delay_max.text()),
            default_max_results=int(float(self._max_results.text())),
            default_request_timeout=int(float(self._request_timeout.text() or "30")),
            default_headless=self._chk_headless.isChecked(),
            default_scrape_emails=self._chk_scrape_emails.isChecked(),
            default_respect_robots=self._chk_robots.isChecked(),
            default_bypass_cache=self._chk_bypass_cache.isChecked(),
            default_extract_social_profiles=self._chk_extract_social.isChecked(),
            debug_screenshots=self._chk_debug_screenshots.isChecked(),
            email_discovery_paths=paths,
            blacklisted_domains=blacklist,
            whitelisted_domains=whitelist,
            proxy_enabled=self._chk_proxy.isChecked(),
            proxies=[self._proxy_url.text().strip()] if self._proxy_url.text().strip() else [],
            user_agents=user_agents or config_manager.settings.user_agents,
            log_level=self._log_level_combo.currentData() or "INFO",
            app_language=selected_language,
            browser_engine=self._engine_combo.currentData(),
            last_search_radius=int(self._default_radius_combo.currentData() if self._default_radius_combo.currentData() is not None else 200),
            email_smtp_host=self._smtp_host_cfg.text().strip() or "smtp.gmail.com",
            email_smtp_port=self._smtp_port_cfg.text().strip() or "587",
            email_smtp_auth=self._chk_smtp_auth.isChecked(),
            email_smtp_tls=self._chk_smtp_tls.isChecked(),
            email_from_name=self._email_from_name.text().strip(),
            email_reply_to=self._email_reply_to.text().strip(),
            email_rotation_mode=self._rotation_mode_combo.currentData() or "pairs",
            email_rotation_interval=int(float(self._rotation_interval.text() or "35")),
            max_concurrent_jobs=int(float(self._max_concurrent.text() or "5")),
            notify_job_completion=self._chk_notify.isChecked(),
            default_export_dir=self._default_export_dir.text().strip(),
            auto_backup=self._chk_backup.isChecked(),
            backup_dir=self._backup_dir.text().strip(),
            auto_update_enabled=self._chk_auto_update.isChecked(),
            security_enabled=self._chk_security_enabled.isChecked(),
        )
        self._language = selected_language
        self._mark_clean()
        self._snapshot_state()
        InfoBar.success(tr("settings.saved", self._language), tr("settings.saved.body", self._language), duration=2000, parent=self.window())
        if selected_language != previous_language:
            InfoBar.info(tr("settings.title", self._language), tr("settings.language.restart", self._language), duration=3000, parent=self.window())

    def _reset(self):
        msg = ZugzwangDialog(
            tr("settings.dialog.reset.title", self._language),
            tr("settings.dialog.reset.body", self._language),
            self.window(),
        )
        if msg.exec():
            config_manager.reset()
            config_manager.update(email_discovery_paths=[
                "impressum", "kontakt", "karriere", "stellenangebote", "jobs",
                "bewerbung", "über uns", "team", "datenschutz", "kontaktformular",
            ])
            self._load_values()
            InfoBar.info("Restored", "Factory defaults applied", duration=2000, parent=self.window())

    def _download_backup(self):
        start_dir = self._backup_dir.text() or os.path.expanduser("~")
        default_name = f"zugzwang_backup_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"
        out_path, _ = QFileDialog.getSaveFileName(
            self,
            tr("settings.backup.download", self._language),
            os.path.join(start_dir, default_name),
            "Backup Archive (*.zip)",
        )
        if not out_path:
            return
        try:
            config_manager.flush()
            app_dir = Path(get_app_data_dir())
            settings_file = app_dir / "settings.json"
            db_file = Path(get_memory_db_path())
            with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                if settings_file.exists():
                    zf.write(settings_file, arcname="settings.json")
                if db_file.exists():
                    zf.write(db_file, arcname=db_file.name)
            InfoBar.success("Backup Saved", f"Exported backup to {os.path.basename(out_path)}.", duration=2500, parent=self.window())
        except Exception as e:
            InfoBar.error("Backup Failed", f"Could not create backup: {e}", duration=3000, parent=self.window())

    def _restore_backup(self):
        if orchestrator.is_running:
            InfoBar.warning(tr("monitor.status.running", self._language), "Stop current job first.", parent=self.window())
            return

        start_dir = self._backup_dir.text() or os.path.expanduser("~")
        in_path, _ = QFileDialog.getOpenFileName(
            self,
            tr("settings.backup.restore", self._language),
            start_dir,
            "Backup Files (*.zip *.db)",
        )
        if not in_path:
            return

        msg = ZugzwangDialog(
            tr("settings.backup.restore", self._language),
            "Restoring from this backup will replace your current settings and leads database. Continue?",
            self.window(),
        )
        if not msg.exec():
            return

        try:
            app_dir = Path(get_app_data_dir())
            db_file = Path(get_memory_db_path())
            if in_path.lower().endswith(".zip"):
                with zipfile.ZipFile(in_path, "r") as zf:
                    for member in zf.namelist():
                        base = os.path.basename(member)
                        if base == "settings.json":
                            with zf.open(member) as src, open(app_dir / "settings.json", "wb") as dst:
                                shutil.copyfileobj(src, dst)
                        elif base == db_file.name or base.endswith(".db"):
                            db_file.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(member) as src, open(db_file, "wb") as dst:
                                shutil.copyfileobj(src, dst)
            else:
                db_file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(in_path, db_file)

            config_manager.reload_trial_state()
            self._load_values()
            self._refresh_db_labels()
            InfoBar.success("Backup Restored", "Settings and database restored successfully.", duration=2500, parent=self.window())
        except Exception as e:
            InfoBar.error("Restore Failed", f"Could not restore backup: {e}", duration=3000, parent=self.window())

    def _refresh_db_labels(self):
        leads_count = len(orchestrator.get_app_memory_records())
        db_path = get_memory_db_path()
        db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
        db_size_str = f"{db_bytes / (1024 * 1024):.1f} MB" if db_bytes >= 1024 * 1024 else f"{max(1, db_bytes // 1024) if db_bytes > 0 else 0} KB"
        self._env_leads_lbl.setText(tr("settings.env.records", self._language).format(count=leads_count))
        self._env_dbsize_lbl.setText(db_size_str)
        if hasattr(self, "_rail_db_lbl"):
            self._rail_db_lbl.setText(f"{leads_count} saved leads · {db_size_str}")

    def _clear_saved_leads(self):
        if orchestrator.is_running:
            InfoBar.warning(tr("monitor.status.running", self._language), "Stop current job first.", parent=self.window())
            return

        msg = ZugzwangDialog(
            tr("settings.dialog.wipe.title", self._language),
            tr("settings.dialog.wipe.body", self._language),
            self.window(),
            destructive=True,
        )
        if msg.exec():
            try:
                orchestrator.clear_app_memory()
                self._refresh_db_labels()
                InfoBar.success("Cleaned", "Saved leads DB cleared", duration=2000, parent=self.window())
            except Exception as e:
                InfoBar.error("Clean Failed", f"Could not clear saved leads: {e}", parent=self.window())

    def _clear_cached_appdata(self):
        if orchestrator.is_running:
            InfoBar.warning(tr("monitor.status.running", self._language), "Stop current job first.", parent=self.window())
            return
        if self._cache_cleanup_in_progress:
            return

        msg = ZugzwangDialog(
            tr("settings.dialog.clean_cache.title", self._language),
            tr("settings.dialog.clean_cache.body", self._language),
            self.window(),
            destructive=False,
        )
        if msg.exec():
            self._cache_cleanup_in_progress = True
            self._clean_cache_btn.setEnabled(False)
            config_manager.clear_cached_app_data_async()

    def _on_cache_cleanup_finished(self, success: bool, error: str):
        if not self._cache_cleanup_in_progress:
            return
        self._cache_cleanup_in_progress = False
        self._clean_cache_btn.setEnabled(True)

        if success:
            self._load_values()
            InfoBar.success("Cache Cleaned", "Old AppData settings were reset. SMTP and saved leads were preserved.", duration=2500, parent=self.window())
        else:
            InfoBar.error("Cleanup Failed", f"Could not clean cached AppData: {error}", parent=self.window())

    def _trigger_update_check(self):
        if self._pending_update:
            version, url, notes = self._pending_update
            self._show_app_update(version, url, notes)
            return

        self._check_update_btn.setEnabled(False)
        self._check_update_btn.setText("Checking...")
        self._update_card_desc.setText("Checking GitHub for updates...")
        self._update_card_desc.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; background: transparent; border: none;")

        try:
            from ..services.update_service import UpdateService
            self._update_svc = UpdateService(self)
            self._update_svc.update_available.connect(self._on_update_available)
            self._update_svc.no_update_available.connect(self._on_no_update)
            self._update_svc.check()
        except Exception as e:
            InfoBar.warning("Check Failed", str(e), duration=3000, parent=self.window())
            self._check_update_btn.setEnabled(True)
            self._check_update_btn.setText(tr("settings.update.button", self._language).capitalize())
            self._update_card_desc.setText(tr("settings.update.desc", self._language))

    def _show_app_update(self, version: str, url: str, release_notes: str = ""):
        win = self.window()
        if win and hasattr(win, "_show_update_dialog"):
            win._show_update_dialog(version, url, release_notes)
        else:
            self._show_local_update_dialog(version, url, release_notes)

    def _on_update_available(self, version: str, url: str, release_notes: str = ""):
        self._pending_update = (version, url, release_notes)
        self._check_update_btn.setEnabled(True)
        self._check_update_btn.setText("Update now")
        self._update_card_desc.setText(f"Version {version} is available! Ready to install.")
        self._update_card_desc.setStyleSheet(f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 600; background: transparent; border: none;")
        self._show_app_update(version, url, release_notes)

    def _show_local_update_dialog(self, version: str, url: str, release_notes: str = ""):
        from .update_dialog import UpdateDialog
        self._update_dialog = UpdateDialog(version, url, self.window() or self, release_notes=release_notes)
        self._update_dialog.update_started.connect(self._on_local_update_started)
        self._update_dialog.show()

    def _on_local_update_started(self, url: str):
        if hasattr(self, "_update_svc") and self._update_svc:
            self._update_svc.start_download(
                url,
                progress_callback=self._update_dialog.set_progress,
                finished_callback=self._on_local_update_downloaded,
                error_callback=self._update_dialog.set_error,
            )

    def _on_local_update_downloaded(self, path: str):
        if hasattr(self, "_update_dialog") and self._update_dialog:
            self._update_dialog.set_finished()
        QTimer.singleShot(800, lambda: self._update_svc.apply_update(path))

    def _on_no_update(self):
        self._pending_update = None
        self._check_update_btn.setEnabled(True)
        self._check_update_btn.setText(tr("settings.update.button", self._language).capitalize())
        Theme.refresh_all()
        self._update_card_desc.setText(f"Zugzwang is up to date (v{APP_VERSION}, build {APP_BUILD}).")
        self._update_card_desc.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; background: transparent; border: none;")
        InfoBar.info(
            "Up to Date",
            f"You are running the latest version of Zugzwang (v{APP_VERSION}).",
            duration=3000, parent=self.window(),
        )
