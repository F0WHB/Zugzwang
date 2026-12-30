"""
ZUGZWANG - Monitor Page
Modern Fluent 2030 Edition live scraping monitor.
"""

from __future__ import annotations

import queue
import time
from dataclasses import replace
from typing import Optional

from PySide6.QtCore import Qt, QTimer, QSize, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QVBoxLayout, QHBoxLayout, QWidget, QFrame, QGridLayout, QLabel,
    QTextEdit, QSizePolicy, QPushButton
)

from qfluentwidgets import IconWidget, FluentIcon

from ..core.config import config_manager
from ..core.i18n import get_language, tr
from ..services.orchestrator import orchestrator
from .theme import Theme
from .components import StatCard, SectionCard

class MonitorControlButton(QPushButton):
    """Custom high-fidelity button with stable icon/text alignment."""
    def __init__(self, text: str, is_danger: bool = False, is_primary: bool = False, 
                 is_success: bool = False, is_warning: bool = False):
        super().__init__()
        self.setFixedHeight(34)
        self.setCursor(Qt.PointingHandCursor)
        self.setText(text)
        self.is_danger = is_danger
        self.is_primary = is_primary
        self.is_success = is_success
        self.is_warning = is_warning
        Theme.bind(self, lambda: self._set_style())

    def _set_style(self):
        # Override default theme padding for compact fit across locales while keeping :disabled styles
        padding_fix = "QPushButton { padding: 0 10px; font-size: 12px; }"
        if self.is_danger:
            self.setStyleSheet(Theme.zugzwang_danger_button() + padding_fix)
        elif self.is_primary:
            self.setStyleSheet(Theme.zugzwang_primary_button() + padding_fix)
        elif self.is_success:
            self.setStyleSheet(Theme.zugzwang_success_button() + padding_fix)
        elif self.is_warning:
            self.setStyleSheet(Theme.zugzwang_warning_button() + padding_fix)
        else:
            self.setStyleSheet(Theme.zugzwang_button() + padding_fix)
        self.setMinimumWidth(0)


