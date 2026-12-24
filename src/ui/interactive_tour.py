"""
ZUGZWANG - Full-App Interactive Navigation Walkthrough
Guides brand-new users through every tab and core button one click at a time,
waiting for interaction before advancing to the next control.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtCore import QEvent, QPoint, QRect, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPainterPath, QPen, QRegion
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from ..core.config import config_manager
from ..core.i18n import get_language, tr
from .theme import Theme


@dataclass(frozen=True)
class TourStep:
    page_idx: int
    target_fn: Callable[[object], QWidget | None]
    mode: str  # "click" | "input" | "click_or_next"
    title: str
    body: str
    sample_text: str = ""
    on_enter: Callable[[object], None] | None = None


def _ensure_edit_template_mode(mw, enabled: bool) -> None:
    ep = mw._page_instances.get(7)
    if ep is None:
        return
    is_tpl = bool(getattr(ep, "_is_template_mode", False))
    if enabled and not is_tpl and hasattr(ep, "_edit_template"):
        ep._edit_template()
        QApplication.processEvents()
    elif not enabled and is_tpl and hasattr(ep, "_cancel_template_mode"):
        ep._cancel_template_mode()
        QApplication.processEvents()


_TOUR_CHROME: dict[str, dict[str, str]] = {
    "en": {
        "step_of": "STEP {n}/{total}",
        "wait_click": "👆 Click inside the green box",
        "wait_input": "👆 Check this spot, then click Next",
        "try_sample": 'TRY "{val}"',
        "back": "← BACK",
        "next": "NEXT →",
        "skip": "Skip",
        "finish": "DONE ✓",
    },
    "ar": {
        "step_of": "{n}/{total}",
        "wait_click": "👆 اضغط داخل المربع الأخضر",
        "wait_input": "👆 اطّلع على هذا المكان ثم اضغط التالي",
        "try_sample": 'جرّب "{val}"',
        "back": "← رجوع",
        "next": "التالي →",
        "skip": "تخطي",
        "finish": "تم ✓",
    },
    "fr": {
        "step_of": "{n}/{total}",
        "wait_click": "👆 Cliquez dans le cadre vert",
        "wait_input": "👆 Regardez ici puis cliquez sur Suivant",
        "try_sample": 'ESSAYER "{val}"',
        "back": "← RETOUR",
        "next": "SUIVANT →",
        "skip": "Passer",
        "finish": "TERMINÉ ✓",
    },
    "de": {
        "step_of": "{n}/{total}",
        "wait_click": "👆 Klicke in den grünen Rahmen",
        "wait_input": "👆 Hier ansehen, dann auf Weiter klicken",
        "try_sample": 'TEST: "{val}"',
        "back": "← ZURÜCK",
        "next": "WEITER →",
        "skip": "Beenden",
        "finish": "FERTIG ✓",
    },
}


_TOUR_TEXTS: dict[str, list[tuple[str, str, str]]] = {
    "en": [
        ("Welcome to Dashboard", "This home screen shows how many leads and emails you have saved.", ""),
        ("Start a New Search", "Click NEW SEARCH here to open the company search page.", ""),
        ("Pick a Source", "Click Google Maps here (best place to find company emails & phones).", ""),
        ("Type What You Want", "Write the job or business you are looking for (example: Bäckerei).", "Bäckerei"),
        ("Type a City", "Write which city to search in (example: Berlin).", "Berlin"),
        ("Launch Search", "Click START SEARCH when ready (or click Next to continue the tour).", ""),
        ("Open Monitor", "Click Monitor here to watch live progress and pause/stop anytime.", ""),
        ("Open Results", "Click Results here to see every company you collected.", ""),
        ("Search & Filter Leads", "Type any word in Search, or click Source / Verified / City / Columns to filter companies.", ""),
        ("Inspect Company Row", "Click any row in this table to view website, phone, and contact details on the right.", ""),
        ("Import Extra Leads", "Click IMPORT to bring companies from Excel, CSV, SQLite, or your clipboard.", ""),
        ("Save / Export Leads", "Click EXPORT anytime to download your companies as Excel, Word, or CSV.", ""),
        ("Send Leads to Queue", "Click ADD TO QUEUE (green) to send companies with emails straight to the Send tab.", ""),
        ("Open Letters", "Click Letters here to prepare your CV and cover letter PDFs.", ""),
        ("Add Your Info", "Click SET YOUR INFORMATION to type your name, phone, address, and email.", ""),
        ("Edit Letter Template", "Click EDIT ANSCHREIBEN to change your master letter text (one template used for all companies).", ""),
        ("Auto-Fill {{Variables}}", "Don't delete green {{CODES}} like {{FIRMA}} or {{SENDER_NAME}} — Zugzwang fills them for each company automatically! Click any code to insert it.", ""),
        ("Save Your Template", "When done editing, click Save template here to apply your changes cleanly.", ""),
        ("Choose PDF Style", "Full Mappe = 1 merged PDF. Letter+CV = combined letter & CV. Separate = individual files.", ""),
        ("Upload & Order Files", "Click Deckblatt, Lebenslauf, and Zeugnisse to add your PDFs. Drag ≡ to change order.", ""),
        ("Check Finished PDF", "Click PREVIEW PDF to make sure your application looks clean before sending.", ""),
        ("Import Companies", "Click IMPORT LEADS to bring your searched companies (or CSV) into Letters.", ""),
        ("Update Letters", "Changed your text or info? Click REGENERATE ALL to refresh every company's PDF.", ""),
        ("Move to Send Tab", "Click SEND ALL TO QUEUE when done to load all PDFs into the Send page.", ""),
        ("Open Send", "Click Send here when you are ready to email the companies.", ""),
        ("Your Gmail Address", "Type your sending Gmail email address here.", ""),
        ("Gmail App Password", "Put your 16-letter Google App Password here (NEVER your normal Gmail login password!).", ""),
        ("Multi-Account Pool", "Click POOL to add extra Gmail accounts (with 16-letter App Passwords). Keep Pairs rotation (~100/day per Gmail), click Test on each account, then Done.", ""),
        ("Test Gmail Connection", "Click TEST CONNECTION first and wait for the green Connected dot.", ""),
        ("Email Subject Line", "Write your email title here. Tags like {{BERUF}} fill in each job automatically.", ""),
        ("Email Message & Files", "Write a short message here. Use {} to add {{FIRMA}}, and + to attach extra files.", ""),
        ("Delay & Batch Safety", "Wait time (25–35s) and batch limit keep Gmail from blocking your account.", ""),
        ("Manage Queue List", "Click + to load leads from database or CSV into your waiting list below.", ""),
        ("Clean Duplicates & Sent", "Click CLEAN to remove duplicates and PURGE SENT to skip people already emailed.", ""),
        ("Test With 1 Email", "Click SEND ONE first to send 1 email and double-check everything looks right.", ""),
        ("Send All Campaign", "Click SEND ALL to email every company in your queue! Click STOP anytime to pause.", ""),
        ("Open Settings", "Click Settings here to change language, speed, or Gmail Sender Pool accounts.", ""),
        ("Open Logs", "Click Logs here if you ever need to check activity details.", ""),
        ("Need Help Anytime?", "Click Help here anytime to replay this guide or message support. You're ready!", ""),
    ],
    "ar": [
        ("مرحباً بك في لوحة التحكم", "هذه الشاشة الرئيسية تعرض عدد الشركات والإيميلات المحفوظة.", ""),
        ("ابدأ بحثاً جديداً", "اضغط «بحث جديد» هنا لفتح صفحة البحث عن الشركات.", ""),
        ("اختر المصدر", "اضغط Google Maps هنا (أفضل مصدر لإيميلات وهواتف الشركات).", ""),
        ("اكتب المهنة المطلوبة", "اكتب العمل الذي تبحث عنه (مثلاً: Bäckerei).", "Bäckerei"),
        ("اكتب المدينة", "اكتب اسم المدينة للبحث فيها (مثلاً: Berlin).", "Berlin"),
        ("ابدأ البحث", "اضغط START SEARCH عند الجاهزية (أو التالي لإكمال الجولة).", ""),
        ("افتح المراقبة", "اضغط «المراقبة» هنا لمتابعة البحث مباشرة أو إيقافه.", ""),
        ("افتح النتائج", "اضغط «النتائج» هنا لرؤية كل الشركات التي جمعتها.", ""),
        ("بحث وتصفية الشركات", "ابحث بالاسم هنا أو صفِّ النتائج حسب المصدر أو الحالة (موثّق/إيميل) أو المدينة.", ""),
        ("جدول الشركات والتفاصيل", "اضغط على أي شركة هنا لعرض هاتفها وموقعها وروابطها في اليسار/اليمين.", ""),
        ("جلب شركات من ملف", "اضغط «استيراد» لجلب شركات من ملف Excel أو CSV أو الحافظة.", ""),
        ("تصدير الملفات", "اضغط «تصدير» في أي وقت لحفظ الشركات في ملف Excel أو Word أو CSV.", ""),
        ("نقل لقائمة الإرسال", "اضغط الزر الأخضر «إضافة إلى القائمة» لإرسال كل الشركات التي لها إيميل إلى تبويب الإرسال.", ""),
        ("افتح الرسائل", "اضغط «الرسائل» هنا لتجهيز سيرتك الذاتية (CV) ورسالة التقديم.", ""),
        ("أدخل معلوماتك", "اضغط «إدخال بياناتك» لكتابة اسمك وهاتفك وعنوانك وإيميلك.", ""),
        ("تعديل نص الرسالة الرئيسي", "اضغط «تعديل نص الرسالة» هنا لفتح القالب العام الذي يُنشئ الخطاب لكل شركة.", ""),
        ("شرح المتغيرات الخضراء {{...}}", "لا تحذف الأكواد الخضراء مثل {{FIRMA}} أو {{SENDER_NAME}} — البرنامج يبدّلها تلقائياً باسم كل شركة وبياناتك! اضغط أي متغير لإدراجه.", ""),
        ("حفظ القالب", "عند الانتهاء من التعديل اضغط «حفظ القالب» هنا لتطبيق النص الجديد.", ""),
        ("اختر شكل الملف", "ملف كامل = PDF واحد. رسالة+CV = مدمجان. ملفات منفصلة = كل ملف لوحده.", ""),
        ("أضف ورتّب الملفات", "اضغط على الغلاف والسيرة والشهادات لإضافة ملفات PDF، واسحب ≡ للترتيب.", ""),
        ("معاينة الـ PDF", "اضغط «معاينة الـ PDF» لترى شكل ملف التقديم النهائي قبل الإرسال.", ""),
        ("جلب الشركات", "اضغط «جلب الشركات» لتحميل الشركات من البحث أو ملف CSV إلى هنا.", ""),
        ("تحديث الرسائل", "إذا عدّلت النص أو معلوماتك اضغط «إعادة توليد الكل» لتحديث كل الملفات.", ""),
        ("إرسال لقائمة البريد", "اضغط «إرسال الكل للقائمة» عندما تجهز لنقل كل الملفات إلى تبويب الإرسال.", ""),
        ("افتح الإرسال", "اضغط «الإرسال» هنا عندما تكون جاهزاً لإرسال الإيميلات.", ""),
        ("بريدك المرسِل", "اكتب هنا عنوان Gmail الذي ستُرسل منه طلباتك.", ""),
        ("كلمة مرور التطبيق", "ضع كود App Password من جوجل (16 حرفاً) — لا تستعمل كلمة سر Gmail العادية أبداً!", ""),
        ("تدوير عدة حسابات", "اضغط «المجموعة» لإضافة حسابات Gmail إضافية مع كلمة مرور التطبيق (16 خانة). اختر «تناوب ثنائي» (~100 رسالة/يوم لكل حساب) واضغط اختبار ثم تم.", ""),
        ("اختبار الاتصال", "اضغط «اختبار الاتصال» وتأكد من ظهور نقطة «متصل» الخضراء قبل الإرسال.", ""),
        ("عنوان الإيميل", "عدّل موضوع الإيميل هنا؛ الرمز {{BERUF}} يضع اسم المهنة تلقائياً.", ""),
        ("نص الرسالة والمرفقات", "اكتب رسالة قصيرة هنا، واستعمل {} لإدراج اسم الشركة و + لإرفاق ملفات إضافية.", ""),
        ("الفاصل الزمني والأمان", "حدد ثواني الانتظار بين كل إيميل (مثلاً 25-35 ثانية) وحجم الدفعة لحماية حسابك.", ""),
        ("إدارة قائمة الإرسال", "اضغط + هنا لتحميل الإيميلات من قاعدة البيانات أو ملف CSV إلى القائمة.", ""),
        ("تنظيف المكرر والمرسَل", "اضغط «تنظيف» لحذف الإيميلات المكررة و«مسح المرسل» لتجنب إعادة الإرسال لنفس الشركة.", ""),
        ("تجربة إيميل واحد", "اضغط «إرسال واحد» أولاً لتجربة إيميل واحد والتأكد أن كل شيء يظهر بشكل ممتاز.", ""),
        ("بدء الإرسال للكل", "عند التأكد، اضغط الزر الأخضر «إرسال الكل»! ويمكنك الضغط على «إيقاف» في أي لحظة.", ""),
        ("افتح الإعدادات", "اضغط «الإعدادات» هنا لتغيير اللغة أو سرعة البحث أو حسابات الإرسال.", ""),
        ("افتح السجلات", "اضغط «السجلات» هنا إذا أردت رؤية تفاصيل عمل البرنامج.", ""),
        ("تحتاج مساعدة؟", "اضغط «مساعدة» في أي وقت لإعادة هذا الشرح أو مراسلة الدعم. بالتوفيق!", ""),
    ],
    "fr": [
        ("Bienvenue sur le Tableau de bord", "Cet écran affiche vos entreprises et e-mails enregistrés.", ""),
        ("Nouvelle recherche", "Cliquez sur NOUVELLE RECHERCHE pour chercher des entreprises.", ""),
        ("Choisir une source", "Cliquez sur Google Maps ici (idéal pour e-mails et téléphones).", ""),
        ("Taper le métier", "Écrivez le métier recherché (ex. Bäckerei).", "Bäckerei"),
        ("Taper une ville", "Écrivez la ville ciblée (ex. Berlin).", "Berlin"),
        ("Lancer la recherche", "Cliquez sur START SEARCH (ou Suivant pour continuer la visite).", ""),
        ("Ouvrir Suivi", "Cliquez sur Suivi ici pour voir l'avancement en direct.", ""),
        ("Ouvrir Résultats", "Cliquez sur Résultats ici pour voir toutes vos entreprises.", ""),
        ("Rechercher et filtrer", "Tapez un mot ou filtrez par source, e-mail vérifié, ville et colonnes.", ""),
        ("Tableau des entreprises", "Cliquez sur une ligne pour voir site web, téléphone et réseaux à droite.", ""),
        ("Importer des contacts", "Cliquez sur IMPORTER pour ajouter des entreprises depuis Excel, CSV ou presse-papiers.", ""),
        ("Exporter en Excel / CSV", "Cliquez sur EXPORTER à tout moment pour télécharger la liste.", ""),
        ("Envoyer vers la file", "Cliquez sur AJOUTER À LA FILE (vert) pour envoyer les e-mails vers l'onglet Envoi.", ""),
        ("Ouvrir Lettres", "Cliquez sur Lettres ici pour préparer votre CV et lettre PDF.", ""),
        ("Vos informations", "Cliquez sur VOS INFORMATIONS pour votre nom, téléphone, adresse et e-mail.", ""),
        ("Modifier la lettre type", "Cliquez sur MODIFIER LA LETTRE pour éditer votre modèle utilisé pour toutes les entreprises.", ""),
        ("Codes automatiques {{...}}", "Ne supprimez pas les {{CODES}} verts ({{FIRMA}}, {{SENDER_NAME}}) : ils se remplissent tout seuls ! Cliquez un code pour l'insérer.", ""),
        ("Enregistrer le modèle", "Une fois terminé, cliquez ici sur Enregistrer modèle pour appliquer vos modifications.", ""),
        ("Format du PDF", "Dossier complet = 1 seul PDF. Lettre+CV = lettre+CV. Séparés = fichiers séparés.", ""),
        ("Ajouter et trier les PDF", "Cliquez sur Page de garde, CV et Certificats pour charger vos PDF. Glissez ≡ pour trier.", ""),
        ("Vérifier le PDF", "Cliquez sur APERÇU PDF pour vérifier la mise en page avant d'envoyer.", ""),
        ("Importer les entreprises", "Cliquez sur IMPORTER LEADS pour charger vos entreprises trouvées (ou CSV).", ""),
        ("Mettre à jour les lettres", "Après avoir modifié votre texte, cliquez sur TOUT RÉGÉNÉRER pour tout actualiser.", ""),
        ("Envoyer vers Envoi", "Cliquez sur ENVOYER EN FILE pour préparer tous vos PDF dans l'onglet Envoi.", ""),
        ("Ouvrir Envoi", "Cliquez sur Envoi ici pour envoyer vos e-mails.", ""),
        ("Votre adresse Gmail", "Entrez ici votre adresse Gmail utilisée pour envoyer.", ""),
        ("Mot de passe d'application", "Mettez votre code Google à 16 lettres ici (JAMAIS votre mot de passe normal !).", ""),
        ("Pool multi-comptes", "Cliquez sur POOL pour ajouter d'autres Gmail (mot de passe d'app à 16 lettres), gardez Pairs (~100/jour par compte), cliquez Tester puis Terminé.", ""),
        ("Tester la connexion", "Cliquez sur TESTER CONNEXION et vérifiez le point vert Connecté.", ""),
        ("Objet de l'e-mail", "Modifiez le titre ici. {{BERUF}} remplace automatiquement le métier.", ""),
        ("Message et pièces jointes", "Écrivez votre court message ici. Utilisez {} pour {{FIRMA}} et + pour joindre un fichier.", ""),
        ("Délai et sécurité", "Attendez 25–35s entre chaque envoi (lot de 100 max) pour éviter le blocage Gmail.", ""),
        ("Remplir la file", "Cliquez sur + pour charger vos contacts depuis la base ou un fichier CSV.", ""),
        ("Nettoyer la file", "Cliquez sur NETTOYER (doublons) et PURGER ENVOYES pour ne pas renvoyer 2 fois.", ""),
        ("Tester avec 1 e-mail", "Cliquez sur ENVOYER UN d'abord pour envoyer 1 test et vérifier le rendu.", ""),
        ("Envoyer à tous", "Tout est bon ? Cliquez sur TOUT ENVOYER ! Cliquez STOP à tout moment.", ""),
        ("Ouvrir Paramètres", "Cliquez sur Paramètres ici pour changer la langue ou les comptes d'envoi.", ""),
        ("Ouvrir Journaux", "Cliquez sur Journaux ici pour voir l'historique détaillé.", ""),
        ("Besoin d'aide ?", "Cliquez sur Aide ici pour relancer ce guide ou contacter le support !", ""),
    ],
    "de": [
        ("Willkommen auf der Übersicht", "Hier siehst du auf einen Blick deine gespeicherten Firmen und E-Mails.", ""),
        ("Neue Suche starten", "Klicke hier auf NEUE SUCHE, um die Firmensuche zu öffnen.", ""),
        ("Quelle auswählen", "Klicke hier auf Google Maps (am besten für E-Mails & Telefonnummern).", ""),
        ("Beruf eingeben", "Tippe den gewünschten Beruf ein (z. B. Bäckerei).", "Bäckerei"),
        ("Stadt eingeben", "Tippe die Stadt ein (z. B. Berlin).", "Berlin"),
        ("Suche starten", "Drücke START SEARCH (oder Weiter, um die Führung fortzusetzen).", ""),
        ("Monitor öffnen", "Klicke hier auf Monitor, um den Fortschritt live zu sehen.", ""),
        ("Ergebnisse öffnen", "Klicke hier auf Ergebnisse, um alle gefundenen Firmen zu prüfen.", ""),
        ("Suchen & Filtern", "Suche nach Stichwörtern oder filtere nach Quelle, E-Mail-Status, Stadt & Spalten.", ""),
        ("Firmentabelle & Details", "Klicke auf eine Firma, um Website, Telefon und Social-Links rechts zu sehen.", ""),
        ("Leads importieren", "Mit IMPORTIEREN lädst du Firmen aus Excel, CSV oder Zwischenablage.", ""),
        ("Als Excel / CSV speichern", "Mit EXPORTIEREN speicherst du deine Liste jederzeit als Datei.", ""),
        ("An Versand senden", "Klicke auf ZUR WARTESCHLANGE (grün), um Firmen mit E-Mail an Senden zu übergeben.", ""),
        ("Anschreiben öffnen", "Klicke hier auf Anschreiben für deinen Lebenslauf & dein PDF.", ""),
        ("Deine Daten eingeben", "Klicke auf INFORMATIONEN FESTLEGEN für Name, Telefon, Adresse und E-Mail.", ""),
        ("Anschreiben-Vorlage", "Klicke auf ANSCHREIBEN BEARBEITEN, um deinen Haupttext für alle Firmen anzupassen.", ""),
        ("Auto-Platzhalter {{...}}", "Lösche keine grünen {{CODES}} wie {{FIRMA}} oder {{SENDER_NAME}} — Zugzwang füllt sie automatisch! Klicke zum Einfügen.", ""),
        ("Vorlage speichern", "Wenn alles passt, klicke hier auf Vorlage speichern.", ""),
        ("PDF-Format wählen", "Vollmappe = 1 Gesamt-PDF. Brief+CV = Anschreiben+CV. Getrennt = einzelne Dateien.", ""),
        ("Dokumente hochladen", "Klicke auf Deckblatt, Lebenslauf & Zeugnisse für deine PDFs. Mit ≡ Reihenfolge ändern.", ""),
        ("PDF prüfen", "Klicke auf PDF VORSCHAU, um deine fertige Bewerbung vorab anzusehen.", ""),
        ("Firmen laden", "Klicke auf LEADS IMPORTIEREN, um gefundene Firmen (oder CSV) hierher zu laden.", ""),
        ("Briefe aktualisieren", "Text oder Daten geändert? Klicke auf ALLE NEU GENERIEREN, um alle PDFs zu erneuern.", ""),
        ("Ab in den Versand", "Klicke auf ALLE IN WARTESCHLANGE, um alle fertigen PDFs zum Senden vorzubereiten.", ""),
        ("Senden öffnen", "Klicke hier auf Senden, um deine Bewerbungen abzuschicken.", ""),
        ("Deine Gmail-Adresse", "Gib hier deine eigene Absender-Gmail-Adresse ein.", ""),
        ("Gmail App-Passwort", "Gib hier dein 16-stelliges Google App-Passwort ein (NIE das normale Passwort!).", ""),
        ("Mehrere Konten (Pool)", "Klicke auf POOL, um weitere Gmail-Konten (mit 16-stelligem App-Passwort) hinzuzufügen, wähle Paarweise (~100/Tag pro Konto), klicke Testen und Fertig.", ""),
        ("Verbindung testen", "Klicke auf VERBINDUNG TESTEN und prüfe, ob der grüne Punkt erscheint.", ""),
        ("Betreffzeile", "Bearbeite den E-Mail-Betreff hier. {{BERUF}} wird automatisch ersetzt.", ""),
        ("Nachricht & Anhänge", "Schreibe deine E-Mail hier. {} fügt {{FIRMA}} ein, + hängt PDFs an.", ""),
        ("Sendepause & Sicherheit", "25–35 Sek. Pause & Batch-Limit schützen dein Gmail-Konto vor Spam-Sperren.", ""),
        ("Warteschlange füllen", "Klicke auf +, um Kontakte aus der Datenbank oder per CSV hinzuzufügen.", ""),
        ("Aufräumen & Bereinigen", "SAUBER entfernt Duplikate; REINIGUNG GESENDET verhindert doppelte E-Mails.", ""),
        ("Mit 1 E-Mail testen", "Drücke zuerst SENDEN SIE EINS, um 1 Test-Mail vorab zu prüfen.", ""),
        ("Alle absenden", "Passt alles? Klicke auf ALLES SENDEN! Mit STOPPEN pausierst du jederzeit.", ""),
        ("Einstellungen öffnen", "Klicke hier auf Einstellungen für Sprache, Tempo oder Sender-Pool-Konten.", ""),
        ("Protokolle öffnen", "Klicke hier auf Protokolle, um technische Details einzusehen.", ""),
        ("Jederzeit Hilfe", "Klicke hier auf Hilfe, um diese Anleitung neu zu starten oder Support zu fragen!", ""),
    ],
}


def build_default_steps(lang: str) -> list[TourStep]:
    """Return full interactive walkthrough covering every tab and Results/Letters/Send controls."""
    texts = _TOUR_TEXTS.get(lang, _TOUR_TEXTS["en"])
    specs: list[tuple[int, Callable[[object], QWidget | None], str, Callable[[object], None] | None]] = [
        (0, lambda mw: getattr(mw.dashboard_page, "metric_leads", None), "input", None),
        (0, lambda mw: getattr(mw.dashboard_page, "newSearchBtn", None), "click", None),
        (1, lambda mw: mw._page_instances.get(1)._source_buttons.get("maps") if mw._page_instances.get(1) else None, "click", None),
        (1, lambda mw: getattr(mw._page_instances.get(1), "_job_title", None), "input", None),
        (1, lambda mw: getattr(mw._page_instances.get(1), "_city", None), "input", None),
        (1, lambda mw: getattr(mw._page_instances.get(1), "_launch_btn", None), "click_or_next", None),
        (1, lambda mw: mw._page_btns.get(3), "click", None),
        (3, lambda mw: mw._page_btns.get(2), "click", None),
        (2, lambda mw: getattr(mw._page_instances.get(2), "_filter_bar", None), "input", None),
        (2, lambda mw: getattr(mw._page_instances.get(2), "_table", None), "input", None),
        (2, lambda mw: getattr(mw._page_instances.get(2), "_btn_import", None), "input", None),
        (2, lambda mw: getattr(mw._page_instances.get(2), "_btn_export", None), "input", None),
        (2, lambda mw: getattr(mw._page_instances.get(2), "_btn_send_emails", None), "input", None),
        (2, lambda mw: mw._page_btns.get(7), "click", None),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_edit_profile", None), "input", lambda mw: _ensure_edit_template_mode(mw, False)),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_edit_template", None), "click_or_next", lambda mw: _ensure_edit_template_mode(mw, False)),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_template_inspector", None), "input", lambda mw: _ensure_edit_template_mode(mw, True)),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_save_template", None), "click_or_next", lambda mw: _ensure_edit_template_mode(mw, True)),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_bewerbung_mode_bar", None), "input", lambda mw: _ensure_edit_template_mode(mw, False)),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_doc_order_container", None), "input", None),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_preview_pdf", None), "input", None),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_sync_leads", None), "input", None),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_regen_all", None), "input", None),
        (7, lambda mw: getattr(mw._page_instances.get(7), "_btn_export_and_send_left", None), "input", None),
        (7, lambda mw: mw._page_btns.get(4), "click", lambda mw: _ensure_edit_template_mode(mw, False)),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_smtp_user", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_smtp_pass", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_sender_pool", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_test_conn", None), "click_or_next", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_subject", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_body_text", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_interval_input", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_load_leads", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_dedup", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_send_one", None), "input", None),
        (4, lambda mw: getattr(mw._page_instances.get(4), "_btn_send_all", None), "input", None),
        (4, lambda mw: mw._page_btns.get(5), "click", None),
        (5, lambda mw: mw._page_btns.get(6), "click", None),
        (6, lambda mw: getattr(mw, "_help_btn", None), "click_or_next", None),
    ]
    return [
        TourStep(page_idx=p_idx, target_fn=t_fn, mode=mode, title=title, body=body, sample_text=sample, on_enter=on_enter)
        for (p_idx, t_fn, mode, on_enter), (title, body, sample) in zip(specs, texts)
    ]


class InteractiveTourOverlay(QWidget):
    """Dimmed spotlight overlay with pulsing cutout, pointer line, and click-through."""

    finished = Signal()

    def __init__(self, main_window, steps: list[TourStep] | None = None) -> None:
        super().__init__(main_window)
        self._mw = main_window
        self._language = get_language(config_manager.settings.app_language)
        self._chrome = _TOUR_CHROME.get(self._language, _TOUR_CHROME["en"])
        self._steps = steps or build_default_steps(self._language)
        self._idx = 0
        self._target: QWidget | None = None
        self._hole_rect = QRect()
        self._advancing = False
        self._pulse_on = False

        self.setAttribute(Qt.WA_StyledBackground, False)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setLayoutDirection(Qt.LeftToRight)
        self.setGeometry(main_window.rect())

        main_window.installEventFilter(self)

        self._pulse_timer = QTimer(self)
        self._pulse_timer.setInterval(520)
        self._pulse_timer.timeout.connect(self._toggle_pulse)

        self._bubble = QFrame(main_window)
        self._bubble.setObjectName("TourBubble")
        self._bubble.setLayoutDirection(Qt.LeftToRight)
        self._bubble.setFixedWidth(440)
        self._bubble.setStyleSheet(
            f"""
            QFrame#TourBubble {{
                background: {Theme.BG_ZINC};
                border: 2px solid {Theme.ACCENT_PRIMARY};
                border-radius: 16px;
            }}
            """
        )
        self._dots: list[QLabel] = []
        self._build_bubble()

    def _toggle_pulse(self) -> None:
        self._pulse_on = not self._pulse_on
        self.update()

    def _build_bubble(self) -> None:
        lay = QVBoxLayout(self._bubble)
        lay.setContentsMargins(18, 15, 18, 15)
        lay.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(8)
        self._step_lbl = QLabel()
        self._step_lbl.setStyleSheet(
            f"color: {Theme.ACCENT_ACTIVE_TEXT}; font-size: 11px; font-weight: 700; letter-spacing: 0.8px; background: transparent; border: none;"
        )
        top.addWidget(self._step_lbl)

        dots_row = QHBoxLayout()
        dots_row.setSpacing(2)
        for _ in self._steps:
            dot = QLabel()
            dot.setFixedSize(4, 4)
            dots_row.addWidget(dot)
            self._dots.append(dot)
        top.addLayout(dots_row)
        top.addStretch(1)

        self._skip_btn = QPushButton(self._chrome["skip"])
        self._skip_btn.setCursor(Qt.PointingHandCursor)
        self._skip_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: transparent;
                color: {Theme.TEXT_SECONDARY};
                border: none;
                padding: 2px 6px;
                font-size: 11px;
                font-weight: 600;
            }}
            QPushButton:hover {{ color: {Theme.TEXT_PRIMARY}; }}
            """
        )
        self._skip_btn.clicked.connect(self.stop_tour)
        top.addWidget(self._skip_btn)
        lay.addLayout(top)

        self._title_lbl = QLabel()
        self._title_lbl.setWordWrap(True)
        self._title_lbl.setFixedWidth(404)
        self._title_lbl.setStyleSheet(
            f"color: {Theme.TEXT_PRIMARY}; font-size: 18px; font-weight: 700; background: transparent; border: none;"
        )
        lay.addWidget(self._title_lbl)

        self._body_lbl = QLabel()
        self._body_lbl.setWordWrap(True)
        self._body_lbl.setFixedWidth(404)
        self._body_lbl.setStyleSheet(
            f"color: {Theme.TEXT_SECONDARY}; font-size: 13.5px; background: transparent; border: none;"
        )
        lay.addWidget(self._body_lbl)

        self._try_btn = QPushButton()
        self._try_btn.setFixedHeight(30)
        self._try_btn.setCursor(Qt.PointingHandCursor)
        self._try_btn.setStyleSheet(
            f"""
            QPushButton {{
                background: {Theme.ACCENT_SOFT};
                color: {Theme.ACCENT_ACTIVE_TEXT};
                border: 1px solid {Theme.ACCENT_BORDER};
                border-radius: 8px;
                padding: 0 12px;
                font-size: 11px;
                font-weight: 700;
            }}
            QPushButton:hover {{ background: {Theme.BTN_SEC_HOVER}; border-color: {Theme.ACCENT_PRIMARY}; }}
            """
        )
        self._try_btn.clicked.connect(self._fill_sample)
        lay.addWidget(self._try_btn, 0, Qt.AlignLeft)

        self._hint_lbl = QLabel()
        self._hint_lbl.setWordWrap(True)
        self._hint_lbl.setStyleSheet(
            f"color: {Theme.ACCENT_ACTIVE_TEXT}; font-size: 12px; font-weight: 600; background: transparent; border: none;"
        )
        lay.addWidget(self._hint_lbl)

        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        self._back_btn = QPushButton(self._chrome["back"])
        self._back_btn.setFixedHeight(34)
        self._back_btn.setCursor(Qt.PointingHandCursor)
        self._back_btn.setStyleSheet(Theme.zugzwang_button())
        self._back_btn.clicked.connect(self.go_back)
        bottom.addWidget(self._back_btn)

        bottom.addStretch(1)

        self._next_btn = QPushButton(self._chrome["next"])
        self._next_btn.setFixedHeight(34)
        self._next_btn.setCursor(Qt.PointingHandCursor)
        self._next_btn.setStyleSheet(Theme.zugzwang_primary_button())
        self._next_btn.clicked.connect(self.advance)
        bottom.addWidget(self._next_btn)
        lay.addLayout(bottom)

    def _fill_sample(self) -> None:
        step = self._steps[self._idx]
        if step.sample_text and isinstance(self._target, QLineEdit):
            self._target.setText(step.sample_text)
            self._target.setFocus()

    def start(self, step_index: int = 0) -> None:
        self._idx = max(0, min(step_index, len(self._steps) - 1))
        self.show()
        self._bubble.show()
        self._pulse_timer.start()
        self.raise_()
        self._bubble.raise_()
        self._show_step(self._idx)

    def stop_tour(self) -> None:
        _ensure_edit_template_mode(self._mw, False)
        self._pulse_timer.stop()
        self._detach_target()
        self._mw.removeEventFilter(self)
        self._bubble.hide()
        self.hide()
        self._bubble.deleteLater()
        self.deleteLater()
        self.finished.emit()

    def _detach_target(self) -> None:
        if self._target is not None:
            try:
                self._target.removeEventFilter(self)
            except RuntimeError:
                pass
            self._target = None

    def _ensure_page(self, page_idx: int) -> None:
        if self._mw._stack.currentIndex() != page_idx:
            if page_idx == 7:
                self._mw._open_edit_page()
            else:
                self._mw._switch(page_idx)
            QApplication.processEvents()

    def _scroll_into_view(self, widget: QWidget) -> None:
        parent = widget.parentWidget()
        while parent is not None and parent is not self._mw:
            if isinstance(parent, QScrollArea):
                parent.ensureWidgetVisible(widget, 48, 48)
                QApplication.processEvents()
                break
            parent = parent.parentWidget()

    def go_back(self) -> None:
        if self._idx > 0:
            self._show_step(self._idx - 1)

    def _show_step(self, idx: int) -> None:
        if idx >= len(self._steps):
            self.stop_tour()
            return

        self._advancing = False
        self._idx = idx
        step = self._steps[idx]
        self._detach_target()
        self._ensure_page(step.page_idx)
        if step.on_enter is not None:
            step.on_enter(self._mw)
        QTimer.singleShot(90, lambda: self._bind_step_target(idx))

    def _bind_step_target(self, idx: int) -> None:
        if idx != self._idx or not self.isVisible():
            return
        step = self._steps[idx]
        target = step.target_fn(self._mw)
        if target is None or not target.isVisible():
            self.advance()
            return

        self._scroll_into_view(target)
        self._target = target
        target.installEventFilter(self)

        is_last = idx == len(self._steps) - 1
        self._step_lbl.setText(self._chrome["step_of"].format(n=idx + 1, total=len(self._steps)))
        for d_idx, dot in enumerate(self._dots):
            if d_idx == idx:
                dot.setStyleSheet(f"background: {Theme.ACCENT_PRIMARY}; border-radius: 2px;")
            elif d_idx < idx:
                dot.setStyleSheet(f"background: {Theme.ACCENT_BORDER}; border-radius: 2px;")
            else:
                dot.setStyleSheet(f"background: {Theme.BORDER_LIGHT}; border-radius: 2px;")

        self._title_lbl.setText(step.title)
        self._body_lbl.setText(step.body)

        if step.sample_text and isinstance(target, QLineEdit):
            self._try_btn.setText(self._chrome["try_sample"].format(val=step.sample_text))
            self._try_btn.setVisible(True)
        else:
            self._try_btn.setVisible(False)

        self._back_btn.setVisible(idx > 0)
        if step.mode == "click":
            self._hint_lbl.setText(self._chrome["wait_click"])
            self._next_btn.setVisible(is_last)
        else:
            self._hint_lbl.setText(self._chrome["wait_input"] if step.mode == "input" else self._chrome["wait_click"])
            self._next_btn.setText(self._chrome["finish"] if is_last else self._chrome["next"])
            self._next_btn.setVisible(True)

        if step.mode == "input" and isinstance(target, QLineEdit):
            target.setFocus()

        self._reposition()

    def _reposition(self) -> None:
        self.setGeometry(self._mw.rect())
        if self._target is None:
            return
        top_left = self._target.mapTo(self._mw, QPoint(0, 0))
        pad = 7
        self._hole_rect = QRect(
            top_left.x() - pad,
            top_left.y() - pad,
            self._target.width() + pad * 2,
            self._target.height() + pad * 2,
        )

        # Punch out the inner spotlight hole so clicks pass straight through while
        # keeping the glowing Cobalt highlight border inside the painted overlay region.
        full = QRegion(self.rect())
        inner_hole = self._hole_rect.adjusted(3, 3, -3, -3)
        hole = QRegion(inner_hole if inner_hole.isValid() else self._hole_rect)
        self.setMask(full.subtracted(hole))

        self._title_lbl.adjustSize()
        self._body_lbl.adjustSize()
        self._bubble.setMinimumHeight(0)
        self._bubble.setMaximumHeight(16777215)
        if self._bubble.layout() is not None:
            self._bubble.layout().activate()
        self._bubble.adjustSize()
        bh = self._bubble.sizeHint().height()
        bw = self._bubble.width()
        self._bubble.resize(bw, bh)
        mw_rect = self._mw.rect()
        gap = 18

        candidates = [
            QPoint(self._hole_rect.left(), self._hole_rect.bottom() + gap),
            QPoint(self._hole_rect.left(), self._hole_rect.top() - bh - gap),
            QPoint(self._hole_rect.right() + gap, self._hole_rect.top()),
            QPoint(self._hole_rect.left() - bw - gap, self._hole_rect.top()),
        ]
        chosen = candidates[0]
        for cand in candidates:
            x = max(16, min(cand.x(), mw_rect.width() - bw - 16))
            y = max(16, min(cand.y(), mw_rect.height() - bh - 16))
            if not QRect(x, y, bw, bh).intersects(self._hole_rect):
                chosen = QPoint(x, y)
                break
        else:
            chosen = QPoint(
                max(16, min(candidates[0].x(), mw_rect.width() - bw - 16)),
                max(16, min(candidates[0].y(), mw_rect.height() - bh - 16)),
            )

        self._bubble.move(chosen)
        self.raise_()
        self._bubble.raise_()
        self.update()

    def advance(self) -> None:
        if self._advancing:
            return
        self._advancing = True
        self._show_step(self._idx + 1)

    def paintEvent(self, event) -> None:
        with QPainter(self) as painter:
            painter.setRenderHint(QPainter.Antialiasing)
            path = QPainterPath()
            path.addRect(self.rect())
            if not self._hole_rect.isEmpty():
                hole_path = QPainterPath()
                hole_path.addRoundedRect(self._hole_rect, 11, 11)
                path = path.subtracted(hole_path)
            painter.fillPath(path, QColor(0, 0, 0, 182))

            if not self._hole_rect.isEmpty():
                glow_color = QColor(Theme.ACCENT_PRIMARY)
                glow_color.setAlpha(115 if self._pulse_on else 55)
                painter.setPen(QPen(glow_color, 6))
                painter.drawRoundedRect(self._hole_rect.adjusted(-3, -3, 3, 3), 13, 13)

                border_clr = QColor(Theme.ACCENT_HOVER if self._pulse_on else Theme.ACCENT_PRIMARY)
                painter.setPen(QPen(border_clr, 3))
                painter.drawRoundedRect(self._hole_rect.adjusted(-1, -1, 1, 1), 11, 11)

                if self._bubble.isVisible():
                    b_center = self._bubble.geometry().center()
                    h_center = self._hole_rect.center()
                    line_clr = QColor(Theme.ACCENT_PRIMARY)
                    line_clr.setAlpha(170)
                    painter.setPen(QPen(line_clr, 2, Qt.DashLine))
                    painter.drawLine(b_center, h_center)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key_Escape:
            self.stop_tour()
            return
        super().keyPressEvent(event)

    def eventFilter(self, obj, event) -> bool:
        if obj is self._mw and event.type() in (QEvent.Resize, QEvent.Move):
            QTimer.singleShot(0, self._reposition)
        elif obj is self._target:
            step = self._steps[self._idx]
            if (
                event.type() == QEvent.MouseButtonRelease
                and step.mode in ("click", "click_or_next")
                and event.button() == Qt.LeftButton
                and self._target.rect().contains(event.position().toPoint())
            ):
                if not self._advancing:
                    self._advancing = True
                    QTimer.singleShot(220, lambda: self._show_step(self._idx + 1))
            elif (
                event.type() == QEvent.KeyPress
                and step.mode == "input"
                and event.key() in (Qt.Key_Return, Qt.Key_Enter)
            ):
                if not self._advancing:
                    self._advancing = True
                    QTimer.singleShot(120, lambda: self._show_step(self._idx + 1))
        return super().eventFilter(obj, event)
