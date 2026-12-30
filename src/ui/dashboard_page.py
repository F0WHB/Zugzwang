"""
ZUGZWANG - Dashboard Page
Premium Obsidian Core analytics and recent activity overview.
"""

from __future__ import annotations

import json
import time
from collections import deque

from PySide6.QtCore import Qt, Signal, QTimer, QPropertyAnimation, QEasingCurve, QSize, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
    QGraphicsDropShadowEffect
)

from qfluentwidgets import (
    TransparentPushButton,
    ElevatedCardWidget,
    FluentIcon,
    IconWidget,
    PrimaryPushButton,
    PushButton,
    TransparentToolButton
)

from ..core.events import event_bus
from ..core.i18n import get_language, tr
from ..core.config import config_manager
from ..core.models import ScrapingJob
from ..core.security import LicenseManager
from .theme import Theme
from .components import FeedbackDialog
from ..services.orchestrator import orchestrator


class DashboardMetricCard(QFrame):
    """Metric card using dual-mode Deep Navy / Clean White + Cobalt Blue design."""

    def __init__(self, icon: FluentIcon, title: str, value: str = "0", meta: str = "", color: str | None = None, parent=None):
        super().__init__(parent)
        self._icon_enum = icon
        self._accent_role = color  # None, "neutral", "accent", "success", "warn", "danger"
        self.setFixedHeight(122)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setObjectName("DashboardMetricCard")

        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(16, 14, 16, 14)
        self.main_layout.setSpacing(2)

        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)

        self.iconBadge = QFrame()
        self.iconBadge.setFixedSize(28, 28)
        icon_l = QVBoxLayout(self.iconBadge)
        icon_l.setContentsMargins(0, 0, 0, 0)
        self.iconWidget = IconWidget(icon)
        self.iconWidget.setFixedSize(15, 15)
        icon_l.addWidget(self.iconWidget, 0, Qt.AlignCenter)
        top_row.addWidget(self.iconBadge)
        top_row.addStretch(1)

        self.metaLabelWrapper = QFrame()
        l_wrap = QHBoxLayout(self.metaLabelWrapper)
        l_wrap.setContentsMargins(8, 2, 8, 2)
        self.metaLabel = QLabel(meta)
        l_wrap.addWidget(self.metaLabel)

        top_row.addWidget(self.metaLabelWrapper)

        self.main_layout.addLayout(top_row)
        self.main_layout.addStretch(1)

        self.valueLabel = QLabel(value)
        self.main_layout.addWidget(self.valueLabel)

        self.titleLabel = QLabel(title)
        self.main_layout.addWidget(self.titleLabel)

        Theme.bind(self, lambda: self._apply_card_theme())

    def _resolved_accent(self) -> str:
        r = str(self._accent_role or "neutral")
        if r == "success" or r == "#30D158":
            return Theme.SUCCESS
        if r == "warn" or r == "#FF9F0A":
            return Theme.WARNING
        if r == "danger" or r == "#FF453A":
            return Theme.DANGER_TEXT
        if r == "accent" or r in ("#0A84FF", "#5E5CE6"):
            return Theme.ACCENT_ACTIVE_TEXT
        if r.startswith("#") and r.upper() not in ("#E5E5EA", "#A1A1AA", "#8E8E93"):
            return r
        return Theme.TEXT_SECONDARY

    def _resolved_soft_bg(self) -> str:
        r = str(self._accent_role or "neutral")
        if r == "success" or r == "#30D158":
            return Theme.SUCCESS_SOFT_HEX
        if r == "warn" or r == "#FF9F0A":
            return Theme.WARNING_SOFT
        if r == "danger" or r == "#FF453A":
            return Theme.DANGER_SOFT
        if r == "accent" or r in ("#0A84FF", "#5E5CE6"):
            return Theme.ACCENT_SOFT
        return Theme.BG_SURFACE_2

    def _apply_card_theme(self):
        acc = self._resolved_accent()
        soft = self._resolved_soft_bg()
        self.setStyleSheet(
            f"QFrame#DashboardMetricCard {{ "
            f"background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; "
            f"border-radius: 12px; "
            f"}} "
            f"QFrame#DashboardMetricCard:hover {{ "
            f"border-color: {Theme.BORDER_STRONG}; "
            f"}}"
        )
        self.iconBadge.setStyleSheet(f"background: {soft}; border: none; border-radius: 7px;")
        self.iconWidget.setIcon(self._icon_enum.icon(color=QColor(acc)))
        self.iconWidget.setStyleSheet("background: transparent; border: none;")
        self.metaLabelWrapper.setStyleSheet(
            f"background: {soft}; border: none; border-radius: 10px;"
        )
        self.metaLabel.setStyleSheet(
            f"color: {acc}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 600; letter-spacing: 0px; background: transparent; border: none;"
        )
        self.valueLabel.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 28px; font-weight: 600; background: transparent; border: none;"
        )
        self.titleLabel.setStyleSheet(
            f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 500; letter-spacing: 0px; background: transparent; border: none;"
        )

    def enterEvent(self, event):
        super().enterEvent(event)

    def leaveEvent(self, event):
        super().leaveEvent(event)

    def set_value(self, value: str):
        self.valueLabel.setText(str(value))

    def set_meta(self, meta: str):
        self.metaLabel.setText(str(meta))

    def set_meta_color(self, color: str):
        if self._accent_role == color:
            return
        self._accent_role = color
        self._apply_card_theme()

    def set_title(self, title: str):
        self.titleLabel.setText(str(title))

class TrialStatusCard(DashboardMetricCard):
    """Special card for free trial users."""
    def __init__(self, language: str, parent=None):
        self._language = language
        super().__init__(
            FluentIcon.HISTORY, tr("dashboard.metric.trial", self._language), "0", "0 / 5",
            color="danger", parent=parent
        )
        self.setToolTip(tr("dashboard.metric.trial.tip", self._language))
        self._refresh()
        
    def _refresh(self):
        status = LicenseManager.get_trial_status()
        total = max(1, int(status.get('total', 5) or 5))
        self.set_value(f"{status['remaining']}")
        self.set_meta(f"{status['used']} / {total}")
        
        used = status.get('used', 0)
        if used < max(1, total - 1):
            self.set_meta_color("neutral")
        elif used < total:
            self.set_meta_color("warn")
        else:
            self.set_meta_color("danger")
        
        if status['is_active']:
            self.hide()
        else:
            self.show()


