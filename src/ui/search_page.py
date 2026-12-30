"""
ZUGZWANG - Search Page
Target Generation workflow using Obsidian Core design language.
"""

from __future__ import annotations
from src.ui.toast_system import ToastNotification

from PySide6.QtCore import QCoreApplication, QEvent, QLocale, QRect, QRegularExpression, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QIntValidator, QMouseEvent, QPalette, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QScrollArea, QSizePolicy, QStackedLayout, QVBoxLayout, QWidget,
)
from qfluentwidgets import Action, FluentIcon, IconWidget, LineEdit
from .components import MacComboBox, MacSwitch
from .coverage_panel import CoverageTrackerPanel, city_keys

from ..core.config import config_manager
from ..core.i18n import get_language, tr
from ..core.models import SearchConfig, SourceType
from .theme import Theme


SOURCE_ICONS = {
    "maps": FluentIcon.GLOBE, "jobsuche": FluentIcon.SEARCH,
    "ausbildung": FluentIcon.EDUCATION, "aubiplus": FluentIcon.CERTIFICATE,
    "dasoertliche": FluentIcon.DICTIONARY, "azubiyo": FluentIcon.PEOPLE,
}

OFFER_VALUES = ("Arbeit", "Ausbildung/Duales Studium", "Praktikum/Trainee/Werkstudent", "Selbstständigkeit")

DEFAULT_QUICK_ROLES: tuple[str, ...] = (
    "Pflegefachmann", "Softwareentwickler", "Kraftfahrer", "Mechatroniker", "Bürokaufmann",
)


class SourceButton(QPushButton):
    """Let all source cards share the height needed by the longest description."""

    def heightForWidth(self, width):
        return max(self.minimumHeight(), self.layout().totalHeightForWidth(width))


class SearchHistoryDropdown(QFrame):
    """Floating history dropdown anchored to the job title input."""
    item_selected = Signal(dict)  # dict with job_title, city, source, offer_type
    closed = Signal()

    def __init__(self, language: str, parent=None):
        super().__init__(parent, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowDoesNotAcceptFocus)
        self.setObjectName("HistoryDropdown")
        self._language = language
        
        from ..core.i18n import tr
        
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("QFrame#HistoryDropdown { background: transparent; border: none; }")
        self._entries: list = []  # (id, job_title, city, source, offer_type, is_saved)
        self._anchor_widget = None
        self._app_filter_installed = False

        # Container to hold styles and shadow
        self.container = QFrame(self)
        self.container.setObjectName("HistoryContainer")
        Theme.bind(self.container, lambda: f"""
            QFrame#HistoryContainer {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 10px;
            }}
        """)
        # Main layout holds container
        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.addWidget(self.container)

        # Content layout inside container
        self.content_layout = QVBoxLayout(self.container)
        self.content_layout.setContentsMargins(0, 6, 0, 6)
        self.content_layout.setSpacing(0)

        self._history_scroll = QScrollArea()
        self._history_scroll.setWidgetResizable(True)
        self._history_scroll.setFrameShape(QFrame.NoFrame)
        self._history_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._history_scroll.setStyleSheet("QScrollArea { background: transparent; border: none; }")
        rows = QWidget()
        rows.setStyleSheet("background: transparent;")
        self._history_scroll.setWidget(rows)
        self._list_layout = QVBoxLayout(rows)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(0)
        self.content_layout.addWidget(self._history_scroll)
        config_manager.history_updated.connect(self._sync_visible_history)

        # Divider + Clear button
        div = QFrame()
        div.setFixedHeight(1)
        Theme.bind(div, lambda: f"background: {Theme.BORDER_LIGHT}; border: none;")
        self.content_layout.addWidget(div)

        self._clear_btn = QPushButton(tr("search.history.clear", self._language).upper())
        self._clear_btn.setFixedHeight(36)
        self._clear_btn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self._clear_btn, lambda: f"""
            QPushButton {{
                background: transparent; border: none;
                color: {Theme.DANGER_TEXT}; font-family: 'Google Sans', sans-serif;
                font-size: 12px; font-weight: 600; letter-spacing: 1.0px;
                text-align: center;
            }}
            QPushButton:hover {{ color: {Theme.DANGER}; }}
        """)
        self._clear_btn.clicked.connect(self._clear_history)
        self.content_layout.addWidget(self._clear_btn)

    def showEvent(self, event):
        super().showEvent(event)
        if not self._app_filter_installed:
            app = QCoreApplication.instance()
            if app is not None:
                app.installEventFilter(self)
                self._app_filter_installed = True

    def hideEvent(self, event):
        if self._app_filter_installed:
            app = QCoreApplication.instance()
            if app is not None:
                app.removeEventFilter(self)
            self._app_filter_installed = False
        super().hideEvent(event)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.MouseButtonPress and self.isVisible():
            if isinstance(event, QMouseEvent):
                try:
                    pos = event.globalPosition().toPoint() if hasattr(event, 'globalPosition') else event.globalPos()
                except AttributeError:
                    return False

                if not self.geometry().contains(pos):
                    if getattr(self, '_anchor_widget', None):
                        top_left = self._anchor_widget.mapToGlobal(self._anchor_widget.rect().topLeft())
                        bottom_right = self._anchor_widget.mapToGlobal(self._anchor_widget.rect().bottomRight())
                        if QRect(top_left, bottom_right).contains(pos):
                            return False
                    self.hide()
        return False

    def _sync_visible_history(self):
        if self.isVisible():
            self.refresh()
            if self._entries:
                self.adjustSize()
            else:
                self.hide()

    def refresh(self) -> None:
        """Reload from DB and rebuild rows if changed."""
        new_entries = config_manager.get_search_history()
        # Optimization: Avoid rebuilding if data is identical and list is already populated
        if new_entries == self._entries and self._list_layout.count() > 0:
            return
            
        self._entries = new_entries
        self._history_scroll.setFixedHeight(min(216, max(32, 36 * len(new_entries))))
        # clear old rows
        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._entries:
            no_lbl = QLabel("  No recent searches")
            no_lbl.setFixedHeight(32)
            no_lbl.setStyleSheet(f"color: {Theme.TEXT_TERTIARY}; font-size: 12px; font-family: 'Google Sans', sans-serif; background: transparent; border: none;")
            self._list_layout.addWidget(no_lbl)
            self._clear_btn.hide()
            return

        self._clear_btn.show()
        for row in self._entries:
            self._list_layout.addWidget(self._make_row(row))

    def _make_row(self, row) -> QWidget:
        """Build a single history row widget."""
        rid, job_title, city, source, offer_type, radius, is_saved = row
        item = QFrame()
        item.setFixedHeight(36)
        item.setStyleSheet("QFrame { background: transparent; border: none; }")
        item.setCursor(Qt.PointingHandCursor)
        hl = QHBoxLayout(item)
        hl.setContentsMargins(14, 0, 10, 0)
        hl.setSpacing(8)

        # Star button
        star = QPushButton("★" if is_saved else "☆")
        star.setFixedSize(20, 20)
        star.setCursor(Qt.PointingHandCursor)
        star_color = Theme.WARNING if is_saved else Theme.TEXT_TERTIARY
        star.setStyleSheet(f"""
            QPushButton {{
                background: transparent; border: none;
                color: {star_color}; font-size: 14px;
            }}
            QPushButton:hover {{ color: {Theme.WARNING}; }}
        """)
        star.clicked.connect(lambda: config_manager.toggle_saved(rid))
        hl.addWidget(star, 0, Qt.AlignVCenter)

        # Label
        label_text = job_title or ""
        if city:
            label_text += f"  ·  {city}"
        if source:
            label_text += f"  ·  {source}"
        lbl = QLabel(label_text)
        lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; background: transparent; border: none;")
        lbl.setToolTip(f"Re-apply this search configuration:\nRole: {job_title or 'Any'}\nCity: {city or 'Any'}\nSource: {source or 'Maps'}")
        hl.addWidget(lbl, 1)

        # Hover effect (event filter)
        item.mousePressEvent = lambda e, r=row: self._on_select(r)

        def on_enter(e, l=lbl):
            l.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; background: transparent; border: none;")

        def on_leave(e, l=lbl):
            l.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; background: transparent; border: none;")
            
        item.enterEvent = on_enter
        item.leaveEvent = on_leave
        return item

    def _on_select(self, row) -> None:
        _, job_title, city, source, offer_type, radius, _ = row
        self.item_selected.emit({
            "job_title": job_title or "",
            "city": city or "",
            "source": source or "maps",
            "offer_type": offer_type or "",
            "radius": radius if radius is not None else 25,
        })
        self.hide()
        self.closed.emit()

    def _clear_history(self) -> None:
        config_manager.clear_unsaved_history()
        self.refresh()

    def show_below(self, anchor_widget: QWidget) -> None:
        """Position the dropdown below anchor_widget and show."""
        self._anchor_widget = anchor_widget
        self.refresh()
        if not self._entries:
            self.hide()
            return
        pos = anchor_widget.mapToGlobal(anchor_widget.rect().bottomLeft())
        self.setFixedWidth(max(anchor_widget.width(), 360))
        self.adjustSize()
        screen = anchor_widget.screen().availableGeometry()
        if pos.y() + self.height() > screen.bottom():
            pos.setY(max(screen.top(), anchor_widget.mapToGlobal(anchor_widget.rect().topLeft()).y() - self.height()))
        self.move(pos)
        self.show()
        self.raise_()




