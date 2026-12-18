"""
ZUGZWANG - Settings Page
Apple macOS System Preferences — Obsidian Edition.
"""

from __future__ import annotations
import os
import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QDoubleValidator, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton as _QPBtn,
    QSizePolicy, QStyleFactory, QVBoxLayout, QWidget,
)

from qfluentwidgets import (
    FluentIcon, IconWidget, LineEdit, SearchLineEdit, TextEdit,
)
from .components import MacComboBox, MacSwitch
from .theme import Theme
from .toast_system import ToastNotification as InfoBar

from ..core.config import APP_BUILD, APP_VERSION, config_manager, get_app_data_dir, get_memory_db_path
from ..core.i18n import SUPPORTED_LANGUAGES, get_language, tr
from ..core.security import LicenseManager
from ..services.browser_installer import is_chromium_installed
from ..services.orchestrator import orchestrator


_PROXY_RE = re.compile(r"^(https?|socks5)://", re.IGNORECASE)


class SettingsPage(QWidget):
    """Balanced three-column settings workspace with zero scrolling."""

    def __init__(self):
        super().__init__()
        self._dirty = False
        self._cache_cleanup_in_progress = False
        self._language = get_language(config_manager.settings.app_language)
        self._original_state: dict = {}
        self._pending_update = None

        self._build_ui()
        self._load_values()
        self._connect_change_tracking()
        self._update_deep_scan_state()
        config_manager.cache_cleanup_finished.connect(self._on_cache_cleanup_finished)

    # ── Shared Styling & Widget Factories ────────────────────────────────────

    def _style_combo(self, combo: QWidget) -> None:
        combo.setStyleSheet("""
            QComboBox {
                background: #2C2C2E;
                border: 1px solid #3E3E42;
                border-radius: 8px;
                color: #FFFFFF;
                font-family: 'PT Root UI', sans-serif;
                font-size: 12px;
                font-weight: 600;
                padding: 0 10px;
            }
            QComboBox:hover { border: 1px solid #5A5A5E; background: #343438; }
            QComboBox:focus { border: 1px solid #30D158; }
        """)

    def _style_input(self, widget: QWidget) -> None:
        if hasattr(widget, "setCustomFocusedBorderColor"):
            widget.setCustomFocusedBorderColor(QColor(0, 0, 0, 0), QColor(0, 0, 0, 0))
        widget.setStyleSheet("""
            LineEdit, QLineEdit, SearchLineEdit, TextEdit, QTextEdit {
                background-color: #232326;
                border: 1px solid #343438;
                border-radius: 8px;
                color: #FFFFFF;
                padding: 4px 10px;
                font-family: 'PT Root UI', sans-serif;
                font-size: 12px;
                font-weight: 500;
            }
            SearchLineEdit { padding-left: 30px; }
            LineEdit:focus, QLineEdit:focus, SearchLineEdit:focus, TextEdit:focus, QTextEdit:focus {
                border: 1px solid #30D158;
                background-color: #2A2A2E;
            }
            LineEdit:disabled, QLineEdit:disabled, SearchLineEdit:disabled, TextEdit:disabled, QTextEdit:disabled {
                background-color: #1A1A1C;
                border-color: #262629;
                color: #636366;
            }
        """)

    def _inset_group(self) -> tuple[QFrame, QVBoxLayout]:
        group = QFrame()
        group.setObjectName("SettingsInset")
        group.setStyleSheet("""
            QFrame#SettingsInset {
                background: rgba(255, 255, 255, 0.025);
                border: 1px solid rgba(255, 255, 255, 0.06);
                border-radius: 10px;
            }
        """)
        layout = QVBoxLayout(group)
        layout.setContentsMargins(12, 4, 12, 4)
        layout.setSpacing(0)
        return group, layout

    def _hairline(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet("background: rgba(255, 255, 255, 0.055); border: none;")
        return line

    def _section_caption(self, text: str, desc: str = "") -> QWidget:
        if not desc:
            lbl = QLabel(text.upper())
            lbl.setStyleSheet(
                "color: #8E8E93; font-family: 'PT Root UI', sans-serif; "
                "font-size: 10px; font-weight: 700; letter-spacing: 1.2px; "
                "background: transparent; border: none;"
            )
            return lbl
        wrap = QWidget()
        wrap.setStyleSheet("background: transparent; border: none;")
        wl = QVBoxLayout(wrap)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(1)
        lbl = QLabel(text.upper())
        lbl.setStyleSheet(
            "color: #AEAEB2; font-family: 'PT Root UI', sans-serif; "
            "font-size: 10px; font-weight: 700; letter-spacing: 1.1px; "
            "background: transparent; border: none;"
        )
        sub = QLabel(desc)
        sub.setStyleSheet(
            "color: #8E8E93; font-family: 'PT Root UI', sans-serif; "
            "font-size: 10.5px; background: transparent; border: none;"
        )
        wl.addWidget(lbl)
        wl.addWidget(sub)
        return wrap

    def _setting_row(
        self,
        title: str,
        widget: QWidget,
        description: str = "",
        icon: FluentIcon = None,
        expand_widget: bool = False,
    ) -> QFrame:
        row = QFrame()
        row.setStyleSheet("background: transparent; border: none;")
        widget.setAccessibleName(title)
        hl = QHBoxLayout(row)
        hl.setContentsMargins(0, 2, 0, 2)
        hl.setSpacing(10)

        if icon:
            ic = IconWidget(icon)
            ic.setFixedSize(15, 15)
            ic.setStyleSheet("IconWidget { color: #8E8E93; } IconWidget:disabled { color: #48484A; }")
            hl.addWidget(ic)

        txt = QVBoxLayout()
        txt.setContentsMargins(0, 0, 0, 0)
        txt.setSpacing(1)
        txt.setAlignment(Qt.AlignVCenter)
        t_lbl = QLabel(title)
        t_lbl.setStyleSheet(
            "QLabel { color: #F5F5F7; font-family: 'PT Root UI', sans-serif; font-size: 12.5px; font-weight: 600; background: transparent; border: none; } "
            "QLabel:disabled { color: #525256; }"
        )
        txt.addWidget(t_lbl)
        if description:
            d_lbl = QLabel(description)
            d_lbl.setWordWrap(True)
            d_lbl.setStyleSheet(
                "QLabel { color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; background: transparent; border: none; } "
                "QLabel:disabled { color: #424246; }"
            )
            txt.addWidget(d_lbl)

        hl.addLayout(txt, 1)
        if expand_widget:
            hl.addWidget(widget, 1)
        else:
            hl.addWidget(widget, 0, Qt.AlignVCenter | Qt.AlignRight)
        return row

    def _column_card(self, num: str, title: str, content: QWidget) -> QFrame:
        card = QFrame()
        card.setObjectName(f"StepCard{num}")
        card.setStyleSheet(
            f"QFrame#StepCard{num} {{ "
            f"background: rgba(255, 255, 255, 0.015); "
            f"border-radius: 14px; border: 1px solid #2C2C2E; }}"
        )
        vl = QVBoxLayout(card)
        vl.setContentsMargins(13, 10, 13, 12)
        vl.setSpacing(8)

        hdr = QHBoxLayout()
        hdr.setSpacing(10)
        badge = QFrame()
        badge.setObjectName(f"Badge{num}")
        badge.setFixedSize(20, 20)
        badge.setStyleSheet(f"QFrame#Badge{num} {{ background: #323230; border-radius: 10px; border: none; }}")
        bl = QHBoxLayout(badge)
        bl.setContentsMargins(0, 0, 0, 0)
        bn = QLabel(num)
        bn.setAlignment(Qt.AlignCenter)
        bn.setStyleSheet("color: #F1F1ED; font-family: 'PT Root UI', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;")
        bl.addWidget(bn)
        hdr.addWidget(badge)

        tl = QLabel(str(title).upper())
        tl.setStyleSheet(
            "color: #AEAEB2; font-family: 'PT Root UI', sans-serif; font-size: 11px; font-weight: 800; "
            "letter-spacing: 1.4px; background: transparent; border: none;"
        )
        hdr.addWidget(tl)
        hdr.addStretch()
        vl.addLayout(hdr)

        div = QFrame()
        div.setFixedHeight(1)
        div.setStyleSheet("background: #2C2C2E; border: none;")
        vl.addWidget(div)

        vl.addWidget(content, 1)
        return card

    def _action_banner(
        self,
        object_name: str,
        icon: FluentIcon,
        accent_hex: str,
        bg_rgba: str,
        border_rgba: str,
        btn_bg: str,
        btn_hover: str,
        title: str,
        desc: str,
        button_text: str,
    ) -> tuple[QFrame, QLabel, QLabel, _QPBtn]:
        card = QFrame()
        card.setObjectName(object_name)
        card.setStyleSheet(
            f"QFrame#{object_name} {{ background: {bg_rgba}; border: 1px solid {border_rgba}; border-radius: 10px; }}"
        )
        hl = QHBoxLayout(card)
        hl.setContentsMargins(12, 9, 12, 9)
        hl.setSpacing(10)

        ic = IconWidget(icon.icon(color=QColor(accent_hex)))
        ic.setFixedSize(16, 16)
        hl.addWidget(ic)

        txt = QVBoxLayout()
        txt.setContentsMargins(0, 0, 0, 0)
        txt.setSpacing(1)
        txt.setAlignment(Qt.AlignVCenter)
        h_lbl = QLabel(title.upper())
        h_lbl.setStyleSheet(
            f"color: {accent_hex}; font-family: 'PT Root UI', sans-serif; font-size: 11px; "
            "font-weight: 800; letter-spacing: 0.9px; background: transparent; border: none;"
        )
        b_lbl = QLabel(desc)
        b_lbl.setStyleSheet("color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; background: transparent; border: none;")
        b_lbl.setWordWrap(True)
        txt.addWidget(h_lbl)
        txt.addWidget(b_lbl)
        hl.addLayout(txt, 1)

        btn = _QPBtn(button_text.upper())
        btn.setFixedHeight(34)
        btn.setMinimumWidth(122)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {btn_bg};
                border: none;
                border-radius: 8px;
                color: {accent_hex};
                font-family: 'PT Root UI', sans-serif;
                font-size: 10.5px;
                font-weight: 700;
                letter-spacing: 1px;
                padding: 0 12px;
            }}
            QPushButton:hover {{ background-color: {btn_hover}; }}
        """)
        btn.setStyle(QStyleFactory.create("Fusion"))
        hl.addWidget(btn)
        return card, h_lbl, b_lbl, btn

    # ── Main Layout ──────────────────────────────────────────────────────────

    def _build_ui(self):
        self.setObjectName("SettingsPage")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.ClickFocus)
        self.setStyleSheet(f"QWidget#SettingsPage {{ background: {Theme.BG_OBSIDIAN}; }}")

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 10, 16, 10)
        root.setSpacing(0)

        # Balanced 3-column workspace filling full height without negative space
        columns = QHBoxLayout()
        columns.setContentsMargins(0, 0, 0, 0)
        columns.setSpacing(12)
        columns.addWidget(self._column_card("1", tr("settings.scraping.title", self._language), self._build_scraping_col()), 34)
        columns.addWidget(self._column_card("2", tr("settings.email.title", self._language) + " & " + tr("settings.syspref.title", self._language), self._build_discovery_col()), 33)
        columns.addWidget(self._column_card("3", tr("settings.protection.title", self._language) + " & " + tr("settings.system", self._language), self._build_system_col()), 33)
        root.addLayout(columns, 1)

        save_sc = QShortcut(QKeySequence.StandardKey.Save, self, context=Qt.WidgetWithChildrenShortcut)
        save_sc.activated.connect(self._save_btn.click)

    # ── Column 1: Scraping & Network ─────────────────────────────────────────

    def _build_scraping_col(self) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(container)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(8)

        # Browser & Policy Group
        browser_grp, b_vl = self._inset_group()
        browser_grp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._engine_combo = MacComboBox()
        self._engine_combo.setFixedHeight(28)
        self._engine_combo.setMinimumWidth(132)
        self._engine_combo.addItem("Chromium (Bundled)", "chromium")
        self._engine_combo.addItem("Google Chrome", "chrome")
        self._engine_combo.addItem("Microsoft Edge", "msedge")
        self._engine_combo.addItem("Apple Safari", "safari")
        self._engine_combo.addItem("Mozilla Firefox", "firefox")
        self._engine_combo.addItem("Brave Browser", "brave")
        self._engine_combo.addItem("Arc Browser", "arc")
        self._style_combo(self._engine_combo)
        self._engine_combo.currentIndexChanged.connect(self._on_engine_changed)

        self._chk_headless = MacSwitch()
        self._chk_robots = MacSwitch()
        self._chk_bypass_cache = MacSwitch()
        self._chk_extract_social = MacSwitch()
        self._default_radius_combo = MacComboBox()
        self._default_radius_combo.setFixedHeight(28)
        self._default_radius_combo.setMinimumWidth(98)
        for r_km in (0, 10, 20, 25, 50, 100, 200):
            self._default_radius_combo.addItem(f"{r_km} km", r_km)
        self._style_combo(self._default_radius_combo)

        b_rows = [
            self._setting_row(tr("settings.scraping.browser_engine", self._language), self._engine_combo, tr("settings.scraping.browser_engine.desc", self._language), icon=FluentIcon.APPLICATION),
            self._setting_row(tr("settings.headless.title", self._language), self._chk_headless, tr("settings.headless.desc", self._language), icon=FluentIcon.COMMAND_PROMPT),
            self._setting_row(tr("settings.robots.title", self._language), self._chk_robots, tr("settings.robots.desc", self._language), icon=FluentIcon.ROBOT),
            self._setting_row(tr("settings.bypass_cache.title", self._language), self._chk_bypass_cache, tr("settings.bypass_cache.desc", self._language), icon=FluentIcon.SYNC),
            self._setting_row(tr("settings.social.title", self._language), self._chk_extract_social, tr("settings.social.desc", self._language), icon=FluentIcon.SHARE),
            self._setting_row(tr("settings.radius.title", self._language), self._default_radius_combo, tr("settings.radius.desc", self._language), icon=FluentIcon.GLOBE),
        ]
        for idx, r_w in enumerate(b_rows):
            if idx > 0:
                b_vl.addWidget(self._hairline())
            r_w.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            b_vl.addWidget(r_w, 1)
        vl.addWidget(browser_grp, 3)

        # Timing & Limits Strip
        limits_grp, lim_vl = self._inset_group()
        lim_vl.setContentsMargins(10, 7, 10, 8)
        lim_vl.setSpacing(6)
        lim_vl.addWidget(self._section_caption(tr("settings.limits.title", self._language), tr("settings.limits.desc", self._language)))
        limits_hl = QHBoxLayout()
        limits_hl.setSpacing(8)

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

        for lbl_text, w in [
            (tr("settings.scraping.min", self._language), self._delay_min),
            (tr("settings.scraping.max", self._language), self._delay_max),
            (tr("settings.scraping.limit", self._language), self._max_results),
            (tr("settings.limits.timeout", self._language), self._request_timeout),
            (tr("settings.scraping.jobs", self._language), self._max_concurrent),
        ]:
            w.setFixedHeight(30)
            w.setMinimumWidth(42)
            self._style_input(w)
            col = QVBoxLayout()
            col.setSpacing(3)
            lbl = QLabel(lbl_text)
            lbl.setStyleSheet("color: #8E8E93; font-size: 9.5px; font-weight: 700; letter-spacing: 0.6px; background: transparent; border: none;")
            col.addWidget(lbl)
            col.addWidget(w)
            limits_hl.addLayout(col)

        lim_vl.addLayout(limits_hl)
        vl.addWidget(limits_grp)

        # Proxy Group
        proxy_grp, p_vl = self._inset_group()
        self._chk_proxy = MacSwitch()
        self._chk_proxy.toggled.connect(self._on_proxy_toggled)
        p_vl.addWidget(self._setting_row(tr("settings.scraping.proxy", self._language), self._chk_proxy, tr("settings.scraping.proxy.desc", self._language), icon=FluentIcon.GLOBE))

        proxy_inputs = QHBoxLayout()
        proxy_inputs.setContentsMargins(0, 2, 0, 6)
        proxy_inputs.setSpacing(8)
        self._proxy_url = LineEdit()
        self._proxy_url.setFixedHeight(30)
        self._proxy_url.setPlaceholderText("http://user:pass@proxy.com")
        self._proxy_port = LineEdit()
        self._proxy_port.setFixedHeight(30)
        self._proxy_port.setFixedWidth(72)
        self._proxy_port.setPlaceholderText("8080")
        self._style_input(self._proxy_url)
        self._style_input(self._proxy_port)
        proxy_inputs.addWidget(self._proxy_url, 1)
        proxy_inputs.addWidget(self._proxy_port)
        p_vl.addLayout(proxy_inputs)
        vl.addWidget(proxy_grp)

        # Domain Blacklist
        bl_grp, bl_vl = self._inset_group()
        bl_grp.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        bl_vl.setContentsMargins(10, 7, 10, 8)
        bl_vl.setSpacing(5)
        bl_vl.addWidget(self._section_caption(tr("settings.blacklist.title", self._language), tr("settings.blacklist.desc", self._language)))
        self._blacklist_edit = TextEdit()
        self._blacklist_edit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self._blacklist_edit.setMinimumHeight(38)
        self._blacklist_edit.setMaximumHeight(54)
        self._blacklist_edit.setPlaceholderText("indeed.de, stepstone.de, monster.de...")
        self._style_input(self._blacklist_edit)
        bl_vl.addWidget(self._blacklist_edit)
        vl.addWidget(bl_grp)

        # User Agents Pool
        ua_grp, ua_vl = self._inset_group()
        ua_vl.setContentsMargins(10, 7, 10, 8)
        ua_vl.setSpacing(5)
        ua_hdr = QHBoxLayout()
        ua_hdr.setSpacing(8)
        ua_hdr.addWidget(self._section_caption(tr("settings.user_agents.title", self._language), tr("settings.ua.desc", self._language)))
        self._ua_count_lbl = QLabel(tr("settings.ua.agents_count", self._language).format(count=0))
        self._ua_count_lbl.setStyleSheet("color: #636366; font-family: 'SF Mono', monospace; font-size: 10px; font-weight: 600; background: transparent; border: none;")
        ua_hdr.addWidget(self._ua_count_lbl)
        ua_hdr.addStretch()
        ua_vl.addLayout(ua_hdr)

        self._user_agents = TextEdit()
        self._user_agents.setMinimumHeight(44)
        self._user_agents.setMaximumHeight(118)
        self._style_input(self._user_agents)
        ua_vl.addWidget(self._user_agents, 1)
        vl.addWidget(ua_grp, 1)

        return container

    # ── Column 2: Email Discovery, SMTP & Preferences ────────────────────────

    def _build_discovery_col(self) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(container)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(8)

        # Discovery Toggles
        disc_grp, d_vl = self._inset_group()
        self._chk_scrape_emails = MacSwitch()
        d_vl.addWidget(self._setting_row(tr("settings.discovery.deep_scan", self._language), self._chk_scrape_emails, tr("settings.discovery.deep_scan.desc", self._language), icon=FluentIcon.SEARCH))
        d_vl.addWidget(self._hairline())

        self._chk_debug_screenshots = MacSwitch()
        self._debug_out_frame = self._setting_row(tr("settings.discovery.debug_output", self._language), self._chk_debug_screenshots, tr("settings.discovery.debug_output.desc", self._language), icon=FluentIcon.DEVELOPER_TOOLS)
        d_vl.addWidget(self._debug_out_frame)
        vl.addWidget(disc_grp)

        # Discovery Paths + Domain Whitelist
        paths_grp, p_vl = self._inset_group()
        p_vl.setContentsMargins(10, 6, 10, 6)
        p_vl.setSpacing(4)
        p_vl.addWidget(self._section_caption(tr("settings.discovery.paths", self._language), tr("settings.discovery.paths.desc", self._language)))
        self._discovery_paths_edit = TextEdit()
        self._discovery_paths_edit.setMinimumHeight(34)
        self._discovery_paths_edit.setMaximumHeight(74)
        self._discovery_paths_edit.setPlaceholderText("impressum, kontakt, karriere, stellenangebote...")
        self._style_input(self._discovery_paths_edit)
        p_vl.addWidget(self._discovery_paths_edit, 1)
        vl.addWidget(paths_grp, 1)

        wl_grp, wl_vl = self._inset_group()
        wl_vl.setContentsMargins(10, 6, 10, 6)
        wl_vl.setSpacing(4)
        wl_vl.addWidget(self._section_caption(tr("settings.whitelist.title", self._language), tr("settings.whitelist.desc", self._language)))
        self._whitelist_edit = TextEdit()
        self._whitelist_edit.setMinimumHeight(34)
        self._whitelist_edit.setMaximumHeight(68)
        self._whitelist_edit.setPlaceholderText(tr("settings.whitelist.placeholder", self._language))
        self._style_input(self._whitelist_edit)
        wl_vl.addWidget(self._whitelist_edit, 1)
        vl.addWidget(wl_grp, 1)

        # SMTP & Sending Defaults
        smtp_grp, s_vl = self._inset_group()
        s_vl.setContentsMargins(10, 6, 10, 6)
        s_vl.setSpacing(5)
        s_vl.addWidget(self._section_caption(tr("settings.email.smtp", self._language), tr("settings.smtp.desc", self._language)))

        smtp_row = QHBoxLayout()
        smtp_row.setSpacing(8)
        self._smtp_host_cfg = LineEdit()
        self._smtp_host_cfg.setFixedHeight(28)
        self._smtp_host_cfg.setPlaceholderText("smtp.gmail.com")
        self._smtp_port_cfg = LineEdit()
        self._smtp_port_cfg.setFixedHeight(28)
        self._smtp_port_cfg.setFixedWidth(68)
        self._smtp_port_cfg.setPlaceholderText("587")
        self._style_input(self._smtp_host_cfg)
        self._style_input(self._smtp_port_cfg)
        for lbl_txt, w, stretch in [(tr("settings.smtp.host", self._language), self._smtp_host_cfg, 1), (tr("settings.smtp.port", self._language), self._smtp_port_cfg, 0)]:
            col = QVBoxLayout()
            col.setSpacing(2)
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet("color: #8E8E93; font-size: 9.5px; font-weight: 700; letter-spacing: 0.6px; background: transparent; border: none;")
            col.addWidget(lbl)
            col.addWidget(w)
            smtp_row.addLayout(col, stretch)
        s_vl.addLayout(smtp_row)

        sender_row = QHBoxLayout()
        sender_row.setSpacing(8)
        self._email_from_name = LineEdit()
        self._email_from_name.setFixedHeight(28)
        self._email_from_name.setPlaceholderText("Sender name")
        self._email_reply_to = LineEdit()
        self._email_reply_to.setFixedHeight(28)
        self._email_reply_to.setPlaceholderText("reply@domain.com")
        self._style_input(self._email_from_name)
        self._style_input(self._email_reply_to)
        for lbl_txt, w, st in [(tr("settings.smtp.from_name", self._language), self._email_from_name, 2), (tr("settings.smtp.reply_to", self._language), self._email_reply_to, 3)]:
            col = QVBoxLayout()
            col.setSpacing(2)
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet("color: #8E8E93; font-size: 9.5px; font-weight: 700; letter-spacing: 0.6px; background: transparent; border: none;")
            col.addWidget(lbl)
            col.addWidget(w)
            sender_row.addLayout(col, st)
        s_vl.addLayout(sender_row)

        rot_row = QHBoxLayout()
        rot_row.setSpacing(8)
        self._rotation_mode_combo = MacComboBox()
        self._rotation_mode_combo.setFixedHeight(28)
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_pairs", self._language), "pairs")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_single", self._language), "single")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_batch5", self._language), "batch5")
        self._rotation_mode_combo.addItem(tr("settings.smtp.rot_none", self._language), "none")
        self._style_combo(self._rotation_mode_combo)

        self._rotation_interval = LineEdit()
        self._rotation_interval.setFixedHeight(28)
        self._rotation_interval.setFixedWidth(68)
        self._rotation_interval.setValidator(QDoubleValidator(1, 600, 0, self))
        self._style_input(self._rotation_interval)

        for lbl_txt, w, stretch in [(tr("settings.smtp.rotation", self._language), self._rotation_mode_combo, 1), (tr("settings.smtp.delay", self._language), self._rotation_interval, 0)]:
            col = QVBoxLayout()
            col.setSpacing(2)
            lbl = QLabel(lbl_txt)
            lbl.setStyleSheet("color: #8E8E93; font-size: 9.5px; font-weight: 700; letter-spacing: 0.6px; background: transparent; border: none;")
            col.addWidget(lbl)
            col.addWidget(w)
            rot_row.addLayout(col, stretch)
        s_vl.addLayout(rot_row)

        self._chk_smtp_auth = MacSwitch()
        s_vl.addWidget(self._hairline())
        s_vl.addWidget(self._setting_row(tr("settings.smtp.auth.title", self._language), self._chk_smtp_auth, tr("settings.smtp.auth.desc", self._language), icon=FluentIcon.CERTIFICATE))

        self._chk_smtp_tls = MacSwitch()
        s_vl.addWidget(self._hairline())
        s_vl.addWidget(self._setting_row(tr("settings.smtp.tls.title", self._language), self._chk_smtp_tls, tr("settings.smtp.tls.desc", self._language), icon=FluentIcon.MAIL))
        vl.addWidget(smtp_grp)

        # Preferences (compact 3 rows)
        pref_grp, pr_vl = self._inset_group()
        self._language_combo = MacComboBox()
        self._language_combo.setFixedHeight(28)
        self._language_combo.setMinimumWidth(118)
        self._style_combo(self._language_combo)
        for code, label in SUPPORTED_LANGUAGES.items():
            self._language_combo.addItem(label, userData=code)
        pr_vl.addWidget(self._setting_row(tr("settings.language.title", self._language), self._language_combo, tr("settings.language.desc", self._language), icon=FluentIcon.LANGUAGE))
        pr_vl.addWidget(self._hairline())

        self._chk_notify = MacSwitch()
        pr_vl.addWidget(self._setting_row(tr("settings.syspref.notifications", self._language), self._chk_notify, tr("settings.syspref.notifications.desc", self._language), icon=FluentIcon.RINGER))
        pr_vl.addWidget(self._hairline())

        self._default_export_dir = LineEdit()
        self._default_export_dir.setFixedHeight(28)
        self._default_export_dir.setMinimumWidth(96)
        self._default_export_dir.setMaximumWidth(150)
        self._default_export_dir.setPlaceholderText("Browse...")
        self._default_export_dir.setReadOnly(True)
        self._default_export_dir.setFocusPolicy(Qt.NoFocus)
        self._default_export_dir.setCursor(Qt.PointingHandCursor)
        self._style_input(self._default_export_dir)

        def _browse_export_dir(event):
            from PySide6.QtWidgets import QFileDialog
            start_path = self._default_export_dir.text() or os.path.expanduser("~")
            path = QFileDialog.getExistingDirectory(self, "Select Export Directory", start_path)
            if path:
                self._default_export_dir.setText(path)

        self._default_export_dir.mousePressEvent = _browse_export_dir
        pr_vl.addWidget(self._setting_row(tr("settings.syspref.export_dir", self._language), self._default_export_dir, tr("settings.syspref.export_dir.desc", self._language), icon=FluentIcon.FOLDER))
        vl.addWidget(pref_grp)

        return container

    # ── Column 3: Environment, Backups, Updates, License & Data ──────────────

    def _build_system_col(self) -> QWidget:
        container = QWidget()
        container.setStyleSheet("background: transparent;")
        vl = QVBoxLayout(container)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(10)

        # Environment Summary Inset (expands to keep cards & Wipe Data anchored above Save)
        env_grp, e_vl = self._inset_group()
        e_vl.setContentsMargins(12, 7, 12, 7)
        e_vl.setSpacing(2)
        e_vl.addWidget(self._section_caption(tr("settings.env.title", self._language)))

        def _kv_row(key: str, val: str, color: str = "#E5E5EA") -> tuple[QWidget, QLabel]:
            w = QWidget()
            w.setStyleSheet("background: transparent;")
            hl = QHBoxLayout(w)
            hl.setContentsMargins(0, 1, 0, 1)
            k = QLabel(key)
            k.setStyleSheet("color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 11px; font-weight: 600;")
            v = QLabel(val)
            v.setStyleSheet(f"color: {color}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 10.5px; font-weight: 500;")
            hl.addWidget(k)
            hl.addStretch()
            hl.addWidget(v)
            return w, v

        cfg_short = str(get_app_data_dir()).replace(os.path.expanduser("~"), "~")
        db_path = get_memory_db_path()
        db_short = str(db_path).replace(os.path.expanduser("~"), "~")
        leads_count = len(orchestrator.get_app_memory_records())
        db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
        db_size_str = f"{db_bytes / (1024 * 1024):.1f} MB" if db_bytes >= 1024 * 1024 else f"{max(1, db_bytes // 1024) if db_bytes > 0 else 0} KB"

        r_ver, _ = _kv_row(tr("settings.env.version", self._language), f"v{APP_VERSION} (Build {APP_BUILD})")
        r_brw, self._env_browser_lbl = _kv_row(
            tr("settings.env.browser", self._language),
            tr("settings.env.browser_ready", self._language) if is_chromium_installed() else tr("settings.env.browser_missing", self._language),
            "#30D158" if is_chromium_installed() else "#FF9F0A",
        )
        r_leads, self._env_leads_lbl = _kv_row(tr("settings.env.leads", self._language), tr("settings.env.records", self._language).format(count=leads_count))
        r_dbsize, self._env_dbsize_lbl = _kv_row(tr("settings.env.db_size", self._language), db_size_str)
        r_cfg, _ = _kv_row(tr("settings.env.config_dir", self._language), cfg_short)
        r_db, _ = _kv_row(tr("settings.env.db_file", self._language), db_short)
        r_mid, _ = _kv_row(tr("settings.env.machine_id", self._language), LicenseManager.get_machine_id())

        for idx, row_w in enumerate([r_ver, r_brw, r_leads, r_dbsize, r_cfg, r_db, r_mid]):
            if idx > 0:
                e_vl.addWidget(self._hairline())
            e_vl.addWidget(row_w, 1)
        vl.addWidget(env_grp, 1)

        # Backups, Updates & Security Toggles
        sync_grp, sec_vl = self._inset_group()
        sec_vl.setContentsMargins(12, 6, 12, 5)
        sec_vl.addWidget(self._section_caption(tr("settings.protection.section", self._language)))
        self._chk_backup = MacSwitch()
        sec_vl.addWidget(self._setting_row(tr("settings.protection.auto_backup", self._language), self._chk_backup, tr("settings.protection.auto_backup.desc", self._language), icon=FluentIcon.SAVE))
        sec_vl.addWidget(self._hairline())

        self._backup_dir = LineEdit()
        self._backup_dir.setFixedHeight(28)
        self._backup_dir.setMinimumWidth(96)
        self._backup_dir.setMaximumWidth(150)
        self._backup_dir.setPlaceholderText("Browse...")
        self._backup_dir.setReadOnly(True)
        self._backup_dir.setFocusPolicy(Qt.NoFocus)
        self._backup_dir.setCursor(Qt.PointingHandCursor)
        self._style_input(self._backup_dir)

        def _browse_backup_dir(event):
            from PySide6.QtWidgets import QFileDialog
            start_path = self._backup_dir.text() or os.path.expanduser("~")
            path = QFileDialog.getExistingDirectory(self, "Select Backup Directory", start_path)
            if path:
                self._backup_dir.setText(path)

        self._backup_dir.mousePressEvent = _browse_backup_dir
        sec_vl.addWidget(self._setting_row(tr("settings.protection.backup_location", self._language), self._backup_dir, tr("settings.protection.backup_location.desc", self._language), icon=FluentIcon.FOLDER))
        sec_vl.addWidget(self._hairline())

        self._chk_auto_update = MacSwitch()
        sec_vl.addWidget(self._setting_row(tr("settings.autoupdate.title", self._language), self._chk_auto_update, tr("settings.autoupdate.desc", self._language), icon=FluentIcon.UPDATE))
        sec_vl.addWidget(self._hairline())

        self._chk_security_enabled = MacSwitch()
        self._chk_security_enabled.toggled.connect(self._on_security_toggled)
        sec_vl.addWidget(self._setting_row(tr("settings.pin.title", self._language), self._chk_security_enabled, tr("settings.pin.desc", self._language), icon=FluentIcon.CERTIFICATE))
        sec_vl.addWidget(self._hairline())

        self._log_level_combo = MacComboBox()
        self._log_level_combo.setFixedHeight(28)
        self._log_level_combo.setMinimumWidth(112)
        for lvl_code, lvl_lbl in [("INFO", "INFO"), ("WARNING", "WARNING"), ("DEBUG", "DEBUG")]:
            self._log_level_combo.addItem(lvl_lbl, lvl_code)
        self._style_combo(self._log_level_combo)
        sec_vl.addWidget(self._setting_row(tr("settings.log_level.title", self._language), self._log_level_combo, tr("settings.log_level.desc", self._language), icon=FluentIcon.DEVELOPER_TOOLS))
        vl.addWidget(sync_grp)

        # Update Card
        update_card, self._update_card_title, self._update_card_desc, self._check_update_btn = self._action_banner(
            "UpdateCard",
            FluentIcon.UPDATE,
            "#0A84FF",
            "rgba(10, 132, 255, 0.05)",
            "rgba(10, 132, 255, 0.14)",
            "#0A2540",
            "#0D3060",
            tr("settings.update.title", self._language),
            tr("settings.update.desc", self._language),
            tr("settings.update.button", self._language),
        )
        self._check_update_btn_default_style = self._check_update_btn.styleSheet()
        self._check_update_btn.clicked.connect(self._trigger_update_check)
        vl.addWidget(update_card)

        # Product License Card
        lic_card = QFrame()
        lic_card.setObjectName("LicCard")
        lic_card.setStyleSheet(
            "QFrame#LicCard { background: rgba(48, 209, 88, 0.05); "
            "border: 1px solid rgba(48, 209, 88, 0.14); border-radius: 10px; }"
        )
        lic_hl = QHBoxLayout(lic_card)
        lic_hl.setContentsMargins(12, 9, 12, 9)
        lic_hl.setSpacing(10)

        l_ic = IconWidget(FluentIcon.CERTIFICATE.icon(color=QColor("#30D158")))
        l_ic.setFixedSize(16, 16)
        lic_hl.addWidget(l_ic)

        lic_lt = QVBoxLayout()
        lic_lt.setContentsMargins(0, 0, 0, 0)
        lic_lt.setSpacing(1)
        lic_lt.setAlignment(Qt.AlignVCenter)
        lic_lbl = QLabel(tr("settings.license.title", self._language).upper())
        lic_lbl.setStyleSheet("color: rgba(48, 209, 88, 0.95); font-family: 'PT Root UI', sans-serif; font-size: 11px; font-weight: 800; letter-spacing: 0.9px; background: transparent; border: none;")
        self._lic_desc_card4 = QLabel(tr("Loading...", self._language))
        self._lic_desc_card4.setStyleSheet("color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; background: transparent; border: none;")
        self._lic_desc_card4.setWordWrap(True)
        lic_lt.addWidget(lic_lbl)
        lic_lt.addWidget(self._lic_desc_card4)
        lic_hl.addLayout(lic_lt, 1)

        self._btn_deactivate_card4 = _QPBtn(tr("settings.button.reset_trial", self._language).upper())
        self._btn_deactivate_card4.setFixedHeight(32)
        self._btn_deactivate_card4.setMinimumWidth(116)
        self._btn_deactivate_card4.setCursor(Qt.PointingHandCursor)
        self._btn_deactivate_card4.setStyleSheet("""
            QPushButton {
                background-color: #2C2C2E; border: none; border-radius: 8px;
                color: #AEAEB2; font-family: 'PT Root UI', sans-serif; font-size: 10.5px;
                font-weight: 700; letter-spacing: 1px; padding: 0 12px;
            }
            QPushButton:hover { background-color: #3A3A3C; color: #FFFFFF; }
        """)
        self._btn_deactivate_card4.setStyle(QStyleFactory.create("Fusion"))
        self._btn_deactivate_card4.clicked.connect(self._reset_to_trial)
        lic_hl.addWidget(self._btn_deactivate_card4)

        self._btn_activate_card4 = _QPBtn(tr("settings.button.activate", self._language).upper())
        self._btn_activate_card4.setFixedHeight(32)
        self._btn_activate_card4.setMinimumWidth(116)
        self._btn_activate_card4.setCursor(Qt.PointingHandCursor)
        self._btn_activate_card4.setStyleSheet("""
            QPushButton {
                background-color: #0F3A20; border: none; border-radius: 8px;
                color: #30D158; font-family: 'PT Root UI', sans-serif; font-size: 10.5px;
                font-weight: 700; letter-spacing: 1px; padding: 0 12px;
            }
            QPushButton:hover { background-color: #144C2A; color: #4CD964; }
        """)
        self._btn_activate_card4.setStyle(QStyleFactory.create("Fusion"))
        self._btn_activate_card4.clicked.connect(self._open_activation)
        lic_hl.addWidget(self._btn_activate_card4)
        vl.addWidget(lic_card)

        # Cache Cleanup Card
        cache_card, _, _, self._clean_cache_btn = self._action_banner(
            "CacheCard",
            FluentIcon.SYNC,
            "#FFB340",
            "rgba(255, 159, 10, 0.05)",
            "rgba(255, 159, 10, 0.14)",
            "#3A2A12",
            "#483419",
            tr("settings.appdata.title", self._language),
            tr("settings.appdata.desc", self._language),
            tr("settings.button.clean_cache", self._language),
        )
        self._clean_cache_btn.clicked.connect(self._clear_cached_appdata)
        vl.addWidget(cache_card)

        # Danger Zone Card
        danger_card, _, _, self._clear_btn = self._action_banner(
            "DangerCard",
            FluentIcon.INFO,
            "#FF453A",
            "rgba(255, 69, 58, 0.05)",
            "rgba(255, 69, 58, 0.14)",
            "#3C1A1A",
            "#4A2020",
            tr("settings.db.title", self._language),
            tr("settings.db.desc", self._language),
            tr("settings.button.wipe", self._language),
        )
        self._clear_btn.clicked.connect(self._clear_saved_leads)
        vl.addWidget(danger_card)

        # Save & Reset Actions Row (directly below Wipe Data)
        actions_row = QHBoxLayout()
        actions_row.setContentsMargins(0, 2, 0, 0)
        actions_row.setSpacing(10)

        self._reset_btn = _QPBtn(tr("settings.button.reset", self._language).upper())
        self._reset_btn.setFixedHeight(38)
        self._reset_btn.setCursor(Qt.PointingHandCursor)
        self._reset_btn.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                border: 1px solid #3A3A3E;
                border-radius: 8px;
                color: #AEAEB2;
                font-family: 'PT Root UI', sans-serif;
                font-size: 11px;
                font-weight: 600;
                letter-spacing: 0.9px;
                padding: 0 14px;
            }
            QPushButton:hover { color: #FFFFFF; border-color: #5A5A60; background: rgba(255, 255, 255, 0.04); }
        """)
        self._reset_btn.setStyle(QStyleFactory.create("Fusion"))
        self._reset_btn.clicked.connect(self._reset)
        actions_row.addWidget(self._reset_btn, 2)

        self._save_btn = _QPBtn(tr("settings.button.save", self._language).upper())
        self._save_btn.setFixedHeight(38)
        self._save_btn.setCursor(Qt.PointingHandCursor)
        self._save_btn.setStyleSheet("""
            QPushButton {
                background: #30D158;
                border: 1px solid #30D158;
                border-radius: 8px;
                color: #0D2012;
                font-family: 'PT Root UI', sans-serif;
                font-size: 11px;
                font-weight: 700;
                letter-spacing: 0.9px;
                padding: 0 18px;
            }
            QPushButton:hover { background: #57DE76; border-color: #57DE76; }
            QPushButton:pressed { background: #26B349; border-color: #26B349; }
        """)
        self._save_btn.setStyle(QStyleFactory.create("Fusion"))
        self._save_btn.clicked.connect(self._save)
        actions_row.addWidget(self._save_btn, 3)

        vl.addLayout(actions_row)

        return container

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
        pin_dialog.setStyleSheet("QDialog { background: #1E1E1E; border: 1px solid #323232; border-radius: 14px; }")
        lay = QVBoxLayout(pin_dialog)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(10)
        lbl = QLabel(tr("settings.pin.prompt.title", self._language))
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet("color: #FFFFFF; font-size: 15px; font-weight: 700;")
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
        from .components import ZugzwangDialog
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
            color = "#30D158"
            btn_text = tr("settings.button.change_license", self._language)
        else:
            status = tr("settings.license.status.trial", self._language)
            color = "#8E8E93"
            btn_text = tr("settings.button.activate", self._language)

        mid_label = tr("settings.license.machine_id", self._language)
        self._lic_desc_card4.setText(
            f'<span style="color: {color}; font-size: 10.5px;">{status}</span>'
            f' <span style="color: #636366; font-size: 10.5px;">| {mid_label}: {mid}</span>'
        )
        self._btn_activate_card4.setText(btn_text.upper())
        self._btn_activate_card4.setVisible(not is_active)
        self._btn_deactivate_card4.setVisible(is_active)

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

    def _smart_mark_dirty(self, *args):
        current = self._get_current_state_dict()
        is_dirty = current != self._original_state
        if is_dirty != self._dirty:
            self._dirty = is_dirty
            base = tr("settings.button.save", self._language).upper()
            self._save_btn.setText(base + " *" if is_dirty else base)

    def _mark_dirty(self):
        self._smart_mark_dirty()

    def _mark_clean(self):
        self._dirty = False
        self._save_btn.setText(tr("settings.button.save", self._language).upper())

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
        from .components import ZugzwangDialog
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

    def _clear_saved_leads(self):
        if orchestrator.is_running:
            InfoBar.warning(tr("monitor.status.running", self._language), "Stop current job first.", parent=self.window())
            return

        from .components import ZugzwangDialog
        msg = ZugzwangDialog(
            tr("settings.dialog.wipe.title", self._language),
            tr("settings.dialog.wipe.body", self._language),
            self.window(),
            destructive=True,
        )
        if msg.exec():
            try:
                orchestrator.clear_app_memory()
                self._env_leads_lbl.setText("0 records")
                db_path = get_memory_db_path()
                db_bytes = os.path.getsize(db_path) if os.path.exists(db_path) else 0
                self._env_dbsize_lbl.setText(f"{db_bytes / (1024 * 1024):.1f} MB" if db_bytes >= 1024 * 1024 else f"{max(1, db_bytes // 1024) if db_bytes > 0 else 0} KB")
                InfoBar.success("Cleaned", "Saved leads DB cleared", duration=2000, parent=self.window())
            except Exception as e:
                InfoBar.error("Clean Failed", f"Could not clear saved leads: {e}", parent=self.window())

    def _clear_cached_appdata(self):
        if orchestrator.is_running:
            InfoBar.warning(tr("monitor.status.running", self._language), "Stop current job first.", parent=self.window())
            return
        if self._cache_cleanup_in_progress:
            return

        from .components import ZugzwangDialog
        msg = ZugzwangDialog(
            tr("settings.dialog.clean_cache.title", self._language),
            tr("settings.dialog.clean_cache.body", self._language),
            self.window(),
            destructive=True,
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
        self._check_update_btn.setText("CHECKING...")
        self._update_card_desc.setText("Checking GitHub for updates...")
        self._update_card_desc.setStyleSheet("color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; background: transparent; border: none;")

        try:
            from ..services.update_service import UpdateService
            self._update_svc = UpdateService(self)
            self._update_svc.update_available.connect(self._on_update_available)
            self._update_svc.no_update_available.connect(self._on_no_update)
            self._update_svc.check()
        except Exception as e:
            InfoBar.warning("Check Failed", str(e), duration=3000, parent=self.window())
            self._check_update_btn.setEnabled(True)
            self._check_update_btn.setText(tr("settings.update.button", self._language).upper())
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
        self._check_update_btn.setText("UPDATE NOW")
        self._check_update_btn.setStyleSheet("""
            QPushButton {
                background-color: #0A84FF; border: none; border-radius: 8px;
                color: #FFFFFF; font-family: 'PT Root UI', sans-serif;
                font-size: 10.5px; font-weight: 700; letter-spacing: 1px; padding: 0 12px;
            }
            QPushButton:hover { background-color: #409CFF; }
            QPushButton:pressed { background-color: #0071E3; }
        """)
        self._update_card_desc.setText(f"Version {version} is available! Ready to install.")
        self._update_card_desc.setStyleSheet("color: #30D158; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; font-weight: 600; background: transparent; border: none;")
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
        self._check_update_btn.setText(tr("settings.update.button", self._language).upper())
        self._check_update_btn.setStyleSheet(self._check_update_btn_default_style)
        self._update_card_desc.setText(f"Zugzwang is up to date (v{APP_VERSION}, build {APP_BUILD}).")
        self._update_card_desc.setStyleSheet("color: #8E8E93; font-family: 'PT Root UI', sans-serif; font-size: 10.5px; background: transparent; border: none;")
        InfoBar.info(
            "Up to Date",
            f"You are running the latest version of Zugzwang (v{APP_VERSION}).",
            duration=3000, parent=self.window(),
        )

# 1.5.3
