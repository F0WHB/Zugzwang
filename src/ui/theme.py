"""
ZUGZWANG - Design System (Theme)
Cool, European-professional Deep Navy + Clean White + Cobalt Blue design system
with intentional Light and Dark modes matching the ZUGZWANG web workspace.
"""

from __future__ import annotations

import inspect
import weakref
from typing import Callable

from PySide6.QtGui import QColor


_LIGHT_PALETTE: dict[str, str] = {
    # Surfaces & Canvas (One Light)
    "BG_OBSIDIAN": "#F5F5F5",
    "BG_ZINC": "#FFFFFF",
    "BG_SURFACE_2": "#EAEAEB",
    "BG_INPUT": "#FFFFFF",
    "BG_INPUT_ALT": "#F8F8F9",
    "BG_GLASS": "#FFFFFF",
    "BG_HOVER": "#E4E4E7",
    "BG_HOVER_LIGHT": "#F2F2F4",

    # Hairline Borders
    "BORDER_LIGHT": "#E2E2E6",
    "BORDER_STRONG": "#CFCFD5",
    "BORDER_SUBTLE": "#ECECEF",

    # Accent (One Light Blue)
    "ACCENT_PRIMARY": "#4078F2",
    "ACCENT_HOVER": "#2F66DF",
    "ACCENT_PRESSED": "#2554BD",
    "ACCENT_INK": "#FFFFFF",
    "ACCENT_SOFT": "#EBF1FE",
    "ACCENT_BORDER": "#C2D4FA",
    "ACCENT_ACTIVE_TEXT": "#2D62D4",
    "ACCENT_SECONDARY": "rgba(64, 120, 242, 0.10)",

    # Semantic (One Light toned)
    "SUCCESS": "#50A14F",
    "SUCCESS_HOVER": "#3E8B3D",
    "SUCCESS_SOFT": "rgba(80, 161, 79, 0.11)",
    "SUCCESS_SOFT_HEX": "#EDF7ED",
    "SUCCESS_BORDER": "#B9E1B8",
    "DANGER": "#E45649",
    "DANGER_TEXT": "#C93B2F",
    "DANGER_HOVER": "#CA3E31",
    "DANGER_SOFT": "#FCECEB",
    "DANGER_BORDER": "#F4C2BE",
    "WARNING": "#C18401",
    "WARNING_HOVER": "#A67000",
    "WARNING_SOFT": "#FDF5E6",
    "INFO": "#4078F2",

    # Typography (One Light #383A42)
    "TEXT_PRIMARY": "#383A42",
    "TEXT_SECONDARY": "#696C77",
    "TEXT_TERTIARY": "#9E9FA8",

    # Secondary Buttons
    "BTN_SEC_BG": "#EAEAEB",
    "BTN_SEC_HOVER": "#DFDFE2",
    "BTN_SEC_PRESSED": "#D4D4D8",
    "BTN_SEC_TEXT": "#383A42",
    "BTN_SEC_BORDER": "#D8D8DD",
    "BTN_DISABLED_BG": "#F5F5F5",
    "BTN_DISABLED_TEXT": "#A0A1A7",

    # Switches
    "SWITCH_ON_BG": "#383A42",
    "SWITCH_ON_KNOB": "#FFFFFF",
    "SWITCH_OFF_BG": "#DCDCE0",
    "SWITCH_OFF_KNOB": "#FFFFFF",
    "SWITCH_OFF_BORDER": "#CFCFD5",

    # Shell / Header / Scrollbar / Tooltip
    "HEADER_BG": "#FFFFFF",
    "HEADER_NAV_HOVER_BG": "#F0F0F2",
    "HEADER_NAV_ACTIVE_BG": "#EBF1FE",
    "HEADER_NAV_ACTIVE_BORDER": "#C2D4FA",
    "HEADER_NAV_ACTIVE_TEXT": "#2D62D4",
    "SCROLLBAR_HANDLE": "#CFCFD5",
    "SCROLLBAR_HOVER": "#A0A1A7",
    "TOOLTIP_BG": "#FFFFFF",
    "TOOLTIP_BORDER": "#DCDCE0",
    "TOOLTIP_TEXT": "#383A42",
}

