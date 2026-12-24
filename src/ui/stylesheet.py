"""
ZUGZWANG - Global Stylesheet
Unified Light & Dark stylesheet built dynamically from Theme tokens
(Deep Navy + Clean White + Cobalt Blue).
"""

from __future__ import annotations

from .icons import stylesheet_icon_url
from .theme import Theme

_CHEVRON_DOWN = stylesheet_icon_url("chevron-down.svg")
_CHEVRON_UP = stylesheet_icon_url("chevron-up.svg")


def get_app_stylesheet() -> str:
    """Build the full application QSS from the active Theme Light/Dark tokens."""
    return f"""
* {{
    font-family: "PT Root UI", "-apple-system", "SF Pro Text", "Segoe UI", sans-serif;
    color: {Theme.TEXT_PRIMARY};
    outline: none;
}}

QLabel,
BodyLabel,
CaptionLabel,
StrongBodyLabel,
SubtitleLabel,
TitleLabel {{
    background: transparent;
    border: none;
}}

QApplication,
QMainWindow,
#WindowCanvas {{
    background: {Theme.BG_OBSIDIAN};
}}

QWidget {{
    background: transparent;
}}

#dashboardPage QScrollBar:vertical,
#dashboardPage QScrollBar:horizontal {{
    width: 0px;
    height: 0px;
    background: transparent;
}}

#dashboardPage QScrollBar::handle:vertical,
#dashboardPage QScrollBar::handle:horizontal {{
    background: transparent;
}}

#SectionDivider {{
    background-color: {Theme.BORDER_LIGHT};
    max-height: 1px;
    min-height: 1px;
    margin: 0 8px;
}}

/* Cards & Section Containers */
#Card,
QFrame#DashboardMetricCard,
QFrame#DashboardTableCard,
QFrame#DashboardSideCard,
QFrame#SectionCard,
QWidget#SectionCard,
ElevatedCardWidget,
SimpleCardWidget,
QFrame#GlassCard {{
    background: {Theme.BG_ZINC};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: {Theme.RADIUS_CARD}px;
}}

#CardTitle {{
    font-size: 11px;
    font-weight: 700;
    color: {Theme.TEXT_SECONDARY};
    text-transform: uppercase;
    letter-spacing: 1.4px;
}}

#CardValue {{
    font-size: 28px;
    font-weight: 700;
    color: {Theme.TEXT_PRIMARY};
}}

#CardSub {{
    font-size: 12px;
    color: {Theme.TEXT_SECONDARY};
}}

#PageHeader {{
    font-size: 24px;
    font-weight: 700;
    color: {Theme.TEXT_PRIMARY};
    letter-spacing: -0.4px;
}}

#PageSubtitle {{
    font-size: 12.5px;
    font-weight: 500;
    color: {Theme.TEXT_SECONDARY};
}}

QLabel#FieldLabel {{
    font-size: 12px;
    font-weight: 600;
    color: {Theme.TEXT_SECONDARY};
    margin-bottom: 4px;
}}

QLabel#SectionCardTitle {{
    font-size: 15.5px;
    font-weight: 700;
    color: {Theme.TEXT_PRIMARY};
}}

QLabel#SectionCardSubtitle {{
    font-size: 12px;
    color: {Theme.TEXT_SECONDARY};
}}

/* Empty State */
QFrame#EmptyState {{
    background: {Theme.BG_ZINC};
    border: 1px dashed {Theme.BORDER_STRONG};
    border-radius: 16px;
}}

QLabel#EmptyStateIcon {{
    font-size: 36px;
    color: {Theme.TEXT_TERTIARY};
}}

QLabel#EmptyStateTitle {{
    font-size: 16px;
    font-weight: 700;
    color: {Theme.TEXT_PRIMARY};
}}

QLabel#EmptyStateBody {{
    font-size: 13px;
    color: {Theme.TEXT_SECONDARY};
}}

/* Workspace / Dashboard Rows */
QFrame#WorkspaceItem {{
    background: transparent;
    border: 1px solid transparent;
    border-radius: 12px;
}}

QFrame#WorkspaceItem:hover {{
    background: {Theme.BG_HOVER_LIGHT};
    border-color: {Theme.BORDER_LIGHT};
}}

QFrame#WorkspaceItem[active="true"] {{
    background: {Theme.ACCENT_SOFT};
    border-color: {Theme.ACCENT_BORDER};
}}

QLabel#WorkspaceItemTitle {{
    font-size: 13px;
    font-weight: 700;
    color: {Theme.TEXT_PRIMARY};
}}

QLabel#WorkspaceItemMeta,
QLabel#WorkspaceItemPreview {{
    font-size: 11.5px;
    color: {Theme.TEXT_SECONDARY};
}}

QLabel#WorkspaceItemBadge {{
    background: {Theme.BG_SURFACE_2};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: 999px;
    padding: 3px 8px;
    font-size: 9.5px;
    font-weight: 700;
    color: {Theme.TEXT_SECONDARY};
}}

QFrame#DashboardJobRow {{
    background: transparent;
    border: none;
}}

/* Step Badges & Semantic Status Badges */
QFrame#StepBadge {{
    background: {Theme.BG_SURFACE_2};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: 14px;
}}

QLabel#StepBadgeLabel {{
    color: {Theme.TEXT_PRIMARY};
    font-size: 13px;
    font-weight: 700;
}}

QLabel#BadgeInfo {{
    background: {Theme.ACCENT_SOFT};
    color: {Theme.ACCENT_ACTIVE_TEXT};
    border: 1px solid {Theme.ACCENT_BORDER};
    padding: 3px 12px;
    border-radius: 11px;
    font-size: 10.5px;
    font-weight: 700;
}}

QLabel#BadgeSuccess {{
    background: {Theme.SUCCESS_SOFT_HEX};
    color: {Theme.SUCCESS};
    border: 1px solid {Theme.SUCCESS_BORDER};
    padding: 3px 12px;
    border-radius: 11px;
    font-size: 10.5px;
    font-weight: 700;
}}

QLabel#BadgeWarning {{
    background: {Theme.WARNING_SOFT};
    color: {Theme.WARNING};
    border: 1px solid {Theme.WARNING};
    padding: 3px 12px;
    border-radius: 11px;
    font-size: 10.5px;
    font-weight: 700;
}}

QLabel#BadgeError {{
    background: {Theme.DANGER_SOFT};
    color: {Theme.DANGER_TEXT};
    border: 1px solid {Theme.DANGER_BORDER};
    padding: 3px 12px;
    border-radius: 11px;
    font-size: 10.5px;
    font-weight: 700;
}}

/* Menus */
QMenu {{
    background: {Theme.BG_ZINC};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: 12px;
    padding: 6px;
}}

QMenu::item {{
    padding: 8px 14px;
    border-radius: 8px;
    color: {Theme.TEXT_PRIMARY};
}}

QMenu::item:selected {{
    background: {Theme.BG_SURFACE_2};
    color: {Theme.TEXT_PRIMARY};
}}

/* Inputs */
QLineEdit,
QComboBox,
QSpinBox,
QDoubleSpinBox,
QTextEdit,
QPlainTextEdit,
QTextBrowser {{
    background: {Theme.BG_INPUT};
    border: 1px solid {Theme.BORDER_STRONG};
    border-radius: 8px;
    color: {Theme.TEXT_PRIMARY};
    selection-background-color: {Theme.ACCENT_SOFT};
    selection-color: {Theme.TEXT_PRIMARY};
}}

QLineEdit:focus,
QComboBox:focus,
QSpinBox:focus,
QDoubleSpinBox:focus,
QTextEdit:focus,
QPlainTextEdit:focus,
QTextBrowser:focus,
QTableView:focus {{
    border: 1px solid {Theme.ACCENT_PRIMARY};
}}

QComboBox::drop-down {{
    border: none;
    background: transparent;
    width: 24px;
}}

QComboBox::down-arrow {{
    image: url("{_CHEVRON_DOWN}");
    width: 12px;
    height: 12px;
}}

QDoubleSpinBox::up-arrow,
QSpinBox::up-arrow {{
    image: url("{_CHEVRON_UP}");
    width: 10px;
    height: 10px;
}}

QDoubleSpinBox::down-arrow,
QSpinBox::down-arrow {{
    image: url("{_CHEVRON_DOWN}");
    width: 10px;
    height: 10px;
}}

/* Buttons */
QPushButton {{
    background: {Theme.BTN_SEC_BG};
    border: 1px solid {Theme.BTN_SEC_BORDER};
    border-radius: {Theme.RADIUS_BUTTON}px;
    color: {Theme.BTN_SEC_TEXT};
    padding: 8px 16px;
    font-weight: 600;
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

QPushButton#PrimaryBtn,
QPushButton#DashboardPrimaryBtn,
QPushButton#SearchLaunchBtn,
QPushButton#ResultsHeaderPrimaryBtn,
QPushButton#SettingsPrimaryBtn,
QPushButton#btn_save {{
    background: {Theme.ACCENT_PRIMARY};
    color: {Theme.ACCENT_INK};
    border: 1px solid {Theme.ACCENT_PRIMARY};
    border-radius: {Theme.RADIUS_BUTTON}px;
    font-weight: 700;
}}

QPushButton#PrimaryBtn:hover,
QPushButton#DashboardPrimaryBtn:hover,
QPushButton#SearchLaunchBtn:hover,
QPushButton#ResultsHeaderPrimaryBtn:hover,
QPushButton#SettingsPrimaryBtn:hover,
QPushButton#btn_save:hover {{
    background: {Theme.ACCENT_HOVER};
    border-color: {Theme.ACCENT_HOVER};
}}

QPushButton#DangerBtn,
QPushButton#SettingsDangerBtn,
QPushButton#btn_wipe_data {{
    background: {Theme.DANGER_SOFT};
    color: {Theme.DANGER_TEXT};
    border: 1px solid {Theme.DANGER_BORDER};
    border-radius: 8px;
}}

QPushButton#DangerBtn:hover,
QPushButton#SettingsDangerBtn:hover,
QPushButton#btn_wipe_data:hover {{
    background: {Theme.DANGER};
    color: #FFFFFF;
    border-color: {Theme.DANGER};
}}

QPushButton#btn_reset {{
    background-color: {Theme.BTN_SEC_BG};
    border: 1px solid {Theme.BTN_SEC_BORDER};
    border-radius: 8px;
    color: {Theme.TEXT_SECONDARY};
    height: 36px;
    padding: 0px 18px;
    font-size: 12px;
    font-weight: 600;
}}

QPushButton#btn_reset:hover {{
    background-color: {Theme.BTN_SEC_HOVER};
    color: {Theme.TEXT_PRIMARY};
}}

/* Checkboxes (neutral slate so dense settings stay quiet) */
QCheckBox::indicator {{
    background: {Theme.BG_SURFACE_2};
    border: 1px solid {Theme.BORDER_STRONG};
    border-radius: 5px;
}}

QCheckBox::indicator:checked {{
    background: {Theme.SWITCH_ON_BG};
    border-color: {Theme.SWITCH_ON_BG};
}}

/* Progress */
QProgressBar {{
    background: {Theme.BG_SURFACE_2};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: 999px;
}}

QProgressBar::chunk {{
    background: {Theme.ACCENT_PRIMARY};
    border-radius: 999px;
}}

/* Tables */
QTableWidget,
QTableView {{
    background: {Theme.BG_ZINC};
    border: 1px solid {Theme.BORDER_LIGHT};
    border-radius: 12px;
    gridline-color: {Theme.BORDER_SUBTLE};
    selection-background-color: {Theme.ACCENT_SOFT};
    selection-color: {Theme.TEXT_PRIMARY};
}}

QTableWidget::item,
QTableView::item {{
    padding: 10px 12px;
}}

QTableWidget::item:selected,
QTableView::item:selected {{
    background: {Theme.ACCENT_SOFT};
    color: {Theme.TEXT_PRIMARY};
}}

QHeaderView::section {{
    background: {Theme.BG_SURFACE_2};
    border-bottom: 1px solid {Theme.BORDER_LIGHT};
    border-right: 1px solid {Theme.BORDER_SUBTLE};
    color: {Theme.TEXT_SECONDARY};
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    padding: 10px 12px;
}}

/* Scrollbars */
QScrollBar:vertical,
QScrollBar:horizontal {{
    background: transparent;
    border: none;
}}

QScrollBar::handle:vertical,
QScrollBar::handle:horizontal {{
    background: {Theme.SCROLLBAR_HANDLE};
    border-radius: 4px;
}}

QScrollBar::handle:vertical:hover,
QScrollBar::handle:horizontal:hover {{
    background: {Theme.SCROLLBAR_HOVER};
}}

QSplitter::handle {{
    background: {Theme.BORDER_LIGHT};
}}

QToolTip {{
    background: {Theme.TOOLTIP_BG};
    border: 1px solid {Theme.TOOLTIP_BORDER};
    border-radius: 6px;
    padding: 6px 10px;
    color: {Theme.TOOLTIP_TEXT};
}}
"""


APP_STYLESHEET = get_app_stylesheet()
