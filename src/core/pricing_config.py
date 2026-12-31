"""
ZUGZWANG - Centralized Pricing & Promotional Configuration
Single source of truth for all five offers (Free, Pro 1 Month, Pro 3 Months,
Lifetime, Ultimate Pack), Free vs Pro comparison rows, and WhatsApp order URLs.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import quote

LRI = "\u2066"
PDI = "\u2069"

def ltr(text: str) -> str:
    """Wrap an English/numeric token in Unicode LRI..PDI so RTL never reorders it."""
    return f"{LRI}{text}{PDI}"


_PRO_NAME = ltr("ZUGZWANG")
_AUSBILDUNG = ltr("Ausbildung")
_ANSCHREIBEN = ltr("Anschreiben")
_BEWERBUNG = ltr("Bewerbung")
_BEWERBUNG_PDF = ltr("Bewerbung PDF")
_PDF = ltr("PDF")
_ZUG2 = ltr("ZUG2")
_P_149 = ltr("149 DH")
_P_199 = ltr("199 DH")
_P_399 = ltr("399 DH")
_P_499 = ltr("499 DH")
_CV_LEBENSLAUF = ltr("CV Lebenslauf")
_CV_PLUS_ANSCHREIBEN = ltr("CV Lebenslauf + Anschreiben")
_GMAIL_APP_PASSWORD = ltr("Gmail\u00a0App\u00a0Password")

WHATSAPP_NUMBER = "212663007212"
PAYMENT_METHODS: list[str] = ["CIH Bank", "Simple", "Attijariwafa bank"]

PRICING_CONFIG: dict[str, Any] = {
    "headline": f"فرص أكثر، وقت أقل، وتقديمات بلا حدود — {_PRO_NAME}",
    "subheadline": f"منصة متكاملة لأتمتة التقديم على عروض {_AUSBILDUNG} في ألمانيا",
    "core_benefits": [
        f"البحث عن شركات {_AUSBILDUNG} تلقائياً",
        f"إنشاء {_ANSCHREIBEN} وملفات {_BEWERBUNG_PDF}",
        "إدارة وإرسال الطلبات من مكان واحد",
    ],
    "launch_offer": {
        "enabled": True,
        "badge_ar": "عرض الإطلاق",
        "note_ar": f"دفع محلي وتفعيل فوري بمفتاح {_ZUG2}",
    },
    "savings_explanation_ar": (
        f"خطة شهر واحد ({_P_149}) مناسبة للبداية السريعة، بينما خطة 3 أشهر ({_P_199} ≈ 66 درهم/شهر) "
        f"توفر لك أكثر طوال موسم التقديم، ومدى الحياة ({_P_399}) تلغي التجديد للأبد، والباقة الكاملة ({_P_499}) تضيف ملف التقديم الجاهز"
    ),
    "plans": [
        {
            "id": "free",
            "name": "FREE",
            "price": 0,
            "currency": "DH",
            "period_ar": "مجاناً",
            "badge_ar": "",
            "featured": False,
            "savings_ar": "للتجربة اليومية",
            "features_ar": [
                "5 عمليات بحث يومياً",
                "5 ملفات PDF يومياً",
                "5 إيميلات يومياً",
                "المزايا القياسية",
            ],
            "cta_ar": "جرّب مجاناً",
        },
        {
            "id": "pro_1m",
            "name": "PRO 1M",
            "price": 149,
            "currency": "DH",
            "period_ar": "/ شهر",
            "badge_ar": "مرونة شهرية",
            "featured": False,
            "savings_ar": "بداية سريعة لمدة شهر",
            "features_ar": [
                "بحث واستخراج غير محدود",
                f"إنشاء {_ANSCHREIBEN} و {_PDF}",
                "إرسال إيميلات بلا حدود",
                "تحديثات ودعم مباشر",
            ],
            "cta_ar": "ابدأ شهر واحد",
        },
        {
            "id": "pro",
            "name": "PRO 3M",
            "price": 199,
            "currency": "DH",
            "period_ar": "/ 3 أشهر",
            "badge_ar": "الأكثر اختياراً",
            "featured": True,
            "savings_ar": "توفير — 66 درهم/شهر",
            "features_ar": [
                "بحث واستخراج غير محدود",
                f"إنشاء {_ANSCHREIBEN} و {_PDF} بلا حدود",
                "إرسال إيميلات بلا حدود",
                "تحديثات مستمرة ودعم مباشر",
            ],
            "cta_ar": "اشترك 3 أشهر",
        },
        {
            "id": "lifetime",
            "name": "LIFETIME",
            "price": 399,
            "currency": "DH",
            "period_ar": "دفعة واحدة",
            "badge_ar": "أفضل قيمة",
            "featured": False,
            "savings_ar": "بدون اشتراك متكرر",
            "features_ar": [
                "جميع مميزات برو الكاملة",
                "دفع لمرة واحدة فقط",
                "تحديثات مستمرة للأبد",
            ],
            "cta_ar": "اختر مدى الحياة",
        },
    ],
    "ultimate_pack": {
        "id": "pack",
        "name": "ULTIMATE PACK",
        "price": 499,
        "currency": "DH",
        "period_ar": "دفعة واحدة",
        "badge_ar": "الباقة الكاملة",
        "subtitle_ar": f"برو مدى الحياة + باقة {_BEWERBUNG} الكاملة",
        "description_ar": f"تشمل وصول برو مدى الحياة + {_CV_LEBENSLAUF} + {_ANSCHREIBEN} + إعداد {_GMAIL_APP_PASSWORD}",
        "features_ar": [
            "برو مدى الحياة",
            _CV_PLUS_ANSCHREIBEN,
            f"إعداد {_GMAIL_APP_PASSWORD}",
        ],
        "cta_ar": "اطلب الباقة الكاملة",
    },
    "comparison": [
        ("البحث واستخراج الشركات", "5 / يوم", "غير محدود"),
        (f"إنشاء {_ANSCHREIBEN} و {_PDF}", "5 ملفات / يوم", f"غير محدود + {_PDF} كامل"),
        ("إرسال الإيميلات اليومية", "5 إيميلات / يوم", "غير محدود"),
        ("التحديثات والدعم المباشر", "القياسية", "تحديثات مستمرة + دعم مباشر"),
    ],
}


def get_plan(plan_id: str) -> dict[str, Any]:
    if plan_id in ("pack", "ultimate_pack"):
        return PRICING_CONFIG["ultimate_pack"]
    for plan in PRICING_CONFIG["plans"]:
        if plan["id"] == plan_id:
            return plan
    # Default to featured Pro 3M plan
    return next((p for p in PRICING_CONFIG["plans"] if p.get("featured")), PRICING_CONFIG["plans"][0])


def format_whatsapp_order_url(plan_id: str = "pro", machine_id: str = "") -> str:
    plan = get_plan(plan_id)
    mid_part = f" | Machine ID: {machine_id.strip()}" if machine_id.strip() else ""
    extra = " (Pro Lifetime + CV Lebenslauf + Anschreiben + Gmail App Password)" if plan["id"] == "pack" else ""
    msg = (
        f"Salam, bghit n-tlob ZUGZWANG {plan['name']}{extra} "
        f"({plan['price']} {plan['currency']} {plan['period_ar']}){mid_part}"
    )
    return f"https://wa.me/{WHATSAPP_NUMBER}?text={quote(msg)}"
