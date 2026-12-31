"""
ZUGZWANG - Darija Policy & Pricing Announcement Dialog
Shown once on startup to inform users in Moroccan Darija about the 5/day free limits,
local Morocco Pro tiers (150 / 200 / 400 / 500 DH), and ZUG2 key security.
"""

from __future__ import annotations

from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from ..core.config import APP_VERSION
from ..core.security import LicenseManager
from .theme import Theme


class PolicyDarijaDialog(QDialog):
    """One-time Darija announcement popup for pricing & policy updates."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._machine_id = LicenseManager.get_machine_id()
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._build_ui()

    def _build_ui(self) -> None:
        from ..core.pricing_config import PRICING_CONFIG, PAYMENT_METHODS, format_whatsapp_order_url, ltr
        cfg = PRICING_CONFIG
        payments_str = ltr(" · ".join(PAYMENT_METHODS))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        card = QFrame(self)
        card.setObjectName("DarijaPolicyCard")
        card.setFixedWidth(800)
        card.setLayoutDirection(Qt.RightToLeft)
        card.setStyleSheet(
            f"""
            QFrame#DarijaPolicyCard {{
                background: {Theme.BG_ZINC};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 14px;
            }}
            """
        )
        outer.addWidget(card)

        root = QVBoxLayout(card)
        root.setContentsMargins(22, 18, 22, 18)
        root.setSpacing(10)
        root.setSizeConstraint(QVBoxLayout.SetFixedSize)

        # Top launch badge + close
        top_row = QHBoxLayout()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 26)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {Theme.TEXT_TERTIARY}; border: none; border-radius: 13px; font-size: 13px; }}"
            f"QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; color: {Theme.TEXT_PRIMARY}; }}"
        )
        close_btn.clicked.connect(self.reject)

        launch = cfg.get("launch_offer", {})
        if launch.get("enabled") and launch.get("badge_ar"):
            badge = QLabel(f"\u200f{launch['badge_ar']} · v{APP_VERSION}")
            badge.setStyleSheet(
                f"background: {Theme.SUCCESS_SOFT_HEX}; color: {Theme.SUCCESS}; "
                f"border: 1px solid {Theme.SUCCESS_BORDER}; border-radius: 6px; "
                f"padding: 3px 10px; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700;"
            )
            top_row.addWidget(badge, 0, Qt.AlignVCenter)
        top_row.addStretch(1)
        top_row.addWidget(close_btn, 0, Qt.AlignVCenter)
        root.addLayout(top_row)

        # Headline only (concise, no redundant subheadline/benefit duplication)
        title = QLabel(f"\u200f{cfg['headline']}")
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        title.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 16px; font-weight: 700; background: transparent; border: none;"
        )
        root.addWidget(title)

        # 3-Tier SaaS Cards
        plans_row = QHBoxLayout()
        plans_row.setSpacing(10)
        for plan in cfg["plans"]:
            is_feat = bool(plan.get("featured"))
            box = QFrame()
            border_c = Theme.ACCENT_PRIMARY if is_feat else Theme.BORDER_LIGHT
            bg_c = Theme.BG_SURFACE_2 if is_feat else Theme.BG_INPUT_ALT
            bw = "1.5px" if is_feat else "1px"
            box.setStyleSheet(f"QFrame {{ background: {bg_c}; border: {bw} solid {border_c}; border-radius: 10px; }}")
            pl = QVBoxLayout(box)
            pl.setContentsMargins(12, 10, 12, 10)
            pl.setSpacing(4)

            p_head = QHBoxLayout()
            p_name = QLabel(plan["name"])
            p_name.setStyleSheet(f"color: {Theme.ACCENT_ACTIVE_TEXT if is_feat else Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;")
            p_head.addWidget(p_name)
            p_head.addStretch(1)
            if plan.get("badge_ar"):
                b = QLabel(f"\u200f{plan['badge_ar']}")
                b.setStyleSheet(
                    f"background: {Theme.ACCENT_SOFT if is_feat else Theme.SUCCESS_SOFT_HEX}; "
                    f"color: {Theme.ACCENT_ACTIVE_TEXT if is_feat else Theme.SUCCESS}; "
                    "border: none; border-radius: 5px; padding: 1px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
                )
                p_head.addWidget(b)
            pl.addLayout(p_head)

            price_row = QHBoxLayout()
            price_row.setSpacing(6)
            p_val = QLabel(f"\u2066{plan['price']} {plan['currency']}\u2069")
            p_val.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 19px; font-weight: 700; background: transparent; border: none;")
            p_per = QLabel(f"\u200f{plan['period_ar']}")
            p_per.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
            price_row.addWidget(p_val, 0, Qt.AlignVCenter)
            price_row.addWidget(p_per, 0, Qt.AlignVCenter)
            price_row.addStretch(1)
            pl.addLayout(price_row)

            for feat in plan["features_ar"]:
                fl = QLabel(f"\u200f✓ {feat}")
                fl.setWordWrap(True)
                fl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
                fl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
                pl.addWidget(fl)
            pl.addStretch(1)
            plans_row.addWidget(box, 1)
        root.addLayout(plans_row)

        # Horizontal 4th Offer: ULTIMATE PACK — 499 DH
        is_dark = (Theme.MODE == "dark")
        pack = cfg["ultimate_pack"]
        pack_card = QFrame()
        if is_dark:
            pack_card.setStyleSheet(
                f"QFrame {{ background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_STRONG}; border-radius: 10px; }}"
            )
        else:
            pack_card.setStyleSheet(
                f"QFrame {{ background: {Theme.WARNING_SOFT}; border: 1.5px solid {Theme.WARNING}; border-radius: 10px; }}"
            )
        pack_hl = QHBoxLayout(pack_card)
        pack_hl.setContentsMargins(14, 10, 14, 10)
        pack_hl.setSpacing(12)

        pack_info = QVBoxLayout()
        pack_info.setSpacing(3)
        pack_top = QHBoxLayout()
        pack_top.setSpacing(7)
        ptag = QLabel(pack["name"])
        ptag.setStyleSheet(f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; background: transparent; border: none;")
        pbadge = QLabel(f"\u200f{pack['badge_ar']}")
        pbadge.setStyleSheet(
            f"background: {Theme.WARNING_SOFT if is_dark else Theme.BG_ZINC}; color: {Theme.WARNING}; "
            f"border: {'none' if is_dark else f'1px solid {Theme.WARNING}'}; "
            f"border-radius: 5px; padding: 2px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
        )
        psub = QLabel(f"\u200f{pack['subtitle_ar']}")
        psub.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        pack_top.addWidget(ptag)
        pack_top.addWidget(pbadge)
        pack_top.addWidget(psub)
        pack_top.addStretch(1)
        pack_info.addLayout(pack_top)

        pdesc = QLabel(f"\u200f{pack['description_ar']}")
        pdesc.setWordWrap(True)
        pdesc.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        pdesc.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
        pack_info.addWidget(pdesc)
        pack_hl.addLayout(pack_info, 1)

        p_price = QLabel(f"\u2066{pack['price']} {pack['currency']}\u2069")
        p_price.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 18px; font-weight: 700; background: transparent; border: none;")
        pack_btn = QPushButton(f"\u200f{pack['cta_ar']}")
        pack_btn.setLayoutDirection(Qt.RightToLeft)
        pack_btn.setCursor(Qt.PointingHandCursor)
        pack_btn.setFixedHeight(32)
        if is_dark:
            pack_btn.setStyleSheet(
                f"QPushButton {{ background: {Theme.BG_ZINC}; color: {Theme.WARNING}; border: 1px solid {Theme.WARNING}; border-radius: 8px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; padding: 0 12px; }}"
                f"QPushButton:hover {{ background: {Theme.WARNING}; color: #141415; }}"
            )
        else:
            pack_btn.setStyleSheet(
                f"QPushButton {{ background: {Theme.WARNING}; color: #FFFFFF; border: none; border-radius: 8px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 11.5px; font-weight: 700; padding: 0 12px; }}"
                f"QPushButton:hover {{ background: {Theme.WARNING_HOVER}; }}"
            )
        pack_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(format_whatsapp_order_url("pack", self._machine_id))))
        pack_hl.addWidget(p_price, 0, Qt.AlignVCenter)
        pack_hl.addWidget(pack_btn, 0, Qt.AlignVCenter)
        root.addWidget(pack_card)

        # Separated Payment & Machine ID box (concise)
        sav_card = QFrame()
        sav_card.setStyleSheet(
            f"background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_STRONG}; border-radius: 9px;"
        )
        sl = QHBoxLayout(sav_card)
        sl.setContentsMargins(12, 8, 12, 8)
        sl.setSpacing(8)
        pay_ar = f"{ltr('CIH Bank')} و {ltr('Simple')} و {ltr('Attijariwafa bank')}"
        id_txt = QLabel(f"\u200fالدفع المحلي: {pay_ar}  \u200f·  رقم جهازك ({ltr(self._machine_id)}) مربوط بمفتاح التفعيل")
        id_txt.setWordWrap(True)
        id_txt.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        id_txt.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
        sl.addWidget(id_txt, 1)
        root.addWidget(sav_card)

        # Action row
        actions = QHBoxLayout()
        actions.setSpacing(8)

        wa_btn = QPushButton("اشترك في برو الآن")
        wa_btn.setLayoutDirection(Qt.RightToLeft)
        wa_btn.setCursor(Qt.PointingHandCursor)
        wa_btn.setFixedHeight(36)
        wa_btn.setStyleSheet(Theme.zugzwang_primary_button(radius=8))
        wa_btn.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(format_whatsapp_order_url("pro", self._machine_id))))

        ok_btn = QPushButton("متابعة المجاني")
        ok_btn.setLayoutDirection(Qt.RightToLeft)
        ok_btn.setCursor(Qt.PointingHandCursor)
        ok_btn.setFixedHeight(36)
        ok_btn.setStyleSheet(Theme.zugzwang_button(radius=8))
        ok_btn.clicked.connect(self.accept)

        actions.addWidget(wa_btn, 1)
        actions.addWidget(ok_btn, 1)
        root.addLayout(actions)
