"""Searchable coverage of German cities for the selected source."""
from PySide6.QtCore import QAbstractListModel, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFontMetrics, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QAbstractItemView, QFrame, QHBoxLayout, QLabel, QLineEdit,
    QSizePolicy, QListView, QToolButton, QVBoxLayout,
)

from .components import MacComboBox
from .theme import Theme
from ..core.i18n import tr
from ..core.locations import ALL_CITIES, GERMAN_CITIES_BY_STATE


def city_keys(text):
    text = text.strip().casefold()
    return (text.replace("ä", "a").replace("ö", "o").replace("ü", "u"),
            text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue"))


class CityCoverageModel(QAbstractListModel):
    def __init__(self, language, font, parent):
        super().__init__(parent)
        self.labels = [tr(key, language) for key in ("coverage.pending", "coverage.done", "coverage.active")]
        self.cities = [(city, state, city_keys(city), city_keys(state))
                       for state, cities in sorted(GERMAN_CITIES_BY_STATE.items()) for city in sorted(cities)]
        metrics = QFontMetrics(font)
        self.pill_sizes = {city: QSize(min(300, metrics.horizontalAdvance(city) + 52), 30)
                           for city in ALL_CITIES}
        self.rows = self.cities
        self.covered = set()
        self.active = set()
        self.preview = False

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == Qt.SizeHintRole:
            return QSize(80, 30) if self.preview else self.pill_sizes[self.rows[index.row()][0]]
        if self.preview:
            return "••••" if role == Qt.DisplayRole else None
        city, state, keys, _ = self.rows[index.row()]
        status = 2 if self.active.intersection(keys) else int(bool(self.covered.intersection(keys)))
        if role == Qt.DisplayRole:
            return ("", "✓  ", "●  ")[status] + city
        if role in (Qt.AccessibleTextRole, Qt.ToolTipRole):
            return f"{city} · {state} · {self.labels[status]}"
        if role == Qt.ForegroundRole:
            return QColor((Theme.TEXT_SECONDARY, Theme.SUCCESS, Theme.ACCENT_ACTIVE_TEXT)[status])
        return None

    def filter(self, text, state):
        parts = city_keys(text)
        self.beginResetModel()
        if self.preview:
            self.rows = self.cities[:5]
        elif text.strip() or state:
            self.rows = [row for row in self.cities if (not state or state == row[1]) and
                         (not text.strip() or any(part in key for part in parts for key in (*row[2], *row[3])))]
        else:
            self.rows = self.cities
        self.endResetModel()

    def refresh_status(self):
        if self.rows:
            self.dataChanged.emit(self.index(0, 0), self.index(len(self.rows) - 1, 0),
                                  [Qt.DisplayRole, Qt.ForegroundRole, Qt.ToolTipRole, Qt.AccessibleTextRole])


class CoverageTrackerPanel(QFrame):
    city_clicked = Signal(str)
    expanded_changed = Signal(bool)

    def __init__(self, language, parent=None):
        super().__init__(parent)
        self._language = language
        self.setObjectName("CityCoverage")
        Theme.bind(self, lambda: f"""
            QFrame#CityCoverage {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 10px; }}
            QToolButton {{ background: transparent; border: 1px solid transparent; border-radius: 5px;
                          color: {Theme.TEXT_SECONDARY}; padding: 4px; font-size: 11px; font-weight: 700; letter-spacing: 1px; }}
            QToolButton:hover {{ background: {Theme.BG_SURFACE_2}; color: {Theme.TEXT_PRIMARY}; }}
            QToolButton:focus, QLineEdit:focus {{ border: 1px solid {Theme.ACCENT_PRIMARY}; }}
            QLineEdit, QComboBox {{ background: {Theme.BG_INPUT}; color: {Theme.TEXT_PRIMARY}; border: 1px solid {Theme.BORDER_STRONG};
                                   border-radius: 6px; padding: 4px 8px; font-size: 12px; }}
            QListView#CoverageCities {{ background: transparent; border: 1px solid transparent; outline: 0; }}
            QListView#CoverageCities::item {{ background: transparent; border: 1px solid {Theme.BORDER_LIGHT};
                                             border-radius: 12px; margin: 2px 3px; padding: 2px 8px; }}
            QListView#CoverageCities::item:hover {{ background: {Theme.BG_SURFACE_2}; border-color: {Theme.BORDER_STRONG}; }}
            QListView#CoverageCities::item:selected {{ background: {Theme.ACCENT_SOFT}; border-color: {Theme.ACCENT_BORDER}; color: {Theme.ACCENT_ACTIVE_TEXT}; }}
        """)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(4)
        header = QHBoxLayout()
        self._toggle = QToolButton()
        self._toggle.setCheckable(True)
        self._toggle.setChecked(True)
        self._toggle.setText(tr("coverage.title", language).upper())
        self._toggle.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
        self._toggle.setCursor(Qt.PointingHandCursor)
        header.addWidget(self._toggle)
        self._summary_label = QLabel()
        Theme.bind(self._summary_label, lambda: f"color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        header.addWidget(self._summary_label)
        header.addStretch()
        self._regions = MacComboBox()
        self._regions.addItem(tr("coverage.all_states", language), "")
        for state in sorted(GERMAN_CITIES_BY_STATE):
            self._regions.addItem(state, state)
        self._regions.setAccessibleName(tr("coverage.state", language))
        header.addWidget(self._regions)
        self._search_box = QLineEdit()
        self._search_box.setPlaceholderText(tr("coverage.search.placeholder", language))
        self._search_box.setAccessibleName(self._search_box.placeholderText())
        self._search_box.setClearButtonEnabled(True)
        self._search_box.setFixedHeight(34)
        self._search_box.setFixedWidth(218)
        header.addWidget(self._search_box)
        layout.addLayout(header)

        self._cities = QListView()
        self._cities.setAttribute(Qt.WA_MacShowFocusRect, False)
        self._cities.ensurePolished()
        self.model = CityCoverageModel(language, self._cities.font(), self)
        self._cities.setObjectName("CoverageCities")
        self._cities.setModel(self.model)
        self._cities.setAccessibleName(self._toggle.text())
        self._cities.setFlow(QListView.LeftToRight)
        self._cities.setWrapping(True)
        self._cities.setResizeMode(QListView.Adjust)
        self._cities.setMovement(QListView.Static)
        self._cities.setLayoutMode(QListView.Batched)
        self._cities.setBatchSize(256)
        self._cities.setSelectionMode(QAbstractItemView.SingleSelection)
        self._cities.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self._cities.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self._cities.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
        self._cities.clicked.connect(self._pick)
        for key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            shortcut = QShortcut(QKeySequence(key), self._cities, context=Qt.WidgetShortcut)
            shortcut.activated.connect(lambda: self._pick(self._cities.currentIndex()))
        layout.addWidget(self._cities)
        self._empty = QLabel(tr("coverage.no_matches", language))
        self._empty.setAlignment(Qt.AlignCenter)
        layout.addWidget(self._empty)
        self._toggle.toggled.connect(self._update_view)
        self._toggle.toggled.connect(self.expanded_changed)
        self._search_box.textChanged.connect(self._filter)
        self._regions.currentIndexChanged.connect(self._filter)
        self.set_covered_cities(set())
        self._update_view()

    def _pick(self, index):
        if index.isValid() and self.isEnabled() and not self.model.preview:
            self.city_clicked.emit(self.model.rows[index.row()][0])

    def _filter(self):
        self.model.filter(self._search_box.text(), self._regions.currentData())
        self._update_view()

    def is_expanded(self):
        return self._toggle.isChecked()

    def _update_view(self):
        expanded = self._toggle.isChecked()
        self._toggle.setArrowType(Qt.DownArrow if expanded else
                                  (Qt.LeftArrow if self.layoutDirection() == Qt.RightToLeft else Qt.RightArrow))
        self._cities.setVisible(expanded and bool(self.model.rows))
        self._empty.setVisible(expanded and not self.model.rows)
        self._search_box.setVisible(expanded)
        self._regions.setVisible(expanded)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding if expanded else QSizePolicy.Fixed)
        self.setMinimumHeight(130 if expanded else 0)
        self.setMaximumHeight(16777215 if expanded else self.sizeHint().height())

    def reload_full_coverage(self, preview_mode=False):
        self.model.preview = preview_mode
        if preview_mode:
            self._toggle.setChecked(True)
        self._filter()

    def set_active_city(self, city):
        self.model.active = set(city_keys(city)) if city else set()
        self.model.refresh_status()
        if city and not self.model.preview:
            for row, item in enumerate(self.model.rows):
                if self.model.active.intersection(item[2]):
                    self._cities.scrollTo(self.model.index(row, 0))
                    break

    def set_covered_cities(self, covered_cities):
        self.model.covered = set(covered_cities)
        count = len({city for city, _, keys, _ in self.model.cities if self.model.covered.intersection(keys)})
        self._summary_label.setText(tr("coverage.summary", self._language).format(covered=count, total=len(ALL_CITIES)))
        self.model.refresh_status()

# 1.5.3