class MonitorPage(QWidget):
    """Live scraping monitor rebuilt with PySide6-Fluent-Widgets."""
    scrape_more_requested = Signal(object) # emits SearchConfig

    def __init__(self):
        super().__init__()
        self._current_config = None
        self._is_paused = False
        self._job_start_time = 0.0
        self._leads_found = 0
        self._total_expected_results = 0
        self._user_scrolling = False
        self._active_job_id: Optional[str] = None
        self._update_queue: queue.Queue = queue.Queue()
        self._dropped_log_count = 0
        self._language = get_language(config_manager.settings.app_language)
        self._job_is_running = False
        self._session_new = 0
        self._session_library = 0
        self._session_phones = 0
        self._session_websites = 0

        self._recent_leads: list[str] = []

        self._build_ui()
        self._connect_events()

        self._timer = QTimer(self)
        self._timer.setInterval(150)
        self._timer.timeout.connect(self._drain_queue)
        self._timer.start()

        self._clock_timer = QTimer(self)
        self._clock_timer.setInterval(1000)
        self._clock_timer.timeout.connect(self._tick_elapsed)

    def _tick_elapsed(self):
        if not self._job_is_running or self._is_paused or self._job_start_time <= 0:
            return
        elapsed = time.monotonic() - self._job_start_time
        self._elapsed_value.setText(
            f"{tr('monitor.label.elapsed', self._language)} {self._format_time(elapsed, fixed=True)}"
        )
        rate = self._average_rate()
        self._session_speed_value.setText(f"{rate:.1f}/min" if self._leads_found > 0 else "—")

    def _build_ui(self):
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        Theme.bind(self, lambda: f"""
            MonitorPage {{ background: {Theme.BG_OBSIDIAN}; }}
            #Card {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; }}
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(0)

        # ── Workspace ─────────────────────────────────────────────────────────
        workspace = QHBoxLayout()
        workspace.setSpacing(12)
        root.addLayout(workspace, 1)

        sidebar = QWidget()
        left_col = QVBoxLayout(sidebar)
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(10)
        workspace.addWidget(sidebar, 44)

        right_col = QVBoxLayout()
        right_col.setSpacing(0)
        workspace.addLayout(right_col, 56)

        # ── Hero Card ─────────────────────────────────────────────────────────
        hero = SectionCard()
        hero.body_layout().setContentsMargins(16, 14, 16, 14)
        hero.body_layout().setSpacing(10)
        hero_layout = hero.body_layout()

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        self._query_label = QLabel(tr("monitor.query.idle", self._language))
        Theme.bind(self._query_label, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 14px; font-weight: 600; background: transparent; border: none;")
        title_row.addWidget(self._query_label, 1)

        self._status_badge = QLabel(tr("monitor.status.idle", self._language))
        self._status_badge.setAlignment(Qt.AlignCenter)
        Theme.bind(self._status_badge, lambda: f"color: {Theme.WARNING}; background: {Theme.WARNING_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")
        title_row.addWidget(self._status_badge, 0, Qt.AlignRight)
        hero_layout.addLayout(title_row)

        # Progress bar spec
        from PySide6.QtWidgets import QProgressBar
        self._progress_bar = QProgressBar()
        self._progress_bar.setRange(0, 100)
        self._progress_bar.setValue(0)
        self._progress_bar.setTextVisible(False)
        self._progress_bar.setFixedHeight(4)
        Theme.bind(self._progress_bar, lambda: f"""
            QProgressBar {{
                background: {Theme.BG_SURFACE_2};
                border: none;
                border-radius: 2px;
            }}
            QProgressBar::chunk {{
                background: {Theme.ACCENT_PRIMARY};
                border-radius: 2px;
            }}
        """)
        hero_layout.addWidget(self._progress_bar)

        prog_hdr = QHBoxLayout()
        self._progress_label = QLabel(tr("monitor.status_line.idle", self._language))
        Theme.bind(self._progress_label, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; background: transparent; border: none;")
        prog_hdr.addWidget(self._progress_label, 1)
        self._pct_label = QLabel("0%")
        Theme.bind(self._pct_label, lambda: f"color: {Theme.ACCENT_ACTIVE_TEXT}; font-family: 'Google Sans', monospace; font-size: 12px; font-weight: 600; background: transparent; border: none;")
        prog_hdr.addWidget(self._pct_label)
        hero_layout.addLayout(prog_hdr)

        time_row = QHBoxLayout()
        time_row.setContentsMargins(0, 2, 0, 0)
        time_row.setSpacing(6)

        # Control Buttons
        more_text = tr("monitor.button.scrape_more", self._language)
        if more_text == "monitor.button.scrape_more":
            more_text = "Search more"
        self._btn_more = MonitorControlButton(more_text, is_primary=True)
        self._btn_more.setEnabled(False)
        self._btn_more.clicked.connect(self._scrape_more)
        time_row.addWidget(self._btn_more)

        self._btn_pause = MonitorControlButton(tr("monitor.button.pause", self._language), is_warning=True)
        self._btn_pause.setEnabled(False)
        self._btn_pause.clicked.connect(self._pause)
        time_row.addWidget(self._btn_pause)

        self._btn_resume = MonitorControlButton(tr("monitor.button.resume", self._language), is_success=True)
        self._btn_resume.setEnabled(False)
        self._btn_resume.clicked.connect(self._resume)
        time_row.addWidget(self._btn_resume)

        self._btn_cancel = MonitorControlButton(tr("monitor.button.stop", self._language), is_danger=True)
        self._btn_cancel.setEnabled(False)
        self._btn_cancel.clicked.connect(self._cancel)
        time_row.addWidget(self._btn_cancel)
        hero_layout.addLayout(time_row)
        left_col.addWidget(hero)

        def _ui_lbl(key: str) -> str:
            table = {
                "quality_title": {"de": "Sitzungs- & Lead-Qualität", "fr": "Session & qualité", "ar": "جودة الجلسة والنتائج"},
                "source": {"de": "Quelle", "fr": "Source", "ar": "المصدر"},
                "city": {"de": "Stadt", "fr": "Ville", "ar": "المدينة"},
                "target": {"de": "Ziel", "fr": "Objectif", "ar": "الهدف"},
                "speed": {"de": "Tempo", "fr": "Vitesse", "ar": "السرعة"},
                "fresh": {"de": "Neu / Bibliothek", "fr": "Nouveau / Biblio", "ar": "جديد / المكتبة"},
                "phone": {"de": "Mit Telefon", "fr": "Avec téléphone", "ar": "برقم هاتف"},
                "web": {"de": "Mit Website", "fr": "Avec site web", "ar": "بموقع إلكتروني"},
                "recent": {"de": "Zuletzt erfasst", "fr": "Capturés récemment", "ar": "المسجلة حديثاً"},
                "recent_empty": {
                    "de": "Wartet auf den Start einer Suche. Gefundene Unternehmen erscheinen hier.",
                    "fr": "En attente d'une recherche. Les entreprises capturées apparaîtront ici.",
                    "ar": "في انتظار بدء البحث. ستظهر الشركات المكتشفة هنا.",
                },
                "stream_empty": {
                    "de": "Der Live-Aktivitätsstream erscheint hier, sobald eine Suche startet.",
                    "fr": "Le flux d'activité en direct apparaîtra ici au démarrage.",
                    "ar": "سيظهر سجل النشاط المباشر هنا عند بدء المهمة.",
                },
                "domains": {"de": "Domains", "fr": "Domaines", "ar": "نطاقات"},
                "warnings": {"de": "Warnungen", "fr": "Alertes", "ar": "تنبيهات"},
            }
            defaults = {
                "quality_title": "Session & lead quality",
                "source": "Source",
                "city": "City",
                "target": "Target",
                "speed": "Speed",
                "fresh": "New / Library",
                "phone": "With phone",
                "web": "With website",
                "recent": "Recently captured",
                "recent_empty": "Waiting for a search to begin. Captured companies and contact badges will appear here.",
                "stream_empty": "The live activity stream will appear here when a job starts.",
                "domains": "domains",
                "warnings": "warnings",
            }
            return table.get(key, {}).get(self._language, defaults[key])

        # ── Metrics Grid ──────────────────────────────────────────────────────
        self._card_found  = StatCard(tr("monitor.metric.found", self._language),  "0", "—")
        self._card_emails = StatCard(tr("monitor.metric.emails", self._language), "0", tr("dashboard.meta.valid", self._language).format(ratio=0), "success")
        self._card_sites  = StatCard(tr("monitor.metric.sites", self._language),  "0", _ui_lbl("domains"),     "accent")
        self._card_errors = StatCard(tr("monitor.metric.errors", self._language), "0", _ui_lbl("warnings"),    "danger")

        self._add_glass_icon(self._card_found, FluentIcon.PEOPLE, "neutral")
        self._add_glass_icon(self._card_emails, FluentIcon.MAIL, "success")
        self._add_glass_icon(self._card_sites, FluentIcon.GLOBE, "accent")
        self._add_glass_icon(self._card_errors, FluentIcon.INFO, "danger")

        tiles_grid = QGridLayout()
        tiles_grid.setHorizontalSpacing(10)
        tiles_grid.setVerticalSpacing(10)
        for card in (self._card_found, self._card_emails, self._card_sites, self._card_errors):
            card.layout().setContentsMargins(14, 10, 14, 12)
            card.layout().setSpacing(2)
            card.setMinimumHeight(96)
            card.setMaximumHeight(114)

        tiles_grid.addWidget(self._card_found,  0, 0)
        tiles_grid.addWidget(self._card_emails, 0, 1)
        tiles_grid.addWidget(self._card_sites,  1, 0)
        tiles_grid.addWidget(self._card_errors, 1, 1)
        tiles_grid.setColumnStretch(0, 1)
        tiles_grid.setColumnStretch(1, 1)
        left_col.addLayout(tiles_grid)

        # ── Session & Lead Quality Card (compact, zero-scroll) ────────────────
        self._session_card = QFrame()
        self._session_card.setObjectName("Card")
        session_layout = QVBoxLayout(self._session_card)
        session_layout.setContentsMargins(16, 14, 16, 14)
        session_layout.setSpacing(10)

        session_head = QHBoxLayout()
        session_head.setContentsMargins(0, 0, 0, 0)
        lbl = QLabel(_ui_lbl("quality_title"))
        Theme.bind(lbl, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        session_head.addWidget(lbl)
        session_head.addStretch()

        self._snapshot_updated_value = QLabel("—")
        Theme.bind(self._snapshot_updated_value, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 10px; font-weight: 500; background: transparent; border: none;")
        session_head.addWidget(self._snapshot_updated_value)
        session_layout.addLayout(session_head)

        def _mini_cell(title: str, value: str, role: str = "neutral"):
            cell = QFrame()
            Theme.bind(cell, lambda: f"QFrame {{ background: {Theme.BG_INPUT_ALT}; border-radius: 7px; border: 1px solid {Theme.BORDER_LIGHT}; }}")
            cl = QVBoxLayout(cell)
            cl.setContentsMargins(10, 7, 10, 7)
            cl.setSpacing(2)

            hdr = QHBoxLayout()
            hdr.setContentsMargins(0, 0, 0, 0)
            hdr.setSpacing(5)
            dot = QLabel("●")
            def _dot_col():
                c = Theme.SUCCESS if role == "success" else (Theme.WARNING if role == "warn" else (Theme.ACCENT_PRIMARY if role == "accent" else Theme.TEXT_TERTIARY))
                return f"color: {c}; font-size: 8px; background: transparent; border: none;"
            Theme.bind(dot, _dot_col)
            hdr.addWidget(dot)
            t_lbl = QLabel(title)
            Theme.bind(t_lbl, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 500; background: transparent; border: none;")
            hdr.addWidget(t_lbl)
            hdr.addStretch()

            v_lbl = QLabel(value)
            Theme.bind(v_lbl, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 600; background: transparent; border: none;")
            cl.addLayout(hdr)
            cl.addWidget(v_lbl)
            return cell, v_lbl

        meta_grid = QGridLayout()
        meta_grid.setHorizontalSpacing(8)
        meta_grid.setVerticalSpacing(8)
        src_cell, self._snapshot_source_value = _mini_cell(_ui_lbl("source"), "—", "neutral")
        city_cell, self._snapshot_city_value = _mini_cell(_ui_lbl("city"), "—", "accent")
        target_cell, self._snapshot_limit_value = _mini_cell(_ui_lbl("target"), "—", "warn")
        speed_cell, self._session_speed_value = _mini_cell(_ui_lbl("speed"), "—", "neutral")
        meta_grid.addWidget(src_cell, 0, 0)
        meta_grid.addWidget(city_cell, 0, 1)
        meta_grid.addWidget(target_cell, 0, 2)
        meta_grid.addWidget(speed_cell, 0, 3)
        session_layout.addLayout(meta_grid)

        quality_grid = QGridLayout()
        quality_grid.setHorizontalSpacing(8)
        quality_grid.setVerticalSpacing(8)
        fresh_cell, self._quality_fresh_value = _mini_cell(_ui_lbl("fresh"), "0 / 0", "success")
        phone_cell, self._quality_phone_value = _mini_cell(_ui_lbl("phone"), "0 (0%)", "success")
        web_cell, self._quality_web_value = _mini_cell(_ui_lbl("web"), "0 (0%)", "accent")
        quality_grid.addWidget(fresh_cell, 0, 0)
        quality_grid.addWidget(phone_cell, 0, 1)
        quality_grid.addWidget(web_cell, 0, 2)
        session_layout.addLayout(quality_grid)

        recent_box = QFrame()
        Theme.bind(recent_box, lambda: f"QFrame {{ background: {Theme.BG_INPUT_ALT}; border-radius: 7px; border: 1px solid {Theme.BORDER_LIGHT}; }}")
        recent_l = QVBoxLayout(recent_box)
        recent_l.setContentsMargins(10, 8, 10, 8)
        recent_l.setSpacing(6)

        recent_hdr = QHBoxLayout()
        recent_hdr.setContentsMargins(0, 0, 0, 0)
        recent_title = QLabel(_ui_lbl("recent"))
        Theme.bind(recent_title, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        recent_hdr.addWidget(recent_title)
        recent_hdr.addStretch()
        self._recent_count_lbl = QLabel("")
        Theme.bind(self._recent_count_lbl, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 10px; background: transparent; border: none;")
        recent_hdr.addWidget(self._recent_count_lbl)
        recent_l.addLayout(recent_hdr)

        self._recent_feed = QTextEdit()
        self._recent_feed.setReadOnly(True)
        self._recent_feed.setUndoRedoEnabled(False)
        self._recent_feed.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._recent_feed.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._recent_feed.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)
        self._recent_feed.setMinimumHeight(80)
        Theme.bind(self._recent_feed, lambda: f"""
            QTextEdit {{
                background: transparent;
                border: none;
                padding: 0;
                color: {Theme.TEXT_SECONDARY};
                font-family: 'Google Sans', sans-serif;
                font-size: 12px;
                line-height: 1.55;
            }}
        """)
        self._recent_feed.document().setDocumentMargin(0)
        self._recent_feed.setHtml(f"<span style='color:{Theme.TEXT_TERTIARY};'>{_ui_lbl('recent_empty')}</span>")
        recent_l.addWidget(self._recent_feed, 1)

        session_layout.addWidget(recent_box, 1)

        left_col.addWidget(self._session_card, 1)

        # ── Activity Stream (full right column) ───────────────────────────────
        activity_card = SectionCard(tr("monitor.section.activity", self._language), "")
        activity_card.body_layout().setContentsMargins(16, 16, 16, 16)
        activity_card.body_layout().setSpacing(12)
        
        self._elapsed_value = QLabel(f"{tr('monitor.label.elapsed', self._language)} 00:00:00")
        Theme.bind(self._elapsed_value, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 10px; font-weight: 500;")
        activity_card.add_header_widget(self._elapsed_value)
        
        self._remaining_value = QLabel(f"{tr('monitor.label.remaining', self._language)} —")
        Theme.bind(self._remaining_value, lambda: f"color: {Theme.TEXT_TERTIARY}; font-family: 'SF Mono', 'JetBrains Mono', monospace; font-size: 10px; font-weight: 500;")
        activity_card.add_header_widget(self._remaining_value)
        
        self._live_indicator = QLabel("● Idle")
        Theme.bind(self._live_indicator, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-weight: 600; font-size: 11px;")
        activity_card.add_header_widget(self._live_indicator)

        from PySide6.QtWidgets import QStackedWidget
        self._stream_stack = QStackedWidget()
        activity_card.body_layout().addWidget(self._stream_stack, 1)

        from .components import EmptyStateWidget
        self._empty_state = EmptyStateWidget(
            FluentIcon.INFO,
            title=tr("monitor.section.activity", self._language),
            description=_ui_lbl("stream_empty")
        )
        self._empty_state.setMinimumHeight(0)
        self._stream_stack.addWidget(self._empty_state)

        self._log_tail = QTextEdit()
        self._log_tail.setReadOnly(True)
        self._log_tail.setUndoRedoEnabled(False)
        self._log_tail.setLineWrapMode(QTextEdit.LineWrapMode.WidgetWidth)
        self._log_tail.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._log_tail.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        Theme.bind(self._log_tail, lambda: f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                font-family: 'SF Mono', 'JetBrains Mono', monospace;
                padding: 0;
                color: {Theme.TEXT_SECONDARY};
                font-size: 11px;
                line-height: 1.5;
                selection-background-color: {Theme.ACCENT_SOFT};
            }}
        """)
        self._log_tail.document().setDocumentMargin(0)
        self._stream_stack.addWidget(self._log_tail)
        self._stream_stack.setCurrentWidget(self._empty_state)

        right_col.addWidget(activity_card, 1)

        scrollbar = self._log_tail.verticalScrollBar()
        scrollbar.valueChanged.connect(self._on_log_scrolled)

    def header_action_widgets(self) -> list[QWidget]:
        return []

    def _connect_events(self):
        from .event_bridge import event_bridge
        event_bridge.job_started.connect(self._on_started)
        event_bridge.job_progress.connect(self._on_progress)
        event_bridge.job_result.connect(self._on_result)
        event_bridge.job_completed.connect(self._on_completed)
        event_bridge.job_failed.connect(self._on_failed)
        event_bridge.job_paused.connect(self._on_paused)
        event_bridge.job_resumed.connect(self._on_resumed)
        event_bridge.job_cancelled.connect(self._on_cancelled)
        event_bridge.job_log.connect(self._on_log)
        event_bridge.trial_limit_reached.connect(self._on_trial_limit_reached)

    def _on_started(self, job_id="", config=None, **kw):
        self._current_config = config
        data = {"job_id": job_id}
        if config:
            data.update(
                {
                    "job_title": config.job_title or "",
                    "city": config.city or config.country or "",
                    "source_type": config.source_type.value if config.source_type else "",
                    "max_results": config.max_results,
                }
            )
        self._active_job_id = job_id
        self._update_queue.put(("started", data))

    def _on_progress(self, data: dict):
        self._update_queue.put(
            (
                "progress",
                {
                    "found": int(data.get("total_found", 0)),
                    "emails": int(data.get("total_emails", 0)),
                    "websites": int(data.get("total_websites", 0)),
                    "errors": int(data.get("total_errors", 0)),
                    "pct": int(data.get("completion", 0.0) * 100),
                },
            )
        )

    def _on_result(self, record):
        company = getattr(record, "company_name", None) or "Unnamed employer"
        title = getattr(record, "job_title", None) or "-"
        city = getattr(record, "city", None) or getattr(record, "region", None) or getattr(record, "country", None) or "-"
        
        email = bool(getattr(record, "email", None))
        phone = bool(getattr(record, "phone", None))
        website = bool(getattr(record, "website", None))
        duplicate = bool(getattr(record, "is_duplicate", False))
        
        self._update_queue.put(
            (
                "result",
                {
                    "company": str(company).strip(),
                    "title": str(title).strip(),
                    "city": str(city).strip(),
                    "email": email,
                    "phone": phone,
                    "website": website,
                    "duplicate": duplicate,
                },
            )
        )

    def _on_log(self, job_id: str = "", level: str = "INFO", message: str = "", *args, **kw):
        if self._active_job_id and job_id and job_id != self._active_job_id:
            return
        self._update_queue.put(("log", {"level": str(level), "message": str(message)}))

    def _on_completed(self, job_id: str = "", total_found: int = 0, total_emails: int = 0, total_websites: int = 0, *args, **kw):
        self._active_job_id = ""
        self._update_queue.put((
            "completed",
            {
                "total_found": total_found,
                "total_emails": total_emails,
                "total_websites": total_websites,
            }
        ))

    def _on_failed(self, job_id: str = "", error: str = "", *args, **kw):
        self._active_job_id = ""
        err_str = str(error) if error is not None else "Unknown error"
        self._update_queue.put(("failed", {"error": err_str[:120]}))

    def _on_paused(self, job_id: str = "", *args, **kw):
        self._update_queue.put(("paused", {}))

    def _on_resumed(self, job_id: str = "", *args, **kw):
        self._update_queue.put(("resumed", {}))

    def _on_cancelled(self, job_id: str = "", *args, **kw):
        self._active_job_id = ""
        self._update_queue.put(("cancelled", {}))

    def _on_trial_limit_reached(self, job_id: str):
        if self._active_job_id and job_id and job_id != self._active_job_id:
            return
        self._update_queue.put(("trial_limit", {}))

    from src.diagnostics import monitor_slot
    @monitor_slot
    def _drain_queue(self):
        """Processes pending UI updates in batches."""
            
        processed_count = 0
        max_per_tick = 15  # Lowered: prevents >100ms slot time under heavy load
        batch_lines = []
        last_log_summary = None
        latest_progress = None
        completed_data = None
        job_ended_in_batch = False
        
        while not self._update_queue.empty() and processed_count < max_per_tick:
            try:
                event_type, data = self._update_queue.get_nowait()
                processed_count += 1
            except queue.Empty:
                break

            if event_type == "started":
                self._ui_started(data)
                job_ended_in_batch = False
            elif event_type == "progress":
                latest_progress = data
            elif event_type == "completed":
                completed_data = data
                job_ended_in_batch = True
            elif event_type == "failed":
                self._ui_failed(data.get("error", ""))
                job_ended_in_batch = True
            elif event_type == "paused":
                self._ui_paused()
            elif event_type == "resumed":
                self._ui_resumed()
            elif event_type == "cancelled":
                self._ui_cancelled()
                job_ended_in_batch = True
            elif event_type == "result":
                if data.get("duplicate"):
                    self._session_library += 1
                else:
                    self._session_new += 1
                if data.get("phone"):
                    self._session_phones += 1
                if data.get("website"):
                    self._session_websites += 1
                line, summary = self._prepare_result_line(data)
                batch_lines.append(line)
                last_log_summary = summary
                import html as _html
                tags_html = []
                if data.get("email"):
                    tags_html.append(f"<span style='color:{Theme.SUCCESS};font-weight:600;'>Email ✓</span>")
                if data.get("phone"):
                    tags_html.append(f"<span style='color:{Theme.SUCCESS};font-weight:600;'>Phone ✓</span>")
                if data.get("website"):
                    tags_html.append(f"<span style='color:{Theme.WARNING};font-weight:600;'>Web ✓</span>")
                if data.get("duplicate"):
                    tags_html.append(f"<span style='color:{Theme.TEXT_SECONDARY};'>Library</span>")
                lead_company = data.get("company") or "Lead"
                if len(lead_company) > 30:
                    lead_company = lead_company[:27].rstrip() + "..."
                lead_city = data.get("city") or ""
                city_part = f" <span style='color:{Theme.TEXT_TERTIARY};'>({ _html.escape(lead_city) })</span>" if lead_city and lead_city != "-" else ""
                badges = " · ".join(tags_html) if tags_html else f"<span style='color:{Theme.TEXT_TERTIARY};'>Basic info</span>"
                row_html = f"<div style='margin-bottom:4px;'><span style='color:{Theme.TEXT_PRIMARY};font-weight:600;'>{_html.escape(lead_company)}</span>{city_part} <span style='color:{Theme.TEXT_TERTIARY};'>—</span> {badges}</div>"
                self._recent_leads.insert(0, row_html)
                if len(self._recent_leads) > 12:
                    self._recent_leads = self._recent_leads[:12]
                self._recent_feed.setHtml("".join(self._recent_leads))
                self._recent_count_lbl.setText(f"Latest {len(self._recent_leads)}")
                self._refresh_quality_breakdown()
            elif event_type == "log":
                line = data.get("line")
                summary = data.get("summary")
                if not line:
                    # Fallback for events that don't have pre-formatted plain text
                    line, summary = self._prepare_log(data.get("level", "INFO"), data.get("message", ""))

                batch_lines.append(line)
                if summary:
                    last_log_summary = summary
            elif event_type == "trial_limit":
                self._ui_trial_limit()

        if latest_progress:
            self._ui_progress(latest_progress)

        if job_ended_in_batch and completed_data is not None:
            self._ui_completed(completed_data)

        if self._dropped_log_count:
            batch_lines.append(f"{time.strftime('%H:%M:%S')} [monitor] throttled {self._dropped_log_count} verbose log lines")
            self._dropped_log_count = 0

        # Apply log batch in one go
        if batch_lines:
            self._apply_logs_batch(batch_lines, last_log_summary)

    def _refresh_quality_breakdown(self):
        total = self._session_new + self._session_library
        self._quality_fresh_value.setText(f"{self._session_new:,} / {self._session_library:,}")
        phone_pct = int((self._session_phones / total) * 100) if total else 0
        web_pct = int((self._session_websites / total) * 100) if total else 0
        self._quality_phone_value.setText(f"{self._session_phones:,} ({phone_pct}%)")
        self._quality_web_value.setText(f"{self._session_websites:,} ({web_pct}%)")

    def _ui_started(self, data: dict):
        self._job_start_time = time.monotonic()
        self._leads_found = 0
        self._session_new = 0
        self._session_library = 0
        self._session_phones = 0
        self._session_websites = 0
        job_title = data.get("job_title", "")
        city = data.get("city", "")
        self._total_expected_results = data.get("max_results", 0)
        self._job_is_running = True
        self._clock_timer.start()

        query_text = f"{job_title} — {city}" if city else (job_title or "Unnamed Search")
        self._query_label.setText(query_text)

        self._status_badge.setText(tr("monitor.status.running", self._language))
        self._status_badge.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT}; background: {Theme.ACCENT_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._snapshot_source_value.setText(str(data.get('source_type', '')).upper() or "—")
        self._snapshot_city_value.setText(city or "—")
        self._snapshot_limit_value.setText(str(self._total_expected_results or "—"))
        self._session_speed_value.setText("—")
        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")
        self._recent_leads = []
        self._recent_count_lbl.setText("")
        self._recent_feed.setHtml(f"<span style='color:{Theme.TEXT_TERTIARY};'>Searching for matching leads...</span>")
        self._refresh_quality_breakdown()

        self._progress_bar.setValue(0)
        self._progress_label.setText(tr("monitor.status_line.running", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._pct_label.setText("0%")
        self._elapsed_value.setText(f"{tr('monitor.label.elapsed', self._language)} 00:00:00")
        self._remaining_value.setText(f"{tr('monitor.label.remaining', self._language)} —")
        self._live_indicator.setText("● Live")
        self._live_indicator.setStyleSheet(f"color: {Theme.ACCENT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-weight: 600; font-size: 11px;")

        self._btn_more.setEnabled(True)
        self._btn_pause.setEnabled(True)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(True)
        self._is_paused = False
        self._log_tail.clear()

        self._card_found.set_value("0")
        self._card_found.set_subtitle("—")
        self._card_emails.set_value("0")
        self._card_emails.set_subtitle(tr("dashboard.meta.valid", self._language).format(ratio=0))
        self._card_sites.set_value("0")
        self._card_sites.set_subtitle("domains")
        self._card_errors.set_value("0")
        self._card_errors.set_subtitle("warnings")

    def _ui_progress(self, data: dict):
        found = data.get("found", 0)
        emails = data.get("emails", 0)
        websites = data.get("websites", 0)
        errors = data.get("errors", 0)
        pct = data.get("pct", 0)

        self._card_found.set_value(f"{found:,}")
        self._leads_found = found
        rate = self._average_rate()
        self._card_found.set_subtitle(tr("monitor.rate", self._language) + f" · {rate:.1f}")
        self._session_speed_value.setText(f"{rate:.1f}/min" if found > 0 else "—")

        self._card_emails.set_value(f"{emails:,}")
        coverage = int((emails / found) * 100) if found else 0
        self._card_emails.set_subtitle(tr("dashboard.meta.valid", self._language).format(ratio=coverage))

        self._card_sites.set_value(f"{websites:,}")
        self._card_errors.set_value(f"{errors:,}")

        # If job has already completed or is not running, do not let progress update overwrite completed state
        if not self._job_is_running:
            return

        if self._progress_bar.value() != pct:
            self._progress_bar.setValue(pct)
        if self._pct_label.text() != f"{pct}%":
            self._pct_label.setText(f"{pct}%")
        self._progress_label.setText(tr("monitor.progress.scanning", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        elapsed = time.monotonic() - self._job_start_time
        self._elapsed_value.setText(f"{tr('monitor.label.elapsed', self._language)} {self._format_time(elapsed, fixed=True)}")
        if 0 < pct < 100:
            total_est = elapsed / (pct / 100.0)
            remaining = max(total_est - elapsed, 0)
            self._remaining_value.setText(f"{tr('monitor.label.remaining', self._language)} {self._format_time(remaining, fixed=True)}")
        else:
            self._remaining_value.setText(f"{tr('monitor.label.remaining', self._language)} 00:00:00")

        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")

    def _ui_completed(self, data: dict = None):
        self._job_is_running = False
        self._clock_timer.stop()
        if data:
            found = data.get("total_found", 0)
            emails = data.get("total_emails", 0)
            websites = data.get("total_websites", 0)
            if found:
                self._card_found.set_value(f"{found:,}")
            if emails or found:
                self._card_emails.set_value(f"{emails:,}")
                coverage = int((emails / found) * 100) if found else 0
                self._card_emails.set_subtitle(tr("dashboard.meta.valid", self._language).format(ratio=coverage))
            if websites:
                self._card_sites.set_value(f"{websites:,}")

        self._progress_bar.setValue(100)
        self._pct_label.setText("100%")

        self._status_badge.setText(tr("monitor.status.done", self._language))
        self._status_badge.setStyleSheet(f"color: {Theme.SUCCESS}; background: {Theme.SUCCESS_SOFT_HEX}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")

        self._progress_label.setText(tr("monitor.progress.done", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._elapsed_value.setText(f"{tr('monitor.label.elapsed', self._language)} {self._format_time(time.monotonic() - self._job_start_time, fixed=True)}")
        self._remaining_value.setText(f"{tr('monitor.label.remaining', self._language)} —")
        self._live_indicator.setText("● Done")
        self._live_indicator.setStyleSheet(f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-weight: 600; font-size: 11px;")
        self._btn_more.setEnabled(bool(self._current_config))
        self._btn_pause.setEnabled(False)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(False)
        self._ui_log("INFO", "=== Job completed successfully ===")

    def _ui_failed(self, error: str):
        self._job_is_running = False
        self._clock_timer.stop()

        self._status_badge.setText(tr("monitor.status.failed", self._language))
        self._status_badge.setStyleSheet(f"color: {Theme.DANGER_TEXT}; background: {Theme.DANGER_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")

        self._progress_label.setText(tr("monitor.status_line.failed", self._language).format(error=error or 'Unexpected error'))
        self._progress_label.setStyleSheet(f"color: {Theme.DANGER_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._live_indicator.setText("● Idle")
        self._live_indicator.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-weight: 600; font-size: 11px;")
        self._btn_more.setEnabled(bool(self._current_config))
        self._btn_pause.setEnabled(False)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(False)

    def _ui_paused(self):
        self._status_badge.setText(tr("monitor.status.paused", self._language))
        self._status_badge.setStyleSheet(f"color: {Theme.WARNING}; background: {Theme.WARNING_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")
        self._progress_label.setText(tr("monitor.progress.paused", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._btn_pause.setEnabled(False)
        self._btn_resume.setEnabled(True)
        self._btn_cancel.setEnabled(True)
        self._is_paused = True
        self._ui_log("WARNING", "=== Job paused ===")

    def _ui_resumed(self):
        self._status_badge.setText(tr("monitor.status.running", self._language))
        self._status_badge.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT}; background: {Theme.ACCENT_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._progress_label.setText(tr("monitor.progress.scanning", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._btn_pause.setEnabled(True)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(True)
        self._is_paused = False
        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")
        self._ui_log("INFO", "=== Job resumed ===")

    def _ui_cancelled(self):
        self._job_is_running = False
        self._clock_timer.stop()
        self._status_badge.setText("Stopped")
        self._status_badge.setStyleSheet(f"color: {Theme.DANGER_TEXT}; background: {Theme.DANGER_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 10px; font-weight: 600;")

        self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")
        self._progress_label.setText(tr("monitor.progress.cancelled", self._language))
        self._progress_label.setStyleSheet(f"color: {Theme.DANGER_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        if self._job_start_time > 0:
            elapsed = time.monotonic() - self._job_start_time
            self._elapsed_value.setText(f"{tr('monitor.label.elapsed', self._language)} {self._format_time(elapsed, fixed=True)}")
        self._remaining_value.setText(f"{tr('monitor.label.remaining', self._language)} —")
        self._live_indicator.setText("● Idle")
        self._live_indicator.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-weight: 600; font-size: 11px;")
        self._btn_more.setEnabled(bool(self._current_config))
        self._btn_pause.setEnabled(False)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(False)
        self._ui_log("WARNING", "=== Job cancelled ===")

    def _ui_trial_limit(self):
        """Show the trial limit dialog and stop UI timers."""
        self._job_is_running = False
        self._clock_timer.stop()

        self._status_badge.setText("Trial ended")
        self._status_badge.setStyleSheet(f"color: {Theme.DANGER_TEXT}; background: {Theme.DANGER_SOFT}; border-radius: 6px; padding: 3px 9px; font-family: 'Google Sans', monospace; font-size: 11px; font-weight: 500;")

        from ..core.security import MAX_FREE_TRIAL_SCRAPS

        self._progress_label.setText(f"Daily limit of {MAX_FREE_TRIAL_SCRAPS} scraps reached. Upgrade to unlock unlimited scraping.")
        self._progress_label.setStyleSheet(f"color: {Theme.DANGER_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 12px;")
        self._live_indicator.setText("Idle")
        self._live_indicator.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-weight: 500; font-size: 11px;")
        self._btn_pause.setEnabled(False)
        self._btn_resume.setEnabled(False)
        self._btn_cancel.setEnabled(False)
        
        from .components import ZugzwangDialog
        dialog = ZugzwangDialog(
            "Trial Limit Reached",
            f"You have reached your daily limit of {MAX_FREE_TRIAL_SCRAPS} lead extractions.\n\nPlease upgrade to Pro to continue scraping without limits.",
            self.window()
        )
        dialog.ok_btn.setText("Upgrade to Pro")
        dialog.cancel_btn.setText("Close")
        if dialog.exec():
            self.window().show_activation_dialog()

    def _prepare_log(self, level: str, message: str) -> tuple[str, str]:
        """Prepare one colorful log line and a short summary."""
        display_msg = message or ""
        active_id = self._active_job_id
        if active_id and display_msg.startswith(f"[{active_id}]"):
            prefix_len = len(active_id) + 2
            display_msg = display_msg[prefix_len:].strip()
        
        summary = display_msg.strip()
        if summary.startswith("===") and summary.endswith("==="):
            summary = summary.strip("= ").strip()
        if len(summary) > 72:
            summary = summary[:69].rstrip() + "..."

        level_text = str(level or "INFO").upper()
        
        # Color mapping
        colors = {
            "INFO": Theme.ACCENT_ACTIVE_TEXT,
            "WARNING": Theme.WARNING,
            "ERROR": Theme.DANGER_TEXT,
            "SUCCESS": Theme.SUCCESS,
            "DEBUG": Theme.TEXT_SECONDARY,
        }
        color = colors.get(level_text, Theme.TEXT_SECONDARY)

        timestamp = f"<span style='color: {Theme.TEXT_TERTIARY};'>{time.strftime('%H:%M:%S')}</span>"
        tag = f"<span style='color: {color}; font-weight: bold;'>[{level_text}]</span>"
        content = f"<span style='color: {Theme.TEXT_PRIMARY};'>{display_msg}</span>"

        line = f"{timestamp} {tag} {content}"
        return line, summary

    def _prepare_result_line(self, data: dict) -> tuple[str, str]:
        company = str(data.get("company") or "Unnamed employer").strip()
        title = str(data.get("title") or "-").strip()
        city = str(data.get("city") or "-").strip()

        email_val = data.get("email")
        email_color = Theme.SUCCESS if email_val else Theme.TEXT_TERTIARY
        email_text = f"<span style='color: {email_color};'>email={'YES' if email_val else 'NO'}</span>"

        phone_val = data.get("phone")
        phone_color = Theme.SUCCESS if phone_val else Theme.TEXT_TERTIARY
        phone_text = f"<span style='color: {phone_color};'>phone={'YES' if phone_val else 'NO'}</span>"

        site_val = data.get("website")
        site_color = Theme.ACCENT_ACTIVE_TEXT if site_val else Theme.TEXT_TERTIARY
        site_text = f"<span style='color: {site_color};'>{'SITE' if site_val else 'NO-SITE'}</span>"

        duplicate_text = ""
        if data.get("duplicate"):
            duplicate_text = f" | <span style='color: {Theme.WARNING}; font-weight: bold;'>LIBRARY</span>"

        summary = f"{company} | {title}" if len(company) + len(title) <= 72 else f"{company[:30]}... | {title[:30]}..."

        timestamp = f"<span style='color: {Theme.TEXT_TERTIARY};'>{time.strftime('%H:%M:%S')}</span>"
        tag = f"<span style='color: {Theme.SUCCESS}; font-weight: bold;'>[LEAD]</span>"
        content = f"<span style='color: {Theme.TEXT_PRIMARY}; font-weight: 600;'>{company}</span> | <span style='color: {Theme.TEXT_SECONDARY};'>{title}</span> | <span style='color: {Theme.TEXT_TERTIARY};'>{city}</span> | {email_text} | {phone_text} | {site_text}{duplicate_text}"
        
        line = f"{timestamp} {tag} {content}"
        return line, summary

    def _apply_logs_batch(self, batch_lines: list[str], last_summary: str | None):
        """Append a batch of log lines using fast batching.

        Appends multiple lines and trims the document if it exceeds the limit.
        Trimming is done in a single block operation to avoid multiple layout passes.
        """
        if not batch_lines:
            return

        if self._stream_stack.currentWidget() != self._log_tail:
            self._stream_stack.setCurrentWidget(self._log_tail)

        # Disable updates for mass insertion
        self._log_tail.setUpdatesEnabled(False)
        try:
            for line in batch_lines:
                if line:
                    self._log_tail.append(line)

            # Cap the log size efficiently (bulk removal)
            doc = self._log_tail.document()
            MAX_LINES = 2000
            TRIM_THRESHOLD = 200 # Only trim when 200 lines over, to avoid trimming every tick
            
            if doc.blockCount() > MAX_LINES + TRIM_THRESHOLD:
                to_remove = doc.blockCount() - MAX_LINES
                cursor = self._log_tail.textCursor()
                cursor.movePosition(cursor.MoveOperation.Start)
                # Select the first N blocks (lines)
                for _ in range(to_remove):
                    cursor.movePosition(cursor.MoveOperation.NextBlock, cursor.MoveMode.KeepAnchor)
                # Remove them all in one go
                cursor.removeSelectedText()
        finally:
            self._log_tail.setUpdatesEnabled(True)

        if last_summary:
            self._snapshot_updated_value.setText(f"Updated {time.strftime('%H:%M:%S')}")

        if not self._user_scrolling:
            scrollbar = self._log_tail.verticalScrollBar()
            scrollbar.setValue(scrollbar.maximum())

    def _ui_log(self, level: str, message: str):
        """Fallback for individual logs if needed (now batched via _drain_queue)."""
        line, summary = self._prepare_log(level, message)
        self._apply_logs_batch([line], summary)

    def _scrape_more(self):
        if self._current_config:
            base_step = max(1, self._current_config.search_more_step or self._current_config.max_results)
            current_job = orchestrator.current_job
            previous_ids = [r.id for r in current_job.results if getattr(r, "id", "")] if current_job else []
            more_config = replace(
                self._current_config,
                max_results=max(len(previous_ids), self._current_config.max_results) + base_step,
                continue_from_previous=True,
                search_more_step=base_step,
                skip_known_ids=previous_ids,
            )
            self.scrape_more_requested.emit(more_config)

    def _pause(self):
        orchestrator.pause_job()

    def _resume(self):
        orchestrator.resume_job()
        self._btn_resume.setEnabled(False)

    def _cancel(self):
        from .components import ZugzwangDialog
        msg = ZugzwangDialog(
            tr("monitor.dialog.stop.title", self._language),
            tr("monitor.dialog.stop.body", self._language),
            self.window(),
            destructive=True
        )
        if msg.exec():
            orchestrator.cancel_job()

    def _on_log_scrolled(self, value):
        scrollbar = self._log_tail.verticalScrollBar()
        self._user_scrolling = value < scrollbar.maximum() - 5

    def _clear_log(self):
        self._log_tail.clear()

    def _average_rate(self):
        elapsed = time.monotonic() - self._job_start_time
        return 60 * self._leads_found / elapsed if self._job_start_time and elapsed > 0 else 0.0

    @staticmethod
    def _set_meta(card, text: str) -> None:
        if isinstance(card, StatCard):
            card.set_subtitle(text)

    def _add_glass_icon(self, card: StatCard, icon_enum, role: str):
        icon_bg = QFrame()
        icon_bg.setFixedSize(28, 28)
        icon_l = QVBoxLayout(icon_bg)
        icon_l.setContentsMargins(0, 0, 0, 0)

        icon_w = IconWidget(icon_enum)
        icon_w.setFixedSize(14, 14)
        icon_l.addWidget(icon_w, 0, Qt.AlignCenter)

        layout = card.layout()
        title_widget = layout.itemAt(0).widget()
        if isinstance(title_widget, QLabel):
            title_widget.setWordWrap(True)

        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        layout.removeWidget(title_widget)
        row.addWidget(title_widget, 1, Qt.AlignTop)
        row.addWidget(icon_bg, 0, Qt.AlignTop)

        layout.insertLayout(0, row)

        val_lbl = card.findChild(QLabel, "CardValue")
        if val_lbl:
            val_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        sub_lbl = card.findChild(QLabel, "CardSub")
        if sub_lbl:
            sub_lbl.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        def _apply_tile():
            if role == "success":
                color_hex = Theme.SUCCESS
            elif role == "danger":
                color_hex = Theme.DANGER_TEXT
            elif role == "accent":
                color_hex = Theme.ACCENT_ACTIVE_TEXT
            elif role == "warn":
                color_hex = Theme.WARNING
            else:
                color_hex = Theme.TEXT_PRIMARY
            qc = QColor(color_hex)
            icon_bg.setStyleSheet(f"background: rgba({qc.red()},{qc.green()},{qc.blue()},0.14); border-radius: 14px; border: none;")
            icon_w.setStyleSheet(f"color: {color_hex}; background: transparent;")
            if val_lbl:
                val_lbl.setStyleSheet(f"color: {color_hex}; font-family: 'Google Sans', sans-serif; font-size: 32px; font-weight: 600; background: transparent; border: none;")
            if sub_lbl:
                sub_lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 500; background: transparent; border: none;")

        Theme.bind(card, _apply_tile)

    @staticmethod
    def _format_time(seconds: float, fixed: bool = False) -> str:
        total = max(0, int(seconds))
        hours, rem = divmod(total, 3600)
        minutes, secs = divmod(rem, 60)
        if fixed:
            return f"{hours:02d}:{minutes:02d}:{secs:02d}"
        if hours > 0:
            return f"{hours}h {minutes}m"
        if minutes > 0:
            return f"{minutes}m {secs}s"
        return f"{secs}s"

# 1.5.3