class ProDarijaAdBanner(QFrame):
    """Permanent SaaS promo banner shown on Dashboard for Free-tier users."""

    activate_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        from ..core.pricing_config import PRICING_CONFIG, get_plan, PAYMENT_METHODS, format_whatsapp_order_url, ltr
        self._cfg = PRICING_CONFIG
        self._get_plan = get_plan
        self._payments_str = " · ".join(PAYMENT_METHODS)
        self._wa_url_fn = format_whatsapp_order_url

        self.setObjectName("ProDarijaAdBanner")
        self.setLayoutDirection(Qt.RightToLeft)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(10)

        # Top row: Launch Offer badge + headline + close
        top = QHBoxLayout()
        top.setSpacing(8)

        launch = self._cfg.get("launch_offer", {})
        self._badge = QLabel(f"\u200f{launch.get('badge_ar', 'عرض الإطلاق')}")
        self._badge.setVisible(bool(launch.get("enabled")))
        top.addWidget(self._badge, 0, Qt.AlignVCenter)

        pro_plan = self._get_plan("pro")
        pro_period_inline = str(pro_plan["period_ar"]).lstrip("/ ").strip()
        self._price_chip = QLabel(
            f"\u200f{pro_plan['badge_ar']} · \u2066{pro_plan['price']} {pro_plan['currency']}\u2069 · {pro_period_inline}"
        )
        top.addWidget(self._price_chip, 0, Qt.AlignVCenter)

        self._headline = QLabel(f"\u200f{self._cfg['headline']}")
        self._headline.setWordWrap(True)
        self._headline.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        top.addWidget(self._headline, 1, Qt.AlignVCenter)
        root.addLayout(top)

        self._benefit_labels: list[QLabel] = []

        # Compact 3-Plan SaaS comparison cards (FREE · PRO Focal · LIFETIME)
        plans_row = QHBoxLayout()
        plans_row.setSpacing(10)
        self._plan_cards: list[tuple[QFrame, bool]] = []
        self._plan_titles: list[QLabel] = []
        self._plan_prices: list[QLabel] = []
        self._plan_notes: list[QLabel] = []
        for plan in self._cfg["plans"]:
            is_feat = bool(plan.get("featured"))
            card = QFrame()
            cl = QVBoxLayout(card)
            cl.setContentsMargins(12, 8, 12, 8)
            cl.setSpacing(2)

            head_l = QHBoxLayout()
            head_l.setSpacing(6)
            p_name = QLabel(plan["name"])
            p_name.setLayoutDirection(Qt.LeftToRight)
            self._plan_titles.append(p_name)
            head_l.addWidget(p_name, 0, Qt.AlignVCenter)
            head_l.addStretch(1)
            if plan.get("badge_ar"):
                p_badge = QLabel(f"\u200f{plan['badge_ar']}")
                p_badge.setStyleSheet(
                    f"background: {Theme.ACCENT_SOFT if is_feat else Theme.SUCCESS_SOFT_HEX}; "
                    f"color: {Theme.ACCENT_ACTIVE_TEXT if is_feat else Theme.SUCCESS}; "
                    "border: none; border-radius: 5px; padding: 1px 7px; font-size: 10px; font-weight: 700;"
                )
                head_l.addWidget(p_badge, 0, Qt.AlignVCenter)
            cl.addLayout(head_l)

            period_inline = str(plan["period_ar"]).lstrip("/ ").strip()
            p_price = QLabel(f"\u200f\u2066{plan['price']} {plan['currency']}\u2069 · {period_inline}")
            p_price.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
            self._plan_prices.append(p_price)
            cl.addWidget(p_price)

            summary = (
                "\u200f5 بحث \u200f· 5 ملفات \u2066PDF\u2069 \u200f· 5 إيميلات يومياً"
                if plan["id"] == "free"
                else (plan.get("savings_ar") or " · ".join(plan["features_ar"][:2]))
            )
            p_note = QLabel(f"\u200f{summary}")
            p_note.setWordWrap(True)
            p_note.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
            self._plan_notes.append(p_note)
            cl.addWidget(p_note)

            self._plan_cards.append((card, is_feat))
            plans_row.addWidget(card, 1)
        root.addLayout(plans_row)

        # Horizontal 4th Offer: ULTIMATE PACK — 500 DH
        pack = self._cfg["ultimate_pack"]
        self._pack_strip = QFrame()
        pack_l = QHBoxLayout(self._pack_strip)
        pack_l.setContentsMargins(12, 8, 12, 8)
        pack_l.setSpacing(10)

        self._pack_tag = QLabel(pack["name"])
        self._pack_badge = QLabel(f"\u200f{pack['badge_ar']}")
        self._pack_price = QLabel(f"\u2066{pack['price']} {pack['currency']}\u2069")
        self._pack_desc = QLabel(
            f"\u200f{pack['subtitle_ar']} — {ltr('CV Lebenslauf')} و {ltr('Anschreiben')} وإعداد {ltr('Gmail App Password')}"
        )
        self._pack_desc.setWordWrap(True)
        self._pack_desc.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        self._pack_cta = QPushButton(f"\u200f{pack['cta_ar']}")
        self._pack_cta.setFixedHeight(28)
        self._pack_cta.setCursor(Qt.PointingHandCursor)
        self._pack_cta.clicked.connect(self._open_pack_whatsapp)

        pack_l.addWidget(self._pack_tag, 0, Qt.AlignVCenter)
        pack_l.addWidget(self._pack_badge, 0, Qt.AlignVCenter)
        pack_l.addWidget(self._pack_price, 0, Qt.AlignVCenter)
        pack_l.addWidget(self._pack_desc, 1, Qt.AlignVCenter)
        pack_l.addWidget(self._pack_cta, 0, Qt.AlignVCenter)
        root.addWidget(self._pack_strip)

        # Social-share free bonus callout (20 emails/day)
        self._share_strip = QFrame()
        share_l = QHBoxLayout(self._share_strip)
        share_l.setContentsMargins(12, 7, 12, 7)
        share_l.setSpacing(10)

        self._share_lbl = QLabel(
            f"\u200fبغيتي 20 إيميل فالنّهار فابور؟ بارطاجي التطبيق وشارك تجربتك فالسوشيال ميديا ({ltr('Facebook')} و {ltr('Instagram')} و {ltr('TikTok')}) وصيفط السكرين فواتساب"
        )
        self._share_lbl.setWordWrap(True)
        self._share_lbl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        share_l.addWidget(self._share_lbl, 1, Qt.AlignVCenter)

        self._share_btn = QPushButton("\u200fصيفط السكرين وخذ 20/اليوم")
        self._share_btn.setFixedHeight(28)
        self._share_btn.setCursor(Qt.PointingHandCursor)
        self._share_btn.clicked.connect(self._open_share_claim)
        share_l.addWidget(self._share_btn, 0, Qt.AlignVCenter)
        root.addWidget(self._share_strip)

        # Footer: savings summary + payment methods + primary/secondary CTAs
        footer = QHBoxLayout()
        footer.setSpacing(10)

        pay_ar = f"{ltr('CIH Bank')} و {ltr('Simple')} و {ltr('Attijariwafa bank')}"
        self._tiers_lbl = QLabel(
            f"\u200fالدفع عبر {pay_ar}  \u200f·  توفير أكبر في خطة 3 أشهر أو مدى الحياة"
        )
        self._tiers_lbl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        footer.addWidget(self._tiers_lbl, 1, Qt.AlignVCenter)

        self._cta_btn = QPushButton("تفعيل المفتاح أو الترقية")
        self._cta_btn.setLayoutDirection(Qt.RightToLeft)
        self._cta_btn.setFixedHeight(32)
        self._cta_btn.setCursor(Qt.PointingHandCursor)
        self._cta_btn.clicked.connect(self.activate_requested.emit)
        footer.addWidget(self._cta_btn, 0, Qt.AlignVCenter)

        root.addLayout(footer)
        Theme.bind(self, self._apply_theme)

    def _open_whatsapp(self):
        mid = LicenseManager.get_machine_id()
        QDesktopServices.openUrl(QUrl(self._wa_url_fn("pro", mid)))

    def _open_pack_whatsapp(self):
        mid = LicenseManager.get_machine_id()
        QDesktopServices.openUrl(QUrl(self._wa_url_fn("pack", mid)))

    def _open_share_claim(self):
        from urllib.parse import quote
        mid = LicenseManager.get_machine_id()
        msg = (
            "Salam khoya, bartajit ZUGZWANG w charkat tajribti f social media "
            "bash nakhod 20 emails/nhar fabour. Hada screenshot + "
            f"Machine ID: {mid}"
        )
        QDesktopServices.openUrl(QUrl(f"https://wa.me/212663007212?text={quote(msg)}"))

    def _apply_theme(self):
        is_dark = (Theme.MODE == "dark")
        self.setStyleSheet(
            f"QFrame#ProDarijaAdBanner {{ "
            f"background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; "
            f"border-radius: 12px; "
            f"}}"
        )
        self._badge.setStyleSheet(
            f"background: {Theme.SUCCESS_SOFT_HEX}; color: {Theme.SUCCESS}; "
            f"border: 1px solid {Theme.SUCCESS_BORDER}; border-radius: 6px; padding: 3px 9px; "
            f"font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700;"
        )
        self._price_chip.setStyleSheet(
            f"background: {Theme.ACCENT_SOFT}; color: {Theme.ACCENT_ACTIVE_TEXT}; "
            f"border: none; border-radius: 6px; padding: 3px 9px; "
            f"font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700;"
        )
        self._headline.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; "
            f"font-size: 14px; font-weight: 700; background: transparent; border: none;"
        )
        for lbl in self._benefit_labels:
            lbl.setStyleSheet(
                f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; "
                f"font-size: 11.5px; font-weight: 500; background: transparent; border: none;"
            )
        for card, is_feat in self._plan_cards:
            if is_feat:
                border = Theme.ACCENT_PRIMARY
                bg = Theme.BG_SURFACE_2 if is_dark else Theme.ACCENT_SOFT
                bw = "1.5px"
            else:
                border = Theme.BORDER_LIGHT
                bg = Theme.BG_INPUT if is_dark else Theme.BG_INPUT_ALT
                bw = "1px"
            card.setStyleSheet(f"QFrame {{ background: {bg}; border: {bw} solid {border}; border-radius: 9px; }}")
        for lbl in self._plan_titles:
            lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;")
        for lbl in self._plan_prices:
            lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 14px; font-weight: 700; background: transparent; border: none;")
        for lbl in self._plan_notes:
            lbl.setStyleSheet(f"color: {Theme.SUCCESS}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        self._tiers_lbl.setStyleSheet(
            f"color: {Theme.TEXT_TERTIARY}; font-family: 'Google Sans', sans-serif; "
            f"font-size: 11.5px; font-weight: 600; background: transparent; border: none;"
        )
        self._cta_btn.setStyleSheet(
            Theme.zugzwang_primary_button(radius=8)
            + "QPushButton { padding: 0 14px; font-size: 12px; }"
        )
        self._share_strip.setStyleSheet(
            f"QFrame {{ background: {Theme.BG_INPUT if is_dark else Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 8px; }}"
        )
        self._share_lbl.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; "
            f"font-size: 11.5px; font-weight: 600; background: transparent; border: none;"
        )
        self._share_btn.setStyleSheet(
            f"QPushButton {{ background: {Theme.SUCCESS_SOFT_HEX}; color: {Theme.SUCCESS}; border: 1px solid {Theme.SUCCESS_BORDER}; "
            f"border-radius: 7px; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; padding: 0 10px; }} "
            f"QPushButton:hover {{ background: {Theme.ACCENT_SOFT}; color: {Theme.ACCENT_ACTIVE_TEXT}; border-color: {Theme.ACCENT_BORDER}; }}"
        )
        if is_dark:
            self._pack_strip.setStyleSheet(
                f"QFrame {{ background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_STRONG}; border-radius: 9px; }}"
            )
            self._pack_tag.setStyleSheet(
                f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;"
            )
            self._pack_badge.setStyleSheet(
                f"background: {Theme.WARNING_SOFT}; color: {Theme.WARNING}; border: none; "
                f"border-radius: 5px; padding: 2px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
            )
            self._pack_cta.setStyleSheet(
                f"QPushButton {{ background: {Theme.BG_ZINC}; color: {Theme.WARNING}; border: 1px solid {Theme.WARNING}; border-radius: 7px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; padding: 0 12px; }} "
                f"QPushButton:hover {{ background: {Theme.WARNING}; color: #141415; }}"
            )
        else:
            self._pack_strip.setStyleSheet(
                f"QFrame {{ background: {Theme.WARNING_SOFT}; border: 1px solid {Theme.WARNING}; border-radius: 9px; }}"
            )
            self._pack_tag.setStyleSheet(
                f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;"
            )
            self._pack_badge.setStyleSheet(
                f"background: {Theme.BG_ZINC}; color: {Theme.WARNING}; border: 1px solid {Theme.WARNING}; "
                f"border-radius: 5px; padding: 1px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
            )
            self._pack_cta.setStyleSheet(
                f"QPushButton {{ background: {Theme.WARNING}; color: #FFFFFF; border: none; border-radius: 7px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; padding: 0 11px; }} "
                f"QPushButton:hover {{ background: {Theme.WARNING_HOVER}; }}"
            )
        self._pack_price.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 13.5px; font-weight: 700; background: transparent; border: none;"
        )
        self._pack_desc.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 600; background: transparent; border: none;"
        )


