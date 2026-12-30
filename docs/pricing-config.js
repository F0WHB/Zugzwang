/* Centralized Pricing & Promotion Configuration for ZUGZWANG Web & Landing Page */
window.ZUGZWANG_PRICING_CONFIG = {
  whatsappNumber: "212663007212",
  paymentMethods: ["CIH Bank", "Simple", "Attijariwafa bank"],
  headline: "فرص أكثر، وقت أقل، وتقديمات بلا حدود — \u2066ZUGZWANG\u2069",
  subheadline:
    "منصة متكاملة لأتمتة التقديم على عروض \u2066Ausbildung\u2069 في ألمانيا من البحث حتى الإرسال",
  coreBenefits: [
    "البحث عن شركات ومؤسسات \u2066Ausbildung\u2069 تلقائياً",
    "إنشاء \u2066Anschreiben\u2069 وملفات \u2066Bewerbung PDF\u2069",
    "إدارة وإرسال طلبات التقديم من مكان واحد",
  ],
  launchOffer: {
    enabled: true,
    badge: "عرض الإطلاق",
    note: "الدفع متاح محلياً عبر \u2066CIH Bank · Simple · Attijariwafa bank\u2069 وتفعيل فوري بمفتاح \u2066ZUG2\u2069",
  },
  savingsExplanation:
    "خطة شهر واحد (\u2066149 DH\u2069) مناسبة للبداية السريعة، بينما خطة 3 أشهر (\u2066199 DH\u2069، أي 66 درهم/شهر) تمنحك استمرارية كاملة بتكلفة أقل، ومدى الحياة (\u2066399 DH\u2069) تلغي التجديد للأبد، والباقة الكاملة (\u2066499 DH\u2069) تضيف ملف التقديم الجاهز",
  plans: [
    {
      id: "free",
      name: "FREE",
      price: 0,
      currency: "DH",
      period: "مجاناً",
      badge: "",
      featured: false,
      savings: "للتجربة اليومية",
      features: [
        "5 عمليات بحث يومياً",
        "5 ملفات PDF يومياً",
        "5 إيميلات يومياً",
        "المزايا القياسية",
      ],
      cta: "جرّب مجاناً",
    },
    {
      id: "pro_1m",
      name: "PRO 1M",
      price: 149,
      currency: "DH",
      period: "/ شهر",
      badge: "مرونة شهرية",
      featured: false,
      savings: "بداية سريعة لمدة شهر",
      features: [
        "بحث واستخراج غير محدود",
        "إنشاء \u2066Anschreiben\u2069 و \u2066PDF\u2069",
        "إرسال إيميلات بلا حدود",
        "تحديثات ودعم مباشر",
      ],
      cta: "ابدأ شهر واحد",
    },
    {
      id: "pro",
      name: "PRO 3M",
      price: 199,
      currency: "DH",
      period: "/ 3 أشهر",
      badge: "الأكثر اختياراً",
      featured: true,
      savings: "توفير — 66 درهم/شهر",
      features: [
        "بحث واستخراج غير محدود",
        "إنشاء \u2066Anschreiben\u2069 و \u2066PDF\u2069 بلا حدود",
        "إرسال إيميلات بلا حدود",
        "تحديثات مستمرة ودعم مباشر",
      ],
      cta: "اشترك 3 أشهر",
    },
    {
      id: "lifetime",
      name: "LIFETIME",
      price: 399,
      currency: "DH",
      period: "دفعة واحدة",
      badge: "أفضل قيمة",
      featured: false,
      savings: "بدون اشتراك متكرر",
      features: [
        "جميع مميزات برو الكاملة",
        "دفع لمرة واحدة فقط",
        "تحديثات مستمرة للأبد",
      ],
      cta: "اختر مدى الحياة",
    },
  ],
  ultimatePack: {
    id: "pack",
    name: "ULTIMATE PACK",
    price: 499,
    currency: "DH",
    period: "دفعة واحدة",
    badge: "الباقة الكاملة",
    subtitle: "برو مدى الحياة مع باقة \u2066Bewerbung\u2069 الكاملة",
    description:
      "تشمل وصول برو مدى الحياة + \u2066CV Lebenslauf\u2069 + \u2066Anschreiben\u2069 + إعداد \u2066Gmail\u00a0App\u00a0Password\u2069",
    features: [
      "برو مدى الحياة",
      "\u2066CV Lebenslauf + Anschreiben\u2069",
      "إعداد \u2066Gmail\u00a0App\u00a0Password\u2069",
    ],
    cta: "اطلب الباقة الكاملة",
  },
  comparison: [
    { label: "البحث واستخراج الشركات", free: "5 / يوم", pro: "غير محدود" },
    { label: "إنشاء \u2066Anschreiben\u2069 وملفات \u2066PDF\u2069", free: "5 ملفات / يوم", pro: "غير محدود + PDF كامل" },
    { label: "إرسال الإيميلات اليومية", free: "5 إيميلات / يوم", pro: "غير محدود" },
    { label: "التحديثات والدعم المباشر", free: "القياسية", pro: "تحديثات مستمرة + دعم مباشر" },
  ],
  buildWhatsappUrl(planId, accountId) {
    const plan =
      planId === "pack" || planId === "ultimate_pack"
        ? this.ultimatePack
        : this.plans.find((p) => p.id === planId) || this.plans.find((p) => p.featured) || this.plans[1];
    const idSuffix = accountId ? ` | ID: ${accountId}` : "";
    const extra =
      plan.id === "pack"
        ? " (Pro Lifetime + CV Lebenslauf + Anschreiben + Gmail App Password)"
        : "";
    const msg = `Salam, bghit n-tlob ZUGZWANG ${plan.name}${extra} (${plan.price} ${plan.currency} ${plan.period})${idSuffix}`;
    return `https://wa.me/${this.whatsappNumber}?text=${encodeURIComponent(msg)}`;
  },
};