_DARK_PALETTE: dict[str, str] = {
    # Surfaces & Canvas (Neutral Graphite Dark)
    "BG_OBSIDIAN": "#141415",
    "BG_ZINC": "#19191B",
    "BG_SURFACE_2": "#232325",
    "BG_INPUT": "#161618",
    "BG_INPUT_ALT": "#19191B",
    "BG_GLASS": "#19191B",
    "BG_HOVER": "#2B2B2E",
    "BG_HOVER_LIGHT": "#1F1F22",

    # Hairline Borders
    "BORDER_LIGHT": "#2B2B2E",
    "BORDER_STRONG": "#3A3A3F",
    "BORDER_SUBTLE": "#222225",

    # Accent (Crisp Blue matching One Light)
    "ACCENT_PRIMARY": "#5B8CFF",
    "ACCENT_HOVER": "#7AA2FF",
    "ACCENT_PRESSED": "#4578F0",
    "ACCENT_INK": "#FFFFFF",
    "ACCENT_SOFT": "#1D2B49",
    "ACCENT_BORDER": "#2F4A80",
    "ACCENT_ACTIVE_TEXT": "#8CB0FF",
    "ACCENT_SECONDARY": "rgba(91, 140, 255, 0.14)",

    # Semantic
    "SUCCESS": "#4CC38A",
    "SUCCESS_HOVER": "#62D49E",
    "SUCCESS_SOFT": "rgba(76, 195, 138, 0.14)",
    "SUCCESS_SOFT_HEX": "#162A22",
    "SUCCESS_BORDER": "#275340",
    "DANGER": "#E5484D",
    "DANGER_TEXT": "#F28B8E",
    "DANGER_HOVER": "#F06064",
    "DANGER_SOFT": "#2C181A",
    "DANGER_BORDER": "#52282C",
    "WARNING": "#E5A94D",
    "WARNING_HOVER": "#F0BC6B",
    "WARNING_SOFT": "#2D2416",
    "INFO": "#5B8CFF",

    # Typography
    "TEXT_PRIMARY": "#EDEDED",
    "TEXT_SECONDARY": "#A1A1A6",
    "TEXT_TERTIARY": "#85858B",

    # Secondary Buttons
    "BTN_SEC_BG": "#232325",
    "BTN_SEC_HOVER": "#2E2E32",
    "BTN_SEC_PRESSED": "#1C1C1F",
    "BTN_SEC_TEXT": "#EDEDED",
    "BTN_SEC_BORDER": "#2E2E32",
    "BTN_DISABLED_BG": "#19191B",
    "BTN_DISABLED_TEXT": "#636369",

    # Switches (neutral slate so toggles match One Light feel without loud color)
    "SWITCH_ON_BG": "#D4D4D8",
    "SWITCH_ON_KNOB": "#141415",
    "SWITCH_OFF_BG": "#232325",
    "SWITCH_OFF_KNOB": "#A1A1A6",
    "SWITCH_OFF_BORDER": "#3A3A3F",

    # Shell / Header / Scrollbar / Tooltip
    "HEADER_BG": "#19191B",
    "HEADER_NAV_HOVER_BG": "#232325",
    "HEADER_NAV_ACTIVE_BG": "#1D2B49",
    "HEADER_NAV_ACTIVE_BORDER": "#2F4A80",
    "HEADER_NAV_ACTIVE_TEXT": "#EDEDED",
    "SCROLLBAR_HANDLE": "#3A3A3F",
    "SCROLLBAR_HOVER": "#525259",
    "TOOLTIP_BG": "#232325",
    "TOOLTIP_BORDER": "#3A3A3F",
    "TOOLTIP_TEXT": "#EDEDED",
}