class JobTableRow(QFrame):
    """Compact job summary row, Obsidian Core style."""
    rerun_requested = Signal(object)  # SearchConfig

    def __init__(self, job: ScrapingJob, language: str, parent=None):
        super().__init__(parent)
        self._language = language
        self._job = job
        self.setFixedHeight(70)
        self.setObjectName("DashboardJobRow")
        Theme.bind(self, lambda: (
            f"QFrame#DashboardJobRow {{ "
            f"background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; "
            f"border-radius: 12px; "
            f"margin: 0; "
            f"}} "
            f"QFrame#DashboardJobRow:hover {{ "
            f"background: {Theme.BG_HOVER_LIGHT}; "
            f"border: 1px solid {Theme.BORDER_STRONG}; "
            f"}}"
        ))

        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 0, 16, 0)
        layout.setSpacing(16)

        source = getattr(job.config, "source_type", None)
        source_val = getattr(source, "value", "unknown") if source else "unknown"

        icon_type = FluentIcon.SEARCH
        icon_role = "accent"

        if "google" in source_val.lower():
            icon_type = FluentIcon.GLOBE
            icon_role = "accent"
        elif "ausbildung" in source_val.lower():
            icon_type = FluentIcon.EDUCATION
            icon_role = "success"
        elif "aubi" in source_val.lower():
            icon_type = FluentIcon.GAME
            icon_role = "warn"

        icon_badge = QFrame()
        icon_badge.setFixedSize(34, 34)
        ib_l = QVBoxLayout(icon_badge)
        ib_l.setContentsMargins(0, 0, 0, 0)
        icon_widget = IconWidget(icon_type)
        icon_widget.setFixedSize(16, 16)
        ib_l.addWidget(icon_widget, 0, Qt.AlignCenter)
        def _icon_style():
            if icon_role == "success":
                c, bg = Theme.SUCCESS, Theme.SUCCESS_SOFT_HEX
            elif icon_role == "warn":
                c, bg = Theme.WARNING, Theme.WARNING_SOFT
            else:
                c, bg = Theme.ACCENT_ACTIVE_TEXT, Theme.ACCENT_SOFT
            icon_badge.setStyleSheet(f"background: {bg}; border: none; border-radius: 8px;")
            icon_widget.setIcon(icon_type.icon(color=QColor(c)))
            return "background: transparent; border: none;"
        Theme.bind(icon_widget, _icon_style)
        icon_badge.setToolTip("Platform source for this search")
        layout.addWidget(icon_badge, 0, Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 14, 0, 14)
        text_col.setSpacing(1)
        text_col.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        title = QLabel(job.config.job_title or job.query_label or "Untitled Search")
        Theme.bind(title, lambda: f"font-size: 13.5px; font-weight: 500; color: {Theme.TEXT_PRIMARY}; background: transparent; border: none;")
        title.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        title.setToolTip("Your defined search query or job title")
        text_col.addWidget(title)

        def _format_time(ts):
            if not ts: return "Just now"
            try:
                import datetime
                dt = datetime.datetime.fromisoformat(ts.replace("Z", "+00:00"))
                if dt.tzinfo is None: dt = dt.replace(tzinfo=datetime.timezone.utc)
                now = datetime.datetime.now(datetime.timezone.utc)
                diff = now - dt
                if diff.total_seconds() < 60: return "Just now"
                if diff.total_seconds() < 3600: return f"{int(diff.total_seconds() // 60)} min ago"
                if diff.total_seconds() < 86400: return f"{int(diff.total_seconds() // 3600)} hr ago"
                return dt.strftime("%b %d, %I:%M %p").replace(" 0", " ")
            except:
                return ts[:16]

        started = _format_time(getattr(job, "started_at", ""))
        meta_txt = tr("dashboard.job.records", self._language).format(count=job.total_found, started=started)
        if source_val != "unknown":
            meta_txt = f"{source_val.replace('_', ' ').title()}  •  {meta_txt}"

        meta = QLabel(meta_txt)
        Theme.bind(meta, lambda: f"color: {Theme.TEXT_SECONDARY}; font-size: 11px; background: transparent; border: none;")
        meta.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        meta.setToolTip(f"Found {job.total_found} total records\nEmails: {job.total_emails}\nWebsites: {job.total_websites}\nErrors: {job.total_errors}")
        text_col.addWidget(meta)
        layout.addLayout(text_col, 1)

        status_raw = str(job.status.value).upper()
        status_txt = str(job.status.value).replace("_", " ").title()
        badge_label = QLabel(status_txt)

        def _badge_style():
            if status_raw in {"RUNNING", "PAUSED", "PENDING", "QUEUED"}:
                b_bg, b_clr = Theme.ACCENT_SOFT, Theme.ACCENT_ACTIVE_TEXT
            elif status_raw == "COMPLETED":
                b_bg, b_clr = Theme.SUCCESS_SOFT_HEX, Theme.SUCCESS
            elif status_raw == "FAILED":
                b_bg, b_clr = Theme.DANGER_SOFT, Theme.DANGER_TEXT
            else:
                b_bg, b_clr = Theme.BG_SURFACE_2, Theme.TEXT_SECONDARY
            return f"""
                QLabel {{
                    background: {b_bg};
                    color: {b_clr};
                    border: none;
                    border-radius: 6px;
                    font-family: 'Google Sans', 'Segoe UI', sans-serif;
                    font-size: 11px;
                    font-weight: 500;
                    padding: 3px 9px;
                }}
            """
        Theme.bind(badge_label, _badge_style)
        badge_label.setToolTip(f"Current scraping status: {status_txt}")
        layout.addWidget(badge_label, 0, Qt.AlignVCenter)

        # RE-RUN button
        # RE-RUN button
        rerun_btn = TransparentToolButton(FluentIcon.HISTORY)
        rerun_btn.setFixedSize(36, 36)
        rerun_btn.setIconSize(QSize(18, 18))
        rerun_btn.setCursor(Qt.PointingHandCursor)
        rerun_btn.setToolTip("Click to run this search again with the same parameters")
        rerun_btn.clicked.connect(lambda: self.rerun_requested.emit(self._job.config))
        layout.addWidget(rerun_btn, 0, Qt.AlignVCenter)


