from src.ui.toast_system import ToastNotification
"""
ZUGZWANG - Activation & Pricing Modal
Clean 4-offer SaaS pricing separated from Device Activation & Key entry.
"""

from PySide6.QtCore import Qt, Signal, QSize, QUrl
from PySide6.QtGui import QColor, QGuiApplication, QDesktopServices
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QLineEdit, QFrame, QPushButton, QSizePolicy,
)
from qfluentwidgets import FluentIcon, IconWidget, InfoBarPosition
from .theme import Theme
from ..core.security import LicenseManager


class ActivationDialog(QDialog):
    """Streamlined Activation & 4-Offer Pricing modal."""

    activated = Signal()
    open_send_requested = Signal()

    def __init__(self, parent=None, startup_prompt: bool = False):
        super().__init__(parent)
        self._startup_prompt = startup_prompt
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Dialog)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._build_ui()

    def _build_ui(self):
        dialog_layout = QVBoxLayout(self)
        dialog_layout.setContentsMargins(0, 0, 0, 0)

        self.container = QFrame(self)
        self.container.setObjectName("MainContainer")
        self.container.setLayoutDirection(Qt.RightToLeft)
        self.container.setStyleSheet(
            f"QFrame#MainContainer {{ background: {Theme.BG_ZINC}; border: 1px solid {Theme.BORDER_LIGHT}; border-radius: 14px; }}"
        )
        from ..core.pricing_config import PRICING_CONFIG, PAYMENT_METHODS, format_whatsapp_order_url

        cfg = PRICING_CONFIG
        self.setFixedWidth(820)
        self.container.setFixedWidth(820)
        dialog_layout.addWidget(self.container)

        layout = QVBoxLayout(self.container)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(12)
        layout.setSizeConstraint(QVBoxLayout.SetFixedSize)

        def open_url(url: str):
            QDesktopServices.openUrl(QUrl(url))

        # ── 1. HEADER ──
        header = QHBoxLayout()
        header.setSpacing(12)

        icon_chip = QFrame()
        icon_chip.setFixedSize(36, 36)
        icon_chip.setStyleSheet(f"background: {Theme.ACCENT_SOFT}; border: 1px solid {Theme.ACCENT_BORDER}; border-radius: 9px;")
        chip_l = QVBoxLayout(icon_chip)
        chip_l.setContentsMargins(0, 0, 0, 0)
        icon_type = getattr(FluentIcon, "SHIELD", FluentIcon.VPN)
        icon = IconWidget(icon_type)
        icon.setFixedSize(17, 17)
        icon.setIcon(icon_type.icon(color=QColor(Theme.ACCENT_ACTIVE_TEXT)))
        icon.setStyleSheet("background: transparent;")
        chip_l.addWidget(icon, 0, Qt.AlignCenter)
        header.addWidget(icon_chip, 0, Qt.AlignVCenter)

        title = QLabel(f"\u200f{cfg['headline']}")
        title.setWordWrap(True)
        title.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        title.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; background: transparent; border: none; "
            f"font-family: 'Google Sans', sans-serif; font-size: 16px; font-weight: 700;"
        )
        header.addWidget(title, 1, Qt.AlignVCenter)

        launch = cfg.get("launch_offer", {})
        if launch.get("enabled") and launch.get("badge_ar"):
            launch_lbl = QLabel(f"\u200f{launch['badge_ar']}")
            launch_lbl.setStyleSheet(
                f"background: {Theme.SUCCESS_SOFT_HEX}; color: {Theme.SUCCESS}; "
                f"border: 1px solid {Theme.SUCCESS_BORDER}; border-radius: 6px; padding: 3px 10px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 10.5px; font-weight: 700;"
            )
            header.addWidget(launch_lbl, 0, Qt.AlignVCenter)

        close_x = QPushButton("✕")
        close_x.setFixedSize(26, 26)
        close_x.setCursor(Qt.PointingHandCursor)
        close_x.setStyleSheet(
            f"QPushButton {{ background: transparent; color: {Theme.TEXT_TERTIARY}; border: none; border-radius: 13px; font-size: 13px; }}"
            f"QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; color: {Theme.TEXT_PRIMARY}; }}"
        )
        close_x.clicked.connect(self._on_exit_clicked)
        header.addWidget(close_x, 0, Qt.AlignVCenter)
        layout.addLayout(header)

        # ── 2. OFFERS ZONE (3 COLUMNS + HORIZONTAL 500 DH PACK) ──
        tiers_row = QHBoxLayout()
        tiers_row.setSpacing(10)
        for plan in cfg["plans"]:
            is_feat = bool(plan.get("featured"))
            is_free = plan["id"] == "free"
            t_card = QFrame()
            border_c = Theme.ACCENT_PRIMARY if is_feat else Theme.BORDER_LIGHT
            bg_c = Theme.BG_SURFACE_2 if is_feat else Theme.BG_INPUT_ALT
            bw = "1.5px" if is_feat else "1px"
            t_card.setStyleSheet(f"QFrame {{ background: {bg_c}; border: {bw} solid {border_c}; border-radius: 10px; }}")
            tl = QVBoxLayout(t_card)
            tl.setContentsMargins(12, 11, 12, 11)
            tl.setSpacing(5)

            top_t = QHBoxLayout()
            p_name = QLabel(plan["name"])
            p_name.setLayoutDirection(Qt.LeftToRight)
            p_name.setStyleSheet(
                f"color: {Theme.ACCENT_ACTIVE_TEXT if is_feat else Theme.TEXT_SECONDARY}; "
                "font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;"
            )
            top_t.addWidget(p_name)
            top_t.addStretch(1)
            if plan.get("badge_ar"):
                b_lbl = QLabel(f"\u200f{plan['badge_ar']}")
                b_lbl.setStyleSheet(
                    f"background: {Theme.ACCENT_SOFT if is_feat else Theme.SUCCESS_SOFT_HEX}; "
                    f"color: {Theme.ACCENT_ACTIVE_TEXT if is_feat else Theme.SUCCESS}; "
                    "border: none; border-radius: 5px; padding: 2px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
                )
                top_t.addWidget(b_lbl)
            tl.addLayout(top_t)

            price_row = QHBoxLayout()
            price_row.setSpacing(6)
            price_lbl = QLabel(f"{plan['price']} {plan['currency']}")
            price_lbl.setLayoutDirection(Qt.LeftToRight)
            price_lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 20px; font-weight: 700; background: transparent; border: none;")
            period_lbl = QLabel(f"\u200f{plan['period_ar']}")
            period_lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 500; background: transparent; border: none;")
            price_row.addWidget(price_lbl, 0, Qt.AlignVCenter)
            price_row.addWidget(period_lbl, 0, Qt.AlignVCenter)
            price_row.addStretch(1)
            tl.addLayout(price_row)

            if plan.get("savings_ar"):
                sav_lbl = QLabel(f"\u200f{plan['savings_ar']}")
                sav_lbl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
                sav_color = Theme.SUCCESS if not is_free else Theme.TEXT_TERTIARY
                sav_lbl.setStyleSheet(f"color: {sav_color}; font-family: 'Google Sans', sans-serif; font-size: 10.5px; font-weight: 600; background: transparent; border: none; margin-bottom: 2px;")
                tl.addWidget(sav_lbl)

            for feat in plan["features_ar"]:
                f_lbl = QLabel(f"\u200f✓  {feat}")
                f_lbl.setWordWrap(True)
                f_lbl.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
                f_lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 11.5px; background: transparent; border: none;")
                tl.addWidget(f_lbl)

            tl.addStretch(1)
            tl.addSpacing(4)
            cta_btn = QPushButton(plan["cta_ar"])
            cta_btn.setLayoutDirection(Qt.RightToLeft)
            cta_btn.setCursor(Qt.PointingHandCursor)
            cta_btn.setFixedHeight(32)
            if is_free:
                cta_btn.setStyleSheet(Theme.zugzwang_button(radius=8) + "QPushButton { font-size: 12px; padding: 0 8px; }")
                cta_btn.clicked.connect(self._on_exit_clicked)
            elif is_feat:
                cta_btn.setStyleSheet(Theme.zugzwang_primary_button(radius=8) + "QPushButton { font-size: 12px; padding: 0 8px; }")
                cta_btn.clicked.connect(lambda _c=False, pid=plan["id"]: open_url(format_whatsapp_order_url(pid, self.mid_field.text().strip())))
            else:
                cta_btn.setStyleSheet(
                    f"QPushButton {{ background: {Theme.BG_ZINC}; color: {Theme.ACCENT_ACTIVE_TEXT}; "
                    f"border: 1px solid {Theme.ACCENT_BORDER}; border-radius: 8px; "
                    f"font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 600; padding: 0 8px; }}"
                    f"QPushButton:hover {{ background: {Theme.ACCENT_SOFT}; border-color: {Theme.ACCENT_PRIMARY}; }}"
                )
                cta_btn.clicked.connect(lambda _c=False, pid=plan["id"]: open_url(format_whatsapp_order_url(pid, self.mid_field.text().strip())))
            tl.addWidget(cta_btn)
            tiers_row.addWidget(t_card, 1)

        layout.addLayout(tiers_row)

        # Horizontal 4th Offer: ULTIMATE PACK — 499 DH
        is_dark = (Theme.MODE == "dark")
        pack = cfg["ultimate_pack"]
        pack_card = QFrame()
        pack_card.setObjectName("UltimatePackCard")
        if is_dark:
            pack_card.setStyleSheet(
                f"QFrame#UltimatePackCard {{ background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_STRONG}; border-radius: 10px; }}"
            )
        else:
            pack_card.setStyleSheet(
                f"QFrame#UltimatePackCard {{ background: {Theme.WARNING_SOFT}; border: 1.5px solid {Theme.WARNING}; border-radius: 10px; }}"
            )
        pack_hl = QHBoxLayout(pack_card)
        pack_hl.setContentsMargins(14, 10, 14, 10)
        pack_hl.setSpacing(14)

        pack_info = QVBoxLayout()
        pack_info.setSpacing(3)
        pack_head = QHBoxLayout()
        pack_head.setSpacing(8)
        pack_tag = QLabel(pack["name"])
        pack_tag.setLayoutDirection(Qt.LeftToRight)
        pack_tag.setStyleSheet(f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 700; background: transparent; border: none;")
        pack_badge = QLabel(f"\u200f{pack['badge_ar']}")
        pack_badge.setStyleSheet(
            f"background: {Theme.WARNING_SOFT if is_dark else Theme.BG_ZINC}; color: {Theme.WARNING}; "
            f"border: {'none' if is_dark else f'1px solid {Theme.WARNING}'}; "
            f"border-radius: 5px; padding: 2px 7px; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 700;"
        )
        pack_sub = QLabel(f"\u200f{pack['subtitle_ar']}")
        pack_sub.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        pack_sub.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        pack_head.addWidget(pack_tag)
        pack_head.addWidget(pack_badge)
        pack_head.addWidget(pack_sub)
        pack_head.addStretch(1)
        pack_info.addLayout(pack_head)

        pack_desc = QLabel(f"\u200f{pack['description_ar']}")
        pack_desc.setWordWrap(True)
        pack_desc.setAlignment(Qt.AlignRight | Qt.AlignAbsolute | Qt.AlignVCenter)
        pack_desc.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 500; background: transparent; border: none;")
        pack_info.addWidget(pack_desc)
        pack_hl.addLayout(pack_info, 1)

        pack_price_col = QVBoxLayout()
        pack_price_col.setSpacing(0)
        pack_price_lbl = QLabel(f"{pack['price']} {pack['currency']}")
        pack_price_lbl.setLayoutDirection(Qt.LeftToRight)
        pack_price_lbl.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 18px; font-weight: 700; background: transparent; border: none;")
        pack_per_lbl = QLabel(f"\u200f{pack['period_ar']}")
        pack_per_lbl.setAlignment(Qt.AlignCenter)
        pack_per_lbl.setStyleSheet(f"color: {Theme.WARNING}; font-family: 'Google Sans', sans-serif; font-size: 10px; font-weight: 600; background: transparent; border: none;")
        pack_price_col.addWidget(pack_price_lbl)
        pack_price_col.addWidget(pack_per_lbl)

        pack_cta = QPushButton(pack["cta_ar"])
        pack_cta.setLayoutDirection(Qt.RightToLeft)
        pack_cta.setCursor(Qt.PointingHandCursor)
        pack_cta.setFixedHeight(32)
        if is_dark:
            pack_cta.setStyleSheet(
                f"QPushButton {{ background: {Theme.BG_ZINC}; color: {Theme.WARNING}; border: 1px solid {Theme.WARNING}; border-radius: 8px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 700; padding: 0 14px; }}"
                f"QPushButton:hover {{ background: {Theme.WARNING}; color: #141415; }}"
            )
        else:
            pack_cta.setStyleSheet(
                f"QPushButton {{ background: {Theme.WARNING}; color: #FFFFFF; border: none; border-radius: 8px; "
                f"font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 700; padding: 0 14px; }}"
                f"QPushButton:hover {{ background: {Theme.WARNING_HOVER}; }}"
            )
        pack_cta.clicked.connect(lambda: open_url(format_whatsapp_order_url("pack", self.mid_field.text().strip())))
        pack_hl.addLayout(pack_price_col, 0)
        pack_hl.addWidget(pack_cta, 0)
        layout.addWidget(pack_card)

        # ── 3. SEPARATED DEVICE ACTIVATION & PAYMENT ZONE ──
        act_zone = QFrame()
        act_zone.setObjectName("ActivationZone")
        act_zone.setStyleSheet(
            f"QFrame#ActivationZone {{ background: {Theme.BG_SURFACE_2}; border: 1px solid {Theme.BORDER_STRONG}; border-radius: 10px; }}"
        )
        az_l = QVBoxLayout(act_zone)
        az_l.setContentsMargins(14, 11, 14, 11)
        az_l.setSpacing(8)

        az_top = QHBoxLayout()
        az_top.setSpacing(8)
        az_title = QLabel("تفعيل الجهاز")
        az_title.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Google Sans', sans-serif; font-size: 12px; font-weight: 700; background: transparent; border: none;")
        az_pay_lbl = QLabel("· الدفع:")
        az_pay_lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; background: transparent; border: none;")
        az_pay_vals = QLabel(" · ".join(PAYMENT_METHODS))
        az_pay_vals.setLayoutDirection(Qt.LeftToRight)
        az_pay_vals.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 600; background: transparent; border: none;")
        az_top.addWidget(az_title)
        az_top.addWidget(az_pay_lbl)
        az_top.addWidget(az_pay_vals)
        az_top.addStretch(1)

        mid_lbl = QLabel("رقم الجهاز:")
        mid_lbl.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; background: transparent; border: none; font-family: 'Google Sans', sans-serif; font-size: 11px; font-weight: 600;")
        az_top.addWidget(mid_lbl)

        self.mid_field = QLabel()
        self.mid_field.setLayoutDirection(Qt.LeftToRight)
        self.mid_field.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.mid_field.setStyleSheet(f"color: {Theme.TEXT_PRIMARY}; font-family: 'Menlo', monospace; font-size: 11px; letter-spacing: 0.4px; background: transparent; border: none;")
        az_top.addWidget(self.mid_field)

        copy_btn = QPushButton()
        copy_btn.setFixedSize(24, 24)
        copy_btn.setCursor(Qt.PointingHandCursor)
        copy_btn.setToolTip("نسخ رقم الجهاز")
        copy_btn.setIcon(FluentIcon.COPY.icon(color=QColor(Theme.TEXT_SECONDARY)))
        copy_btn.setIconSize(QSize(13, 13))
        copy_btn.setStyleSheet(f"QPushButton {{ background: transparent; border: none; }} QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; border-radius: 12px; }}")
        copy_btn.clicked.connect(self._copy_id)
        az_top.addWidget(copy_btn)
        az_l.addLayout(az_top)

        key_row = QHBoxLayout()
        key_row.setSpacing(8)
        self.key_input = QLineEdit()
        self.key_input.setLayoutDirection(Qt.LeftToRight)
        self.key_input.setPlaceholderText("ZUG2-L-... or ZUG2-M...")
        self.key_input.setFixedHeight(34)
        self.key_input.setAttribute(Qt.WA_MacShowFocusRect, 0)
        self.key_input.setStyleSheet(f"""
            QLineEdit {{
                background: {Theme.BG_INPUT};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 8px;
                color: {Theme.TEXT_PRIMARY};
                font-family: "SF Mono", "Menlo", monospace;
                font-size: 12px; padding: 4px 10px; letter-spacing: 0.8px;
                outline: none;
            }}
            QLineEdit:focus {{
                border: 1px solid {Theme.ACCENT_PRIMARY};
                background: {Theme.BG_INPUT};
                outline: none;
            }}
        """)
        self.key_input.textChanged.connect(self._on_key_changed)
        key_row.addWidget(self.key_input, 1)

        self.activate_btn = QPushButton("تفعيل المفتاح")
        self.activate_btn.setLayoutDirection(Qt.RightToLeft)
        self.activate_btn.setFixedHeight(34)
        self.activate_btn.setCursor(Qt.PointingHandCursor)
        self.activate_btn.setProperty("isValid", False)
        self.activate_btn.setStyleSheet(f"""
            QPushButton {{
                background: {Theme.BTN_DISABLED_BG};
                color: {Theme.BTN_DISABLED_TEXT};
                border: 1px solid {Theme.BORDER_LIGHT};
                border-radius: 8px;
                font-family: 'Google Sans', sans-serif;
                font-size: 12.5px; font-weight: 600;
                padding: 0 18px;
            }}
            QPushButton:disabled {{
                background: {Theme.BTN_DISABLED_BG};
                color: {Theme.BTN_DISABLED_TEXT};
            }}
            QPushButton[isValid="true"] {{
                background: {Theme.ACCENT_PRIMARY};
                color: {Theme.ACCENT_INK};
                border: none;
            }}
            QPushButton[isValid="true"]:hover {{
                background: {Theme.ACCENT_HOVER};
            }}
        """)
        self.activate_btn.setEnabled(False)
        self.activate_btn.clicked.connect(self._activate)
        key_row.addWidget(self.activate_btn, 0)
        az_l.addLayout(key_row)
        layout.addWidget(act_zone)

        self._refresh_machine_id()

        if self.parent():
            self.adjustSize()
            center = self.parent().geometry().center()
            self.move(center.x() - self.width() // 2, center.y() - self.height() // 2)

    def _on_key_changed(self, text: str):
        clean = (text or "").strip().upper()
        if clean.startswith("ZUG") and not clean.startswith("ZUG2") and len(clean.replace("-", "")) <= 15:
            raw_hex = clean.replace("-", "")
            parts = [raw_hex[:3], raw_hex[3:7], raw_hex[7:11], raw_hex[11:15]]
            formatted = "-".join(p for p in parts if p)
            if formatted != text:
                self.key_input.blockSignals(True)
                self.key_input.setText(formatted)
                self.key_input.setCursorPosition(len(formatted))
                self.key_input.blockSignals(False)

        norm_len = len(clean.replace("-", "").replace(" ", ""))
        is_valid = norm_len >= 15
        if self.activate_btn.property("isValid") != is_valid:
            self.activate_btn.setProperty("isValid", is_valid)
            self.activate_btn.setEnabled(is_valid)
            self.activate_btn.style().unpolish(self.activate_btn)
            self.activate_btn.style().polish(self.activate_btn)

    def _on_open_send(self):
        self.open_send_requested.emit()
        self.accept()

    def _on_exit_clicked(self):
        self.reject()

    def _copy_id(self):
        machine_id = self.mid_field.text().strip()
        if not machine_id:
            self._refresh_machine_id()
            machine_id = self.mid_field.text().strip()
        QGuiApplication.clipboard().setText(machine_id)
        ToastNotification.success("تم النسخ", "تم نسخ رقم الجهاز بنجاح.", duration=2000, position=InfoBarPosition.TOP, parent=self)

    def _refresh_machine_id(self):
        machine_id = (LicenseManager.get_machine_id() or "").strip().upper()
        self.mid_field.setText(machine_id)

    def _activate(self):
        key = self.key_input.text().strip()
        if not key:
            ToastNotification.error("مطلوب", "عافاك دخل مفتاح التفعيل ديالك.", duration=3000, parent=self)
            return

        if LicenseManager.activate(key):
            self.activated.emit()
            self.accept()
        else:
            ToastNotification.error("مفتاح غير صالح", "هاد المفتاح ما خدامش مع هاد الجهاز.", duration=4000, parent=self)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key_Escape:
            self.reject()
        super().keyPressEvent(event)