class SearchToggleTile(QWidget):
    def __init__(self, title: str, switch: MacSwitch):
        super().__init__()
        self._switch = switch
        switch.setAccessibleName(title)
        self.setCursor(Qt.PointingHandCursor)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        layout.addWidget(switch, 0, Qt.AlignVCenter)

        label = QLabel(title)
        label.setAttribute(Qt.WA_TransparentForMouseEvents)
        Theme.bind(label, lambda: f"QLabel {{ color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 500; background: transparent; border: none; }} QLabel:disabled {{ color: {Theme.TEXT_TERTIARY}; }}")
        layout.addWidget(label, 0, Qt.AlignVCenter)
        layout.addStretch(1)


    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._switch.isEnabled() and self.rect().contains(event.position().toPoint()) and not self._switch.geometry().contains(event.position().toPoint()):
            self._switch.setChecked(not self._switch.isChecked())
            self._switch.toggled.emit(self._switch.isChecked())
            event.accept()
        else:
            super().mouseReleaseEvent(event)


class SearchPage(QWidget):
    job_requested = Signal(object)

    def eventFilter(self, obj, event: QEvent):
        if obj == self._job_title:
            if event.type() in [QEvent.FocusIn, QEvent.MouseButtonPress]:
                QTimer.singleShot(0, self._open_history_if_focused)
            elif event.type() == QEvent.KeyPress and event.key() == Qt.Key_Escape:
                self._history_dropdown.hide()
                return True
            elif event.type() == QEvent.FocusOut:
                # Hide dropdown when field loses focus unless clicking inside the dropdown itself
                if self._history_dropdown.isVisible() and not self._history_dropdown.geometry().contains(QCursor.pos()):
                    self._history_dropdown.hide()
        return super().eventFilter(obj, event)

    def _open_history_if_focused(self):
        if self.isVisible() and self._job_title.hasFocus():
            self._history_dropdown.show_below(self._job_title)

    def __init__(self):
        super().__init__()
        self._language = get_language(config_manager.settings.app_language)
        self._source = "maps"
        self._coverage_request = 0
        self._restoring = True
        self._interactive_widgets: list[QWidget] = []
        self._save_draft_timer = QTimer(self)
        self._save_draft_timer.setSingleShot(True)
        self._save_draft_timer.setInterval(350)
        self._save_draft_timer.timeout.connect(self._save_last_search)

        self._build_ui()
        self._load_last_search()
        self._restoring = False
        self._connect_draft_memory()

        from .event_bridge import event_bridge
        event_bridge.job_completed.connect(lambda j, f, e: self._on_job_done())
        event_bridge.job_cancelled.connect(lambda j: self._on_job_done())
        event_bridge.job_failed.connect(lambda j, err: self._on_job_done())
        event_bridge.job_started.connect(self._on_job_started_coverage)
        event_bridge.db_updated.connect(lambda _records=None: self._load_covered_cities())

    def header_action_widgets(self) -> list[QWidget]:
        return []

    def _show_pro_warning(self, event):
        # Show the actual Pro activation dialog (the main window handles state refreshing automatically if activated)
        self.window().show_activation_dialog()

    def _build_ui(self) -> None:
        self.setObjectName("searchPage")
        def _sync_palette():
            palette = self.palette()
            palette.setColor(QPalette.Highlight, QColor(Theme.ACCENT_SOFT))
            palette.setColor(QPalette.HighlightedText, QColor(Theme.TEXT_PRIMARY))
            self.setPalette(palette)
            return f"QWidget#searchPage {{ background: {Theme.BG_OBSIDIAN}; }}"
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setFocusPolicy(Qt.ClickFocus)
        Theme.bind(self, _sync_palette)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        body = QVBoxLayout()
        body.setContentsMargins(32, 20, 32, 20)
        body.setSpacing(14)
        root.addLayout(body)

        self._clear_btn = QPushButton(tr("search.clear", self._language))
        self._clear_btn.setFixedHeight(42)
        Theme.bind(self._clear_btn, lambda: f"""
            QPushButton {{ color: {Theme.BTN_SEC_TEXT}; background: {Theme.BTN_SEC_BG}; padding: 0 22px;
                          border: 1px solid {Theme.BTN_SEC_BORDER}; border-radius: 9px; font-size: 13px; font-weight: 600; }}
            QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; border-color: {Theme.BORDER_STRONG}; }}
            QPushButton:focus {{ border-color: {Theme.ACCENT_PRIMARY}; }}
            QPushButton:disabled {{ color: {Theme.BTN_DISABLED_TEXT}; background: {Theme.BTN_DISABLED_BG}; }}
        """)
        self._clear_btn.setCursor(Qt.PointingHandCursor)
        self._clear_btn.clicked.connect(self._clear_form)
        self._interactive_widgets.append(self._clear_btn)
        # Source selection
        body.addWidget(self._section(1, tr("search.step.source", self._language), self._build_source_section()))

        # Main Area: Parameters and Advanced Controls side-by-side
        main_layout = QHBoxLayout()
        main_layout.setSpacing(24)
        
        self._target_card = self._section(2, tr("search.step.target", self._language), self._build_target_section())
        self._advanced_card = self._section(3, tr("search.step.advanced", self._language), self._build_advanced_section())
        
        main_layout.addWidget(self._target_card, 55)
        main_layout.addWidget(self._advanced_card, 45)
        body.addLayout(main_layout)

        # Coverage Tracker Panel Container
        self._coverage_container = QWidget()
        coverage_layout = QStackedLayout(self._coverage_container)
        coverage_layout.setStackingMode(QStackedLayout.StackAll)

        self._coverage_panel = CoverageTrackerPanel(language=self._language)
        self._coverage_panel.city_clicked.connect(self._on_coverage_city_clicked)
        coverage_layout.addWidget(self._coverage_panel)
        
        # Pro Overlay
        self._pro_overlay = QFrame()
        self._pro_overlay.setObjectName("ProOverlay")
        Theme.bind(self._pro_overlay, lambda: (
            f"QFrame#ProOverlay {{ background: rgba(20, 20, 21, 218); border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 12px; }}"
            if Theme.is_dark() else
            f"QFrame#ProOverlay {{ background: rgba(245, 245, 245, 225); border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 12px; }}"
        ))
        self._pro_overlay.setCursor(Qt.PointingHandCursor)
        self._pro_overlay.mousePressEvent = self._show_pro_warning
        
        overlay_vbox = QVBoxLayout(self._pro_overlay)
        overlay_vbox.setAlignment(Qt.AlignCenter)
        overlay_vbox.setSpacing(8)
        
        lock_icon = IconWidget(FluentIcon.CERTIFICATE)
        lock_icon.setFixedSize(32, 32)
        overlay_vbox.addWidget(lock_icon, 0, Qt.AlignHCenter)
        
        pro_label = QLabel(tr("tracking.pro.title", self._language))
        Theme.bind(pro_label, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 16px; font-weight: 700; background: transparent; border: none;")
        overlay_vbox.addWidget(pro_label, 0, Qt.AlignHCenter)
        
        pro_desc = QLabel(tr("tracking.pro.body", self._language))
        Theme.bind(pro_desc, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; font-weight: 500; background: transparent; border: none;")
        overlay_vbox.addWidget(pro_desc, 0, Qt.AlignHCenter)
        
        coverage_layout.addWidget(self._pro_overlay)
        
        from ..core.security import LicenseManager
        self._set_coverage_access(LicenseManager.is_active())

        # Launch Button
        self._launch_btn = QPushButton(tr("search.launch", self._language))
        self._launch_btn.setObjectName("SearchLaunchBtn")
        self._launch_btn.setMinimumWidth(248)
        self._launch_btn.setFixedHeight(42)
        self._launch_btn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self._launch_btn, lambda: f"""
            QPushButton {{ color: {Theme.ACCENT_INK}; background: {Theme.ACCENT_PRIMARY}; padding: 0 24px; border: 1px solid {Theme.ACCENT_PRIMARY};
                          border-radius: 8px; font-size: 13px; font-weight: 600; }}
            QPushButton:hover {{ background: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background: {Theme.ACCENT_PRESSED}; }}
            QPushButton:focus {{ border: 2px solid {Theme.ACCENT_BORDER}; }}
            QPushButton:disabled {{ background: {Theme.BTN_DISABLED_BG}; color: {Theme.BTN_DISABLED_TEXT}; border-color: {Theme.BORDER_SUBTLE}; }}
        """)
        self._launch_btn.setToolTip("Initiate the scraping job with the configured parameters")
        self._launch_btn.clicked.connect(self._launch)
        self._interactive_widgets.extend([self._launch_btn, self._target_card, self._advanced_card])
        

        
        action_layout = QHBoxLayout()
        action_layout.setSpacing(16)
        action_layout.addStretch()
        action_layout.addWidget(self._clear_btn)
        action_layout.addWidget(self._launch_btn)
        action_layout.addStretch()
        body.addWidget(self._coverage_container, 1)
        spare = QWidget()
        body.addWidget(spare)
        spare.hide()
        body.addLayout(action_layout)

        def size_coverage():
            german_cities = self._country.currentText() == "Germany"
            self._coverage_container.setVisible(german_cities)
            expanded = not self._coverage_panel.isEnabled() or self._coverage_panel.is_expanded()
            self._coverage_container.setMaximumHeight(16777215 if expanded else self._coverage_panel.sizeHint().height())
            spare.setVisible(not german_cities or not expanded)
            body.setStretchFactor(spare, 1 if not german_cities or not expanded else 0)

        self._coverage_panel.expanded_changed.connect(size_coverage)
        self._country.currentTextChanged.connect(size_coverage)
        self._coverage_container.layout().setContentsMargins(0, 0, 0, 0)
        self._size_coverage = size_coverage

    def _section(self, step: int, title: str, content: QWidget) -> QFrame:
        section = QFrame()
        layout = QVBoxLayout(section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(9)
        header = QHBoxLayout()
        number = QLabel(str(step))
        number.setFixedSize(22, 22)
        number.setAlignment(Qt.AlignCenter)
        Theme.bind(number, lambda: f"background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_LIGHT}; color: {Theme.TEXT_PRIMARY}; border-radius: 6px; font-weight: 600; font-size: 11px;")
        heading = QLabel(title)
        Theme.bind(heading, lambda: f"background: transparent; color: {Theme.TEXT_SECONDARY}; font-size: 12.5px; font-weight: 600;")
        header.addWidget(number)
        header.addWidget(heading)
        header.addStretch()
        layout.addLayout(header)
        if step > 1:
            divider = QFrame()
            divider.setFixedHeight(1)
            Theme.bind(divider, lambda: f"background: {Theme.BORDER_LIGHT};")
            layout.addWidget(divider)
        layout.addWidget(content)
        layout.addStretch()
        return section

    def _build_source_section(self) -> QWidget:
        container = QWidget()
        choices = QHBoxLayout(container)
        choices.setContentsMargins(0, 0, 0, 0)
        choices.setSpacing(10)
        self._source_buttons = {}
        self._source_group = QButtonGroup(container)
        for key, icon in SOURCE_ICONS.items():
            title = tr(f"search.source.{key}.title", self._language)
            description = tr(f"search.source.{key}.body", self._language)
            button = SourceButton()
            policy = QSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
            policy.setHeightForWidth(True)
            button.setSizePolicy(policy)
            button.setCheckable(True)
            button.setAccessibleName(title)
            button.setAccessibleDescription(description)
            button.setToolTip(description)
            button.setFocusPolicy(Qt.StrongFocus)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(108)
            Theme.bind(button, lambda: f"""
                QPushButton {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 11px; }}
                QPushButton:hover {{ background: {Theme.BG_SURFACE_2}; border-color: {Theme.BORDER_STRONG}; }}
                QPushButton:checked {{ background: {Theme.ACCENT_SOFT}; border: 1.5px solid {Theme.ACCENT_PRIMARY}; }}
                QPushButton:focus {{ border: 2px solid {Theme.ACCENT_PRIMARY}; }}
                QPushButton:checked:focus {{ border-color: {Theme.ACCENT_HOVER}; }}
            """)
            layout = QVBoxLayout(button)
            layout.setContentsMargins(12, 9, 12, 9)
            layout.setSpacing(3)
            top = QHBoxLayout()
            symbol_badge = QFrame()
            symbol_badge.setFixedSize(28, 28)
            sb_l = QVBoxLayout(symbol_badge)
            sb_l.setContentsMargins(0, 0, 0, 0)
            symbol = IconWidget(icon)
            symbol.setFixedSize(15, 15)
            sb_l.addWidget(symbol, 0, Qt.AlignCenter)
            def _sync_source_badge(b=button, bg=symbol_badge, ic=symbol, i=icon):
                if b.isChecked():
                    bg.setStyleSheet(f"background: {Theme.ACCENT_PRIMARY}; border-radius: 7px; border: none;")
                    ic.setIcon(i.icon(color=QColor(Theme.ACCENT_INK)))
                else:
                    bg.setStyleSheet(f"background: {Theme.BG_SURFACE_2}; border-radius: 7px; border: none;")
                    ic.setIcon(i.icon(color=QColor(Theme.TEXT_SECONDARY)))
            Theme.bind(symbol_badge, _sync_source_badge)
            button.toggled.connect(lambda _c, fn=_sync_source_badge: fn())
            top.addWidget(symbol_badge)
            top.addStretch()
            mark = QLabel("✓")
            mark.setAlignment(Qt.AlignCenter)
            mark.setFixedSize(16, 16)
            Theme.bind(mark, lambda: f"background: {Theme.ACCENT_PRIMARY}; color: {Theme.ACCENT_INK}; border-radius: 8px; font-size: 11px; font-weight: 700;")
            mark.hide()
            button.toggled.connect(mark.setVisible)
            top.addWidget(mark)
            layout.addLayout(top)
            name = QLabel(title)
            Theme.bind(name, lambda: f"background: transparent; color: {Theme.TEXT_PRIMARY}; font-size: 14px; font-weight: 600;")
            detail = QLabel(description)
            detail.setWordWrap(True)
            detail.setAlignment(Qt.AlignLeading | Qt.AlignTop)
            Theme.bind(detail, lambda: f"background: transparent; color: {Theme.TEXT_SECONDARY}; font-size: 12px;")
            layout.addWidget(name)
            layout.addWidget(detail, 1)
            for child in (symbol_badge, symbol, mark, name, detail):
                child.setAttribute(Qt.WA_TransparentForMouseEvents)
            self._source_group.addButton(button)
            self._source_buttons[key] = button
            button.clicked.connect(lambda checked=False, source=key: self._select_source(source))
            choices.addWidget(button, 1)
        self._interactive_widgets.extend(self._source_buttons.values())
        return container

    def _build_target_section(self) -> QWidget:
        container = QWidget()
        container.setObjectName("SearchTargetContainer")
        container.setStyleSheet("#SearchTargetContainer { background: transparent; border: none; }")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Job Title
        self._job_title = LineEdit()
        self._job_title.setFixedHeight(34)
        self._job_title.setPlaceholderText(tr("search.placeholder.job", self._language))
        self._job_title.addAction(Action(FluentIcon.SEARCH, "Search"), QLineEdit.LeadingPosition)
        self._job_title.textChanged.connect(self._clear_validation_error)
        self._style_input(self._job_title)
        self._job_title.setToolTip("Enter the job title or role to search for (e.g. 'Software Engineer', 'Pflegefachmann')")

        self._title_error = QLabel(tr("search.error.required", self._language))
        self._title_error.setStyleSheet(f"color: {Theme.DANGER}; font-size: 11px; font-weight: 700; background: transparent; border: none;")
        self._title_error.setVisible(False)

        layout.addLayout(self._make_field(tr("search.field.job_title", self._language), self._job_title, self._title_error))

        # ── Search History Dropdown ───────────────────────────────────────────
        self._history_dropdown = SearchHistoryDropdown(language=self._language, parent=self)
        self._history_dropdown.item_selected.connect(self._apply_history)
        self._job_title.textEdited.connect(self._history_dropdown.hide)

        self._job_title.installEventFilter(self)

        # Location Row
        loc_row = QHBoxLayout()
        loc_row.setContentsMargins(0, 0, 0, 0)
        loc_row.setSpacing(12)

        self._country = MacComboBox()
        self._country.setFixedHeight(34)
        self._country.addItems(["Germany", "United States", "United Kingdom", "France", "Netherlands", "Switzerland", "Austria"])
        self._style_combo(self._country)
        self._country.setToolTip("Select the country where you want to search for leads")
        loc_row.addLayout(self._make_field(tr("search.field.country", self._language), self._country), 1)

        self._city = LineEdit()
        self._city.setFixedHeight(34)
        self._city.setPlaceholderText(tr("search.placeholder.city", self._language))
        self._city.addAction(Action(FluentIcon.SEARCH, "Search"), QLineEdit.LeadingPosition)
        self._style_input(self._city)
        self._city.setToolTip("Target a specific city or region (e.g. 'Berlin', 'New York')")
        loc_row.addLayout(self._make_field(tr("search.field.city", self._language), self._city), 1)
        
        self._radius = MacComboBox()
        self._radius.setFixedHeight(34)
        self._radius.addItems(["0 km", "10 km", "20 km", "25 km", "50 km", "100 km", "200 km"])
        self._radius.setCurrentText("25 km")
        self._style_combo(self._radius)
        self._radius.setToolTip("Search radius around the target city (Jobsuche/Ausbildung)")
        loc_row.addLayout(self._make_field(tr("search.field.radius", self._language), self._radius), 1)

        layout.addLayout(loc_row)

        # Single compact 34px row matching Step 3 height when Offer Type is hidden
        self._quick_roles_wrap = QWidget()
        self._quick_roles_wrap.setObjectName("QuickRolesWrap")
        self._quick_roles_wrap.setFixedHeight(36)
        self._quick_roles_wrap.setStyleSheet("#QuickRolesWrap { background: transparent; border: none; }")
        self._quick_roles_row = QHBoxLayout(self._quick_roles_wrap)
        self._quick_roles_row.setContentsMargins(0, 4, 0, 0)
        self._quick_roles_row.setSpacing(8)
        layout.addWidget(self._quick_roles_wrap)

        self._job_title.textChanged.connect(self._sync_quick_role_states)
        self._city.textChanged.connect(self._sync_quick_role_states)
        config_manager.history_updated.connect(self._rebuild_quick_roles)
        self._rebuild_quick_roles()

        # Offer Type (Specific for Jobsuche)
        self._offer_type_container = QWidget()
        self._offer_type_container.setObjectName("OfferTypeContainer")
        self._offer_type_container.setStyleSheet("#OfferTypeContainer { background: transparent; border: none; }")
        offer_vbox = QVBoxLayout(self._offer_type_container)
        offer_vbox.setContentsMargins(0, 0, 0, 0)
        offer_vbox.setSpacing(6)
        
        self._offer_type = MacComboBox()
        self._offer_type.setFixedHeight(34)
        self._offer_type.addItems([
            tr("search.offer.arbeit", self._language),
            tr("search.offer.ausbildung", self._language),
            tr("search.offer.praktikum", self._language),
            tr("search.offer.selbststaendigkeit", self._language)
        ])
        self._style_combo(self._offer_type)
        self._offer_type.setToolTip("Filter by the type of job offer (Apprenticeship, Full-time, etc.)")
        offer_vbox.addLayout(self._make_field(tr("search.field.offer_type", self._language), self._offer_type))
        
        layout.addWidget(self._offer_type_container)
        return container

    def _make_field(self, label: str, widget: QWidget, error: QWidget = None) -> QVBoxLayout:
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addWidget(self._field_label(label))
        col.addWidget(widget)
        if error:
            col.addWidget(error)
        return col

    def _build_advanced_section(self) -> QWidget:
        container = QWidget()
        container.setObjectName("SearchAdvContainer")
        container.setStyleSheet("#SearchAdvContainer { background: transparent; border: none; }")
        layout = QVBoxLayout(container)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        # Limits Row
        limits_row = QHBoxLayout()
        limits_row.setContentsMargins(0, 0, 0, 0)
        limits_row.setSpacing(12)

        self._max_results_input = LineEdit()
        limit_validator = QIntValidator(10, 10000, self)
        locale = QLocale.c()
        locale.setNumberOptions(QLocale.RejectGroupSeparator)
        limit_validator.setLocale(locale)
        self._max_results_input.setValidator(limit_validator)
        self._max_results_input.setText("100")
        self._max_results_input.setFixedHeight(34)
        self._style_input(self._max_results_input)
        self._max_results_input.setToolTip("Maximum number of leads to extract in this session")
        limits_row.addLayout(self._make_field(tr("search.field.max_depth", self._language), self._max_results_input))

        delay_validator = QRegularExpressionValidator(QRegularExpression(r"[0-9]{1,2}([.,][0-9])?"), self)

        self._delay_min = LineEdit()
        self._delay_min.setValidator(delay_validator)
        self._delay_min.setText("0.5")
        self._delay_min.setFixedHeight(34)
        self._style_input(self._delay_min)
        self._delay_min.setToolTip("Minimum seconds to wait between actions (prevents bans)")
        limits_row.addLayout(self._make_field(tr("search.field.min_delay", self._language), self._delay_min))

        self._delay_max = LineEdit()
        self._delay_max.setValidator(delay_validator)
        self._delay_max.setText("0.5")
        self._delay_max.setFixedHeight(34)
        self._style_input(self._delay_max)
        self._delay_max.setToolTip("Maximum seconds to wait (randomized for human-like behavior)")
        limits_row.addLayout(self._make_field(tr("search.field.max_delay", self._language), self._delay_max))
        
        
        layout.addLayout(limits_row)
        self._limits_error = QLabel()
        Theme.bind(self._limits_error, lambda: f"color: {Theme.DANGER_TEXT}; background: transparent; font-size: 12px;")
        self._limits_error.setWordWrap(True)
        self._limits_error.hide()
        layout.addWidget(self._limits_error)
        for field in (self._delay_min, self._delay_max, self._max_results_input):
            field.textChanged.connect(self._limits_error.hide)

        divider = QFrame()
        divider.setObjectName("AdvDivider")
        divider.setFixedHeight(1)
        Theme.bind(divider, lambda: f"QFrame#AdvDivider {{ background: {Theme.BORDER_LIGHT}; border: none; }}")
        layout.addWidget(divider)

        # Toggles Grid
        toggles = QGridLayout()
        toggles.setSpacing(10)
        
        self._chk_emails = MacSwitch()
        self._chk_headless = MacSwitch()
        self._chk_latest = MacSwitch()
        self._chk_robots = MacSwitch()
        self._chk_refresh = MacSwitch()
        self._chk_social = MacSwitch()
        
        for switch in [self._chk_emails, self._chk_headless, self._chk_latest, self._chk_robots, self._chk_refresh, self._chk_social]:
            self._interactive_widgets.append(switch)
        
        self._chk_emails.setToolTip("Extract email addresses from the websites found")
        self._chk_headless.setToolTip("Run the browser invisibly (Faster)")
        self._chk_latest.setToolTip("Only scrape the most recently posted offers")
        self._chk_robots.setToolTip("Respect robots.txt and website policies")
        self._chk_refresh.setToolTip("Ignore cached data and fetch everything fresh")
        self._chk_social.setToolTip("Search for Instagram, LinkedIn, and Facebook profiles")

        toggles.addWidget(SearchToggleTile(tr("search.toggle.emails", self._language), self._chk_emails), 0, 0)
        toggles.addWidget(SearchToggleTile(tr("search.toggle.headless", self._language), self._chk_headless), 0, 1)
        self._latest_tile = SearchToggleTile(tr("search.toggle.latest", self._language), self._chk_latest)
        toggles.addWidget(self._latest_tile, 1, 0)
        toggles.addWidget(SearchToggleTile(tr("search.toggle.robots", self._language), self._chk_robots), 1, 1)
        toggles.addWidget(SearchToggleTile(tr("search.toggle.refresh", self._language), self._chk_refresh), 2, 0)
        toggles.addWidget(SearchToggleTile(tr("search.toggle.social", self._language), self._chk_social), 2, 1)
        
        layout.addLayout(toggles)
        return container

    def _field_label(self, text: str) -> QLabel:
        label = QLabel(text.upper())
        Theme.bind(label, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-size: 10px; font-weight: 600; "
            "letter-spacing: 0.6px; background: transparent; border: none;"
        ))
        return label

    def _style_combo(self, combo: QWidget) -> None:
        if hasattr(combo, "lineEdit") and hasattr(combo.lineEdit(), "setCustomFocusedBorderColor"):
            from PySide6.QtGui import QColor
            combo.lineEdit().setCustomFocusedBorderColor(QColor(0,0,0,0), QColor(0,0,0,0))
        elif hasattr(combo, "setCustomFocusedBorderColor"):
            from PySide6.QtGui import QColor
            combo.setCustomFocusedBorderColor(QColor(0,0,0,0), QColor(0,0,0,0))

        Theme.bind(combo, lambda: f"""
            QComboBox {{
                background-color: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding-left: 10px;
                padding-top: 4px;
                padding-bottom: 4px;
                font-family: 'Google Sans', sans-serif;
                font-size: 13px;
                font-weight: 500;
            }}
            QComboBox:focus {{ border: 1px solid {Theme.ACCENT_PRIMARY}; }}
            QComboBox:hover {{
                background-color: {Theme.BG_SURFACE_2};
                border: 1px solid {Theme.BORDER_STRONG};
            }}
            QComboBox:disabled {{
                background-color: {Theme.BG_SURFACE_2};
                border: 1px solid {Theme.BORDER_LIGHT};
                color: {Theme.TEXT_TERTIARY};
            }}
        """)

    def _style_input(self, widget: QWidget) -> None:
        if hasattr(widget, "setCustomFocusedBorderColor"):
            from PySide6.QtGui import QColor
            widget.setCustomFocusedBorderColor(QColor(0,0,0,0), QColor(0,0,0,0))
        Theme.bind(widget, lambda: f"""
            LineEdit {{
                background-color: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                padding-left: 10px;
                padding-top: 4px;
                padding-bottom: 4px;
                font-family: 'Google Sans', sans-serif;
                font-size: 13px;
                font-weight: 500;
            }}
            SearchLineEdit {{
                padding-left: 32px;
            }}
            LineEdit:focus {{ border: 1px solid {Theme.ACCENT_PRIMARY}; }}
            LineEdit:hover {{
                background-color: {Theme.BG_SURFACE_2};
                border: 1px solid {Theme.BORDER_STRONG};
            }}
        """)

    def _clear_validation_error(self) -> None:
        self._title_error.setVisible(False)

    def _int_value(self, widget: LineEdit, fallback: int) -> int:
        try:
            return int(widget.text().strip() or str(fallback))
        except ValueError:
            return fallback

    def _delay_value(self, widget: LineEdit, fallback: float) -> float:
        text = (widget.text() or "").strip().replace(",", ".")
        try:
            value = float(text)
        except ValueError:
            return fallback
        return max(0.1, value)

    def _make_quick_chip(self, text: str, tooltip: str, on_click) -> QPushButton:
        btn = QPushButton(text)
        btn.setCheckable(True)
        btn.setFixedHeight(26)
        btn.setMinimumWidth(0)
        btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip(tooltip)

        def _chip_css():
            return f"""
                QPushButton {{
                    background: {Theme.BG_INPUT};
                    border: 1px solid {Theme.BORDER_LIGHT};
                    border-radius: 13px;
                    color: {Theme.TEXT_SECONDARY};
                    font-family: 'Google Sans', sans-serif;
                    font-size: 11.5px;
                    font-weight: 500;
                    padding: 0 11px;
                }}
                QPushButton:hover {{
                    background: {Theme.BTN_SEC_HOVER};
                    border-color: {Theme.BORDER_STRONG};
                    color: {Theme.TEXT_PRIMARY};
                }}
                QPushButton:checked {{
                    background: {Theme.ACCENT_SOFT};
                    border-color: {Theme.ACCENT_PRIMARY};
                    color: {Theme.ACCENT_ACTIVE_TEXT};
                    font-weight: 600;
                }}
            """

        Theme.bind(btn, _chip_css)
        btn.clicked.connect(on_click)
        return btn

    def _clear_chip_row(self, row_layout: QHBoxLayout) -> None:
        while row_layout.count():
            item = row_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()

    def _rebuild_quick_roles(self, *_args) -> None:
        self._clear_chip_row(self._quick_roles_row)
        history = config_manager.get_search_history() or []
        label_txt = "RECENT" if history else "QUICK START"
        prefix = self._field_label(label_txt)
        self._quick_roles_row.addWidget(prefix, 0, Qt.AlignVCenter)

        entries: list[tuple[str, str]] = []
        for row in history:
            jt = (row[1] or "").strip() if len(row) > 1 else ""
            ct = (row[2] or "").strip() if len(row) > 2 else ""
            if jt and not any(e[0].lower() == jt.lower() and e[1].lower() == ct.lower() for e in entries):
                entries.append((jt, ct))
            if len(entries) >= 5:
                break
        for role in DEFAULT_QUICK_ROLES:
            if len(entries) >= 5:
                break
            if not any(e[0].lower() == role.lower() and not e[1] for e in entries):
                entries.append((role, ""))

        self._role_chips: dict[tuple[str, str], QPushButton] = {}
        for jt, ct in entries[:5]:
            text = f"{jt} · {ct}" if ct else jt
            if len(text) > 22:
                text = text[:20] + "…"
            chip = self._make_quick_chip(
                text,
                f"Apply search: {jt}" + (f" in {ct}" if ct else ""),
                lambda _checked=False, r=jt, c=ct: self._apply_quick_search(r, c),
            )
            self._role_chips[(jt.lower(), ct.lower())] = chip
            self._quick_roles_row.addWidget(chip, 1, Qt.AlignVCenter)
        self._sync_quick_role_states()

    def _apply_quick_search(self, job_title: str, city: str) -> None:
        self._job_title.blockSignals(True)
        self._job_title.setText(job_title)
        self._job_title.blockSignals(False)
        self._clear_validation_error()
        self._city.blockSignals(True)
        if city:
            self._city.setText(city)
        self._city.blockSignals(False)
        self._sync_quick_role_states()
        QTimer.singleShot(0, self._sync_quick_role_states)

    def _sync_quick_role_states(self, *_args) -> None:
        active_job = self._job_title.text().strip().lower()
        active_city = self._city.text().strip().lower()
        for (jt, ct), chip in getattr(self, "_role_chips", {}).items():
            matched = bool(active_job and jt == active_job and (not ct or ct == active_city))
            chip.blockSignals(True)
            chip.setChecked(matched)
            chip.blockSignals(False)

    def _select_source(self, source: str, preserve_values: bool = False) -> None:
        if source == self._source and not preserve_values:
            return
        self._source = source
        self._source_buttons[source].setChecked(True)
        has_offers = source not in ("maps", "dasoertliche")
        self._offer_type_container.setVisible(has_offers)
        if hasattr(self, "_quick_roles_wrap"):
            self._quick_roles_wrap.setVisible(not has_offers)
        self._latest_tile.setEnabled(has_offers)
        if not has_offers:
            self._chk_latest.setChecked(False)

        if not preserve_values and has_offers:
            ausbildung_text = tr("search.offer.ausbildung", self._language)
            idx = self._offer_type.findText(ausbildung_text)
            self._offer_type.setCurrentIndex(max(idx, 0))
        # Radius is now available for Maps too
        self._radius.setEnabled(True)
        
        # Reload the covered cities for the newly selected source
        self._load_covered_cities()
        
        # Dynamically adjust radius options based on source
        current_radius = self._radius.currentText()
        self._radius.clear()
        
        base_radii = ["0 km", "10 km", "20 km", "25 km", "50 km", "100 km", "200 km"]
        if source == "ausbildung":
            self._radius.addItems(base_radii + ["500 km", "1000 km"])
        else:
            self._radius.addItems(base_radii)
            
        # Restore pre-existing radius or fallback safely to max available without crashing
        if current_radius in [self._radius.itemText(i) for i in range(self._radius.count())]:
            self._radius.setCurrentText(current_radius)
        elif source != "ausbildung" and current_radius in ["500 km", "1000 km"]:
            self._radius.setCurrentText("200 km")
        else:
            self._radius.setCurrentText("25 km")

        self._schedule_draft_save()

    def _connect_draft_memory(self) -> None:
        for line in (self._job_title, self._city, self._max_results_input, self._delay_min, self._delay_max):
            line.textChanged.connect(self._schedule_draft_save)
        for combo in (self._country, self._radius, self._offer_type):
            combo.currentTextChanged.connect(self._schedule_draft_save)
        for sw in (self._chk_emails, self._chk_headless, self._chk_latest, self._chk_robots, self._chk_refresh, self._chk_social):
            sw.toggled.connect(self._schedule_draft_save)

    def _schedule_draft_save(self, *args) -> None:
        if not getattr(self, "_restoring", False):
            self._save_draft_timer.start()

    from src.diagnostics import monitor_slot
    @monitor_slot
    def _launch(self) -> None:
        job_title = self._job_title.text().strip()
        if not job_title:
            self._title_error.setVisible(True)
            self._job_title.setFocus()
            return

        if not self._max_results_input.hasAcceptableInput():
            self._limits_error.setText(tr("search.error.limit", self._language))
            self._limits_error.show()
            self._max_results_input.setFocus()
            return
        min_delay = self._delay_value(self._delay_min, 0.5)
        max_delay = self._delay_value(self._delay_max, 0.5)
        for field, delay in ((self._delay_min, min_delay), (self._delay_max, max_delay)):
            if not field.hasAcceptableInput() or not 0.5 <= delay <= 60 or (field is self._delay_max and max_delay < min_delay):
                self._limits_error.setText(tr("search.error.delays", self._language))
                self._limits_error.show()
                field.setFocus()
                return
        from ..core.security import LicenseManager, MAX_FREE_TRIAL_SCRAPS
        is_active = LicenseManager.is_active()
        max_results = int(self._max_results_input.text())
        if not is_active:
            status = LicenseManager.get_trial_status()
            if status["remaining"] <= 0:
                if not self.window().show_activation_dialog():
                    return
            
            # Enforce strict trial scrap limit silently
            if max_results > MAX_FREE_TRIAL_SCRAPS and not LicenseManager.is_active():
                max_results = MAX_FREE_TRIAL_SCRAPS
                self._max_results_input.setText(str(MAX_FREE_TRIAL_SCRAPS))
                from src.ui.toast_system import ToastNotification as InfoBar
                ToastNotification.warning(
                    tr("search.dialog.trial.title", self._language),
                    f"Free limit enforced ({MAX_FREE_TRIAL_SCRAPS}/day). Upgrade to Pro for unlimited search.",
                    duration=3000,
                    parent=self.window()
                )
        
        backend_offer = OFFER_VALUES[self._offer_type.currentIndex()]

        config = SearchConfig(
            job_title=job_title,
            country=self._country.currentText().strip(),
            city=self._city.text().strip(),
            radius=int(self._radius.currentText().split()[0]),
            source_type=SourceType(self._source),
            offer_type=backend_offer,
            max_results=max_results,
            scrape_emails=self._chk_emails.isChecked(),
            latest_offers_only=self._chk_latest.isChecked(),
            headless=self._chk_headless.isChecked(),
            delay_min=min_delay,
            delay_max=max_delay,
            respect_robots=self._chk_robots.isChecked(),
            bypass_cache=self._chk_refresh.isChecked(),
            extract_social_profiles=self._chk_social.isChecked(),
        )
        self._save_last_search()
        # Also save to search history db
        config_manager.save_search(
            job_title=self._job_title.text().strip(),
            city=self._city.text().strip(),
            source=self._source,
            offer_type=backend_offer,
            radius=int(self._radius.currentText().split()[0]),
        )
        self.job_requested.emit(config)

    def focus_query(self) -> None:
        self._job_title.setFocus()
        self._job_title.selectAll()

    def _clear_form(self) -> None:
        from .components import ZugzwangDialog
        msg = ZugzwangDialog(
            tr("search.clear.title", self._language),
            tr("search.clear.confirm", self._language),
            self.window(),
            confirm_text=tr("search.clear", self._language),
            confirm_color="#50504D",
        )
        erase_history = QCheckBox(tr("search.clear.history", self._language))
        msg.setMinimumWidth(max(msg.width(), erase_history.sizeHint().width() + 52))
        msg.container.layout().insertWidget(2, erase_history)
        if not msg.exec():
            return

        self._restoring = True
        settings = config_manager.settings
        self._job_title.clear()
        self._city.clear()
        self._country.setCurrentText("Germany")
        self._offer_type.setCurrentIndex(1)
        self._clear_validation_error()
        self._limits_error.hide()

        from ..core.security import LicenseManager
        is_free = not LicenseManager.is_active()
        default_max = 20 if is_free else settings.default_max_results

        self._max_results_input.setText(str(max(10, min(10000, default_max))))
        self._delay_min.setText(f"{settings.default_delay_min:.1f}")
        self._delay_max.setText(f"{settings.default_delay_max:.1f}")
        self._chk_emails.setChecked(settings.default_scrape_emails)
        self._chk_headless.setChecked(settings.default_headless)
        self._chk_robots.setChecked(settings.default_respect_robots)
        self._chk_latest.setChecked(False)
        self._chk_refresh.setChecked(settings.default_bypass_cache)
        self._chk_social.setChecked(settings.default_extract_social_profiles)
        self._radius.setCurrentText("25 km")
        self._select_source(self._source, preserve_values=True)
        self._restoring = False

        self._save_last_search()
        if not erase_history.isChecked():
            return

        # Clear city coverage history
        from ..core.config import get_memory_db_path
        import sqlite3
        try:
            db_path = str(get_memory_db_path())
            with sqlite3.connect(db_path, timeout=2.0) as conn:
                conn.execute("DELETE FROM jobs")
            self._load_covered_cities()
            
            from src.ui.toast_system import ToastNotification
            ToastNotification.success(
                title="Cleared",
                content="Search fields and city coverage history have been reset.",
                duration=3000,
                parent=self
            )
        except Exception as e:
            from ..core.logger import get_logger
            get_logger(__name__).warning(f"Failed to clear coverage history: {e}")

    def refresh_license_state(self) -> None:
        from ..core.security import LicenseManager

        settings = config_manager.settings
        is_free = not LicenseManager.is_active()
        current_max = self._int_value(self._max_results_input, settings.default_max_results)

        if is_free:
            current_max = min(20, current_max)

        self._max_results_input.setText(str(max(10, min(10000, current_max))))
        
        self._set_coverage_access(not is_free)
        self._size_coverage()

    def _set_coverage_access(self, is_pro: bool) -> None:
        panel = self._coverage_panel
        preview = not is_pro
        panel.setEnabled(is_pro)
        if panel.model.preview != preview:
            panel.reload_full_coverage(preview_mode=preview)
            if is_pro:
                self._load_covered_cities()
        stack = self._coverage_container.layout()
        stack.setCurrentWidget(panel if is_pro else self._pro_overlay)
        self._pro_overlay.setVisible(preview)

    def _load_last_search(self) -> None:
        self._restoring = True
        try:
            settings = config_manager.settings
            self._job_title.setText(settings.last_search_job_title or "")
            self._city.setText(settings.last_search_city or "")
            self._clear_validation_error()

            self._country.setCurrentText(settings.last_search_country or "Germany")

            self._restore_offer(settings.last_search_offer_type)

            from ..core.security import LicenseManager
            is_free = not LicenseManager.is_active()
            last_max = settings.last_search_max_results or settings.default_max_results
            if is_free:
                last_max = min(20, last_max)

            self._max_results_input.setText(str(max(10, min(10000, last_max))))
            self._delay_min.setText(f"{(settings.last_search_delay_min or settings.default_delay_min):.1f}")
            self._delay_max.setText(f"{(settings.last_search_delay_max or settings.default_delay_max):.1f}")
            self._chk_emails.setChecked(bool(settings.last_search_scrape_emails))
            self._chk_headless.setChecked(bool(settings.last_search_headless))
            self._chk_latest.setChecked(bool(settings.last_search_latest_offers_only))
            self._chk_refresh.setChecked(bool(settings.last_search_bypass_cache))
            self._chk_social.setChecked(bool(settings.last_search_social_profiles))
            self._chk_robots.setChecked(bool(settings.last_search_respect_robots))
            source = settings.last_search_source if settings.last_search_source in SOURCE_ICONS else "maps"
            self._select_source(source, preserve_values=True)
            self._radius.setCurrentText(f"{settings.last_search_radius} km")
        finally:
            self._restoring = False

    def _save_last_search(self) -> None:
        config_manager.update(
            last_search_job_title=self._job_title.text().strip(),
            last_search_country=self._country.currentText().strip() or "Germany",
            last_search_city=self._city.text().strip(),
            last_search_source=self._source,
            last_search_offer_type=OFFER_VALUES[self._offer_type.currentIndex()],
            last_search_max_results=self._int_value(self._max_results_input, 100),
            last_search_delay_min=self._delay_value(self._delay_min, config_manager.settings.default_delay_min),
            last_search_delay_max=self._delay_value(self._delay_max, config_manager.settings.default_delay_max),
            last_search_scrape_emails=self._chk_emails.isChecked(),
            last_search_headless=self._chk_headless.isChecked(),
            last_search_latest_offers_only=self._chk_latest.isChecked(),
            last_search_respect_robots=self._chk_robots.isChecked(),
            last_search_bypass_cache=self._chk_refresh.isChecked(),
            last_search_social_profiles=self._chk_social.isChecked(),
            last_search_radius=int(self._radius.currentText().split()[0]),
        )

    def _restore_offer(self, value):
        if value in OFFER_VALUES:
            self._offer_type.setCurrentIndex(OFFER_VALUES.index(value))
        else:
            index = self._offer_type.findText(value or "")
            self._offer_type.setCurrentIndex(max(0, index))

    def _apply_history(self, item: dict) -> None:
        """Populate all form fields from a history item dict."""
        self._restoring = True
        try:
            self._job_title.setText(item.get("job_title", ""))
            self._city.setText(item.get("city", ""))
            source = item.get("source", "maps")
            if source in SOURCE_ICONS:
                self._select_source(source, preserve_values=True)
            self._restore_offer(item.get("offer_type"))

            radius = item.get("radius", 25)
            self._radius.setCurrentText(f"{radius} km")

            self._clear_validation_error()
        finally:
            self._restoring = False
        self._save_last_search()

    def mousePressEvent(self, event) -> None:
        if hasattr(self, '_job_title'):
            self._job_title.clearFocus()
        if hasattr(self, '_history_dropdown'):
            self._history_dropdown.hide()
        super().mousePressEvent(event)

    def lock(self) -> None:
        for widget in self._interactive_widgets:
            widget.setEnabled(False)
        self._launch_btn.setText(tr("search.launch.loading", self._language))

    def unlock(self) -> None:
        for widget in self._interactive_widgets:
            widget.setEnabled(True)
        self._launch_btn.setText(tr("search.launch", self._language))
        self._select_source(self._source, preserve_values=True)

    def _on_coverage_city_clicked(self, city: str) -> None:
        """Fills the city field when a coverage chip is clicked."""
        if self._city.isEnabled():
            self._city.setText(city)

    def _on_job_started_coverage(self, job_id: str, config) -> None:
        """Highlight the city chip for the currently running scrape job."""
        if not (hasattr(self, '_coverage_panel') and self._coverage_panel):
            return
        city = getattr(config, 'city', None) or getattr(config, 'region', None) or ''
        if city:
            self._coverage_panel.set_active_city(city.strip())

    def _on_job_done(self) -> None:
        """Clear active highlight and refresh completed coverage from DB."""
        if hasattr(self, '_coverage_panel') and self._coverage_panel:
            self._coverage_panel.set_active_city(None)
        self._load_covered_cities()

    def _load_covered_cities(self) -> None:
        """Fetch completed jobs from app_memory.db asynchronously to determine coverage."""
        from ..core.config import get_memory_db_path
        from ..utils.db_worker import run_in_thread
        import sqlite3
        import os
        import json
        
        current_source = self._source
        self._coverage_request += 1
        request = self._coverage_request

        def _fetch_cities():
            db_path = str(get_memory_db_path())
            if not os.path.exists(db_path):
                return set()

            covered = set()
            conn = sqlite3.connect(db_path, timeout=5.0)
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                rows = conn.execute(
                    "SELECT config_json FROM jobs "
                    "WHERE status = 'completed' OR (status = 'cancelled' AND started_at IS NOT NULL)"
                ).fetchall()
                for row in rows:
                    if not row[0]:
                        continue
                    try:
                        config_data = json.loads(row[0])
                        # Only mark as covered if the job was run for the currently selected source
                        # Enums are serialized as their value string, e.g. "maps", "jobsuche"
                        job_source = config_data.get("source_type")
                        if job_source != current_source or (config_data.get("country") or "Germany") != "Germany":
                            continue
                            
                        city = (config_data.get("city") or "").strip()
                        if city:
                            norm_stripped, norm_expanded = city_keys(city)
                            covered.add(norm_stripped)
                            covered.add(norm_expanded)
                    except Exception:
                        pass
                return covered
            except Exception:
                return set()
            finally:
                conn.close()

        def _on_cities_fetched(covered_set: set[str]):
            if request == self._coverage_request:
                self._coverage_panel.set_covered_cities(covered_set)

        run_in_thread(_fetch_cities, on_result=_on_cities_fetched)

# 1.5.3