class Theme:
    MODE: str = "light"
    PREF: str = "light"
    _bindings: list[tuple[weakref.ref, Callable]] = []

    # Active palette attributes (initialized to light defaults below)
    BG_OBSIDIAN = _LIGHT_PALETTE["BG_OBSIDIAN"]
    BG_ZINC = _LIGHT_PALETTE["BG_ZINC"]
    BG_SURFACE_2 = _LIGHT_PALETTE["BG_SURFACE_2"]
    BG_INPUT = _LIGHT_PALETTE["BG_INPUT"]
    BG_INPUT_ALT = _LIGHT_PALETTE["BG_INPUT_ALT"]
    BG_GLASS = _LIGHT_PALETTE["BG_GLASS"]
    BG_HOVER = _LIGHT_PALETTE["BG_HOVER"]
    BG_HOVER_LIGHT = _LIGHT_PALETTE["BG_HOVER_LIGHT"]

    BORDER_LIGHT = _LIGHT_PALETTE["BORDER_LIGHT"]
    BORDER_STRONG = _LIGHT_PALETTE["BORDER_STRONG"]
    BORDER_SUBTLE = _LIGHT_PALETTE["BORDER_SUBTLE"]

    ACCENT_PRIMARY = _LIGHT_PALETTE["ACCENT_PRIMARY"]
    ACCENT_HOVER = _LIGHT_PALETTE["ACCENT_HOVER"]
    ACCENT_PRESSED = _LIGHT_PALETTE["ACCENT_PRESSED"]
    ACCENT_INK = _LIGHT_PALETTE["ACCENT_INK"]
    ACCENT_SOFT = _LIGHT_PALETTE["ACCENT_SOFT"]
    ACCENT_BORDER = _LIGHT_PALETTE["ACCENT_BORDER"]
    ACCENT_ACTIVE_TEXT = _LIGHT_PALETTE["ACCENT_ACTIVE_TEXT"]
    ACCENT_SECONDARY = _LIGHT_PALETTE["ACCENT_SECONDARY"]

    SUCCESS = _LIGHT_PALETTE["SUCCESS"]
    SUCCESS_HOVER = _LIGHT_PALETTE["SUCCESS_HOVER"]
    SUCCESS_SOFT = _LIGHT_PALETTE["SUCCESS_SOFT"]
    SUCCESS_SOFT_HEX = _LIGHT_PALETTE["SUCCESS_SOFT_HEX"]
    SUCCESS_BORDER = _LIGHT_PALETTE["SUCCESS_BORDER"]
    DANGER = _LIGHT_PALETTE["DANGER"]
    DANGER_TEXT = _LIGHT_PALETTE["DANGER_TEXT"]
    DANGER_HOVER = _LIGHT_PALETTE["DANGER_HOVER"]
    DANGER_SOFT = _LIGHT_PALETTE["DANGER_SOFT"]
    DANGER_BORDER = _LIGHT_PALETTE["DANGER_BORDER"]
    WARNING = _LIGHT_PALETTE["WARNING"]
    WARNING_HOVER = _LIGHT_PALETTE["WARNING_HOVER"]
    WARNING_SOFT = _LIGHT_PALETTE["WARNING_SOFT"]
    INFO = _LIGHT_PALETTE["INFO"]

    TEXT_PRIMARY = _LIGHT_PALETTE["TEXT_PRIMARY"]
    TEXT_SECONDARY = _LIGHT_PALETTE["TEXT_SECONDARY"]
    TEXT_TERTIARY = _LIGHT_PALETTE["TEXT_TERTIARY"]

    BTN_SEC_BG = _LIGHT_PALETTE["BTN_SEC_BG"]
    BTN_SEC_HOVER = _LIGHT_PALETTE["BTN_SEC_HOVER"]
    BTN_SEC_PRESSED = _LIGHT_PALETTE["BTN_SEC_PRESSED"]
    BTN_SEC_TEXT = _LIGHT_PALETTE["BTN_SEC_TEXT"]
    BTN_SEC_BORDER = _LIGHT_PALETTE["BTN_SEC_BORDER"]
    BTN_DISABLED_BG = _LIGHT_PALETTE["BTN_DISABLED_BG"]
    BTN_DISABLED_TEXT = _LIGHT_PALETTE["BTN_DISABLED_TEXT"]

    SWITCH_ON_BG = _LIGHT_PALETTE["SWITCH_ON_BG"]
    SWITCH_ON_KNOB = _LIGHT_PALETTE["SWITCH_ON_KNOB"]
    SWITCH_OFF_BG = _LIGHT_PALETTE["SWITCH_OFF_BG"]
    SWITCH_OFF_KNOB = _LIGHT_PALETTE["SWITCH_OFF_KNOB"]
    SWITCH_OFF_BORDER = _LIGHT_PALETTE["SWITCH_OFF_BORDER"]

    HEADER_BG = _LIGHT_PALETTE["HEADER_BG"]
    HEADER_NAV_HOVER_BG = _LIGHT_PALETTE["HEADER_NAV_HOVER_BG"]
    HEADER_NAV_ACTIVE_BG = _LIGHT_PALETTE["HEADER_NAV_ACTIVE_BG"]
    HEADER_NAV_ACTIVE_BORDER = _LIGHT_PALETTE["HEADER_NAV_ACTIVE_BORDER"]
    HEADER_NAV_ACTIVE_TEXT = _LIGHT_PALETTE["HEADER_NAV_ACTIVE_TEXT"]
    SCROLLBAR_HANDLE = _LIGHT_PALETTE["SCROLLBAR_HANDLE"]
    SCROLLBAR_HOVER = _LIGHT_PALETTE["SCROLLBAR_HOVER"]
    TOOLTIP_BG = _LIGHT_PALETTE["TOOLTIP_BG"]
    TOOLTIP_BORDER = _LIGHT_PALETTE["TOOLTIP_BORDER"]
    TOOLTIP_TEXT = _LIGHT_PALETTE["TOOLTIP_TEXT"]

    # Legacy Aliases
    BG_DARK = BG_OBSIDIAN
    BG_ELEVATED = BG_ZINC
    ACCENT_BLUE = ACCENT_PRIMARY
    ACCENT_BLUE_HOVER = ACCENT_HOVER
    TEXT_SUBTLE = TEXT_TERTIARY
    BORDER_ULTRA_LIGHT = BORDER_SUBTLE

    # Geometry Tokens
    RADIUS_CARD = 14
    RADIUS_BUTTON = 8
    _FONTS_LOADED = False

    @classmethod
    def ensure_fonts(cls) -> None:
        if cls._FONTS_LOADED:
            return
        try:
            import sys
            from pathlib import Path
            from PySide6.QtGui import QFontDatabase
            from PySide6.QtWidgets import QApplication
            if QApplication.instance() is None:
                return
            base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent.parent))
            fonts_dir = base / "src" / "ui" / "assets" / "fonts"
            for ttf in sorted(fonts_dir.glob("GoogleSans-*.ttf")):
                try:
                    QFontDatabase.addApplicationFontFromData(ttf.read_bytes())
                except Exception:
                    QFontDatabase.addApplicationFont(str(ttf))
            cls._FONTS_LOADED = True
        except Exception:
            pass

    @classmethod
    def is_dark(cls) -> bool:
        return cls.MODE != "light"

    @classmethod
    def resolve_mode(cls, pref: str | None) -> str:
        raw = str(pref or "").strip().lower()
        if raw == "dark":
            return "dark"
        if raw == "system":
            try:
                from PySide6.QtCore import Qt
                from PySide6.QtWidgets import QApplication
                app = QApplication.instance()
                if app is not None and app.styleHints().colorScheme() == Qt.ColorScheme.Dark:
                    return "dark"
            except Exception:
                pass
            return "light"
        return "light"

    @classmethod
    def set_mode(cls, mode: str) -> str:
        cls.ensure_fonts()
        raw = str(mode or "").strip().lower()
        cls.PREF = raw if raw in ("light", "dark", "system") else "light"
        norm = cls.resolve_mode(cls.PREF)
        cls.MODE = norm
        palette = _LIGHT_PALETTE if norm == "light" else _DARK_PALETTE
        for key, value in palette.items():
            setattr(cls, key, value)
        cls.BG_DARK = cls.BG_OBSIDIAN
        cls.BG_ELEVATED = cls.BG_ZINC
        cls.ACCENT_BLUE = cls.ACCENT_PRIMARY
        cls.ACCENT_BLUE_HOVER = cls.ACCENT_HOVER
        cls.TEXT_SUBTLE = cls.TEXT_TERTIARY
        cls.BORDER_ULTRA_LIGHT = cls.BORDER_SUBTLE
        return norm

    @classmethod
    def bind(cls, widget, updater: Callable):
        """Apply a dynamic style/refresh callback now and on every future theme change."""
        try:
            sig = inspect.signature(updater)
            needs_widget = any(
                p.default is inspect.Parameter.empty
                and p.kind in (inspect.Parameter.POSITIONAL_ONLY, inspect.Parameter.POSITIONAL_OR_KEYWORD)
                for p in sig.parameters.values()
            )
        except (ValueError, TypeError):
            needs_widget = False

        def _invoke(w):
            res = updater(w) if needs_widget else updater()
            if isinstance(res, str) and w.styleSheet() != res:
                w.setStyleSheet(res)

        _invoke(widget)
        cls._bindings = [
            (ref, fn)
            for ref, fn in cls._bindings
            if ref() is not None and ref() is not widget
        ]
        cls._bindings.append((weakref.ref(widget), _invoke))
        return widget

    @classmethod
    def refresh_all(cls) -> None:
        alive: list[tuple[weakref.ref, Callable]] = []
        for ref, fn in cls._bindings:
            widget = ref()
            if widget is None:
                continue
            try:
                fn(widget)
                alive.append((ref, fn))
            except RuntimeError:
                pass
        cls._bindings = alive

    @staticmethod
    def borderless_card() -> str:
        return f"""
            background: {Theme.BG_ZINC};
            border: 1px solid {Theme.BORDER_LIGHT};
            border-radius: {Theme.RADIUS_CARD}px;
        """

    @staticmethod
    def glass_card(radius: int = 12) -> str:
        return f"""
            background: {Theme.BG_ZINC};
            border: 1px solid {Theme.BORDER_LIGHT};
            border-radius: {radius}px;
        """

    @staticmethod
    def vibrant_glow(color: str | None = None, opacity: float = 0.24) -> str:
        c = QColor(color or Theme.ACCENT_PRIMARY)
        return f"rgba({c.red()}, {c.green()}, {c.blue()}, {opacity})"

    @staticmethod
    def zugzwang_button(radius: int | None = None) -> str:
        """Secondary button — clean slate surface matching Light/Dark palette."""
        r = Theme.RADIUS_BUTTON if radius is None else radius
        return f"""
            QPushButton {{
                background: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BTN_SEC_BORDER};
                border-radius: {r}px;
                color: {Theme.BTN_SEC_TEXT};
                font-family: 'Google Sans';
                font-weight: 500;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 14px;
                outline: none;
            }}
            QPushButton:hover {{
                background: {Theme.BTN_SEC_HOVER};
                border-color: {Theme.BORDER_STRONG};
            }}
            QPushButton:pressed {{ background: {Theme.BTN_SEC_PRESSED}; }}
            QPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background: {Theme.BTN_DISABLED_BG};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def zugzwang_primary_button(radius: int | None = None) -> str:
        """Primary CTA button — Cobalt Blue."""
        r = Theme.RADIUS_BUTTON if radius is None else radius
        return f"""
            QPushButton {{
                background: {Theme.ACCENT_PRIMARY};
                border: 1px solid {Theme.ACCENT_PRIMARY};
                border-radius: {r}px;
                color: {Theme.ACCENT_INK};
                font-family: 'Google Sans';
                font-weight: 600;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 16px;
                outline: none;
            }}
            QPushButton:hover {{ background: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background: {Theme.ACCENT_PRESSED}; border-color: {Theme.ACCENT_PRESSED}; }}
            QPushButton:disabled {{
                background: {Theme.BTN_DISABLED_BG};
                color: {Theme.BTN_DISABLED_TEXT};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def primary_button() -> str:
        return Theme.zugzwang_primary_button()

    @staticmethod
    def secondary_button() -> str:
        return Theme.zugzwang_button()

    @staticmethod
    def unified_button() -> str:
        return Theme.zugzwang_button()

    @staticmethod
    def zugzwang_danger_button() -> str:
        """Subtle destructive/danger button."""
        return f"""
            QPushButton {{
                background-color: {Theme.DANGER_SOFT};
                border: 1px solid {Theme.DANGER_BORDER};
                border-radius: {Theme.RADIUS_BUTTON}px;
                color: {Theme.DANGER_TEXT};
                font-family: 'Google Sans';
                font-weight: 600;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 14px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: {Theme.DANGER}; color: #FFFFFF; border-color: {Theme.DANGER}; }}
            QPushButton:pressed {{ background-color: {Theme.DANGER_HOVER}; color: #FFFFFF; }}
            QPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background-color: {Theme.BTN_DISABLED_BG};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def danger_button() -> str:
        return Theme.zugzwang_danger_button()

    @staticmethod
    def zugzwang_destructive_button() -> str:
        """Solid destructive CTA button."""
        return f"""
            QPushButton {{
                background-color: {Theme.DANGER};
                border: 1px solid {Theme.DANGER};
                border-radius: 8px;
                color: #FFFFFF;
                font-family: 'Google Sans';
                font-weight: 600;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 16px;
            }}
            QPushButton:hover {{ background-color: {Theme.DANGER_HOVER}; border-color: {Theme.DANGER_HOVER}; }}
            QPushButton:pressed {{ opacity: 0.9; }}
            QPushButton:disabled {{
                background-color: {Theme.BTN_DISABLED_BG};
                color: {Theme.BTN_DISABLED_TEXT};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def destructive_button() -> str:
        return Theme.zugzwang_destructive_button()

    @staticmethod
    def zugzwang_warning_button() -> str:
        return f"""
            QPushButton {{
                background-color: {Theme.WARNING_SOFT};
                border: 1px solid {Theme.WARNING};
                border-radius: {Theme.RADIUS_BUTTON}px;
                color: {Theme.WARNING};
                font-family: 'Google Sans';
                font-weight: 600;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 14px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: {Theme.WARNING}; color: #FFFFFF; }}
            QPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background-color: {Theme.BTN_DISABLED_BG};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def zugzwang_success_button() -> str:
        return f"""
            QPushButton {{
                background-color: {Theme.SUCCESS_SOFT_HEX};
                border: 1px solid {Theme.SUCCESS_BORDER};
                border-radius: {Theme.RADIUS_BUTTON}px;
                color: {Theme.SUCCESS};
                font-family: 'Google Sans';
                font-weight: 600;
                font-size: 12.5px;
                letter-spacing: 0px;
                padding: 0 14px;
                outline: none;
            }}
            QPushButton:hover {{ background-color: {Theme.SUCCESS}; color: #FFFFFF; border-color: {Theme.SUCCESS}; }}
            QPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background-color: {Theme.BTN_DISABLED_BG};
                border-color: {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def success_button() -> str:
        return Theme.zugzwang_success_button()

    @staticmethod
    def unified_icon_button(size: int | None = None, radius: int = 10) -> str:
        size_rules = f"min-width: {size}px; min-height: {size}px; max-width: {size}px; max-height: {size}px;" if size else ""
        return f"""
            QPushButton, TransparentToolButton, TransparentPushButton {{
                background: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: {radius}px;
                color: {Theme.TEXT_SECONDARY};
                padding: 0;
                {size_rules}
            }}
            QPushButton:hover, TransparentToolButton:hover, TransparentPushButton:hover {{
                background: {Theme.BTN_SEC_HOVER};
                border: 1px solid {Theme.BORDER_STRONG};
                color: {Theme.TEXT_PRIMARY};
            }}
            QPushButton:pressed, TransparentToolButton:pressed, TransparentPushButton:pressed {{
                background: {Theme.BTN_SEC_PRESSED};
            }}
            QPushButton:disabled, TransparentToolButton:disabled, TransparentPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background: {Theme.BTN_DISABLED_BG};
                border: 1px solid {Theme.BORDER_SUBTLE};
            }}
        """

    @staticmethod
    def line_edit() -> str:
        return f"""
            LineEdit, QLineEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding: 4px 12px;
                font-family: 'Google Sans';
                font-size: 14px;
            }}
            LineEdit:focus, QLineEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                background: {Theme.BG_INPUT};
            }}
        """

    @staticmethod
    def combo_box() -> str:
        return f"""
            ComboBox, EditableComboBox, QComboBox {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding: 4px 12px;
                font-family: "Google Sans", "-apple-system", sans-serif;
                font-size: 14px;
            }}
            ComboBox:hover, EditableComboBox:hover, QComboBox:hover {{
                background: {Theme.BG_SURFACE_2};
            }}
            ComboBox:focus, EditableComboBox:focus, QComboBox:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
            }}
        """

    @staticmethod
    def text_edit() -> str:
        return f"""
            TextEdit, PlainTextEdit, QTextEdit, QPlainTextEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-bottom: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 8px;
                padding: 10px;
                color: {Theme.TEXT_PRIMARY};
                font-size: 13px;
            }}
            TextEdit:focus, PlainTextEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                border-bottom: 1px solid {Theme.ACCENT_PRIMARY};
                background: {Theme.BG_INPUT};
            }}
        """

    @staticmethod
    def global_app_stylesheet() -> str:
        """Global baseline stylesheet driven by the active Light or Dark Theme tokens."""
        return f"""
            QLabel {{
                background: transparent;
                border: none;
            }}

            QPushButton {{
                background: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BTN_SEC_BORDER};
                border-radius: {Theme.RADIUS_BUTTON}px;
                color: {Theme.BTN_SEC_TEXT};
                font-family: "Google Sans", "-apple-system", sans-serif;
                font-weight: 600;
                font-size: 12px;
                padding: 0 16px;
            }}
            QPushButton:hover {{
                background: {Theme.BTN_SEC_HOVER};
                border-color: {Theme.BORDER_STRONG};
            }}
            QPushButton:pressed {{
                background: {Theme.BTN_SEC_PRESSED};
            }}
            QPushButton:disabled {{
                color: {Theme.BTN_DISABLED_TEXT};
                background: {Theme.BTN_DISABLED_BG};
                border-color: {Theme.BORDER_SUBTLE};
            }}

            PrimaryPushButton {{
                background: {Theme.ACCENT_PRIMARY};
                border: 1px solid {Theme.ACCENT_PRIMARY};
                border-radius: {Theme.RADIUS_BUTTON}px;
                color: {Theme.ACCENT_INK};
                font-weight: 600;
                font-size: 12.5px;
            }}
            PrimaryPushButton:hover {{ background: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}
            PrimaryPushButton:pressed {{ background: {Theme.ACCENT_PRESSED}; border-color: {Theme.ACCENT_PRESSED}; }}
            PrimaryPushButton:disabled {{
                background: {Theme.BTN_DISABLED_BG};
                color: {Theme.BTN_DISABLED_TEXT};
                border-color: {Theme.BORDER_SUBTLE};
            }}

            LineEdit, QLineEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding: 0 12px;
                font-size: 13px;
                font-family: 'Google Sans';
                selection-background-color: {Theme.ACCENT_SOFT};
                selection-color: {Theme.TEXT_PRIMARY};
            }}
            LineEdit:focus, QLineEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                background: {Theme.BG_INPUT};
            }}
            LineEdit:disabled, QLineEdit:disabled {{
                background: {Theme.BG_SURFACE_2};
                color: {Theme.TEXT_TERTIARY};
                border: 1px solid {Theme.BORDER_LIGHT};
            }}

            TextEdit, PlainTextEdit, QTextEdit, QPlainTextEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 8px;
                padding: 8px 12px;
                color: {Theme.TEXT_PRIMARY};
                font-size: 13px;
                font-family: 'Google Sans';
                selection-background-color: {Theme.ACCENT_SOFT};
                selection-color: {Theme.TEXT_PRIMARY};
            }}
            TextEdit:focus, PlainTextEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                background: {Theme.BG_INPUT};
            }}

            ComboBox, EditableComboBox, QComboBox {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding: 0 12px;
                font-size: 13px;
                font-family: 'Google Sans';
            }}
            ComboBox:hover, EditableComboBox:hover, QComboBox:hover {{
                background: {Theme.BG_SURFACE_2};
            }}
            ComboBox:focus, EditableComboBox:focus, QComboBox:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
            }}
            ComboBox::drop-down, EditableComboBox::drop-down, QComboBox::drop-down {{
                border: none;
                background: transparent;
            }}

            QScrollBar:vertical {{
                border: none;
                background: transparent;
                width: 6px;
                margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {Theme.SCROLLBAR_HANDLE};
                min-height: 20px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {Theme.SCROLLBAR_HOVER};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
                border: none;
                background: none;
            }}
            QScrollBar:horizontal {{
                border: none;
                background: transparent;
                height: 6px;
                margin: 0;
            }}
            QScrollBar::handle:horizontal {{
                background: {Theme.SCROLLBAR_HANDLE};
                min-width: 20px;
                border-radius: 3px;
            }}
            QScrollBar::handle:horizontal:hover {{
                background: {Theme.SCROLLBAR_HOVER};
            }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
                width: 0px;
                border: none;
                background: none;
            }}

            QToolTip {{
                background: {Theme.TOOLTIP_BG};
                border: 1px solid {Theme.TOOLTIP_BORDER};
                border-radius: 8px;
                padding: 6px 12px;
                color: {Theme.TOOLTIP_TEXT};
                font-family: 'Google Sans', sans-serif;
                font-size: 13px;
            }}
        """
