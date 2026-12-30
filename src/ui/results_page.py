"""
ZUGZWANG - Results Page
Modern 2030 Edition live results data grid with high-fidelity side panel.
"""

from __future__ import annotations
from src.ui.toast_system import ToastNotification

import queue
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, QSignalBlocker, QSortFilterProxyModel, QTimer, Signal, QSize, QPoint, QRectF
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut, QColor, QBrush, QFont, QPainter, QPainterPath, QRegion, QCursor
from PySide6.QtWidgets import (
    QAbstractItemView, QHBoxLayout, QVBoxLayout, QWidget, QHeaderView, QFileDialog, QSplitter, QTableView, QFrame,
    QLabel, QPushButton, QStyledItemDelegate, QStyleOptionViewItem, QStyle, QGraphicsDropShadowEffect, QSizePolicy, QScrollArea,
    QStackedWidget
)

from qfluentwidgets import (
    TableWidget, PushButton, PrimaryPushButton, TransparentPushButton,
    SearchLineEdit, ComboBox, ProgressBar, TitleLabel, SubtitleLabel, setThemeColor,
    BodyLabel, CaptionLabel, StrongBodyLabel, IconWidget, FluentIcon, SimpleCardWidget,
    ElevatedCardWidget, InfoBadge, Action, MenuAnimationType, ScrollArea
)

from .icons import load_icon
from ..core.config import config_manager, get_exports_dir, get_projects_dir
from ..core.events import event_bus
from ..core.i18n import get_language, tr
from ..core.models import LeadDeduplicator, LeadRecord
from ..core.logger import get_logger
from .theme import Theme
from ..services.export_service import ExportService


logger = get_logger(__name__)


def _table_columns(language: str):
    return [
        ("company_name", tr("results.column.company", language), 200),
        ("job_title", tr("results.column.job", language), 160),
        ("email", tr("results.column.email", language), 190),
        ("publication_date", tr("results.column.published", language), 110),
        ("phone", tr("results.column.phone", language), 130),
        ("city", tr("results.column.city", language), 100),
        ("source_type", tr("results.column.source", language), 90),
        ("linkedin", tr("results.column.linkedin", language), 120),
        ("status", tr("results.column.status", language), 100),
        ("scraped_at", "SCRAPED AT", 0), # Hidden sort key
    ]


TABLE_COLUMNS = _table_columns(get_language(config_manager.settings.app_language))


# Keep source names consistent in the table, inspector and filter menu.
_SOURCE_LABELS = {
    "maps": "results.source.maps", "jobsuche": "results.source.jobsuche",
    "ausbildung": "results.source.ausbildung", "aubiplus": "results.source.aubiplus",
    "dasoertliche": "Das Örtliche", "azubiyo": "results.source.azubiyo",
    "pflegelando": "Pflegelando", "manual": "results.source.manual", "file": "results.source.file",
}
_SOURCE_KEYS = tuple(_SOURCE_LABELS)


def _source_label(source, language):
    label = _SOURCE_LABELS.get(source, "results.source.unknown")
    return tr(label, language) if label.startswith("results.") else label


class RowSelectionDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        opts = QStyleOptionViewItem(option)
        self.initStyleOption(opts, index)
        
        is_selected = option.state & QStyle.State_Selected
        is_hovered = option.state & QStyle.State_MouseOver
        
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = opts.rect
        
        if is_selected:
            bg_color = QColor(Theme.ACCENT_SOFT)
            painter.fillRect(rect, bg_color)
            if index.column() == 0:
                painter.setBrush(QColor(Theme.ACCENT_PRIMARY))
                painter.setPen(Qt.NoPen)
                painter.drawRect(rect.left(), rect.top(), 2, rect.height())
        elif is_hovered:
            painter.fillRect(rect, QColor(Theme.BG_HOVER_LIGHT))

        text = str(index.data() or "")
        field = TABLE_COLUMNS[index.column()][0] if 0 <= index.column() < len(TABLE_COLUMNS) else ""

        if field == "email":
            font = QFont("Google Sans", 11)
            painter.setFont(font)
            if text and text != "—":
                painter.setPen(QColor(Theme.SUCCESS))
            else:
                painter.setPen(QColor(Theme.TEXT_TERTIARY))
            fm = painter.fontMetrics()
            elided_text = fm.elidedText(text, Qt.ElideRight, rect.width() - 28)
            painter.drawText(rect.adjusted(14, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft, elided_text)

        elif field == "source_type":
            if text and text != "—":
                font = QFont("Google Sans", 11)
                font.setWeight(QFont.Bold)
                painter.setFont(font)
                fm = painter.fontMetrics()
                text_rect = fm.boundingRect(text)

                pill_rect = text_rect.adjusted(-6, -3, 6, 3)
                pill_rect.moveCenter(rect.center())
                pill_rect.moveLeft(rect.left() + 14)

                painter.setBrush(QColor(Theme.BG_SURFACE_2))
                painter.setPen(Qt.NoPen)
                painter.drawRoundedRect(pill_rect, 6, 6)

                painter.setPen(QColor(Theme.TEXT_PRIMARY))
                painter.drawText(pill_rect, Qt.AlignCenter, text)
            else:
                font = QFont("Google Sans", 12)
                painter.setFont(font)
                painter.setPen(QColor(Theme.TEXT_TERTIARY))
                painter.drawText(rect.adjusted(14, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft, "—")
        else:
            font = QFont("Google Sans", 12)
            painter.setFont(font)
            if text == "—":
                painter.setPen(QColor(Theme.TEXT_TERTIARY))
            elif field in ("job_title", "city", "linkedin", "publication_date"):
                painter.setPen(QColor(Theme.TEXT_SECONDARY))
            else:
                painter.setPen(QColor(Theme.TEXT_PRIMARY))
                
            fm = painter.fontMetrics()
            elided_text = fm.elidedText(text, Qt.ElideRight, rect.width() - 28)
            painter.drawText(rect.adjusted(14, 0, -14, 0), Qt.AlignVCenter | Qt.AlignLeft, elided_text)

        painter.restore()

class ResultsTableModel(QAbstractTableModel):
    """A record-backed table model.

    Keeping a QStandardItem for every cell made a 30k-lead import allocate
    roughly 300k Qt objects.  The view only asks for visible cells, so expose
    LeadRecord fields directly instead.
    """
    def __init__(self):
        self._language = get_language(config_manager.settings.app_language)
        super().__init__()
        self._records: list[LeadRecord] = []
        self.email_count = 0
        self.phone_count = 0
        self._record_index_by_id: dict[str, int] = {}
        self._dedup = LeadDeduplicator()

    def rowCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._records)

    def columnCount(self, parent=QModelIndex()) -> int:
        return 0 if parent.isValid() else len(TABLE_COLUMNS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if role == Qt.DisplayRole and orientation == Qt.Horizontal and 0 <= section < len(TABLE_COLUMNS):
            return TABLE_COLUMNS[section][1]
        return super().headerData(section, orientation, role)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or role not in (Qt.DisplayRole, Qt.EditRole):
            return None
        record = self.get_record(index.row())
        if record is None or not (0 <= index.column() < len(TABLE_COLUMNS)):
            return None
        return self._display_value(record, TABLE_COLUMNS[index.column()][0])

    def add_record(self, record: LeadRecord) -> None:
        self.add_records([record])

    def add_records(self, records: list[LeadRecord]) -> None:
        """Merge repeats in arrival order and notify Qt once per changed range."""
        pending: dict[str, LeadRecord] = {}
        changed = set()
        for record in records:
            record = record.normalize()
            record.id = record.stable_id()
            existing_match = self._dedup.find_existing(record)
            target_id = existing_match.id if existing_match is not None else record.id
            row = self._record_index_by_id.get(target_id)
            if row is not None:
                old = self._records[row]
                merged = self._merge_records(old, record)
                self._records[row] = merged
                self._dedup._index_record(merged)
                self.email_count += bool(merged.email) - bool(old.email)
                self.phone_count += bool(merged.phone) - bool(old.phone)
                changed.add(row)
            elif target_id in pending:
                merged_pending = self._merge_records(pending[target_id], record)
                pending[target_id] = merged_pending
                self._dedup._index_record(merged_pending)
            else:
                pending[target_id] = record
                self._dedup._index_record(record)

        if pending:
            first = len(self._records)
            self.beginInsertRows(QModelIndex(), first, first + len(pending) - 1)
            self._record_index_by_id.update((key, i) for i, key in enumerate(pending, first))
            self._records.extend(pending.values())
            self.email_count += sum(1 for r in pending.values() if r.email)
            self.phone_count += sum(1 for r in pending.values() if r.phone)
            self.endInsertRows()

        if changed:
            rows = iter(sorted(changed))
            first = last = next(rows)
            for row in rows:
                if row != last + 1:
                    self.dataChanged.emit(self.index(first, 0), self.index(last, len(TABLE_COLUMNS) - 1))
                    first = row
                last = row
            self.dataChanged.emit(self.index(first, 0), self.index(last, len(TABLE_COLUMNS) - 1))

    def set_records(self, records: list[LeadRecord]) -> None:
        self.beginResetModel()
        self._records = []
        self._record_index_by_id = {}
        self._dedup = LeadDeduplicator()
        for record in records:
            record = record.normalize()
            record.id = record.stable_id()
            existing_match = self._dedup.find_existing(record)
            target_id = existing_match.id if existing_match is not None else record.id
            existing_row = self._record_index_by_id.get(target_id)
            if existing_row is None:
                self._record_index_by_id[record.id] = len(self._records)
                self._records.append(record)
                self._dedup._index_record(record)
            else:
                merged = self._merge_records(self._records[existing_row], record)
                self._records[existing_row] = merged
                self._dedup._index_record(merged)
        self.email_count = sum(1 for r in self._records if r.email)
        self.phone_count = sum(1 for r in self._records if r.phone)
        self.endResetModel()

    def get_record(self, row: int) -> Optional[LeadRecord]:
        return self._records[row] if 0 <= row < len(self._records) else None

    def get_all_records(self) -> list[LeadRecord]:
        return list(self._records)

    def clear_records(self) -> None:
        if not self._records:
            return
        self.beginResetModel()
        self.email_count = self.phone_count = 0
        self._records.clear()
        self._record_index_by_id.clear()
        self._dedup = LeadDeduplicator()
        self.endResetModel()

    def remove_records_by_indices(self, rows: list[int]) -> None:
        rows = {row for row in rows if 0 <= row < len(self._records)}
        if not rows:
            return
        # Deletions are uncommon; a reset prevents one proxy re-filter per row.
        self.beginResetModel()
        self.email_count -= sum(1 for i in rows if self._records[i].email)
        self.phone_count -= sum(1 for i in rows if self._records[i].phone)
        self._records = [r for i, r in enumerate(self._records) if i not in rows]
        self._record_index_by_id = {rec.id: i for i, rec in enumerate(self._records)}
        self._dedup = LeadDeduplicator(self._records)
        self.endResetModel()

    def _merge_records(self, existing: LeadRecord, incoming: LeadRecord) -> LeadRecord:
        merged = existing.to_dict()
        for field, value in incoming.to_dict().items():
            if value not in (None, ""):
                merged[field] = value
        merged["id"] = existing.id or incoming.id
        return LeadRecord.from_dict(merged)

    def _display_value(self, record: LeadRecord, field: str) -> str:
        try:
            if field == "source_type":
                return _source_label(record.source_type, self._language)
            if field == "status":
                return tr("results.status.verified", self._language) if record.email else (tr("results.status.partial", self._language) if record.website else tr("results.status.cold", self._language))
            if field == "job_title":
                return str(record.job_title or record.category or "—")
            return str(getattr(record, field, "") or "—")
        except Exception:
            return "—"

class FilterMenuItem(QWidget):
    """Custom menu item with right-aligned checkmark."""
    clicked = Signal(str, int) # text, index

    def __init__(self, text: str, index: int, is_selected: bool = False, parent=None):
        super().__init__(parent)
        self.text = text
        self.index = index
        self.is_selected = is_selected
        self.setFixedHeight(32)
        self.setCursor(Qt.PointingHandCursor)
        
        layout = QHBoxLayout(self)
        layout.setContentsMargins(14, 0, 14, 0)
        layout.setSpacing(0)
        
        self.label = QLabel(text)
        weight = "600" if is_selected else "400"
        color = Theme.ACCENT_ACTIVE_TEXT if is_selected else Theme.TEXT_SECONDARY
        self.label.setStyleSheet(f"color: {color}; font-family: 'Google Sans'; font-size: 13px; font-weight: {weight}; background: transparent; border: none;")
        layout.addWidget(self.label)

        layout.addStretch()

        if is_selected:
            check = IconWidget(FluentIcon.COMPLETED)
            check.setFixedSize(12, 12)
            check.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT}; background: transparent; border: none;")
            layout.addWidget(check)

        self.setAttribute(Qt.WA_Hover)
        self._update_style(False)

    def _update_style(self, hovering: bool):
        text_color = Theme.TEXT_PRIMARY if hovering else (Theme.ACCENT_ACTIVE_TEXT if self.is_selected else Theme.TEXT_SECONDARY)
        weight = "600" if self.is_selected else "400"
        self.label.setStyleSheet(f"color: {text_color}; font-family: 'Google Sans'; font-size: 13px; font-weight: {weight}; background: transparent; border: none;")
        self.setStyleSheet("background: transparent; border: none; margin: 2px 4px;")

    def enterEvent(self, event):
        self._update_style(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self._update_style(False)
        super().leaveEvent(event)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self.clicked.emit(self.text, self.index)
        super().mouseReleaseEvent(event)

class FilterMenu(QFrame):
    """Custom popup menu for filter chips."""
    itemSelected = Signal(str, int)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("FilterMenu")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self.setMinimumWidth(180)

        self.container = QFrame(self)
        self.container.setObjectName("MenuContainer")
        self.container.setStyleSheet(f"""
            QFrame#MenuContainer {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 10px;
            }}
        """)

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(6, 3, 6, 9)
        self.main_layout.addWidget(self.container)
        
        self.scroll_area = QScrollArea(self.container)
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QFrame.NoFrame)
        self.scroll_area.setStyleSheet(f"""
            QScrollArea {{ background: transparent; border: none; }}
            QScrollBar:vertical {{ background: transparent; width: 6px; margin: 0; }}
            QScrollBar::handle:vertical {{ background: {Theme.SCROLLBAR_HANDLE}; border-radius: 3px; min-height: 40px; }}
            QScrollBar::handle:vertical:hover {{ background: {Theme.SCROLLBAR_HOVER}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        """)
        
        self.scroll_widget = QWidget()
        self.scroll_widget.setStyleSheet("background: transparent;")
        
        self.content_layout = QVBoxLayout(self.scroll_widget)
        self.content_layout.setContentsMargins(0, 6, 0, 6)
        self.content_layout.setSpacing(0)
        
        self.scroll_area.setWidget(self.scroll_widget)
        
        self.container_layout = QVBoxLayout(self.container)
        self.container_layout.setContentsMargins(0, 0, 0, 0)
        self.container_layout.addWidget(self.scroll_area)
        
        self.setMaximumHeight(500)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setColor(QColor(0, 0, 0, 90 if Theme.is_dark() else 28))
        shadow.setOffset(0, 3)
        self.container.setGraphicsEffect(shadow)

    def add_item(self, text: str, index: int, is_selected: bool = False):
        item = FilterMenuItem(text, index, is_selected, self)
        item.clicked.connect(self._on_item_clicked)
        self.content_layout.addWidget(item)

    def add_divider(self):
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {Theme.BORDER_LIGHT}; margin: 4px 0;")
        self.content_layout.addWidget(line)

    def add_placeholder(self, text: str):
        lbl = QLabel(text)
        lbl.setAlignment(Qt.AlignCenter)
        lbl.setStyleSheet(f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans'; font-size: 12px; padding: 12px; background: transparent;")
        self.content_layout.addWidget(lbl)

    def _on_item_clicked(self, text: str, index: int):
        self.itemSelected.emit(text, index)
        self.close()

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.close()
        super().keyPressEvent(event)


class ColumnVisibilityPanel(QFrame):
    """Dropdown for toggling column visibility — matches FilterMenu style."""
    visibilityChanged = Signal(int, bool)
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setObjectName("ColumnVisibilityPanel")
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAutoFillBackground(False)
        self.setFixedWidth(232)

        self.container = QFrame(self)
        self.container.setObjectName("MenuContainer")
        self.container.setStyleSheet(f"""
            QFrame#MenuContainer {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_STRONG};
                border-radius: 10px;
            }}
        """)

        main_l = QVBoxLayout(self)
        main_l.setContentsMargins(6, 3, 6, 9)
        main_l.addWidget(self.container)

        self.content = QVBoxLayout(self.container)
        self.content.setContentsMargins(0, 6, 0, 6)
        self.content.setSpacing(0)

        # Shadow
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(14)
        shadow.setColor(QColor(0, 0, 0, 90 if Theme.is_dark() else 28))
        shadow.setOffset(0, 3)
        self.container.setGraphicsEffect(shadow)

        self._checkboxes = {}

    def add_column(self, title: str, col_idx: int, is_visible: bool):
        from .components import MacSwitch
        row = QFrame()
        row.setObjectName("ColumnRow")
        row.setFixedHeight(40)
        row.setStyleSheet(f"""
            QFrame#ColumnRow {{ background: transparent; border: none; }}
            QFrame#ColumnRow:hover {{ background: {Theme.BG_SURFACE_2}; }}
        """)

        row_l = QHBoxLayout(row)
        row_l.setContentsMargins(16, 0, 16, 0)
        row_l.setSpacing(12)

        lbl = QLabel(title)
        lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans'; font-size: 13px; font-weight: 500; background: transparent; border: none;")
        
        switch = MacSwitch()
        switch.setFixedSize(34, 20)
        switch.setChecked(is_visible)
        switch.toggled.connect(lambda v, c=col_idx: self.visibilityChanged.emit(c, v))
        self._checkboxes[col_idx] = switch
        
        row_l.addWidget(lbl, 1)
        row_l.addWidget(switch, 0, Qt.AlignVCenter)
        self.content.addWidget(row)

    def closeEvent(self, event):
        self.closed.emit()
        super().closeEvent(event)


class FilterChip(QPushButton):
    """
    Premium macOS-style filter button with rotating chevron.
    """
    def __init__(self, text: str, parent=None, *, embedded: bool = False):
        super().__init__(text, parent)
        self._embedded = embedded
        self.setFixedHeight(28 if embedded else 36)
        self.setCursor(Qt.PointingHandCursor)
        self._is_active = False
        self._is_open = False
        self._update_style()
        Theme.bind(self, lambda: self._update_style())

    def set_open(self, is_open: bool):
        self._is_open = is_open
        self._update_style()

    def set_active(self, active: bool):
        self._is_active = active
        self._update_style()

    def _update_style(self):
        is_active = self._is_open or self._is_active
        color = Theme.ACCENT_ACTIVE_TEXT if is_active else (Theme.TEXT_SECONDARY if self._embedded else Theme.TEXT_PRIMARY)
        chevron_color = Theme.ACCENT_ACTIVE_TEXT if is_active else Theme.TEXT_SECONDARY

        if self._embedded:
            bg = Theme.ACCENT_SOFT if is_active else "transparent"
            border_color = Theme.ACCENT_BORDER if is_active else "transparent"
            hover_bg = Theme.ACCENT_SOFT if is_active else Theme.BG_SURFACE_2
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {bg};
                    border: 1px solid {border_color};
                    border-radius: 7px;
                    color: {color};
                    font-family: 'Google Sans', sans-serif;
                    font-size: 11.5px;
                    font-weight: 500;
                    padding: 0 7px;
                    text-align: left;
                    qproperty-iconSize: 9px 9px;
                    spacing: 3px;
                }}
                QPushButton:hover {{
                    background: {hover_bg};
                    color: {Theme.ACCENT_ACTIVE_TEXT if is_active else Theme.TEXT_PRIMARY};
                }}
            """)
        else:
            border_color = Theme.ACCENT_BORDER if is_active else Theme.BORDER_LIGHT
            bg_col = Theme.ACCENT_SOFT if is_active else Theme.BG_ZINC
            self.setStyleSheet(f"""
                QPushButton {{
                    background: {bg_col};
                    border: 1px solid {border_color};
                    border-radius: 9px;
                    color: {color};
                    font-family: 'Google Sans', sans-serif;
                    font-size: 12px;
                    font-weight: 500;
                    padding: 0 11px;
                    text-align: left;
                    qproperty-iconSize: 10px 10px;
                    spacing: 5px;
                }}
                QPushButton:hover {{
                    background: {Theme.BG_SURFACE_2};
                }}
            """)
        
        from .icons import load_icon
        icon_px = 9 if self._embedded else 10
        chevron = FluentIcon.CHEVRON_DOWN_MED.icon(color=chevron_color)
        self.setIcon(chevron)
        self.setIconSize(QSize(icon_px, icon_px))
        self.setLayoutDirection(Qt.RightToLeft) 
        
        # Rotation logic (handled by QIcon in standard Qt, but we rotate the arrow manually if needed)
        # However, CHEVRON_DOWN_MED is already down. For rotation, we could use a custom painter
        # but the simplest is just to change icon if needed or use a transformation.
        # QFluentWidgets doesn't always support easy rotation in QSS.
        # We'll just stick to the correct icon for now.


class LeadFilterProxy(QSortFilterProxyModel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._language = get_language(config_manager.settings.app_language)
        self._source_filter = 0
        self._status_filter = 0
        self._all_cities = tr("results.filter.all_cities", self._language)
        self._city_filter = self._all_cities
        self._postal_code_filter = "" # Prefix filter
        self._date_filter = 0  
        self._cached_search_text = ""
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.setFilterKeyColumn(-1)

    def setFilterRegularExpression(self, pattern) -> None:
        if isinstance(pattern, str):
            self._cached_search_text = pattern.lower()
        else:
            self._cached_search_text = pattern.pattern().lower()
        super().setFilterRegularExpression(pattern)

    def setFilterFixedString(self, pattern: str) -> None:
        self._cached_search_text = pattern.lower()
        super().setFilterFixedString(pattern)

    def reset_filters(self):
        self._source_filter = self._status_filter = self._date_filter = 0
        self._city_filter = self._all_cities
        self._postal_code_filter = ""
        if self._cached_search_text:
            self.setFilterFixedString("")
        else:
            self.invalidateFilter()

    def set_source_filter(self, index: int):
        self._source_filter = index
        self.invalidateFilter()

    def set_status_filter(self, index: int):
        self._status_filter = index
        self.invalidateFilter()

    def set_city_filter(self, city: str):
        self._city_filter = city
        self.invalidateFilter()

    def set_postal_code_filter(self, code: str):
        self._postal_code_filter = code.strip()
        self.invalidateFilter()

    def set_date_filter(self, index: int):
        self._date_filter = index
        self.invalidateFilter()

    def lessThan(self, left: QModelIndex, right: QModelIndex) -> bool:
        # The hidden timestamp is the default sort for live results. Its display
        # value is an ISO string (older imports may contain numeric timestamps).
        if TABLE_COLUMNS[left.column()][0] == "scraped_at":
            model = self.sourceModel()
            a = model.get_record(left.row()).scraped_at
            b = model.get_record(right.row()).scraped_at
            return str(a or "—") < str(b or "—")
        return super().lessThan(left, right)

    def filterAcceptsRow(self, source_row: int, source_parent: QModelIndex) -> bool:
        model = self.sourceModel()
        if model is None:
            return True
        record = model.get_record(source_row)
        if record is None:
            return False

        filter_text = self._cached_search_text
        if filter_text:
            searchable = " ".join(
                [
                    record.company_name or "",
                    record.job_title or "",
                    record.email or "",
                    record.website or "",
                    record.phone or "",
                    record.city or "",
                    record.country or "",
                    record.address or "",
                ]
            ).lower()
            if filter_text not in searchable:
                return False

        if self._source_filter and record.source_type != _SOURCE_KEYS[self._source_filter - 1]:
            return False

        if self._status_filter != 0:
            has_email = bool(record.email)
            has_website = bool(record.website)
            if self._status_filter == 1 and not has_email: # Verified
                return False
            if self._status_filter == 2 and (has_email or not has_website): # Partial
                return False
            if self._status_filter == 3 and (has_email or has_website): # Cold
                return False

        if self._city_filter != self._all_cities:
            if (record.city or "").lower() != self._city_filter.lower():
                return False

        if self._postal_code_filter:
            if not record.postal_code or not record.postal_code.startswith(self._postal_code_filter):
                return False

        if self._date_filter != 0:
            if not record.scraped_at:
                return False
            try:
                dt = record.scraped_at
                if isinstance(dt, str):
                    if not dt.endswith("Z") and "+" not in dt:
                        dt += "+00:00"
                    dt = datetime.fromisoformat(dt.replace("Z", "+00:00"))
                
                # Ensure we compare timezone-aware UTC times
                import datetime as dt_module
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=dt_module.timezone.utc)
                
                now = datetime.now(dt_module.timezone.utc)
                delta = (now - dt).total_seconds()
                
                # 0: All Time
                # 1: Last Minute
                # 2: Last Hour
                # 3: Last 3 Hours
                # 4: Last 6 Hours
                # 5: Last 12 Hours
                # 6: Today
                # 7: Yesterday
                # 8: Last 7 Days
                # 9: Last 30 Days

                if self._date_filter == 1: return delta <= 60
                if self._date_filter == 2: return delta <= 3600
                if self._date_filter == 3: return delta <= 10800
                if self._date_filter == 4: return delta <= 21600
                if self._date_filter == 5: return delta <= 43200
                
                if self._date_filter == 6: # Today
                    return dt.date() == now.date()
                
                if self._date_filter == 7: # Yesterday
                    from datetime import timedelta
                    return dt.date() == (now.date() - timedelta(days=1))
                
                if self._date_filter == 8: return delta <= 7 * 86400
                if self._date_filter == 9: return delta <= 30 * 86400
                
            except Exception:
                pass

        return True


class DetailPanel(QFrame):
    close_requested = Signal()

    # ── Font stacks used across elements ──
    _FONT_DISPLAY = "'Google Sans', -apple-system, BlinkMacSystemFont, sans-serif"
    _FONT_TEXT    = "'Google Sans', -apple-system, BlinkMacSystemFont, sans-serif"
    _TRANSITION   = "all 150ms cubic-bezier(0.4,0,0.2,1)"

    def __init__(self):
        super().__init__()
        self._language = get_language(config_manager.settings.app_language)
        self.setMinimumWidth(396)
        self.setMaximumWidth(500)
        self.setObjectName("DetailPanel")
        Theme.bind(self, lambda: f"""
            QFrame#DetailPanel {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 14px;
            }}
        """)
        self._current_record: Optional[LeadRecord] = None
        self._current_website: Optional[str] = None
        self._current_email: Optional[str] = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # ── HEADER ──────────────────────────────────────────────────────────
        self._hero_card = QFrame()
        self._hero_card.setObjectName("HeroCard")
        Theme.bind(self._hero_card, lambda: f"""
            QFrame#HeroCard {{
                background: transparent;
                border: none;
                border-bottom: 1px solid {Theme.BORDER_LIGHT};
            }}
        """)
        hero_l = QVBoxLayout(self._hero_card)
        hero_l.setContentsMargins(16, 16, 12, 14)
        hero_l.setSpacing(8)

        # Top row: Company title + Close X
        title_row = QHBoxLayout()
        title_row.setContentsMargins(0, 0, 0, 0)
        title_row.setSpacing(10)

        self._company = QLabel("Company Name")
        self._company.setAlignment(Qt.AlignLeft | Qt.AlignTop)
        self._company.setWordWrap(True)
        Theme.bind(self._company, lambda: (
            f"color: {Theme.TEXT_PRIMARY}; font-family: {self._FONT_DISPLAY}; font-size: 16px; font-weight: 700; "
            "line-height: 1.25; letter-spacing: -0.2px; background: transparent; border: none;"
        ))
        title_row.addWidget(self._company, 1)

        self._close_btn = QPushButton()
        self._close_btn.setIconSize(QSize(13, 13))
        self._close_btn.setFixedSize(26, 26)
        self._close_btn.setCursor(Qt.PointingHandCursor)
        self._close_btn.setAccessibleName(tr("results.close_details", self._language))
        self._close_btn.setToolTip(self._close_btn.accessibleName())
        Theme.bind(self._close_btn, lambda: (
            self._close_btn.setIcon(FluentIcon.CLOSE.icon(color=Theme.TEXT_SECONDARY)),
            f"""
            QPushButton {{ border: none; background: transparent; border-radius: 7px; padding: 0; }}
            QPushButton:hover {{ background: {Theme.BG_SURFACE_2}; }}
            QPushButton:pressed {{ background: {Theme.BG_HOVER}; }}
            """
        )[-1])
        self._close_btn.clicked.connect(self.close_requested.emit)
        title_row.addWidget(self._close_btn, 0, Qt.AlignTop)
        hero_l.addLayout(title_row)

        # Subtitle + quiet metadata
        self._job = QLabel("Role")
        self._job.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self._job.setWordWrap(True)
        Theme.bind(self._job, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: {self._FONT_TEXT}; font-size: 12.5px; font-weight: 500; "
            "background: transparent; border: none;"
        ))
        hero_l.addWidget(self._job)

        meta_row = QHBoxLayout()
        meta_row.setContentsMargins(0, 2, 0, 0)
        meta_row.setSpacing(6)

        self._source_badge = QLabel(tr("results.source.jobsuche", self._language))
        Theme.bind(self._source_badge, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 6px; "
            f"padding: 2px 8px; font-family: {self._FONT_TEXT}; font-size: 10px; font-weight: 600; "
            "letter-spacing: 0.6px; text-transform: uppercase;"
        ))
        meta_row.addWidget(self._source_badge)

        self._city_badge = QLabel("")
        Theme.bind(self._city_badge, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: {self._FONT_TEXT}; font-size: 12px; font-weight: 500; "
            "background: transparent; border: none;"
        ))
        self._city_badge.hide()
        meta_row.addWidget(self._city_badge)
        meta_row.addStretch(1)
        hero_l.addLayout(meta_row)

        layout.addWidget(self._hero_card)

        # ── QUICK ACTIONS ───────────────────────────────────────────────────
        self._action_strip = QWidget()
        self._action_strip.setStyleSheet("QWidget { background: transparent; border: none; }")
        act_l = QHBoxLayout(self._action_strip)
        act_l.setContentsMargins(12, 12, 12, 4)
        act_l.setSpacing(6)

        def _action_css():
            return f"""
                QPushButton {{
                    background: {Theme.BTN_SEC_BG};
                    border: 1px solid {Theme.BTN_SEC_BORDER};
                    border-radius: 9px;
                    color: {Theme.BTN_SEC_TEXT};
                    font-family: {self._FONT_DISPLAY};
                    font-size: 10.5px;
                    font-weight: 600;
                    letter-spacing: 0.2px;
                    padding: 0 8px;
                }}
                QPushButton:hover {{
                    background: {Theme.BTN_SEC_HOVER};
                    border-color: {Theme.BORDER_STRONG};
                }}
                QPushButton:pressed {{ background: {Theme.BTN_SEC_PRESSED}; }}
                QPushButton:disabled {{
                    background: {Theme.BTN_DISABLED_BG};
                    border-color: {Theme.BORDER_SUBTLE};
                    color: {Theme.BTN_DISABLED_TEXT};
                }}
            """

        self._btn_site = QPushButton(f" {tr('results.detail.visit_website', self._language)}")
        self._btn_site.setIconSize(QSize(12, 12))
        self._btn_site.setFixedHeight(34)
        self._btn_site.setMinimumWidth(0)
        self._btn_site.setCursor(Qt.PointingHandCursor)
        Theme.bind(self._btn_site, lambda: (
            self._btn_site.setIcon(FluentIcon.GLOBE.icon(color=Theme.TEXT_PRIMARY if self._current_website else Theme.BTN_DISABLED_TEXT)),
            _action_css()
        )[-1])
        self._btn_site.clicked.connect(self._on_site_clicked)
        act_l.addWidget(self._btn_site, 3)

        self._btn_copy_email = QPushButton(f" {tr('results.detail.copy_email', self._language)}")
        self._btn_copy_email.setIconSize(QSize(12, 12))
        self._btn_copy_email.setFixedHeight(34)
        self._btn_copy_email.setMinimumWidth(0)
        self._btn_copy_email.setCursor(Qt.PointingHandCursor)
        Theme.bind(self._btn_copy_email, lambda: (
            self._btn_copy_email.setIcon(FluentIcon.COPY.icon(color=Theme.TEXT_PRIMARY if self._current_email else Theme.BTN_DISABLED_TEXT)),
            _action_css()
        )[-1])
        self._btn_copy_email.clicked.connect(self._on_copy_email_clicked)
        act_l.addWidget(self._btn_copy_email, 2)

        layout.addWidget(self._action_strip)

        # ── CONTACT ROWS ─────────────────────────────────────────────────────
        self._scroll = ScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._scroll.setStyleSheet("QScrollArea { border: none; background: transparent; }")

        scroll_content = QWidget()
        scroll_content.setStyleSheet("background: transparent; border: none;")
        sc_l = QVBoxLayout(scroll_content)
        sc_l.setContentsMargins(16, 12, 16, 16)
        sc_l.setSpacing(4)

        contacts_lbl = QLabel(tr("results.detail.contact_info", self._language))
        Theme.bind(contacts_lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: {self._FONT_TEXT}; font-size: 10px; font-weight: 700; "
            "letter-spacing: 1.2px; background: transparent; border: none; padding: 0 0 6px 0;"
        ))
        sc_l.addWidget(contacts_lbl)

        self._contacts_box = QFrame()
        self._contacts_box.setObjectName("ContactsBox")
        Theme.bind(self._contacts_box, lambda: f"""
            QFrame#ContactsBox {{
                background: transparent;
                border: none;
                border-top: 1px solid {Theme.BORDER_LIGHT};
            }}
        """)
        self._contacts_layout = QVBoxLayout(self._contacts_box)
        self._contacts_layout.setContentsMargins(0, 0, 0, 0)
        self._contacts_layout.setSpacing(0)

        self.email_row    = self._create_row("Email",          FluentIcon.MAIL,   is_last=False)
        self.phone_row    = self._create_row("Phone",          FluentIcon.PHONE,  is_last=False)
        self.contact_row  = self._create_row("Contact Person", FluentIcon.PEOPLE, is_last=False)
        self.website_row  = self._create_row("Website",        FluentIcon.GLOBE,  is_last=False)
        self.address_row  = self._create_row("Address",        FluentIcon.HOME,   is_last=True)

        for row in [self.email_row, self.phone_row, self.contact_row, self.website_row, self.address_row]:
            self._contacts_layout.addWidget(row)

        sc_l.addWidget(self._contacts_box)
        sc_l.addSpacing(10)

        # Social section label
        self._social_label = QLabel("SOCIAL")
        Theme.bind(self._social_label, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: {self._FONT_TEXT}; font-size: 10px; font-weight: 700; "
            "letter-spacing: 1.2px; background: transparent; border: none; padding: 4px 0 6px 0;"
        ))
        self._social_label.hide()
        sc_l.addWidget(self._social_label)

        self._social_box = QFrame()
        self._social_box.setObjectName("SocialBox")
        Theme.bind(self._social_box, lambda: f"""
            QFrame#SocialBox {{
                background: transparent;
                border: none;
                border-top: 1px solid {Theme.BORDER_LIGHT};
            }}
        """)
        social_l = QVBoxLayout(self._social_box)
        social_l.setContentsMargins(0, 0, 0, 0)
        social_l.setSpacing(0)

        self.linkedin_row  = self._create_row(tr("results.detail.linkedin", self._language),  FluentIcon.LINK, is_last=False)
        self.twitter_row   = self._create_row(tr("results.detail.twitter", self._language),   FluentIcon.LINK, is_last=False)
        self.instagram_row = self._create_row(tr("results.detail.instagram", self._language), FluentIcon.LINK, is_last=True)
        for row in [self.linkedin_row, self.twitter_row, self.instagram_row]:
            social_l.addWidget(row)

        self._social_box.hide()
        sc_l.addWidget(self._social_box)
        sc_l.addStretch(1)

        self._scroll.setWidget(scroll_content)
        layout.addWidget(self._scroll, 1)

        # ── Anchored Footer Metadata ────────────────────────────────────────
        self._footer_bar = QFrame()
        self._footer_bar.setObjectName("DetailFooter")
        Theme.bind(self._footer_bar, lambda: f"""
            QFrame#DetailFooter {{
                background: transparent;
                border: none;
                border-top: 1px solid {Theme.BORDER_LIGHT};
            }}
        """)
        fb_l = QHBoxLayout(self._footer_bar)
        fb_l.setContentsMargins(16, 10, 16, 12)
        self._meta_footer = QLabel("")
        Theme.bind(self._meta_footer, lambda: (
            f"color: {Theme.TEXT_TERTIARY}; font-family: {self._FONT_TEXT}; font-size: 11px; "
            "background: transparent; border: none;"
        ))
        fb_l.addWidget(self._meta_footer)
        fb_l.addStretch(1)
        self._footer_bar.hide()
        layout.addWidget(self._footer_bar)

        # ── Placeholder ──────────────────────────────────────────────────────
        from .components import EmptyStateWidget
        self._placeholder = EmptyStateWidget(
            FluentIcon.PEOPLE,
            title=tr("results.detail.placeholder.title", self._language),
            description=tr("results.detail.placeholder.body", self._language)
        )
        layout.addWidget(self._placeholder)

    def _create_row(self, label_text: str, icon, is_last: bool = False):
        container = QFrame()
        container.setObjectName("DetailRow")
        Theme.bind(container, lambda: f"""
            QFrame#DetailRow {{
                background: transparent;
                border: none;
                {"" if is_last else f"border-bottom: 1px solid {Theme.BORDER_SUBTLE};"}
            }}
            QFrame#DetailRow:hover {{ background: {Theme.BG_HOVER_LIGHT}; }}
        """)
        row_l = QHBoxLayout(container)
        row_l.setContentsMargins(2, 9, 0, 9)
        row_l.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        lbl = QLabel(label_text)
        Theme.bind(lbl, lambda: (
            f"color: {Theme.TEXT_SECONDARY}; font-family: {self._FONT_TEXT}; font-size: 11px; "
            "font-weight: 500; background: transparent; border: none;"
        ))
        text_col.addWidget(lbl)

        val_label = QLabel("—")
        val_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        val_label.setWordWrap(True)
        val_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        val_label._has_value = False
        val_label._is_accent = False
        Theme.bind(val_label, lambda vl=val_label: (
            f"color: {(Theme.SUCCESS if vl._is_accent else Theme.TEXT_PRIMARY) if vl._has_value else Theme.TEXT_TERTIARY}; "
            f"font-family: {self._FONT_TEXT}; font-size: 13px; "
            f"font-weight: {'500' if vl._has_value else '400'}; background: transparent; border: none;"
        ))
        text_col.addWidget(val_label)
        row_l.addLayout(text_col, 1)

        copy_btn = QPushButton()
        copy_btn.setIconSize(QSize(13, 13))
        copy_btn.setFixedSize(26, 26)
        copy_btn.setAccessibleName(tr("results.copy_field", self._language).format(field=label_text))
        copy_btn.setToolTip(copy_btn.accessibleName())
        copy_btn.setCursor(Qt.PointingHandCursor)
        Theme.bind(copy_btn, lambda cb=copy_btn: (
            cb.setIcon(FluentIcon.COPY.icon(color=Theme.TEXT_SECONDARY)),
            f"""
            QPushButton {{ border: none; background: transparent; border-radius: 6px; padding: 0; }}
            QPushButton:hover {{ background: {Theme.BG_SURFACE_2}; }}
            """
        )[-1])
        copy_btn.clicked.connect(lambda: self._copy_to_clipboard(val_label.text()))
        row_l.addWidget(copy_btn, 0, Qt.AlignVCenter)

        container.val_label = val_label
        container.copy_btn = copy_btn
        return container

    def _copy_to_clipboard(self, text: str):
        if text and text != "—":
            QGuiApplication.clipboard().setText(text)

    def _on_copy_email_clicked(self):
        if not self._current_email:
            return
        QGuiApplication.clipboard().setText(self._current_email)
        self._btn_copy_email.setText(f" {tr('results.detail.copied', self._language)}")
        self._btn_copy_email.setIcon(FluentIcon.COMPLETED.icon(color=Theme.SUCCESS))
        QTimer.singleShot(1400, self._restore_copy_email_btn)

    def _restore_copy_email_btn(self):
        if not hasattr(self, "_btn_copy_email"):
            return
        self._btn_copy_email.setText(f" {tr('results.detail.copy_email', self._language)}")
        color = Theme.TEXT_PRIMARY if self._current_email else Theme.BTN_DISABLED_TEXT
        self._btn_copy_email.setIcon(FluentIcon.COPY.icon(color=color))

    def show_placeholder(self):
        self._hero_card.hide()
        self._action_strip.hide()
        self._scroll.hide()
        self._footer_bar.hide()
        self._placeholder.show()

    def show_record(self, record: LeadRecord):
        self._placeholder.hide()
        self._hero_card.show()
        self._action_strip.show()
        self._scroll.show()

        name = record.company_name or "Unknown Company"
        self._company.setText(name)

        job = record.job_title or record.category or "No description provided"
        self._job.setText(job)

        self._source_badge.setText(_source_label(record.source_type, self._language))
        city = getattr(record, "city", None) or ""
        if city:
            self._city_badge.setText(f"·  {city}")
            self._city_badge.show()
        else:
            self._city_badge.hide()

        # Quick action buttons
        self._current_website = record.website
        self._btn_site.setEnabled(bool(self._current_website))
        self._btn_site.setIcon(FluentIcon.GLOBE.icon(color=Theme.TEXT_PRIMARY if self._current_website else Theme.BTN_DISABLED_TEXT))

        self._current_email = record.email
        self._btn_copy_email.setEnabled(bool(self._current_email))
        self._restore_copy_email_btn()

        # Contact rows — clean legible values, semantic green on valid email
        def _set(row, value, *, accent: bool = False):
            row.copy_btn.setVisible(bool(value))
            row.val_label._has_value = bool(value)
            row.val_label._is_accent = bool(value and accent)
            if value:
                row.val_label.setText(value)
                val_color = Theme.SUCCESS if accent else Theme.TEXT_PRIMARY
                row.val_label.setStyleSheet(
                    f"color: {val_color}; font-family: {self._FONT_TEXT}; font-size: 13px; "
                    "font-weight: 500; background: transparent; border: none;"
                )
            else:
                row.val_label.setText("\u2014")
                row.val_label.setStyleSheet(
                    f"color: {Theme.TEXT_TERTIARY}; font-family: {self._FONT_TEXT}; font-size: 13px; "
                    "font-weight: 400; background: transparent; border: none;"
                )

        _set(self.email_row,   record.email, accent=True)
        _set(self.phone_row,   record.phone)
        _set(self.contact_row, record.contact_person)
        _set(self.website_row, record.website)
        _set(self.address_row, record.address)

        # Social section — show only if any social data
        _set(self.linkedin_row,  record.linkedin)
        _set(self.twitter_row,   record.twitter)
        _set(self.instagram_row, record.instagram)
        has_social = any([record.linkedin, record.twitter, record.instagram])
        self._social_box.setVisible(has_social)
        self._social_label.setVisible(has_social)

        scraped = getattr(record, "scraped_at", None)
        if scraped:
            self._meta_footer.setText(f"Added {str(scraped)[:16].replace('T', ' ')}")
            self._footer_bar.show()
        else:
            self._footer_bar.hide()


    def _on_site_clicked(self):
        if self._current_website:
            self._open_url(self._current_website)

    def _open_url(self, url):
        from PySide6.QtGui import QDesktopServices
        from PySide6.QtCore import QUrl
        QDesktopServices.openUrl(QUrl(url))


class ResultsPage(QWidget):
    send_emails_to_sender = Signal(list)  # emits list of email strings

    def __init__(self):
        super().__init__()
        self._language = get_language(config_manager.settings.app_language)
        self._export = ExportService()
        self._record_queue: queue.Queue = queue.Queue()
        self._ui_event_queue: queue.Queue = queue.Queue()
        self._job_start_time: float = 0
        self._columns_auto_resized = False

        self._drain_timer = QTimer(self)
        self._drain_timer.setSingleShot(True)
        self._drain_timer.setInterval(40)
        self._drain_timer.timeout.connect(self._drain_queue)

        self._build_ui()
        self._connect_events()
        self._update_count_label()
        self._show_placeholder_state()

    def _build_ui(self):
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        Theme.bind(self, lambda: f"ResultsPage {{ background: {Theme.BG_OBSIDIAN}; }}")
        self.mainLayout = QVBoxLayout(self)
        self.mainLayout.setContentsMargins(16, 14, 16, 14)
        self.mainLayout.setSpacing(12)

        # ── Single Top Command Bar: [Stats] ── [Unified Filter Bar] ── [Actions] ──
        actions = QHBoxLayout()
        actions.setSpacing(8)

        # ── 1. Unified calm counters strip ──
        stats_bar = QFrame()
        stats_bar.setObjectName("ResultsStatsBar")
        stats_bar.setFixedHeight(36)
        Theme.bind(stats_bar, lambda: (
            f"QFrame#ResultsStatsBar {{ background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 10px; }}"
        ))
        sb_lay = QHBoxLayout(stats_bar)
        sb_lay.setContentsMargins(11, 0, 11, 0)
        sb_lay.setSpacing(8)

        def _make_stat_segment(fluent_icon, role: str, label_text: str):
            seg = QWidget()
            seg.setStyleSheet("background: transparent; border: none;")
            lay = QHBoxLayout(seg)
            lay.setContentsMargins(0, 0, 0, 0)
            lay.setSpacing(4)

            ico = IconWidget(fluent_icon)
            ico.setFixedSize(12, 12)
            cnt = QLabel("0")
            lbl = QLabel(label_text)

            def _apply_seg():
                ic_c = Theme.SUCCESS if role == "success" else Theme.TEXT_SECONDARY
                val_c = Theme.SUCCESS if role == "success" else Theme.TEXT_PRIMARY
                ico.setIcon(fluent_icon.icon(color=QColor(ic_c)))
                cnt.setStyleSheet(
                    f"color: {val_c};"
                    "font-family: 'Google Sans', sans-serif;"
                    "font-size: 12.5px; font-weight: 700;"
                    "background: transparent; border: none;"
                )
                lbl.setStyleSheet(
                    f"color: {Theme.TEXT_SECONDARY};"
                    "font-family: 'Google Sans', sans-serif;"
                    "font-size: 11px; font-weight: 500;"
                    "background: transparent; border: none;"
                )

            Theme.bind(seg, _apply_seg)
            lay.addWidget(ico, 0, Qt.AlignVCenter)
            lay.addWidget(cnt, 0, Qt.AlignVCenter)
            lay.addWidget(lbl, 0, Qt.AlignVCenter)
            return seg, cnt

        def _bar_sep(height: int = 16) -> QFrame:
            sep = QFrame()
            sep.setFixedWidth(1)
            sep.setFixedHeight(height)
            Theme.bind(sep, lambda: f"background: {Theme.BORDER_LIGHT}; border: none;")
            return sep

        self._stat_leads_w, self._stat_leads = _make_stat_segment(
            FluentIcon.PEOPLE, "neutral", tr("results.stat.leads", self._language))
        self._stat_emails_w, self._stat_emails = _make_stat_segment(
            FluentIcon.MAIL, "success", tr("results.stat.emails", self._language))
        self._stat_phones_w, self._stat_phones = _make_stat_segment(
            FluentIcon.PHONE, "neutral", tr("results.stat.phones", self._language))

        sb_lay.addWidget(self._stat_leads_w)
        sb_lay.addWidget(_bar_sep(14), 0, Qt.AlignVCenter)
        sb_lay.addWidget(self._stat_emails_w)
        sb_lay.addWidget(_bar_sep(14), 0, Qt.AlignVCenter)
        sb_lay.addWidget(self._stat_phones_w)

        actions.addWidget(stats_bar)
        actions.addStretch(1)

        # ── 2. Centered Unified Filter Toolbar ──
        filter_bar = QFrame()
        self._filter_bar = filter_bar
        filter_bar.setObjectName("ResultsFilterBar")
        filter_bar.setFixedHeight(36)
        Theme.bind(filter_bar, lambda: (
            f"QFrame#ResultsFilterBar {{ background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 10px; }}"
        ))
        filters_lay = QHBoxLayout(filter_bar)
        filters_lay.setContentsMargins(4, 3, 4, 3)
        filters_lay.setSpacing(2)

        self._search_box = SearchLineEdit()
        self._search_box.setPlaceholderText(tr("results.search.placeholder", self._language))
        self._search_box.textChanged.connect(self._apply_text_filter)
        self._search_box.setFixedWidth(168)
        self._search_box.setFixedHeight(28)
        if hasattr(self._search_box, "setCustomFocusedBorderColor"):
            self._search_box.setCustomFocusedBorderColor(QColor(0, 0, 0, 0), QColor(0, 0, 0, 0))
        Theme.bind(self._search_box, lambda: f"""
            SearchLineEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 7px;
                color: {Theme.TEXT_PRIMARY};
                font-family: 'Google Sans', sans-serif;
                font-size: 11.5px;
                font-weight: 500;
                padding: 0 4px 0 9px;
            }}
            SearchLineEdit:hover {{
                background: {Theme.BG_SURFACE_2};
                border-color: {Theme.BORDER_STRONG};
            }}
            SearchLineEdit:focus {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.ACCENT_PRIMARY};
            }}
        """)
        filters_lay.addWidget(self._search_box)
        filters_lay.addWidget(_bar_sep(16), 0, Qt.AlignVCenter)

        self._source_chip = FilterChip(tr("results.all_sources", self._language), embedded=True)
        self._source_chip.clicked.connect(self._show_source_menu)
        filters_lay.addWidget(self._source_chip)

        self._status_chip = FilterChip(tr("results.filter.all_statuses", self._language), embedded=True)
        self._status_chip.clicked.connect(self._show_status_menu)
        filters_lay.addWidget(self._status_chip)

        self._city_chip = FilterChip(tr("results.filter.all_cities", self._language), embedded=True)
        self._city_chip.clicked.connect(self._show_city_menu)
        filters_lay.addWidget(self._city_chip)

        self._date_chip = FilterChip(tr("results.filter.all_time", self._language).upper(), embedded=True)
        self._date_chip.clicked.connect(self._show_date_menu)
        filters_lay.addWidget(self._date_chip)

        self._columns_chip = FilterChip(tr("results.columns", self._language), embedded=True)
        self._columns_chip.clicked.connect(self._show_columns_menu)
        filters_lay.addWidget(self._columns_chip)

        filters_lay.addWidget(_bar_sep(16), 0, Qt.AlignVCenter)

        self._reset_filters_btn = QPushButton()
        self._reset_filters_btn.setIconSize(QSize(13, 13))
        self._reset_filters_btn.setFixedSize(28, 28)
        self._reset_filters_btn.setToolTip(tr("results.reset_filters", self._language))
        self._reset_filters_btn.setAccessibleName(tr("results.reset_filters", self._language))
        self._reset_filters_btn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self._reset_filters_btn, lambda: (
            self._reset_filters_btn.setIcon(FluentIcon.SYNC.icon(color=Theme.ACCENT_ACTIVE_TEXT if self._reset_filters_btn.isEnabled() else Theme.TEXT_TERTIARY)),
            f"""
            QPushButton {{
                background: transparent;
                border: 1px solid transparent;
                border-radius: 7px;
                padding: 0;
            }}
            QPushButton:hover {{
                background: {Theme.ACCENT_SOFT};
                border-color: {Theme.ACCENT_BORDER};
            }}
            QPushButton:pressed {{ background: {Theme.BG_SURFACE_2}; }}
            QPushButton:disabled {{ background: transparent; border-color: transparent; }}
            """
        )[-1])
        self._reset_filters_btn.clicked.connect(self._reset_filters)
        filters_lay.addWidget(self._reset_filters_btn)

        actions.addWidget(filter_bar)
        actions.addStretch(1)

        # ── 3. Action Buttons ──
        btns_lay = QHBoxLayout()
        btns_lay.setContentsMargins(0, 0, 0, 0)
        btns_lay.setSpacing(5)

        def action_button(key, icon, callback, *, primary: bool = False, tooltip: str = ""):
            label = tr(key, self._language).upper()
            button = QPushButton(f" {label}")
            button.setIconSize(QSize(12, 12))
            button.setCursor(Qt.PointingHandCursor)
            button.setFixedHeight(36)
            if tooltip:
                button.setToolTip(tooltip)
            if primary:
                Theme.bind(button, lambda b=button, ic=icon: (
                    b.setIcon(ic.icon(color=Theme.ACCENT_INK)),
                    f"QPushButton {{ background: {Theme.ACCENT_PRIMARY}; border: 1px solid {Theme.ACCENT_PRIMARY}; border-radius: 10px; "
                    f"color: {Theme.ACCENT_INK}; font-family: 'Google Sans', sans-serif; font-size: 11px; "
                    "font-weight: 700; letter-spacing: 0.5px; padding: 0 11px; }"
                    f"QPushButton:hover {{ background: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}"
                    f"QPushButton:pressed {{ background: {Theme.ACCENT_PRESSED}; border-color: {Theme.ACCENT_PRESSED}; }}"
                    f"QPushButton:disabled {{ background: {Theme.BTN_DISABLED_BG}; color: {Theme.BTN_DISABLED_TEXT}; border-color: {Theme.BORDER_SUBTLE}; }}"
                )[-1])
            else:
                Theme.bind(button, lambda b=button, ic=icon: (
                    b.setIcon(ic.icon(color=Theme.BTN_SEC_TEXT)),
                    f"QPushButton {{ background: {Theme.BTN_SEC_BG}; border: 1px solid {Theme.BTN_SEC_BORDER}; border-radius: 10px; "
                    f"color: {Theme.BTN_SEC_TEXT}; font-family: 'Google Sans', sans-serif; font-size: 11px; "
                    "font-weight: 600; letter-spacing: 0.5px; padding: 0 10px; }"
                    f"QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; border-color: {Theme.BORDER_STRONG}; }}"
                    f"QPushButton:pressed {{ background: {Theme.BTN_SEC_PRESSED}; }}"
                    f"QPushButton:disabled {{ color: {Theme.BTN_DISABLED_TEXT}; background: {Theme.BTN_DISABLED_BG}; border-color: {Theme.BORDER_SUBTLE}; }}"
                )[-1])
            button.clicked.connect(callback)
            btns_lay.addWidget(button)
            return button

        self._btn_import = action_button("results.import_action", FluentIcon.ADD, self._handle_import, tooltip="Import leads from Excel, CSV, SQLite, or clipboard")
        self._btn_export = action_button("results.export_action", FluentIcon.DOWNLOAD, self._show_export_menu, tooltip="Export visible leads (Excel, Word, SQLite, TXT)")
        self._btn_send_emails = action_button("results.queue_action", FluentIcon.SEND, self._push_emails_to_sender, primary=True, tooltip="Send leads with email addresses to the Broadcast Queue")
        actions.addLayout(btns_lay)
        self.mainLayout.addLayout(actions)

        # ── Progress Strip ──
        self._progress_strip = QFrame()
        self._progress_strip.setObjectName("ProgressStrip")
        Theme.bind(self._progress_strip, lambda: f"QFrame#ProgressStrip {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 12px; }}")

        prog_layout = QHBoxLayout(self._progress_strip)
        prog_layout.setContentsMargins(20, 14, 20, 14)
        prog_layout.setSpacing(16)
        
        self._badge = InfoBadge.custom("PENDING", "#38BDF8", "#0284C7")
        prog_layout.addWidget(self._badge)
        self._progress_label = StrongBodyLabel("Starting...")
        self._progress_bar = ProgressBar()
        self._progress_bar.setRange(0, 100)
        prog_layout.addWidget(self._progress_bar, 1)
        self._progress_strip.hide()
        self.mainLayout.addWidget(self._progress_strip)

        # ── Table & Detail Splitter ──────────────────────────────────────────
        self._splitter = QSplitter(Qt.Horizontal)
        self._splitter.setHandleWidth(8)
        self._splitter.setStyleSheet("QSplitter::handle { background: transparent; }")

        self._model = ResultsTableModel()
        self._proxy = LeadFilterProxy()
        self._proxy.setSourceModel(self._model)

        class _RoundedResultsTable(QTableView):
            def resizeEvent(self, event):
                super().resizeEvent(event)
                r = self.rect()
                if r.width() > 4 and r.height() > 4:
                    path = QPainterPath()
                    path.addRoundedRect(QRectF(r), 8.5, 8.5)
                    self.setMask(QRegion(path.toFillPolygon().toPolygon()))

        self._table = _RoundedResultsTable()
        self._table.setModel(self._proxy)
        self._table.setAlternatingRowColors(False)
        self._table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self._table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self._table.setSortingEnabled(True)
        self._table.verticalHeader().hide()
        self._table.verticalHeader().setDefaultSectionSize(30)
        self._table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self._table.horizontalHeader().setStretchLastSection(True)
        self._table.horizontalHeader().setMinimumHeight(32)

        # Set default sort: Newest First (scraped_at is the last column)
        self._proxy.sort(len(TABLE_COLUMNS) - 1, Qt.DescendingOrder)
        self._table.setColumnHidden(len(TABLE_COLUMNS) - 1, True)
        self._table.setWordWrap(False)
        self._table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._table.setFrameShape(QFrame.NoFrame)
        self._table.setShowGrid(False)
        self._table.setContextMenuPolicy(Qt.CustomContextMenu)
        self._table.customContextMenuRequested.connect(self._on_context_menu)
        self._table.setItemDelegate(RowSelectionDelegate(self._table))
        Theme.bind(self._table, lambda: f"""
            QTableView, QTableView > QWidget {{
                background-color: {Theme.BG_ZINC};
                border: none;
                color: {Theme.TEXT_SECONDARY};
                gridline-color: transparent;
                selection-background-color: transparent;
                selection-color: {Theme.TEXT_PRIMARY};
                outline: none;
            }}
            QTableView::item {{
                padding: 0;
                border: none;
                border-bottom: 1px solid {Theme.BORDER_SUBTLE};
                background-color: transparent;
            }}
            QTableView::item:selected {{
                color: {Theme.TEXT_PRIMARY};
            }}
            QHeaderView, QHeaderView::section {{
                background-color: {Theme.BG_ZINC};
                color: {Theme.TEXT_SECONDARY};
                font-family: 'Google Sans', sans-serif;
                font-weight: 500;
                font-size: 12px;
                letter-spacing: 0px;
                padding: 0 14px;
                height: 34px;
                border: none;
                border-bottom: 1px solid {Theme.BORDER_LIGHT};
            }}
            QHeaderView {{
                border-top-left-radius: 8px;
                border-top-right-radius: 8px;
            }}
            QAbstractScrollArea::corner {{
                background: {Theme.BG_ZINC};
            }}
            QScrollBar:vertical {{
                background: transparent; width: 6px; margin: 0;
            }}
            QScrollBar::handle:vertical {{
                background: {Theme.SCROLLBAR_HANDLE}; border-radius: 3px; min-height: 40px;
            }}
            QScrollBar::handle:vertical:hover {{ background: {Theme.SCROLLBAR_HOVER}; }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
            QScrollBar:horizontal {{
                background: transparent; height: 6px;
            }}
            QScrollBar::handle:horizontal {{
                background: {Theme.SCROLLBAR_HANDLE}; border-radius: 3px;
            }}
            QScrollBar::handle:horizontal:hover {{ background: {Theme.SCROLLBAR_HOVER}; }}
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        """)
        self._table.viewport().setAutoFillBackground(True)
        for idx, (_, _, width) in enumerate(TABLE_COLUMNS):
            self._table.setColumnWidth(idx, width)
        self._table.selectionModel().currentRowChanged.connect(self._on_row_selected)
        
        table_wrap = QFrame()
        table_wrap.setObjectName("tableWrap")
        Theme.bind(table_wrap, lambda: f"QFrame#tableWrap {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 10px; }}")
        tw_layout = QVBoxLayout(table_wrap)
        tw_layout.setContentsMargins(2, 2, 2, 2)

        from .components import EmptyStateWidget
        empty_title = {
            "de": "Noch keine Leads",
            "fr": "Aucun prospect",
            "ar": "لا توجد نتائج بعد",
        }.get(self._language, "No leads yet")
        empty_desc = {
            "de": "Starten Sie eine neue Suche oder importieren Sie Kontakte aus CSV / Excel.",
            "fr": "Lancez une recherche ou importez des contacts depuis CSV / Excel.",
            "ar": "ابدأ بحثاً جديداً أو قم باستيراد جهات الاتصال من ملف CSV أو Excel.",
        }.get(self._language, "Start a new search or import contacts from CSV or Excel.")
        empty_cta = {
            "de": "Importieren",
            "fr": "Importer",
            "ar": "استيراد",
        }.get(self._language, "Import")

        self._table_empty = EmptyStateWidget(
            FluentIcon.SEARCH,
            title=empty_title,
            description=empty_desc,
            button_text=empty_cta,
            button_callback=self._handle_import,
        )
        self._table_stack = QStackedWidget()
        self._table_stack.addWidget(self._table_empty)
        self._table_stack.addWidget(self._table)
        tw_layout.addWidget(self._table_stack)

        self._splitter.addWidget(table_wrap)

        self._detail_panel = DetailPanel()
        self._detail_panel.close_requested.connect(self._clear_selection)
        self._splitter.addWidget(self._detail_panel)
        self._splitter.setStretchFactor(0, 1)
        self._splitter.setSizes([864, 396])
        
        self.mainLayout.addWidget(self._splitter, 1)

        # ── Improvement 5: Columns Menu Setup ────────────────────────────────
        import json, binascii
        # Default column visibility matching standard style:
        # Company (0), Job/Category (1), Email (2), Phone (4), City (5), Source (6) -> VISIBLE
        # Start Date (3), LinkedIn (7), Status (8), SCRAPED AT (9) -> HIDDEN
        default_visibility = {
            "0": True,
            "1": True,
            "2": True,
            "3": False,
            "4": True,
            "5": True,
            "6": True,
            "7": False,
            "8": False,
            "9": False,
        }
        self._column_visibility = dict(default_visibility)
        saved_cols_str = config_manager.settings.column_visibility
        if saved_cols_str:
            try:
                saved_dict = json.loads(saved_cols_str)
                if isinstance(saved_dict, dict):
                    self._column_visibility.update(saved_dict)
            except Exception:
                pass

        # ── Restore Table Header State ───────────────────────────────────────
        saved_state = config_manager.settings.results_table_state
        if saved_state:
            try:
                self._table.horizontalHeader().restoreState(binascii.unhexlify(saved_state))
            except Exception:
                pass

        # Always enforce Newest First on load, overriding saved sort state
        self._table.sortByColumn(len(TABLE_COLUMNS) - 1, Qt.DescendingOrder)

        # Apply column visibility to table AFTER restoreState so it's not overridden
        for col_idx_str, is_visible in self._column_visibility.items():
            try:
                self._table.setColumnHidden(int(col_idx_str), not is_visible)
            except Exception:
                pass

        self._columns_menu = ColumnVisibilityPanel(self)
        self._columns_menu.closed.connect(lambda: self._columns_chip.set_open(False))
        self._columns_menu.visibilityChanged.connect(self._on_column_visibility_changed)
        
        for idx, (field, title, width) in enumerate(TABLE_COLUMNS):
            is_visible = self._column_visibility.get(str(idx), not self._table.isColumnHidden(idx))
            self._columns_menu.add_column(title, idx, is_visible)

        self._table.horizontalHeader().sectionResized.connect(self._save_table_state)
        self._table.horizontalHeader().sectionMoved.connect(self._save_table_state)
        self._table.horizontalHeader().sortIndicatorChanged.connect(self._save_table_state)

    def _save_table_state(self, *args):
        import binascii
        state = self._table.horizontalHeader().saveState()
        config_manager.settings.results_table_state = binascii.hexlify(state.data()).decode('utf-8')
        config_manager.save()



    def _show_source_menu(self):
        menu = FilterMenu(self)
        menu.add_item(tr("results.all_sources", self._language), 0, self._proxy._source_filter == 0)
        menu.add_divider()
        for index, source in enumerate(_SOURCE_KEYS, 1):
            menu.add_item(_source_label(source, self._language), index, self._proxy._source_filter == index)

        menu.itemSelected.connect(lambda t, i: self._apply_source_filter(i, t))
        self._source_chip.set_open(True)
        menu.closed.connect(lambda: self._source_chip.set_open(False))
        
        pos = self._source_chip.mapToGlobal(QPoint(0, self._source_chip.height() + 6))
        menu.move(pos)
        menu.show()

    def _show_status_menu(self):
        menu = FilterMenu(self)
        menu.add_item(tr("results.filter.all_statuses", self._language), 0, self._proxy._status_filter == 0)
        menu.add_divider()
        menu.add_item(tr("results.filter.verified", self._language), 1, self._proxy._status_filter == 1)
        menu.add_item(tr("results.filter.partial", self._language), 2, self._proxy._status_filter == 2)
        menu.add_item(tr("results.filter.cold", self._language), 3, self._proxy._status_filter == 3)
        
        menu.itemSelected.connect(lambda t, i: self._apply_status_filter(i, t))
        self._status_chip.set_open(True)
        menu.closed.connect(lambda: self._status_chip.set_open(False))
        
        pos = self._status_chip.mapToGlobal(QPoint(0, self._status_chip.height() + 6))
        menu.move(pos)
        menu.show()
            
    def _on_column_visibility_changed(self, col_idx: int, is_visible: bool):
        self._table.setColumnHidden(col_idx, not is_visible)
        self._column_visibility[str(col_idx)] = is_visible
        import json
        config_manager.settings.column_visibility = json.dumps(self._column_visibility)
        config_manager.save()
        self._save_table_state()

    def _show_columns_menu(self):
        self._columns_chip.set_open(True)
        pos = self._columns_chip.mapToGlobal(QPoint(0, self._columns_chip.height() + 4))
        self._columns_menu.move(pos)
        self._columns_menu.show()

    def _setup_filter_menus(self):
        menu = FilterMenu(self)
        all_cities = tr("results.filter.all_cities", self._language)
        menu.add_item(all_cities, 0, self._proxy._city_filter == all_cities)
        menu.add_divider()

    def _show_city_menu(self):
        menu = FilterMenu(self)
        all_cities = tr("results.filter.all_cities", self._language)
        menu.add_item(all_cities, 0, self._proxy._city_filter == all_cities)
        menu.add_divider()
        
        cities = set()
        for record in self._model.get_all_records():
            if record.city: cities.add(record.city.strip())
        
        if not cities:
            menu.add_placeholder(tr("results.menu.no_cities", self._language))
        else:
            for idx, city in enumerate(sorted(list(cities)), 1):
                menu.add_item(city, idx, self._proxy._city_filter == city)
        
        menu.itemSelected.connect(lambda t, i: self._apply_city_filter(t))
        self._city_chip.set_open(True)
        menu.closed.connect(lambda: self._city_chip.set_open(False))
        
        pos = self._city_chip.mapToGlobal(QPoint(0, self._city_chip.height() + 6))
        menu.move(pos)
        menu.show()

    def _show_date_menu(self):
        menu = FilterMenu(self)
        menu.add_item(tr("results.filter.all_time", self._language), 0, self._proxy._date_filter == 0)
        menu.add_divider()
        menu.add_item(tr("results.filter.last_minute", self._language), 1, self._proxy._date_filter == 1)
        menu.add_item(tr("results.filter.last_hour", self._language), 2, self._proxy._date_filter == 2)
        menu.add_item(tr("results.filter.last_3_hours", self._language), 3, self._proxy._date_filter == 3)
        menu.add_item(tr("results.filter.last_6_hours", self._language), 4, self._proxy._date_filter == 4)
        menu.add_item(tr("results.filter.last_12_hours", self._language), 5, self._proxy._date_filter == 5)
        menu.add_divider()
        menu.add_item(tr("results.filter.today", self._language), 6, self._proxy._date_filter == 6)
        menu.add_item(tr("results.filter.yesterday", self._language), 7, self._proxy._date_filter == 7)
        menu.add_item(tr("results.filter.last_7_days", self._language), 8, self._proxy._date_filter == 8)
        menu.add_item(tr("results.filter.last_30_days", self._language), 9, self._proxy._date_filter == 9)
        
        menu.itemSelected.connect(lambda t, i: self._apply_date_filter(i, t))
        self._date_chip.set_open(True)
        menu.closed.connect(lambda: self._date_chip.set_open(False))
        
        pos = self._date_chip.mapToGlobal(QPoint(0, self._date_chip.height() + 6))
        menu.move(pos)
        menu.show()

    def _show_export_menu(self):
        menu = FilterMenu(self)
        menu.setMinimumWidth(230)

        handlers = [
            lambda: self._export_results("xlsx"),
            lambda: self._export_results("docx"),
            lambda: self._export_results("txt"),
            lambda: self._export_results("sqlite"),
            self._copy_all_emails_in_view,
            self._export_no_email_sites,
        ]

        menu.add_item(tr("results.export.excel", self._language), 0)
        menu.add_item(tr("results.export.word", self._language), 1)
        menu.add_item(tr("results.export.txt", self._language), 2)
        menu.add_item(tr("results.export.db", self._language), 3)
        menu.add_divider()
        menu.add_item(tr("results.menu.copy_emails", self._language), 4)
        menu.add_divider()
        menu.add_item(tr("results.export.no_email", self._language), 5)

        menu.itemSelected.connect(
            lambda _text, idx: handlers[idx]() if 0 <= idx < len(handlers) else None
        )

        menu.adjustSize()
        pos = self._btn_export.mapToGlobal(QPoint(0, self._btn_export.height() + 6))
        win = self.window()
        if win is not None:
            max_x = win.frameGeometry().right() - menu.width() - 16
            if pos.x() > max_x:
                pos.setX(max(win.frameGeometry().left() + 16, max_x))
        menu.move(pos)
        menu.show()

    def _handle_import(self):
        from src.ui.components import GlassMenu
        menu = GlassMenu(parent=self._btn_import)
        
        a1 = Action(FluentIcon.COPY, "From Clipboard")
        a1.triggered.connect(self._import_from_clipboard)
        menu.addAction(a1)
        
        a2 = Action(FluentIcon.DOCUMENT, "From File...")
        a2.triggered.connect(self._import_from_file)
        menu.addAction(a2)
        
        pos = self._btn_import.mapToGlobal(self._btn_import.rect().bottomLeft())
        menu.exec(pos)

    def _import_from_clipboard(self):
        text = QGuiApplication.clipboard().text()
        self._start_import(text=text)

    def _import_from_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import Data", "", "Data Files (*.txt *.csv *.xlsx *.docx)")
        if path:
            self._start_import(path=Path(path))

    def _start_import(self, path: Optional[Path] = None, text: str = ""):
        from ..core.config import get_memory_db_path
        from ..utils.db_worker import run_in_thread

        def read_and_save():
            if path and path.suffix.lower() in {".xlsx", ".xls", ".csv"}:
                records = self._export.import_spreadsheet(str(path))
            else:
                content = self._read_text_file(path) if path else text
                records = self._parse_text_records(content)
            self._export.save_records_to_db(records, str(get_memory_db_path()))
            # Match the normalized rows stored in SQLite, including their stable IDs.
            for record in records:
                record.normalize()
            return records

        self._btn_import.setEnabled(False)
        run_in_thread(read_and_save, on_result=self._on_imported,
                      on_error=self._on_import_error,
                      on_finished=lambda: self._btn_import.setEnabled(True))

    @staticmethod
    def _read_text_file(path: Path) -> str:
        if path.suffix.lower() != ".docx":
            return path.read_text(encoding="utf-8-sig", errors="replace")
        import zipfile
        import xml.etree.ElementTree as ET
        with zipfile.ZipFile(path) as document:
            root = ET.fromstring(document.read("word/document.xml"))
        ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
        return "\n".join(" ".join(t.text or "" for t in paragraph.iter(ns + "t"))
                         for paragraph in root.iter(ns + "p"))

    def _on_imported(self, records: list[LeadRecord]):
        if not records:
            ToastNotification.warning("No Data", "No valid records found.", duration=3000, parent=self)
            return
        self._model.add_records(records)
        self._update_count_label()
        event_bus.emit(event_bus.DB_UPDATED, records=[])
        ToastNotification.success("Import Successful", f"Imported {len(records)} leads.", duration=3000, parent=self)

    def _on_import_error(self, traceback: str):
        logger.error("Import failed: %s", traceback)
        ToastNotification.error("Import Failed", traceback.splitlines()[-1], duration=4000, parent=self)

    @staticmethod
    def _parse_text_records(text: str) -> list[LeadRecord]:
        from ..core.models import SourceType
        lines = text.splitlines()
        new_records = []
        for line in lines:
            line = line.strip()
            if not line: continue
            
            if "|" in line: parts = [p.strip() for p in line.split("|")]
            elif "\t" in line: parts = [p.strip() for p in line.split("\t")]
            elif "," in line:
                import csv as _csv
                try:
                    parts = [p.strip() for p in next(_csv.reader([line]))]
                except Exception:
                    parts = [p.strip() for p in line.split(",")]
            else: parts = [line]

            email = ""
            phone = ""
            company = ""
            for p in parts:
                if "@" in p and "." in p and not email:
                    m = re.search(r"([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", p)
                    if m: email = m.group(1).lower()
                elif re.search(r"^\+?[0-9\s()./\-]{8,}$", p) and not phone:
                    phone = p
                elif len(p) > 2 and not company and "http" not in p and p != email and p != phone:
                    company = p
                    
            if not email and not phone:
                em_m = re.search(r"([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})", line)
                ph_m = re.search(r"(\+?[0-9][\d\s()\-./]{7,})", line)
                if em_m: email = em_m.group(1).lower()
                if ph_m: phone = ph_m.group(1).strip()
                
            if email or phone:
                from ..core.config import config_manager
                settings = config_manager.settings
                record = LeadRecord(
                    source_type=SourceType.MANUAL,
                    search_query=settings.last_search_city if settings.last_search_city else "Imported",
                    country=settings.last_search_country if settings.last_search_country else "Import",
                    company_name=company[:200] if company else "Imported Lead",
                    email=email if email else None,
                    phone=phone if phone else None,
                    scraped_at=time.time()
                )
                new_records.append(record)
        return new_records

    def _clear_selection(self) -> None:
        self._table.clearSelection()
        self._table.setCurrentIndex(QModelIndex())
        self._show_placeholder_state()

    def _connect_events(self):
        from .event_bridge import event_bridge
        event_bridge.job_started.connect(self._on_job_started)
        event_bridge.job_result.connect(self._on_job_result)
        event_bridge.job_progress.connect(self._on_job_progress)
        event_bridge.job_completed.connect(self._on_job_completed)
        event_bridge.job_failed.connect(self._on_job_failed)
        event_bridge.job_cancelled.connect(self._on_job_cancelled)
        event_bridge.export_completed.connect(self._on_export_completed)
        event_bridge.export_failed.connect(self._on_export_failed)

    def _on_job_result(self, record=None, count=0, **kw):
        if record is not None:
            self._record_queue.put(record)
            self._schedule_drain()

    def _drain_queue(self):
        batch = []
        while len(batch) < 250:
            try:
                record = self._record_queue.get_nowait()
            except queue.Empty:
                break
            if isinstance(record, dict):
                try:
                    record = LeadRecord.from_dict(record)
                except (ValueError, TypeError):
                    logger.exception("Invalid queued result")
                    continue
            batch.append(record)

        if batch:
            self._model.add_records(batch)
            self._update_count_label()

        while not self._ui_event_queue.empty():
            try:
                event_name, payload = self._ui_event_queue.get_nowait()
            except queue.Empty:
                break
            self._dispatch_ui_event(event_name, payload)

        if not self._record_queue.empty():
            self._schedule_drain()

    def _schedule_drain(self):
        if not self._drain_timer.isActive():
            self._drain_timer.start()

    def _queue_ui_event(self, name, payload=()):
        self._ui_event_queue.put((name, payload))
        self._schedule_drain()

    def _dispatch_ui_event(self, event_name: str, payload: tuple):
        if event_name == "job_started":
            self._ui_job_started()
        elif event_name == "job_progress":
            found, emails, pct = payload
            self._ui_update_progress(found, emails, pct)
        elif event_name == "job_completed":
            self._ui_job_completed()
        elif event_name == "job_failed":
            self._ui_job_failed()
        elif event_name == "job_cancelled":
            self._ui_job_cancelled()
        elif event_name == "export_done":
            fmt, path, count = payload
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.success(tr("results.export.complete", self._language), tr("results.export.complete.body", self._language).format(count=count), duration=4000, parent=self)
        elif event_name == "export_failed":
            fmt, error = payload
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.error(tr("dashboard.activity.export_failed", self._language).format(fmt=fmt.upper()), error, duration=6000, parent=self)

    def _apply_text_filter(self, text: str):
        self._proxy.setFilterFixedString(text.strip())
        self._update_count_label()

    def _apply_source_filter(self, index: int, name: str):
        self._proxy.set_source_filter(index)
        self._source_chip.setText(name.upper())
        self._source_chip.set_active(index > 0)
        self._update_count_label()

    def _apply_status_filter(self, index: int, name: str):
        self._proxy.set_status_filter(index)
        self._status_chip.setText(name.upper())
        self._status_chip.set_active(index > 0)
        self._update_count_label()

    def _apply_city_filter(self, city: str):
        self._proxy.set_city_filter(city)
        self._city_chip.setText(city.upper())
        self._city_chip.set_active(city != self._proxy._all_cities)
        self._update_count_label()

    def _apply_date_filter(self, index: int, name: str):
        self._proxy.set_date_filter(index)
        self._date_chip.setText(name.upper())
        self._date_chip.set_active(index > 0)
        self._update_count_label()

    def _reset_filters(self):
        with QSignalBlocker(self._search_box):
            self._search_box.clear()
        self._proxy.reset_filters()
        for chip, key in ((self._source_chip, "results.all_sources"),
                         (self._status_chip, "results.filter.all_statuses"),
                         (self._city_chip, "results.filter.all_cities"),
                         (self._date_chip, "results.filter.all_time")):
            chip.setText(tr(key, self._language).upper())
            chip.set_active(False)
        self._update_count_label()
        self._search_box.setFocus()

    def _update_count_label(self):
        filtered = bool(self._search_box.text().strip() or self._proxy._source_filter or
                        self._proxy._status_filter or self._proxy._date_filter or
                        self._proxy._postal_code_filter or self._proxy._city_filter != self._proxy._all_cities)
        total = self._model.rowCount()
        self._stat_leads.setText(f"{self._proxy.rowCount():,} / {total:,}" if filtered else f"{total:,}")
        self._reset_filters_btn.setEnabled(filtered)
        self._reset_filters_btn.setIcon(FluentIcon.SYNC.icon(color=Theme.ACCENT_ACTIVE_TEXT if filtered else Theme.TEXT_TERTIARY))
        self._stat_emails.setText(f"{self._model.email_count:,}")
        self._stat_phones.setText(f"{self._model.phone_count:,}")
        if hasattr(self, "_table_stack"):
            visible = self._proxy.rowCount()
            self._table_stack.setCurrentWidget(self._table if visible > 0 else self._table_empty)

    def _on_row_selected(self, current, previous):
        if not current.isValid():
            self._show_placeholder_state()
            return
        source_row = self._proxy.mapToSource(current).row()
        record = self._model.get_record(source_row)
        if record:
            self._show_record_state(record)

    def _on_context_menu(self, pos: QPoint):
        index = self._table.indexAt(pos)
        if not index.isValid():
            return
            
        source_row = self._proxy.mapToSource(index).row()
        record = self._model.get_record(source_row)
        if not record:
            return

        from src.ui.components import GlassMenu
        menu = GlassMenu(parent=self)
        
        selected_indexes = self._table.selectionModel().selectedRows()
        
        # Copy Clicked Cell Value
        cell_data = self._table.model().data(index)
        if cell_data and str(cell_data) != "—":
            copy_cell_action = Action(FluentIcon.COPY, tr("results.menu.copy_cell", self._language), self)
            copy_cell_action.triggered.connect(lambda: QGuiApplication.clipboard().setText(str(cell_data)))
            menu.addAction(copy_cell_action)

        # Copy Selected Records Data
        if len(selected_indexes) >= 1:
            copy_sel_action = Action(FluentIcon.COPY, tr("results.menu.copy_selected_rows", self._language).format(count=len(selected_indexes)), self)
            copy_sel_action.triggered.connect(self._copy_selected_records)
            menu.addAction(copy_sel_action)

        menu.addSeparator()

        # Remove Selection
        if selected_indexes:
            remove_sel_action = Action(FluentIcon.DELETE, tr("results.menu.remove_selection", self._language).format(count=len(selected_indexes)), self)
            remove_sel_action.triggered.connect(self._remove_selection)
            menu.addAction(remove_sel_action)

        # Remove All
        if self._model.rowCount() > 0:
            remove_all_action = Action(FluentIcon.DELETE, tr("results.menu.remove_all", self._language), self)
            remove_all_action.triggered.connect(self._confirm_clear_list)
            menu.addAction(remove_all_action)
            
        menu.addSeparator()
        
        # Copy All Emails in View
        copy_all_action = Action(FluentIcon.MAIL, tr("results.menu.copy_all_emails", self._language), self)
        copy_all_action.triggered.connect(self._copy_all_emails_in_view)
        menu.addAction(copy_all_action)
        
        menu.exec(QCursor.pos())

    def _copy_selected_records(self):
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            return
        lines = []
        for index in selected:
            source_row = self._proxy.mapToSource(index).row()
            record = self._model.get_record(source_row)
            if record:
                fields = [
                    record.company_name or "",
                    record.job_title or record.category or "",
                    record.email or "",
                    str(record.publication_date) if record.publication_date else "",
                ]
                lines.append(" | ".join(filter(bool, fields)))
        if lines:
            QGuiApplication.clipboard().setText("\n".join(lines))
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.success(tr("results.copied", self._language), tr("results.copied.body", self._language).format(count=len(lines)), duration=3000, parent=self)

    def _remove_selection(self):
        selected = self._table.selectionModel().selectedRows()
        if not selected:
            return
        source_rows = sorted([self._proxy.mapToSource(i).row() for i in selected], reverse=True)
        
        # Get IDs to remove from database before removing from model
        records_to_remove = [self._model.get_record(row) for row in source_rows]
        ids_to_remove = [r.id for r in records_to_remove if r and r.id]
        
        # Remove from UI model
        self._model.remove_records_by_indices(source_rows)
        self._clear_selection()
        self._update_count_label()
        
        # Remove from SQLite database
        if ids_to_remove:
            try:
                import sqlite3
                from ..core.config import get_memory_db_path
                from ..core.events import EventBus, event_bus
                
                conn = sqlite3.connect(get_memory_db_path(), timeout=10.0)
                placeholders = ",".join(["?"] * len(ids_to_remove))
                conn.execute(f"DELETE FROM leads WHERE id IN ({placeholders})", ids_to_remove)
                conn.commit()
                conn.close()
                event_bus.emit(EventBus.DB_UPDATED, records=[])
            except Exception as e:
                print(f"[ResultsPage] Failed to delete records from DB: {e}")

    def _remove_all_records(self):
        self._model.clear_records()
        self._clear_selection()
        self._update_count_label()
        
        # Clear orchestrator memory
        from ..services.orchestrator import orchestrator
        orchestrator.clear_app_memory()
        
        # Remove all from SQLite database
        try:
            import sqlite3
            from ..core.config import get_memory_db_path
            from ..core.events import EventBus, event_bus
            
            conn = sqlite3.connect(get_memory_db_path(), timeout=10.0)
            conn.execute("DELETE FROM leads")
            conn.commit()
            conn.close()
            event_bus.emit(EventBus.DB_UPDATED, records=[])
        except Exception as e:
            print(f"[ResultsPage] Failed to delete all records from DB: {e}")

    def _copy_all_emails_in_view(self):
        records = self._get_visible_records()
        emails = [r.email for r in records if r.email]
        if emails:
            QGuiApplication.clipboard().setText("\n".join(emails))
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.success(tr("results.copied", self._language), tr("results.copied.body", self._language).format(count=len(emails)), duration=3000, parent=self)

    def _on_job_started(self, *args, **kw):
        self._queue_ui_event("job_started")

    def _on_job_progress(self, data: dict):
        total_found = data.get("total_found", 0)
        total_emails = data.get("total_emails", 0)
        completion = data.get("completion", 0.0)
        self._queue_ui_event("job_progress", (int(total_found), int(total_emails), int(completion * 100)))

    def _on_job_completed(self, *args, **kw):
        self._queue_ui_event("job_completed")

    def _on_job_failed(self, *args, **kw):
        self._queue_ui_event("job_failed")

    def _on_job_cancelled(self, *args, **kw):
        self._queue_ui_event("job_cancelled")

    def _on_export_completed(self, format="", path="", count=0, **kw):
        self._queue_ui_event("export_done", (str(format), str(path), int(count)))

    def _on_export_failed(self, format="", error="", **kw):
        self._queue_ui_event("export_failed", (str(format), str(error)))

    def _ui_job_started(self):
        self._job_start_time = time.monotonic()
        self._progress_strip.show()
        self._update_badge("RUNNING", "#38BDF8", "#0EA5E9")
        self._progress_label.setText(tr("results.progress.searching", self._language))
        self._progress_bar.setValue(0)
        self._update_count_label()

    def _ui_update_progress(self, found: int, emails: int, pct: int):
        elapsed = time.monotonic() - self._job_start_time
        elapsed_str = self._format_elapsed(elapsed)
        self._progress_bar.setValue(pct)
        self._progress_label.setText(tr("results.progress.found", self._language).format(found=found, emails=emails, elapsed=elapsed_str))

    def _ui_job_completed(self):
        elapsed = time.monotonic() - self._job_start_time
        elapsed_str = self._format_elapsed(elapsed)
        from ..services.orchestrator import orchestrator
        job = orchestrator.current_job
        total = job.total_found if job else self._model.rowCount()
        email_count = job.total_emails if job else sum(1 for r in self._model.get_all_records() if r.email)
        
        self._update_badge("COMPLETED", "#10B981", "#059669")
        self._progress_label.setText(tr("results.progress.completed", self._language).format(total=total, emails=email_count, elapsed=elapsed_str))
        self._progress_bar.setValue(100)
        self._update_count_label()

    def _ui_job_failed(self):
        self._update_badge("FAILED", "#EF4444", "#B91C1C")
        self._progress_label.setText(tr("results.progress.failed", self._language))

    def _ui_job_cancelled(self):
        self._update_badge("STOPPED", "#F59E0B", "#D97706")
        elapsed = time.monotonic() - self._job_start_time
        self._progress_label.setText(tr("results.progress.cancelled", self._language).format(elapsed=self._format_elapsed(elapsed)))

    def _update_badge(self, text, color, bg):
        self._badge.setText(text)
        self._badge.setStyleSheet(f"InfoBadge {{ color: {color}; background-color: {bg}; border: none; font-weight: bold; padding: 2px 8px; border-radius: 4px; }}")

    @staticmethod
    def _format_elapsed(seconds: float) -> str:
        minutes, secs = divmod(int(seconds), 60)
        if minutes > 0:
            return f"{minutes}m {secs:02d}s"
        return f"{secs}s"

    def _export_results(self, fmt: str):
        records = self._get_visible_records()
        self._perform_export(records, fmt)

    def _export_no_email_sites(self):
        # Filter for leads with a website but NO email
        records = [r for r in self._get_visible_records() if not r.email and r.website]
        if not records:
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.warning(tr("results.export.no_targets", self._language), tr("results.export.no_targets.body", self._language), duration=3000, parent=self)
            return
        self._perform_export(records, "xlsx", prefix="Manual_Check")

    def _perform_export(self, records: list[LeadRecord], fmt: str, prefix: str = ""):
        if not records:
            from src.ui.toast_system import ToastNotification as InfoBar
            ToastNotification.warning(tr("results.export.no_data", self._language), tr("results.export.no_data.body", self._language), duration=2000, parent=self)
            return

        ext_map = {"xlsx": "Excel Files (*.xlsx)", "docx": "Word Files (*.docx)", "txt": "Text Files (*.txt)", "sqlite": "SQLite Database (*.db)"}
        ext_ext = {"xlsx": ".xlsx", "docx": ".docx", "txt": ".txt", "sqlite": ".db"}
        export_dir = get_projects_dir() if fmt == "sqlite" else get_exports_dir()
        suggested = self._suggested_export_path(fmt, export_dir, ext_ext[fmt], records, prefix)
        path, _ = QFileDialog.getSaveFileName(self, tr("results.export.as", self._language).format(fmt=fmt.upper()), suggested, ext_map[fmt])
        if not path:
            return

        if fmt == "xlsx":
            config_manager.update(last_xlsx_export_path=path)

        from ..services.orchestrator import orchestrator
        orchestrator.export_results(records, fmt, path)

    def _suggested_export_path(self, fmt: str, export_dir, extension: str, records: list[LeadRecord], prefix: str = "") -> str:
        if fmt == "xlsx":
            last_path = (config_manager.settings.last_xlsx_export_path or "").strip()
            if last_path:
                last_file = Path(last_path)
                last_dir = last_file.parent if last_file.suffix else last_file
                if last_dir.exists():
                    return str(last_dir / self._build_contextual_export_filename(extension, records, prefix))

        if fmt != "sqlite":
            return str(export_dir / self._build_contextual_export_filename(extension, records, prefix))

        return str(export_dir / self._export.generate_filename("project", extension.lstrip(".")))

    def _build_contextual_export_filename(self, extension: str, records: list[LeadRecord], prefix: str = "") -> str:
        job_part = (config_manager.settings.last_search_job_title or "").strip() or "search"
        city_part = (config_manager.settings.last_search_city or "").strip() or "all-cities"
        date_part = datetime.now().strftime("%Y-%m-%d")

        first = records[0] if records else None
        if first:
            search_query = (first.search_query or "").strip()
            city = (first.city or "").strip()
            if search_query:
                job_part = search_query.split(",")[0].strip() or job_part
            elif first.job_title:
                job_part = first.job_title.strip()
            elif first.company_name:
                job_part = first.company_name.strip()

            if city:
                city_part = city

        job_part = self._sanitize_filename_part(job_part)
        city_part = self._sanitize_filename_part(city_part)
        base = f"{job_part}, {city_part}, {date_part}"
        if prefix:
            base = f"{prefix}_{base}"
        return f"{base}{extension}"

    @staticmethod
    def _sanitize_filename_part(value: str) -> str:
        value = re.sub(r'[<>:"/\\\\|?*]+', " ", value)
        value = re.sub(r"\s+", " ", value).strip(" .")
        return value or "search"

    def _get_visible_records(self) -> list[LeadRecord]:
        records: list[LeadRecord] = []
        for proxy_row in range(self._proxy.rowCount()):
            src_row = self._proxy.mapToSource(self._proxy.index(proxy_row, 0)).row()
            record = self._model.get_record(src_row)
            if record:
                records.append(record)
        return records

    def header_action_widgets(self) -> list[QWidget]:
        return []

    def load_records(self, records: list[LeadRecord]) -> None:
        self._model.set_records(records)
        self._update_count_label()
        if self._model.rowCount() > 0:
            self._columns_auto_resized = True
        self._show_placeholder_state()

    def _show_placeholder_state(self) -> None:
        self._detail_panel.show_placeholder()
        self._detail_panel.hide()

    def _show_record_state(self, record: LeadRecord) -> None:
        self._detail_panel.show()
        self._detail_panel.show_record(record)

    def _push_emails_to_sender(self):
        """Extract all emails from the visible records and emit them."""
        records = self._get_visible_records()
        emails = [r.email for r in records if r.email]
        if emails:
            self.send_emails_to_sender.emit(emails)

    def _confirm_clear_list(self):
        from .components import ZugzwangDialog
        msg = ZugzwangDialog(
            tr("results.clear.title", self._language),
            tr("results.clear.body", self._language),
            self,
            destructive=True
        )
        if msg.exec():
            self._remove_all_records()

# 1.5.3