class DashboardPage(QWidget):
    navigate_to_search = Signal()
    navigate_to_results = Signal()
    open_tutorial = Signal()
    open_activation_requested = Signal()
    rerun_requested = Signal(object)  # SearchConfig

    def __init__(self):
        super().__init__()
        self._language = get_language(config_manager.settings.app_language)
        self._jobs: list[ScrapingJob] = []
        self._saved_summary = (0, 0, 0)
        self._activity_items: deque[str] = deque(maxlen=8)
        self._activity_labels: list[QLabel] = []
        self._activity_timer = QTimer(self)
        self._activity_timer.setSingleShot(True)
        self._activity_timer.setInterval(250)
        self._activity_timer.timeout.connect(self._refresh_activity)
        self._last_stats_refresh = 0.0
        self._last_job_list_refresh = 0.0
        self._build_ui()
        self._connect_events()
        self._load_recent_jobs_from_disk()

    def _load_recent_jobs_from_disk(self):
        """Loads historical job definitions from app_memory.db to populate the Recent Jobs list."""
        from ..core.config import get_memory_db_path
        from ..utils.db_worker import run_in_thread
        import sqlite3
        import os
        import json

        def _fetch_jobs():
            db_path = str(get_memory_db_path())
            if not os.path.exists(db_path):
                return []
            
            conn = sqlite3.connect(db_path, timeout=5.0)
            try:
                conn.execute("PRAGMA journal_mode=WAL")
                tables = [r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='jobs'")]
                if not tables:
                    return []
                    
                rows = conn.execute("SELECT * FROM jobs ORDER BY created_at DESC LIMIT 20").fetchall()
                if not rows:
                    return []
                    
                cols = [d[0] for d in conn.execute("SELECT * FROM jobs LIMIT 0").description]
                return [dict(zip(cols, row)) for row in rows]
            except Exception as e:
                print(f"[DASHBOARD] Failed to load jobs from {db_path}: {e}")
                return []
            finally:
                conn.close()

        def _on_result(payloads):
            if not payloads:
                active = orchestrator.current_job
                if active:
                    self._jobs = [active]
                    self._refresh_job_list()
                return

            collected = []
            for meta in payloads:
                try:
                    from ..core.models import ScrapingStatus, SearchConfig, SourceType, ScrapingJob
                    config_data = json.loads(meta.get("config_json", "{}"))
                    if config_data.get("source_type") and isinstance(config_data["source_type"], str):
                        val = config_data["source_type"]
                        if val == "google_maps":
                            val = "maps"
                        elif val == "ausbildung_de":
                            val = "ausbildung"
                        elif val == "aubiplus_de":
                            val = "aubiplus"
                        config_data["source_type"] = SourceType(val)

                    job = ScrapingJob(
                        config=SearchConfig(
                            **{k: v for k, v in config_data.items()
                               if k in SearchConfig.__dataclass_fields__}
                        ),
                        status=ScrapingStatus(meta.get("status", "completed")),
                    )
                    job.id = meta.get("id", "unknown")
                    job.created_at = meta.get("created_at")
                    job.started_at = meta.get("started_at")
                    job.completed_at = meta.get("completed_at")

                    stats = json.loads(meta.get("stats_json", "{}"))
                    job.total_found = stats.get("total_found", 0)
                    job.total_emails = stats.get("total_emails", 0)
                    job.total_websites = stats.get("total_websites", 0)
                    job.total_errors = stats.get("total_errors", 0)

                    collected.append(job)
                except Exception as exc:
                    print(f"[DASHBOARD] Failed to parse job: {exc}")
            
            self._jobs = collected
            self._refresh_stats()
            self._refresh_job_list()

        run_in_thread(
            _fetch_jobs,
            on_result=_on_result,
            on_error=lambda err: print(f"[DASHBOARD] Job fetch failed: {err}")
        )

    def _build_ui(self):
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self.setObjectName("dashboardPage")
        Theme.bind(self, lambda: f"QWidget#dashboardPage {{ background: {Theme.BG_OBSIDIAN}; }}")

        # Content host — fills viewport, no scrolling
        content = QWidget()
        content.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        root.addWidget(content, 1)

        body = QVBoxLayout(content)
        body.setContentsMargins(32, 24, 32, 32)
        body.setSpacing(20)

        # ── Header ────────────────────────────────────────────────────────────
        header = QHBoxLayout()
        header.setSpacing(16)
        
        title_wrap = QVBoxLayout()
        title_wrap.setSpacing(4)
        
        self.heroTitle = QLabel(tr("dashboard.title", self._language))
        Theme.bind(self.heroTitle, lambda: f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 28px; font-weight: 600; background: transparent; border: none;")
        title_wrap.addWidget(self.heroTitle)

        self.heroSubtitle = QLabel(tr("dashboard.subtitle.ready", self._language))
        Theme.bind(self.heroSubtitle, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 13px; background: transparent; border: none;")
        title_wrap.addWidget(self.heroSubtitle)
        
        header.addLayout(title_wrap)
        header.addStretch(1)

        from PySide6.QtWidgets import QPushButton as _QPB
        self.guideBtn = _QPB(tr("dashboard.button.guide", self._language))
        self.guideBtn.setFixedHeight(36)
        self.guideBtn.setMinimumWidth(108)
        self.guideBtn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.guideBtn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self.guideBtn, lambda: f"""
            QPushButton {{
                background-color: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BTN_SEC_BORDER};
                border-radius: 8px;
                color: {Theme.BTN_SEC_TEXT};
                height: 36px;
                padding: 0 16px;
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background-color: {Theme.BTN_SEC_HOVER}; }}
        """)
        self.guideBtn.clicked.connect(self.open_tutorial.emit)
        header.addWidget(self.guideBtn, 0, Qt.AlignVCenter)

        self.loveBtn = _QPB(tr("dashboard.button.support", self._language))
        self.loveBtn.setFixedHeight(36)
        self.loveBtn.setMinimumWidth(140)
        self.loveBtn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.loveBtn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self.loveBtn, lambda: f"""
            QPushButton {{
                background-color: {Theme.BTN_SEC_BG};
                border: 1px solid {Theme.BTN_SEC_BORDER};
                border-radius: 8px;
                color: {Theme.BTN_SEC_TEXT};
                height: 36px;
                padding: 0 16px;
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 500;
            }}
            QPushButton:hover {{ background-color: {Theme.BTN_SEC_HOVER}; }}
        """)
        self.loveBtn.clicked.connect(self._open_feedback)
        header.addWidget(self.loveBtn, 0, Qt.AlignVCenter)

        self.newSearchBtn = _QPB(tr("dashboard.button.new", self._language))
        self.newSearchBtn.setFixedHeight(36)
        self.newSearchBtn.setMinimumWidth(160)
        self.newSearchBtn.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)
        self.newSearchBtn.setCursor(Qt.PointingHandCursor)
        Theme.bind(self.newSearchBtn, lambda: f"""
            QPushButton {{
                background-color: {Theme.ACCENT_PRIMARY};
                border: 1px solid {Theme.ACCENT_PRIMARY};
                border-radius: 8px;
                color: {Theme.ACCENT_INK};
                height: 36px;
                padding: 0 18px;
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px;
                font-weight: 600;
            }}
            QPushButton:hover {{ background-color: {Theme.ACCENT_HOVER}; border-color: {Theme.ACCENT_HOVER}; }}
            QPushButton:pressed {{ background-color: {Theme.ACCENT_PRESSED}; }}
        """)
        header.addWidget(self.newSearchBtn, 0, Qt.AlignVCenter)

        body.addLayout(header)

        # ── Metrics Grid ──────────────────────────────────────────────────────
        metrics = QHBoxLayout()
        metrics.setSpacing(16)
        self.metric_leads = DashboardMetricCard(FluentIcon.PEOPLE, tr("dashboard.metric.leads", self._language), "0", tr("dashboard.meta.no_data", self._language), color="neutral")
        self.metric_websites = DashboardMetricCard(FluentIcon.GLOBE, tr("dashboard.metric.websites", self._language), "0", tr("dashboard.meta.live", self._language), color="neutral")
        self.metric_emails = DashboardMetricCard(FluentIcon.MAIL, tr("dashboard.metric.emails", self._language), "0", tr("dashboard.meta.valid", self._language).format(ratio=0), color="success")
        self.metric_active = DashboardMetricCard(FluentIcon.DEVELOPER_TOOLS, tr("dashboard.metric.active", self._language), "0", tr("dashboard.meta.idle", self._language), color="neutral")
        self.metric_trial = TrialStatusCard(self._language)
        metrics.addWidget(self.metric_leads, 1)
        metrics.addWidget(self.metric_websites, 1)
        metrics.addWidget(self.metric_emails, 1)
        metrics.addWidget(self.metric_active, 1)
        metrics.addWidget(self.metric_trial, 1)
        body.addLayout(metrics)

        # ── Free-tier Darija Pro Promo Ad (Permanent while Free) ────────────────
        self.pro_ad_banner = ProDarijaAdBanner()
        self.pro_ad_banner.activate_requested.connect(self.open_activation_requested.emit)
        self.pro_ad_banner.setVisible(not LicenseManager.is_active())
        body.addWidget(self.pro_ad_banner)

        # ── Lower Split Pane ──────────────────────────────────────────────────
        lower_split = QHBoxLayout()
        lower_split.setSpacing(24)

        # Left Column: Recent Jobs
        left_col = QVBoxLayout()
        left_col.setSpacing(12)

        jobs_hdr = QHBoxLayout()
        jobs_lbl = QLabel(tr("dashboard.section.jobs", self._language))
        Theme.bind(jobs_lbl, lambda: f"color: {Theme.TEXT_SECONDARY}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        jobs_hdr.addWidget(jobs_lbl)
        jobs_hdr.addStretch(1)
        left_col.addLayout(jobs_hdr)

        self.jobsHost = QFrame()
        self.jobsHost.setObjectName("DashboardTableCard")
        self.jobsHost.setStyleSheet(
            f"QFrame#DashboardTableCard {{ "
            f"background: transparent; "
            f"border: none; "
            f"border-radius: 12px; "
            f"}}"
        )
        jobs_host_layout = QVBoxLayout(self.jobsHost)
        jobs_host_layout.setSpacing(8)
        jobs_host_layout.setContentsMargins(0, 0, 0, 0)
        from PySide6.QtWidgets import QScrollArea
        self.jobsScroll = QScrollArea()
        self.jobsScroll.setWidgetResizable(True)
        self.jobsScroll.setStyleSheet("QScrollArea { background: transparent; border: none; } QScrollBar:vertical { width: 0px; }")
        
        self.jobsContainer = QWidget()
        self.jobsContainer.setStyleSheet("background: transparent;")
        
        self.jobsFrame = QVBoxLayout(self.jobsContainer)
        self.jobsFrame.setSpacing(10)
        self.jobsFrame.setContentsMargins(0, 0, 0, 0)
        self.jobsFrame.setAlignment(Qt.AlignTop)
        
        self.jobsScroll.setWidget(self.jobsContainer)
        jobs_host_layout.addWidget(self.jobsScroll)
        left_col.addWidget(self.jobsHost, 1)
        lower_split.addLayout(left_col, 2)

        # Right Column: Activity
        right_col = QVBoxLayout()
        right_col.setSpacing(12)

        act_hdr = QHBoxLayout()
        activity_lbl = QLabel(tr("dashboard.section.activity", self._language))
        Theme.bind(activity_lbl, lambda: f"color: {Theme.TEXT_SECONDARY}; font-size: 13px; font-weight: 600; background: transparent; border: none;")
        act_hdr.addWidget(activity_lbl)
        act_hdr.addStretch(1)
        right_col.addLayout(act_hdr)

        self.activityCard = QFrame()
        self.activityCard.setObjectName("DashboardSideCard")
        Theme.bind(self.activityCard, lambda: (
            f"QFrame#DashboardSideCard {{ "
            f"background: {Theme.BG_ZINC}; "
            f"border: 1px solid {Theme.BORDER_LIGHT}; "
            f"border-radius: 12px; "
            f"}}"
        ))
        activity_layout = QVBoxLayout(self.activityCard)
        activity_layout.setContentsMargins(16, 16, 16, 16)
        activity_layout.setSpacing(8)
        activity_layout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        self.activityLayout = activity_layout
        right_col.addWidget(self.activityCard, 1)
        
        lower_split.addLayout(right_col, 1)
        lower_split.setStretch(0, 2)
        lower_split.setStretch(1, 1)
        body.addLayout(lower_split, 1)

        self._refresh_job_list()
        self._refresh_activity()
        self._refresh_stats()

    def _open_feedback(self):
        msg = FeedbackDialog(self.window())
        msg.exec()

    def _connect_events(self):
        from .event_bridge import event_bridge
        event_bridge.job_started.connect(self._on_job_started)
        event_bridge.job_completed.connect(self._on_job_update)
        event_bridge.job_failed.connect(self._on_job_update)
        event_bridge.job_cancelled.connect(self._on_job_update)
        event_bridge.job_log.connect(self._on_job_log)
        event_bridge.export_completed.connect(self._on_export_completed)
        event_bridge.export_failed.connect(self._on_export_failed)
        event_bridge.job_progress.connect(self._throttled_refresh_stats)
        event_bridge.job_result.connect(self._on_live_result)

        self.newSearchBtn.clicked.connect(self.navigate_to_search.emit)

    def _record_activity(self, text: str):
        if not text:
            return
        self._activity_items.appendleft(text)
        if not self._activity_timer.isActive():
            self._activity_timer.start()

    def _throttled_refresh_stats(self, *args):
        now = time.time()
        if not hasattr(self, "_last_stats_refresh"):
            self._last_stats_refresh = 0
        if now - self._last_stats_refresh >= 2.0: # 2s throttle
            self._last_stats_refresh = now
            self._refresh_stats()

    def _on_job_started(self, job_id: str, config=None):
        label = getattr(config, "job_title", "") if config else ""
        source = getattr(getattr(config, "source_type", None), "value", "")
        summary = label or tr("dashboard.activity.job_started", self._language)
        if source:
            summary = f"{summary} | {source.title()}"
        self._record_activity(summary)
        QTimer.singleShot(0, self._refresh_stats)

    def _on_job_update(self, job_id: str, *args):
        error = args[0] if args and isinstance(args[0], str) else ""
        if error:
            self._record_activity(tr("dashboard.activity.job_failed", self._language).format(job=job_id[:8], error=error[:60]))
        elif job_id:
            self._record_activity(tr("dashboard.activity.job_updated", self._language).format(job=job_id[:8]))
        
        # Ensure the current job is added to the historical list if not present
        active = orchestrator.current_job
        if active and active.id == job_id:
            if active not in self._jobs:
                self._jobs.insert(0, active)
        
        # Throttle refreshes to 5s for job lifecycle changes
        now = time.time()
        if now - self._last_job_list_refresh >= 5.0:
            self._last_job_list_refresh = now
            QTimer.singleShot(100, self._refresh_stats)
            QTimer.singleShot(200, self._refresh_job_list)

    def _on_job_log(self, job_id: str, level: str, message: str):
        level = str(level).upper()
        message = str(message).strip()
        if message:
            self._record_activity(f"{level} | {message[:60]}")

    def _on_live_result(self, record):
        """Adds a live finding note to the activity log."""
        name = getattr(record, "name", None) or getattr(record, "company_name", None)
        if name:
            self._record_activity(tr("dashboard.activity.found", self._language).format(name=str(name)[:40]))

    def _on_export_completed(self, fmt: str, path: str, count: int):
        self._record_activity(tr("dashboard.activity.export_done", self._language).format(
            fmt=fmt.upper(), suffix=f" | {count} records"))

    def _on_export_failed(self, fmt: str, error: str):
        self._record_activity(tr("dashboard.activity.export_failed", self._language).format(fmt=fmt.upper()))

    def refresh(self, jobs: list[ScrapingJob] = None):
        """Unified refresh: update with new jobs list OR just refresh stats/trial."""
        if jobs is not None:
            self._jobs = jobs
            self._refresh_job_list()
        else:
            self._load_recent_jobs_from_disk()
        
        self._refresh_stats()
        if hasattr(self, 'metric_trial'):
            self.metric_trial._refresh()
        if hasattr(self, 'pro_ad_banner'):
            self.pro_ad_banner.setVisible(not LicenseManager.is_active())

    def load_summary(self, total_records: int, total_emails: int, total_websites: int):
        self._saved_summary = (total_records, total_emails, total_websites)
        self._refresh_stats()

    def _totals(self):
        # Always use the global database metrics from _saved_summary as the base
        # MainWindow provides this via load_summary from job_memory.db
        total_leads = self._saved_summary[0]
        total_emails = self._saved_summary[1]
        total_websites = self._saved_summary[2]
        
        # Include active job from orchestrator if not already in self._jobs
        active_job = orchestrator.current_job
        if active_job and active_job not in self._jobs:
            total_leads += active_job.total_found
            total_emails += active_job.total_emails
            total_websites += active_job.total_websites

        active_jobs_count = 0
        if active_job and active_job.status.value in {"running", "paused", "pending"}:
            active_jobs_count = 1
            
        completed_jobs = sum(1 for j in self._jobs if j.status.value == "completed")
        failed_jobs = sum(1 for j in self._jobs if j.status.value in {"failed", "cancelled"})
        total_jobs = len(self._jobs) + (1 if active_job and active_job not in self._jobs else 0)
        
        return total_leads, total_emails, total_websites, active_jobs_count, completed_jobs, failed_jobs, total_jobs


    def _refresh_stats(self):
        total_leads, total_emails, total_websites, active_jobs, completed_jobs, failed_jobs, total_jobs = self._totals()

        self.metric_leads.set_value(f"{total_leads:,}")
        self.metric_leads.set_title(tr("dashboard.metric.leads", self._language))
        self.metric_leads.set_meta(tr("dashboard.meta.no_data", self._language) if total_leads == 0 else tr("dashboard.meta.ready", self._language))
        self.metric_leads.set_meta_color("success" if total_leads > 0 else "neutral")

        self.metric_websites.set_value(f"{total_websites:,}")
        self.metric_websites.set_title(tr("dashboard.metric.websites", self._language))
        self.metric_websites.set_meta(tr("dashboard.meta.live", self._language) if total_websites else tr("dashboard.meta.no_data", self._language))
        self.metric_websites.set_meta_color("accent" if total_websites > 0 else "neutral")

        email_ratio = int((total_emails / total_leads) * 100) if total_leads else 0
        self.metric_emails.set_value(f"{total_emails:,}")
        self.metric_emails.set_title(tr("dashboard.metric.emails", self._language))
        self.metric_emails.set_meta(tr("dashboard.meta.valid", self._language).format(ratio=email_ratio) if total_emails else tr("dashboard.meta.no_data", self._language))
        self.metric_emails.set_meta_color("success" if total_emails > 0 else "neutral")

        self.metric_active.set_value(f"{active_jobs}")
        self.metric_active.set_title(tr("dashboard.metric.active", self._language))
        self.metric_active.set_meta(tr("dashboard.meta.running", self._language) if active_jobs else tr("dashboard.meta.idle", self._language))
        self.metric_active.set_meta_color("accent" if active_jobs > 0 else "neutral")

        if hasattr(self, 'metric_trial'):
            self.metric_trial._refresh()
        if hasattr(self, 'pro_ad_banner'):
            self.pro_ad_banner.setVisible(not LicenseManager.is_active())

        if active_jobs:
            self.heroSubtitle.setText(tr("dashboard.subtitle.running", self._language).format(count=active_jobs))
        elif total_jobs:
            self.heroSubtitle.setText(tr("dashboard.subtitle.workspace", self._language).format(count=total_jobs))
        else:
            self.heroSubtitle.setText(tr("dashboard.subtitle.welcome", self._language))

    def _refresh_job_list(self):
        # Sort by completion date or creation date if not completed
        self._jobs.sort(key=lambda j: j.completed_at or j.created_at, reverse=True)
        recent = self._jobs[:10]
        
        # Check if we actually need to rebuild (simple ID-based check)
        recent_ids = [j.id for j in recent]
        if hasattr(self, "_last_recent_ids") and self._last_recent_ids == recent_ids:
            return
        self._last_recent_ids = recent_ids

        while self.jobsFrame.count():
            item = self.jobsFrame.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

        if not self._jobs:
            from .components import EmptyStateWidget
            empty = EmptyStateWidget(
                FluentIcon.SEARCH,
                title=tr("dashboard.empty.jobs", self._language),
                description="No scraping jobs run yet. Start a new search to see history here.",
                button_text="New Search",
                button_callback=self.navigate_to_search.emit
            )
            self.jobsFrame.addWidget(empty)
            return

        for job in recent:
            row = JobTableRow(job, self._language)
            row.rerun_requested.connect(self.rerun_requested.emit)
            self.jobsFrame.addWidget(row)


    def _refresh_activity(self):
        if not self._activity_items:
            # If no items, ensure there's a placeholder inside and no other elements.
            if not self._activity_labels:
                # Clear existing
                while self.activityLayout.count():
                    item = self.activityLayout.takeAt(0)
                    if item.widget(): item.widget().deleteLater()
                
                # Top-center alignment for empty state
                self.activityLayout.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
                
                placeholder_container = QWidget()
                placeholder_container.setStyleSheet("background: transparent; border: none;")
                pv = QVBoxLayout(placeholder_container)
                pv.setAlignment(Qt.AlignCenter)
                pv.setSpacing(12)

                icon = IconWidget(FluentIcon.RINGER)
                icon.setFixedSize(28, 28)
                Theme.bind(icon, lambda: f"color: {Theme.TEXT_TERTIARY}; border: none;")
                pv.addWidget(icon, 0, Qt.AlignHCenter)

                empty = QLabel(tr("dashboard.empty.activity", self._language))
                Theme.bind(empty, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Menlo', monospace; font-size: 11px; font-weight: 600; letter-spacing: 1px; border: none;")
                pv.addWidget(empty, 0, Qt.AlignHCenter)

                desc = QLabel(tr("dashboard.empty.activity.body", self._language))
                desc.setWordWrap(True)
                desc.setAlignment(Qt.AlignCenter)
                Theme.bind(desc, lambda: f"color: {Theme.TEXT_TERTIARY}; font-size: 12px; border: none;")
                desc.setMinimumWidth(160)
                pv.addWidget(desc, 0, Qt.AlignHCenter)
                
                self.activityLayout.addWidget(placeholder_container)
            return

        # Initialize the fixed UI rows on first data arrival
        if not self._activity_labels:
            # Clear placeholder
            while self.activityLayout.count():
                item = self.activityLayout.takeAt(0)
                if item.widget():
                    item.widget().deleteLater()
            
            self.activityLayout.setContentsMargins(16, 16, 16, 16)
            self.activityLayout.setAlignment(Qt.AlignTop | Qt.AlignLeft)
            
            # Pre-create 8 rows maximum
            for _ in range(8):
                row = QWidget()
                row.setStyleSheet("QWidget { background: transparent; border: none; }")
                row_layout = QHBoxLayout(row)
                row_layout.setContentsMargins(0, 2, 0, 2)
                row_layout.setSpacing(10)

                dot = QLabel(tr("●", self._language))
                Theme.bind(dot, lambda: f"color: {Theme.TEXT_TERTIARY}; font-size: 8px; background: transparent; border: none;")
                dot.setFixedWidth(10)
                dot.setAlignment(Qt.AlignTop | Qt.AlignHCenter)

                label = QLabel("")
                label.setWordWrap(False)
                label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
                Theme.bind(label, lambda: f"color: {Theme.TEXT_SECONDARY}; font-family: 'Menlo', monospace; font-size: 11px; background: transparent; border: none;")
                label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

                row_layout.addWidget(dot, 0, Qt.AlignTop)
                row_layout.addWidget(label, 1, Qt.AlignTop)
                
                # Polish the row appearance: no padding, tight spacing
                row_layout.setContentsMargins(0, 0, 0, 0)
                
                self._activity_labels.append(label)
                self.activityLayout.addWidget(row)
                row.hide() # Hidden until needed

        snapshot = list(self._activity_items)
        for i, label in enumerate(self._activity_labels):
            if i < len(snapshot):
                label.setText(snapshot[i])
                label.parentWidget().show()
            else:
                label.parentWidget().hide()

# 1.5.3
