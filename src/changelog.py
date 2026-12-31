# ZUGZWANG Changelog Definitions
# Contains version history and changes for the "What's New" dialog.

APP_VERSION = "2.0.1"

CHANGELOG = [
    {
        "version": "2.0.1",
        "date": "December 31, 2026",
        "label": "LATEST",
        "label_color": "#4CC38A",
        "changes": [
            {
                "type": "fixed",
                "text": "Windows Python 3.11 Startup Fix — Resolved an f-string backslash SyntaxError in pricing configuration that prevented ZUGZWANG.exe from launching on Windows."
            },
            {
                "type": "improved",
                "text": "Gmail SMTP Port 587 -> 465 Fallback — Automatically falls back to SSL on port 465 and reconnects per message when networks or firewalls time out port 587 STARTTLS."
            },
            {
                "type": "fixed",
                "text": "Auto-Updater Build Comparison Fix — Stripped release build tags cleanly so installed releases do not re-trigger duplicate update prompts."
            },
        ]
    },
    {
        "version": "2.0.0",
        "date": "December 30, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "New ZUGZWANG 2.0.0 Brand Identity & Icon — Modern Cobalt Blue geometric 'Z' monogram icon across macOS (.icns), Windows (.ico), Web, and Showcase Landing Page."
            },
            {
                "type": "new",
                "text": "One Light & Graphite Dark Design System — Refined #F5F5F5 light / #141415 dark palette with Google Sans typography, clean rounded Results table clipping, and unified crisp buttons."
            },
            {
                "type": "new",
                "text": "Transparent 5-Offer Plans & Separated ZUG2 Activation — Centralized pricing (Free 0 DH at 5/day + 20/day social-share bonus, Pro 1M 149 DH, Pro 3M 199 DH, Lifetime 399 DH, and Ultimate Pack 499 DH) with a permanent Free Dashboard banner."
            },
            {
                "type": "fixed",
                "text": "Aubi-Plus Scraper & Pipeline Verification — Tightened result-container offer matching (.result-container + offer ID URLs) across all 6 DACH portals and verified WebsiteEmailCrawler."
            },
        ]
    },
    {
        "version": "1.7.1",
        "date": "December 30, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Updated Free Plan Quotas (5/day) — Free usage is now 5 searches/scrapes, 5 PDF exports, and 5 emails per day across Desktop and Web to keep servers responsive and spam-free."
            },
            {
                "type": "new",
                "text": "Local Morocco Pro Plans (CIH Bank · Simple · Attijariwafa bank) — Pro 1 Month: 150 DH · 3 Months: 200 DH · Lifetime: 400 DH · Pack Dossier Complet + Pro: 500 DH (CV Lebenslauf + Anschreiben + Gmail App Password + Pro)."
            },
            {
                "type": "improved",
                "text": "Upgraded License Security (ZUG2 Keys) — All Pro keys now use Ed25519 signatures bound to your Machine ID or personal Web Account ID. Legacy keys have been retired; previous paying users can contact support on WhatsApp for a free replacement key."
            },
        ]
    },
    {
        "version": "1.7.0",
        "date": "December 25, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Cobalt Blue Light & Dark Design System — Crisp European career-workspace palette (#F6F8FC light default / #101828 dark) with instant theme switching, neutral slate toggles, translucent rounded tooltips, and clean flat dropdown popups."
            },
            {
                "type": "new",
                "text": "Redesigned Single-Scroll Settings & Search Quick-Start — Sticky anchor navigation, 8/4 system status rail, conditional sticky save bar, plus a full-width Recent / Quick-Start chip bar in Search."
            },
            {
                "type": "new",
                "text": "Web Companion Onboarding & Bewerbung Tools — Added guided New-User Dashboard & empty states, batch PDF pack (.zip) export, multi-row manual company entry, Jobsuche freshness filter (1/7/30 days), Excel skip-list upload, and HTML B/I/U email toolbar."
            },
            {
                "type": "improved",
                "text": "Send Workspace & Arabic Layout Consistency — Unified 40:60 Send columns across EN/DE/FR/AR, fixed Arabic RTL/LTR clipping and letter-spacing, and matched semantic status card styling across themes."
            },
            {
                "type": "fixed",
                "text": "Zero-Duplicate Scraper & Database Pipeline — Canonical Google Maps CID identity (ignoring viewport coordinates), normalized company/email deduplication across all 6 scrapers, automatic SQLite compaction, and cross-source Results table merging."
            },
        ]
    },
    {
        "version": "1.6.0",
        "date": "December 18, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "39-Step Interactive New-User Walkthrough — First-time spotlight guide explaining every tab and control step-by-step across Dashboard, Search, Monitor, Results, Letters, Template {{Variables}}, Send, Sender Pool, Settings, Logs, and Help."
            },
            {
                "type": "new",
                "text": "Interactive Template Variables & In-App Guidance — Added beginner explanations and localized descriptions for all 15 auto-fill cover letter {{CODES}}, plus interactive Pool guide banner (~100/day per Gmail)."
            },
            {
                "type": "improved",
                "text": "Complete 4-Language Localization (EN / DE / FR / AR) — Added missing translations across Settings, Letters, Results, Send, Template Editor, and Sender Pool, while preserving Left-to-Right layout in Arabic."
            },
            {
                "type": "improved",
                "text": "Web Companion, Cloud Sync & Jobsuche Engine — Enhanced web mailer controls, cloud state sync, Excel/CSV import pipeline, and Jobsuche search extraction."
            },
            {
                "type": "fixed",
                "text": "UI Polish & Reliability Fixes — Fixed Sender Pool Add Account button clipping, tour bubble height wrapping, blank editor state when closing template mode, and German DIN 5008 export edge cases."
            },
        ]
    },
    {
        "version": "1.5.3",
        "date": "December 1, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Facility Facts Extraction (FacilityFactsService) — Crawls company home/Impressum subpages, classifies care facility types, extracts formal Herr/Frau contacts, and caches clean site text in SQLite."
            },
            {
                "type": "new",
                "text": "Pflegelando Source & Lead Inspector Copy Email — Added Pflegelando source support in models and Excel/CSV import/export alongside 1-click Copy Email in the redesigned Lead Inspector drawer."
            },
            {
                "type": "improved",
                "text": "Unified Obsidian + Emerald UI Redesign — Rolled out a calm dark & emerald aesthetic across all workspaces, balanced Settings 3-column alignment with live Database Size, and moved Broadcast Monitor controls into the Step 3 header."
            },
            {
                "type": "improved",
                "text": "Results Command Bar, Export Menu & Lead Inspector — United stats counters, centered inline filters with icon reset, and action buttons into one row, switched Export to FilterMenu, and redesigned the Inspector into a clean tabular panel matching the app background."
            },
            {
                "type": "improved",
                "text": "Edit Workspace & DIN 5008 Letters — Added debounced paginated lead search, clean street address trimming for cover letters, and legacy template format handling."
            },
            {
                "type": "fixed",
                "text": "Search Memory, History Reload & Playwright Launch — Fixed Ctrl+R 7-tuple unpack, search history deduplication and form state persistence, SQLite-seeded domain crawl memory, and argv-based Playwright invocation."
            },
        ]
    },
    {
        "version": "1.5.2",
        "date": "November 11, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Anti-Spam Guard for Corporate Domains — Automatic deduplication of recipient emails sharing the same company domain during broadcast campaigns, preserving public webmail addresses while preventing duplicate outreach to the same organization."
            },
            {
                "type": "improved",
                "text": "Smart Sender Rotation Logging — Cleaner active-sender switch logs showing remaining daily capacity without redundant turn counters."
            },
            {
                "type": "fixed",
                "text": "Robust Date Placeholder Resolution — Fallback to time.strftime if datetime import fails, guaranteeing {{DATUM}} and {{DATE}} always render correctly in generated letters."
            },
            {
                "type": "fixed",
                "text": "Sender Pool Initialization Fix — Null-safe sender selection prevents IndexError on empty pools and avoids stale account references during rotation."
            },
            {
                "type": "improved",
                "text": "Enhanced Invalid Email Filtering — Import and deduplication now reject administrative, legal, court, and compliance mailboxes (datenschutz, dsgvo, poststelle, billing, invoices, abuse, security, newsletters) using prefix and domain-suffix matching."
            },
            {
                "type": "improved",
                "text": "German Court & Police Domain Exclusion — Automatic rejection of *.justiz.*.de and *.polizei.*.de domains to prevent outreach to official authorities."
            },
            {
                "type": "improved",
                "text": "Portal Support Inbox Filtering — Blocks support@, help@, kundenservice@, service@ on job-board domains to avoid helpdesk dead-ends."
            },
            {
                "type": "improved",
                "text": "Deduplication Pipeline Overhaul — Three-pass cleaning: invalid/admin removal → exact-string dedup → corporate-domain dedup with role-aware ranking (bewerbung > kontakt > info > generic)."
            },
            {
                "type": "improved",
                "text": "Jobsuche Pre-Click Card Preview — Zero-cost DOM evaluation skips already-seen job cards instantly (0 ms vs ~8 s per card), with smart link-based deduplication across pagination."
            },
            {
                "type": "improved",
                "text": "Refined Jobsuche Result Selectors — Updated to article.ergebnisliste-item, li.ergebnisliste-item for stable card targeting across Arbeitsagentur layout changes."
            },
            {
                "type": "improved",
                "text": "Company Website Cache — In-memory caching prevents redundant website crawls for the same employer within a single scraping job."
            },
            {
                "type": "improved",
                "text": "Pending Persistence Flag — Scraping orchestrator queues a follow-up persistence run if a new batch arrives while the previous write is in-flight, eliminating SQLite lock contention."
            },
            {
                "type": "improved",
                "text": "Guaranteed Final Persist on Job Completion — Explicit synchronous persist_current_job(sync=True) on job finish ensures the last batch is never lost."
            },
            {
                "type": "improved",
                "text": "Live Monitor State Indicators — Real-time LIVE / DONE / IDLE / ERROR badges with color-coded dots on the Monitor page for at-a-glance job status."
            },
            {
                "type": "improved",
                "text": "Edit Page Auto-Refresh — Switching to or opening the Edit tab now triggers an automatic refresh to reflect latest profile/sender changes."
            },
        ]
    },
    {
        "version": "1.5.1",
        "date": "November 7, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Expanded Administrative & Compliance Email Filtering — New UNMONITORED_OR_ADMIN_PREFIXES list blocks datenschutz, dsgvo, privacy, dpo, gdpr, poststelle, billing/invoice/rechnung/buchhaltung/finanzen, newsletter/bounce/feedback, and server/admin prefixes (hostmaster, webmaster, abuse, security, noc, spam) in addition to classic noreply patterns."
            },
            {
                "type": "improved",
                "text": "Prefix-Wildcard Matching — Filters now catch prefix.*, prefix-*, prefix_* variants (e.g., datenschutz.berlin@, billing-support@) for comprehensive coverage."
            },
            {
                "type": "improved",
                "text": "German Court & Police Domain Exclusion — Automatic rejection of *.justiz.nrw.de, *.justiz.bayern.de, *.justiz.hessen.de, *.justiz.de, *.polizei.nrw.de, *.polizei.bayern.de, *.polizei.de domains."
            },
            {
                "type": "improved",
                "text": "Job Portal Support Inbox Filtering — Blocks support@, help@, kundenservice@, service@, admin@ on job-board domains (jobboerse, jobportal, stellenportal, stellenmarkt)."
            },
            {
                "type": "improved",
                "text": "Jobsuche Fast Pre-Click Preview — DOM-level evaluate() reads card text/link before click, skipping already-processed cards at ~0 ms overhead."
            },
            {
                "type": "improved",
                "text": "Stable Result Card Selectors — Updated to article.ergebnisliste-item, li.ergebnisliste-item, article:has(a[href*=/jobsuche/jobdetail/]) for robust targeting."
            },
            {
                "type": "improved",
                "text": "Company Website Cache — Per-job in-memory cache avoids re-crawling the same employer website multiple times."
            },
            {
                "type": "improved",
                "text": "Anti-Spam Corporate Domain Deduplication — During broadcast, filters out duplicate emails sharing the same corporate domain (preserving public webmail) with role-aware ranking to keep the most relevant contact (bewerbung > kontakt > info)."
            },
            {
                "type": "improved",
                "text": "Invalid Domain Protection Logging — Explicit Protected Sender Score log when unreachable domains are filtered pre-send."
            },
            {
                "type": "improved",
                "text": "Pending Persistence Flag — Orchestrator marks pending writes when SQLite is busy, then auto-re-runs after current write completes."
            },
            {
                "type": "improved",
                "text": "Guaranteed Final Sync Persist — Job completion triggers synchronous persistence to disk."
            },
            {
                "type": "improved",
                "text": "Live Monitor Status Indicators — Color-coded LIVE / DONE / IDLE badges on the Monitor page with real-time updates on job start, complete, fail, cancel, pause, resume, and trial-limit states."
            },
            {
                "type": "improved",
                "text": "Edit Page Auto-Refresh — Opening or switching to the Edit tab now calls refresh() to sync profile/sender pool state."
            },
        ]
    },
    {
        "version": "1.5.0",
        "date": "October 23, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Multi-Profile Management — Create, configure, and switch between multiple applicant profiles on the fly. Isolates cover letter templates, resume settings, sender identities, and email copy per career track."
            },
            {
                "type": "new",
                "text": "Dynamic SMTP Sender Pool & Account Rotation — Configure multiple outbound email accounts with automated round-robin rotation, hourly sending rate limits, live credential verification, and failover."
            },
            {
                "type": "new",
                "text": "Dynamic Bewerbung PDF Dossier Engine — On-the-fly compilation of full German application packets uniting DIN 5008 cover letters, Lebenslauf, and Zeugnisse directly into professional PDFs."
            },
            {
                "type": "improved",
                "text": "Native macOS Window Geometry — Tailored display logic fits available screen geometry on startup with seamless maximize and restore transitions."
            },
            {
                "type": "improved",
                "text": "System Typography & UI Polish — Refined system font fallback stack (-apple-system, BlinkMacSystemFont), clean background thread teardown, and enhanced profile status indicators."
            },
        ]
    },
    {
        "version": "1.2.2",
        "date": "October 10, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "fixed",
                "text": "Google Maps Locale & Multi-Language Consent — Added explicit German locale binding (?hl=de), multi-lingual consent popup bypass (Arabic, French, Spanish, German, English), and iframe handling."
            },
            {
                "type": "improved",
                "text": "Maps Detail Panel Navigation — Enhanced place detail extraction (header, website, address, phone) with automatic back-button navigation to keep subsequent search cards clickable."
            },
            {
                "type": "fixed",
                "text": "Responsive Email Broadcast Stop — Decoupled active SMTP socket closing into a background thread, preventing UI freezing when aborting broadcasts."
            },
            {
                "type": "improved",
                "text": "Fast Lead Loading Counter — Optimized lead count preview with lightweight COUNT(*) queries, eliminating main-thread SQLite stalls."
            },
        ]
    },
    {
        "version": "1.2.0",
        "date": "September 26, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Company Address Placeholder ({{ADRESSE}}) — Added company address and street support in the editor sidebar, automatic letter generator, and email sending engine with clean line trimming."
            },
            {
                "type": "new",
                "text": "Dynamic PDF Application Pipeline — Outbound emails automatically generate tailored cover letters and application packages on the fly, guaranteeing attachments are never omitted."
            },
            {
                "type": "improved",
                "text": "Fail-Safe Batch Export & Cancellation — Edit page batch exporter provides real-time progress feedback, instant cancellation handling, and cached certificate merging."
            },
            {
                "type": "improved",
                "text": "Attachment Deduplication — Intelligent attachment pipeline prevents duplicate Lebenslauf and Deckblatt inclusions across all export modes."
            },
            {
                "type": "fixed",
                "text": "Fluid Toast Notification Lifecycle — Robust dismissal animations and cleanup timers prevent notifications from hanging or persisting on screen."
            },
        ]
    },
    {
        "version": "1.1.3",
        "date": "September 26, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Dynamic PDF Application Pipeline — Outbound emails automatically generate tailored cover letters and application packages on the fly, guaranteeing attachments are never omitted."
            },
            {
                "type": "improved",
                "text": "Fail-Safe Batch Export & Cancellation — Edit page batch exporter provides real-time progress feedback, instant cancellation handling, and cached certificate merging."
            },
            {
                "type": "improved",
                "text": "Attachment Deduplication — Intelligent attachment pipeline prevents duplicate Lebenslauf and Deckblatt inclusions across all export modes."
            },
            {
                "type": "fixed",
                "text": "Fluid Toast Notification Lifecycle — Robust dismissal animations and cleanup timers prevent notifications from hanging or persisting on screen."
            },
        ]
    },
    {
        "version": "1.1.2.2",
        "date": "September 15, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "fixed",
                "text": "Signal Signature Stability — Resolved update_available() argument mismatch crash when detecting updates."
            },
            {
                "type": "fixed",
                "text": "Lead Import Pipeline — Fixed TypeError in import service and results table when loading leads from CSV, Excel, Word, or clipboard."
            },
            {
                "type": "fixed",
                "text": "PIN Security Lock — Fixed missing QGridLayout import and language attribute in security overlay and settings PIN setup dialog."
            },
            {
                "type": "improved",
                "text": "Search & Editor Robustness — Cleaned up toast notification invocations and added missing type annotations and GUI references."
            },
        ]
    },
    {
        "version": "1.1.2 build 10",
        "date": "September 15, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "In-App Software Update Experience — Added interactive update dialog with release notes, live download progress, and direct installation launch."
            },
            {
                "type": "fixed",
                "text": "Manual Recipient Dialog Localization — Fixed AttributeError where ManualRecipientDialog lacked self._language attribute."
            },
            {
                "type": "improved",
                "text": "Resilient Update Downloader — Protected HTTP stream against missing Content-Length headers and optimized launch handoff."
            },
        ]
    },
    {
        "version": "1.1.2",
        "date": "September 15, 2026",
        "label": "STABLE",
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "In-App Software Update Experience — Introduced an interactive update dialog with release notes display, live download progress tracking, and seamless direct installation from within the app."
            },
            {
                "type": "fixed",
                "text": "Manual Recipient Dialog Language Initialization — Fixed AttributeError where ManualRecipientDialog lacked self._language during localization string rendering."
            },
            {
                "type": "improved",
                "text": "Resilient Update Downloader — Hardened HTTP stream download handler against variable or missing Content-Length response headers and improved launch handoff."
            },
            {
                "type": "fixed",
                "text": "Fail-Proof PDF Generation & Safe XML Escaping — Resolved ReportLab Paragraph XML parsing crashes caused by unescaped ampersands, angle brackets, and placeholders (e.g. GmbH & Co. KG, <Ansprechpartner>) with automatic entity escaping and a robust Canvas-based fallback renderer."
            },
            {
                "type": "fixed",
                "text": "Intelligent Attachment & PDF Candidate Matching — Re-architected dynamic Bewerbung resolution in the email sender with fuzzy candidate lookup in exports, case-insensitive recipient querying, and direct fallback to loaded Lebenslauf to completely eliminate transmission FileNotFoundError."
            },
            {
                "type": "improved",
                "text": "Non-Destructive Multi-Attachment Pipeline — Manual attachments in the Send tab now safely coexist with dynamically generated company-specific Bewerbung letters without suppressing application packages."
            },
            {
                "type": "fixed",
                "text": "Dynamic On-The-Fly Certificate Merging — In letter_cv_certs mode, certificates are automatically compiled in-memory from saved settings if pre-rendered Zeugnisse files are not present on disk."
            },
            {
                "type": "improved",
                "text": "Safe Sent-PDF Lifecycle Management — Rebuilt cleanup routines to prevent premature deletion of company files when multiple leads from the same organization exist in the sending queue."
            },
            {
                "type": "improved",
                "text": "Edit Workspace Polish & Live Synchronized State — Live in-flight editor text is automatically captured during batch exports, signature image rendering is cleanly separated without artifacting, and email profile setup styling is fully modernized."
            },
        ],
    },
    {
        "version": "1.1.1",
        "date": "September 10, 2026",
        "label": "STABLE",
        "label_color": None,
        "changes": [
            {
                "type": "fixed",
                "text": "Headed CAPTCHA Solver Bridge — Fixed event callback parameter handling so the real browser window launches immediately, focuses in front, and synchronizes cookies seamlessly when security challenges appear on Jobsuche or Google Maps."
            },
            {
                "type": "fixed",
                "text": "Resolved Watchdog SIGSEGV Memory Fault — Eliminated unsafe cross-thread stack frame inspections (sys._current_frames) on Apple Silicon / macOS ARM64 to ensure 100% app stability."
            },
            {
                "type": "improved",
                "text": "Zero-Lag Asyncio & SQLite Performance — Removed invasive runtime frame inspections from release builds, restoring native C-speed execution and fluid responsiveness during intense scraping runs."
            },
            {
                "type": "fixed",
                "text": "Smart Update Version Comparison Engine — Re-engineered version comparator to strict SemVer standards, ensuring pre-release versions (Beta / RC) reliably detect and prompt for stable upgrade releases."
            },
            {
                "type": "new",
                "text": "Native Pro-Apple Attachments & Zeugnisse Dialog — Re-architected certificate management with an ultra-sleek macOS card modal, featuring interactive drag-and-drop reordering, fluid animations, instant PDF previewing, and inline document removal."
            },
            {
                "type": "improved",
                "text": "Unified Outreach Trial Quota — Standardized trial limits across the entire platform to 20 Anschreiben cover letters and 20 email deliveries, eliminating quota discrepancies between exports and campaign outreach."
            },
            {
                "type": "fixed",
                "text": "Seamless Zeugnisse Bundle Delivery — Resolved export and email dispatch attachment issues to ensure Zeugnisse PDFs match dynamic file patterns and attach reliably alongside Cover Letters and CVs."
            },
            {
                "type": "new",
                "text": "Azubiyo Intelligent Job & Training Scraper — Added automated extraction for Azubiyo listings with fast pagination, location filtering, and direct company contact discovery."
            },
        ],
    },
    {
        "version": "1.1.0 Beta6",
        "date": "September 10, 2026",
        "label": "BETA",
        "label_color": "#0A84FF",
        "changes": [
            {
                "type": "new",
                "text": "Redesigned macOS Toast Notification System — Introduced a floating native macOS card (#2C2C2E, 14px radius, 0.5px border, 400px fixed width, zero shadow) with role-colored badges, clean typography, smooth physics animations, and persistent top-right window anchoring."
            },
            {
                "type": "improved",
                "text": "Google Maps Real-Time Scraper Streaming — Re-architected lead extraction from blocking batches to concurrent streaming via asyncio.as_completed, displaying discovered leads in the UI instantly without freezing."
            },
            {
                "type": "improved",
                "text": "Intelligent City & Address Tagging — Maps scraper now assigns the user's targeted search city directly to extracted leads, preventing district sub-names (e.g. sub-neighborhoods) from fragmenting your lead lists."
            },
            {
                "type": "improved",
                "text": "Standardized Column Visibility Preset & Persistent Memory — Table column settings now default to the clean standard preset (Company, Job / Category, Email, Phone, City, Source visible; Start Date, LinkedIn, Status, Scraped At hidden) and reliably remember your custom toggles across app launches and version upgrades."
            },
            {
                "type": "fixed",
                "text": "Table Search Filter Responsiveness — Overrode setFilterFixedString in the results proxy model so typing in the search box immediately filters table rows in real-time."
            },
            {
                "type": "fixed",
                "text": "'From Latest City' Import Accuracy — Clicking 'From Latest City' on the Edit Page now identifies the exact city from your recent search rather than restricting imports to a single lead's district."
            },
            {
                "type": "new",
                "text": "Standalone License Key Generator — Refactored genk.py into a zero-dependency, pure Python CLI tool supporting both interactive prompts and command-line arguments for instant PRO and Admin key creation."
            },
        ],
    },
    {
        "version": "1.1.0 Beta5.1",
        "date": "August 15, 2026",
        "label": "RELEASED",
        "label_color": "#007AFF",
        "changes": [
            {
                "type": "new",
                "text": "Extended Multi-Browser Engine — Overhauled browser automation with native detection and execution support for Safari, Brave, Arc, Dia, and custom Chromium/WebKit installations."
            },
            {
                "type": "improved",
                "text": "Project Obsidian UI Overhaul — Full aesthetic refactor aligning the entire application (Settings, Dashboard, Monitor, Edit) with Apple macOS System Preferences dark theme standards (#1C1C1E)."
            },
            {
                "type": "improved",
                "text": "Unified Component Outlines — Standardized all card borders (SectionCards and small metric cards) to a consistent, subtle 0.5px solid rgba(255, 255, 255, 0.1) across all views."
            },
            {
                "type": "improved",
                "text": "Activation & Licensing Dialog Polish — Rebuilt with native glassmorphism styling, synchronized button icon colors with label typography, dedicated grey 'Reset to Trial', and vibrant green 'Activate' CTA."
            },
            {
                "type": "improved",
                "text": "Dashboard Action Hierarchy — Streamlined dashboard controls with a primary green 'Support Us' action and removed redundant export triggers."
            },
            {
                "type": "improved",
                "text": "Monitor Page Seamless Integration — Background perfectly linked to global Obsidian palette, removing clunky inner card shadows for a clean flat surface."
            },
            {
                "type": "improved",
                "text": "Destructive Action Safety — Distinct solid red warning buttons for high-risk operations (such as 'Purge Sent') to prevent inadvertent data loss."
            },
            {
                "type": "fixed",
                "text": "Consecutive Multi-Search Reliability — Resolved an issue where starting a new search after job completion required restarting the app; worker event loops are now strictly isolated with bounded 5-second browser session teardowns."
            },
            {
                "type": "fixed",
                "text": "Send Tab Attachment Isolation — Manually attached files in the Send tab are now strictly isolated, preventing unexpected Anschreiben PDFs from being automatically merged into outbound emails."
            },
            {
                "type": "fixed",
                "text": "Deleted Bewerbung Ghost Removal — Deleting an uploaded PDF in the Edit page now immediately purges raw copies and cached batch PDFs from disk, preventing deleted files from being sent."
            },
            {
                "type": "fixed",
                "text": "Search History Dropdown macOS Ghost Shadow — Eliminated the buggy rectangular bounding box on macOS transparent popups; redesigned 'Clear History' into a clean, centered text-link."
            },
            {
                "type": "fixed",
                "text": "Monitor Activity Log Spam Reduction — Aggressively filtered low-level PyPDF warning noise ('Ignoring wrong pointing object') to keep live telemetry and activity streams clean."
            },
        ],
    },
    {
        "version": "1.1.0 Beta4",
        "date": "August 2, 2026",
        "label": "RELEASED",
        "label_color": "#007AFF",
        "changes": [
            {
                "type": "new",
                "text": "Smart Decision-Maker NLP Extraction — Enhanced contact person detection to extract specific names from German role titles (Pflegedienstleitung, Ansprechpartner für Bewerbungen, HR Manager) across Impressum & team pages"
            },
            {
                "type": "new",
                "text": "Pre-Send DNS Domain Verification — Automatically checks recipient domain DNS resolution before sending email broadcasts to filter out dead or unreachable domains and protect Gmail sender reputation"
            },
            {
                "type": "new",
                "text": "macOS Sleep Prevention (WakeLock) — Automatically prevents Mac from sleeping during long scraping tasks, PDF batch generation, and email outreach broadcasts"
            },
            {
                "type": "new",
                "text": "Das Oertliche Integration — Added a powerful new scraping engine for the German business directory 'Das Örtliche', extracting rich local business leads and B2B contacts directly into Zugzwang."
            },
            {
                "type": "new",
                "text": "Native Spreadsheet Import — Added a sleek, dedicated '+' button (with a vibrant green accent) to the Edit Page, allowing seamless, instant imports of .xlsx and .csv lead lists."
            },
            {
                "type": "improved",
                "text": "Intelligent Data Mapping — The import engine now automatically detects and maps German/English column headers (e.g., GmBh, ansprechner, email, phone) and merges them perfectly into your local database."
            },
            {
                "type": "improved",
                "text": "Dynamic Salutations & Personalization — Email templates and motivation letters now accurately populate placeholders like {{Firma}}, {{Anrede}}, and {{Contact Person}} by pulling rich HR contact data directly from your imported spreadsheets and web scrapers."
            },
            {
                "type": "improved",
                "text": "Apple-Style Logs & Results UI — Completely redesigned the Logs page to feature a native macOS aesthetic. Status indicators now use a pulsing green live dot, while dropdown filters and Export actions are styled as premium dark translucent chips with native dropdown menus. Fixed raw string rendering issues across badges."
            },
            {
                "type": "improved",
                "text": "Destructive Action Safety — Introduced a new distinct solid red 'destructive' button style for high-risk actions like 'Purge Sent' on the Email Sender page to prevent accidental data loss."
            },
            {
                "type": "fixed",
                "text": "Google Maps Scraper Stability — Resolved Playwright headless browser configuration issues, allowing the scraper to reliably bypass consent modals and seamlessly extract Maps listings in the background."
            },
            {
                "type": "fixed",
                "text": "Regenerate All UI Bug — Resolved a critical database synchronization issue where imported or previously modified leads would suddenly disappear from the sidebar when clicking 'Regenerate All'. The SQLite engine now accurately tracks lead visibility states."
            },
        ],
    },
    {
        "version": "1.1.0 Beta 3",
        "date": "August 1, 2026",
        "label": "RELEASED",
        "label_color": "#007AFF",
        "changes": [
            {
                "type": "new",
                "text": "Multi-Email Department & Employee Extraction — Advanced inline website scanner now captures every unique department head, HR manager, and staff email address (karriere@, bewerbung@, personal @domain) from an employer's website as individual leads for maximum outreach coverage"
            },
            {
                "type": "new",
                "text": "Real-Time Cross-Listing Deduplication Engine — Implemented an intelligent emitted_emails pipeline across both the fast Maps feed parser and interactive click/scroll loop, instantly dropping duplicate hospital or clinic entries that share identical email addresses"
            },
            {
                "type": "improved",
                "text": "SMTP Credential Sanitization Shield — Added automated zero-width space (\\u200b), non-breaking space (\\xa0), and BOM stripping when saving and authenticating Gmail App Passwords and SMTP host settings, eliminating silent ascii codec crashes"
            },
            {
                "type": "improved",
                "text": "Broadcast Queue Anti-Spam Protection — Enhanced the recipient import engine with automatic email deduplication (dict.fromkeys), protecting sender domain reputation by ensuring no employer ever receives duplicate outreach emails in a single campaign"
            },
            {
                "type": "improved",
                "text": "Dynamic Broadcast Queue Counter Polish — Refined the Broadcast Monitor status display and log reporting to show exact unique recipient metrics (QUEUE X EMAIL(S)) when loading raw database leads"
            },
            {
                "type": "improved",
                "text": "Smart Domain & Company Name Clustering — Added secondary heuristics to automatically recognize multi-department medical groups and combine redundant Google Maps candidates before starting headless browser enrichment"
            },
            {
                "type": "improved",
                "text": "Dynamic City & Location Normalization — Enhanced address and city extraction algorithms to automatically clean German location strings (Coesfeld, Coesfeld-Lette) without trailing punctuation or postal noise"
            },
            {
                "type": "improved",
                "text": "Universal Invisible Character Scrubbing — Added robust string sanitization across all input fields (SMTP settings, recipient lists, and search queries) to strip hidden copy-paste characters (\\xa0, \\u200b, \\ufeff)"
            },
            {
                "type": "improved",
                "text": "High-Capacity SQLite Memory Optimization — Streamlined local SQLite lead storage and indexing to prevent memory leaks and handle 500+ lead tables smoothly with instant search and category filtering"
            },
            {
                "type": "fixed",
                "text": "Google Maps 'Ergebnisse' Header Glitch Fix — Fixed an XPath extraction bug where German navigation headers and UI labels ('Ergebnisse', 'In der Nähe') on Google Maps were mistakenly scraped as employer titles, ensuring 100% clean lead names"
            },
            {
                "type": "fixed",
                "text": "macOS Qt Main-Thread Window Safeguards — Fortified GUI window instantiation and timer dispatchers to ensure all modal dialogs and notification banners run safely within the primary Cocoa UI event loop without background thread crashes"
            }
        ]
    },
    {
        "version": "1.1.0 Beta 2",
        "date": "July 1, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "85% Maps Scraper Speedup — Removed 120-second timeout delays on missing elements, reducing Google Maps latency drastically"
            },
            {
                "type": "improved",
                "text": "Unified Popup UI — Rewrote the Update Notification dialog to use the new premium draggable macOS-style aesthetic"
            },
            {
                "type": "fixed",
                "text": "Cover Letter Perfection — Tuned the PDF engine to use exactly 10pt fonts, single spacing, and optimized margins so generated Anschreiben always fit beautifully onto a single page"
            }
        ]
    },
    {
        "version": "1.1.0 Beta",
        "date": "June 26, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Dynamic Anschreiben Personalization — automatically generate perfectly tailored and personalized cover letters for every single lead"
            },
            {
                "type": "new",
                "text": "Fail-Forward Batch Exports — seamlessly falls back to attaching your raw uploaded PDF for leads that exceed your daily custom PDF limit without halting the workflow"
            },
            {
                "type": "new",
                "text": "Auto-Clamped Broadcasting — mass email broadcasts now automatically clamp to your remaining limit instead of blocking the entire batch"
            },
            {
                "type": "improved",
                "text": "Ausbildung Engine Upgrade — completely refactored the extraction engine to support robust URL-based radius parameters and true infinite-scroll pagination"
            },
            {
                "type": "improved",
                "text": "Scraping Latency Optimizations — massively reduced search latency by stripping out legacy hardcoded delays and streamlining intelligent browser timeouts"
            },
            {
                "type": "improved",
                "text": "Intrusive Popup Removal — completely removed hard-blocking 'Activate Pro' dialogs from all export and email functions, replacing them with elegant banners"
            },
            {
                "type": "improved",
                "text": "Edit Page Redesign — comprehensive rewrite of the editor UI for better responsiveness, cleaner spacing, and strict adherence to the premium macOS dark theme"
            },
            {
                "type": "fixed",
                "text": "Data Mapping Accuracy — resolved a parsing bug where the lead's city was incorrectly displaying inside the company name field in the activity stream"
            },
            {
                "type": "fixed",
                "text": "Progress Monitor Stability — eliminated a UI race condition in the Monitor page to ensure the extraction progress bar accurately reaches 100% upon completion"
            },
            {
                "type": "fixed",
                "text": "Visual Polish — fixed dark artifacting behind popup text and resolved UI layout overflows across the Settings and Email Sender pages"
            }
        ]
    },
    {
        "version": "1.0.94",
        "date": "April 30, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Internal Build Tracking — ZUGZWANG now keeps a separate app build number so same-version hotfix releases can still be enforced through the updater"
            },
            {
                "type": "fixed",
                "text": "Upgrade State Reset — first launch after updating now refreshes stale local UI state automatically without touching scraped leads, sent-email history, or Pro activation"
            },
            {
                "type": "fixed",
                "text": "Settings Recovery Hardening — settings now save atomically with a backup file to protect Pro activation, Send drafts, and SMTP identity state from silent reset"
            },
            {
                "type": "fixed",
                "text": "Machine ID Recovery — if settings lose the stored machine identifier, ZUGZWANG now restores it from the persisted local machine ID file instead of falling back to an empty value"
            },
            {
                "type": "fixed",
                "text": "Send-State Protection — Send page persistence no longer wipes SMTP server settings during local edits or clear actions, preventing false 'SMTP Host not configured' failures"
            },
            {
                "type": "fixed",
                "text": "Launch Responsiveness — reduced startup/dashboard refresh pressure that could make Google Maps runs appear frozen or trigger temporary 'not responding' behavior on app launch"
            },
            {
                "type": "fixed",
                "text": "Recipient Queue Editing — inline email editing now uses a solid in-row editor so old text no longer bleeds through while typing"
            },
            {
                "type": "fixed",
                "text": "Recipient Queue Add Flow — manual recipient entry now uses a native app-styled dialog instead of the old system prompt"
            },
            {
                "type": "improved",
                "text": "Recipient Queue Controls — added icon actions for manual add, clear sent history, and smarter resend behavior when the composed message changes"
            },
            {
                "type": "fixed",
                "text": "Activity Log Cleanliness — internal startup and activation diagnostics no longer pollute the user-facing activity log"
            },
            {
                "type": "fixed",
                "text": "Jobsuche Flow Stability — Angebotsart, radius, and Detailansicht handling were hardened, with improved Kontakt panel / CAPTCHA recovery in detail pages"
            },
            {
                "type": "fixed",
                "text": "Headed Solver Reliability — duplicate CAPTCHA solver windows are now suppressed per job and shutdown is cleaner after manual solving"
            },
            {
                "type": "improved",
                "text": "Startup Upgrade Prompting — unsubscribed users now get a post-'What's New' activation prompt with recurring reminders while activated users stay quiet"
            },
            {
                "type": "fixed",
                "text": "Trial-to-Pro Transition — stale trial-capped search settings now recover correctly after activation instead of staying stuck at old free limits"
            },
        ]
    },
    {
        "version": "1.0.9b",
        "date": "April 22, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Sender Profiles — saved multiple Gmail sender identities with instant autocomplete and password autofill"
            },
            {
                "type": "new",
                "text": "Startup Pro Prompt — free users now see a launch-time upgrade dialog with a direct path to activation"
            },
            {
                "type": "improved",
                "text": "Broadcast Draft Persistence — Send page now preserves SMTP setup, queue, subject, body, interval, and attachments across cache cleanup"
            },
            {
                "type": "improved",
                "text": "Gmail Delivery Stability — each Gmail recipient now uses a fresh SMTP session to reduce Windows 10 disconnect issues"
            },
            {
                "type": "improved",
                "text": "Update Intelligence — developer builds like 1.0.9b no longer show false downgrade popups when GitHub is still on 1.0.9"
            },
            {
                "type": "improved",
                "text": "Google Maps Search Resilience — added direct search-URL fallback when packaged builds fail to submit the Maps search box"
            },
            {
                "type": "improved",
                "text": "Google Maps Startup Flow — packaged builds now go straight to the direct Maps search URL instead of wasting time on unreliable UI submit fallbacks"
            },
            {
                "type": "improved",
                "text": "Maps Category Extraction — Google Maps business-type buttons like 'Pflegeheim' and 'Plastischer Chirurg' now populate the Job / Category column"
            },
            {
                "type": "improved",
                "text": "Update Check Quiet Mode — offline or DNS lookup failures no longer spam false updater errors when GitHub cannot be reached"
            },
            {
                "type": "fixed",
                "text": "Stop Responsiveness — manual broadcast stop now interrupts long waits instead of hanging until the next delay finishes"
            },
            {
                "type": "fixed",
                "text": "Cached AppData Cleanup — reset stale local settings without touching scraped leads, SMTP credentials, or saved send drafts"
            },
            {
                "type": "fixed",
                "text": "Settings Cleanup Reliability — locked live log files are skipped safely and cleanup no longer runs SQLite operations on the main thread"
            },
            {
                "type": "fixed",
                "text": "License Persistence — machine ID now saves correctly and Pro activation is flushed immediately to survive app restart"
            },
            {
                "type": "fixed",
                "text": "Recipient Queue Editing — Send page emails can now be corrected inline with a double-click instead of delete-and-readd"
            },
            {
                "type": "fixed",
                "text": "Recipient Queue Editor Rendering — inline email editing no longer draws duplicated overlapping text inside the queue"
            },
        ]
    },
    {
        "version": "1.0.9",
        "date": "April 20, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Ausbildung.de Pagination — native infinite scroll support for limitless lead extraction"
            },
            {
                "type": "fixed",
                "text": "Progress Indicators — resolved an update queue glitch where complete runs appeared stuck at 10%"
            },
            {
                "type": "fixed",
                "text": "Radius Accuracy — search URLs now perfectly match their configured catchment area"
            },
        ]
    },
    {
        "version": "1.0.8",
        "date": "April 18, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Main Thread Performance — eliminated 10s-30s UI freezes during active scraping sessions"
            },
            {
                "type": "improved",
                "text": "Database Stability — migrated heavy SQLite operations to non-blocking background workers"
            },
            {
                "type": "new",
                "text": "macOS 'Obsidian' Dark Theme — applied globally via a native QProxyStyle for a cohesive experience"
            },
            {
                "type": "improved",
                "text": "Settings UI Polish — streamlined layout and removed redundant email configuration fields"
            },
        ]
    },
    {
        "version": "1.0.7",
        "date": "April 14, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Persistent Outreach Tracking—auto-skips duplicate emails across application restarts"
            },
            {
                "type": "improved",
                "text": "Broadcast Monitor UI—fully restored elegant card-based monitoring with console-style logs"
            },
            {
                "type": "fixed",
                "text": "Engine Stability—hardened background signals to prevent 'Signal deleted' crashes during I/O"
            },
            {
                "type": "improved",
                "text": "Activity Control—added clear-log and copy-log utilities for better troubleshooting"
            },
        ]
    },
    {
        "version": "1.0.6",
        "date": "April 6, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Azubiyo Scraper Performance — implemented concurrent batched extraction for maximum speed"
            },
            {
                "type": "improved",
                "text": "Dashboard Data Reliability — synchronized startup sequence for perfect leads and metrics loading"
            },
            {
                "type": "fixed",
                "text": "Search History Crash — fixed UI unpacking error related to the new radius field"
            },
            {
                "type": "fixed",
                "text": "Dashboard Initialization — resolved a race condition causing intermittent startup crashes"
            },
        ]
    },
    {
        "version": "1.0.4",
        "date": "April 4, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "10x-20x Performance Boost — concurrent website crawling and optimized Jobsuche/Ausbildung scrapers"
            },
            {
                "type": "fixed",
                "text": "Eliminated Jobsuche CAPTCHA false-positives — now checks for real element visibility"
            },
            {
                "type": "new",
                "text": "Remote Security Engine — real-time kill-switch and discord telemetry integration"
            },
            {
                "type": "improved",
                "text": "Smoother scraping — removed legacy hardcoded delays across all search modules"
            },
            {
                "type": "fixed",
                "text": "Resolved Python SyntaxWarnings in Ausbildung and Azubiyo scrapers"
            },
        ]
    },
    {
        "version": "1.0.3",
        "date": "April 3, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "improved",
                "text": "Ultra-reliable search history — pops up every time you click the field"
            },
            {
                "type": "improved",
                "text": "Comprehensive Guidance — Hover tooltips added to all search and dashboard elements"
            },
            {
                "type": "improved",
                "text": "Refined Results — renamed 'PUBLISHED' column to 'BEGINN' for better apprenticeship clarity"
            },
            {
                "type": "fixed",
                "text": "Fixed Search Page initialization error (RuntimeError)"
            },
            {
                "type": "fixed",
                "text": "Resolved dashboard rendering glitches and item overlap"
            },
        ]
    },
    {
        "version": "1.0.2",
        "date": "April 1, 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Smart search history — re-run past searches instantly"
            },
            {
                "type": "new",
                "text": "Live toast notifications for scrape progress"
            },
            {
                "type": "new",
                "text": "Drag-to-reorder recipient queue in Send page"
            },
            {
                "type": "improved",
                "text": "Aubi-Plus scraper now 10x faster using in-page fetch()"
            },
            {
                "type": "improved",
                "text": "Cookie modal auto-dismissed — no more blocked sessions"
            },
            {
                "type": "fixed",
                "text": "WIPE DATA and RESET buttons now render correctly"
            },
            {
                "type": "fixed",
                "text": "Settings page no longer scrolls out of viewport"
            },
        ]
    },
    {
        "version": "1.0.1",
        "date": "March 2026",
        "label": None,
        "label_color": None,
        "changes": [
            {
                "type": "new",
                "text": "Email Broadcast page with SMTP engine"
            },
            {
                "type": "new",
                "text": "Runtime Monitor with live activity stream"
            },
            {
                "type": "improved",
                "text": "Statistics table with source and city filters"
            },
            {
                "type": "fixed",
                "text": "Browser session no longer crashes on cookie modals"
            },
        ]
    },
    {
        "version": "1.0.0",
        "date": "February 2026",
        "label": "INITIAL",
        "label_color": "#8E8E93",
        "changes": [
            {
                "type": "new",
                "text": "Initial release — Ausbildung.de + Aubi-Plus scrapers"
            },
            {
                "type": "new",
                "text": "Google Maps business extraction"
            },
            {
                "type": "new",
                "text": "Lead database with Excel export"
            },
        ]
    }
]

CHANGELOG_AR = [
    {
        "version": "2.0.1",
        "date": "31 ديسمبر 2026",
        "label": "الأحدث",
        "label_color": "#4CC38A",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحدّث",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "fixed",
                "text": "إصلاح تشغيل ويندوز (Python 3.11) — حل خطأ f-string في إعدادات الأسعار الذي كان يمنع فتح ZUGZWANG.exe على بعض أجهزة ويندوز."
            },
            {
                "type": "improved",
                "text": "تحسين إرسال Gmail SMTP (منفذ 587 إلى 465) — تحويل تلقائي إلى SSL عبر المنفذ 465 مع إعادة الاتصال لكل رسالة عند انقطاع أو حظر المنفذ 587."
            },
            {
                "type": "fixed",
                "text": "إصلاح مقارنة التحديث التلقائي — منع تكرار إشعار التحديث بعد تثبيت نفس الإصدار والـ build."
            },
        ]
    },
    {
        "version": "2.0.0",
        "date": "30 ديسمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحدّث",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "هوية بصرية وشعار ZUGZWANG 2.0.0 جديد — أيقونة عصرية باللون الأزرق الكوبالت مع سهم التقدم الأخضر على macOS وWindows والويب والموقع الرسمي."
            },
            {
                "type": "new",
                "text": "تصميم One Light و Graphite Dark — واجهة هادئة بخط Google Sans مع زوايا جدول نتائج ناعمة وأزرار موحّدة بدون قصّ أو إطارات مزدوجة."
            },
            {
                "type": "new",
                "text": "5 باقات واضحة وقسم تفعيل معزول — Free (5/يوم + 20/يوم بالبارطاج)، شهر (149 DH)، 3 شهور (199 DH)، مدى الحياة (399 DH)، والباقة الكاملة (499 DH) مع بانر دائم للمجانيين."
            },
            {
                "type": "fixed",
                "text": "إصلاح Aubi-Plus وفحص محرك السحب — حصر الروابط داخل حاوية العروض الحقيقية والتحقق من عمل جميع المصادر الستة مع WebsiteEmailCrawler."
            },
        ]
    },
    {
        "version": "1.7.1",
        "date": "30 ديسمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحدّث",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "تحديث النسخة المجانية (5 عمليات يومياً) — أصبحت النسخة التجريبية محدودة بـ 5 عمليات بحث/استخراج و5 ملفات PDF و5 إيميلات في اليوم للحفاظ على سرعة السيرفرات وجودة الخدمة."
            },
            {
                "type": "new",
                "text": "عروض Pro المحلية للمغرب (CIH Bank · Simple · Attijariwafa bank) — شهر واحد بـ 150 درهم، 3 شهور بـ 200 درهم، مدى الحياة بـ 400 درهم، وPack Dossier Complet + Pro بـ 500 درهم (CV Lebenslauf + Anschreiben + Gmail App Password + Pro)."
            },
            {
                "type": "improved",
                "text": "تحديث أمان التفعيل (مفاتيح ZUG2) — أصبحت المفاتيح موقعة رقمياً ومربوطة برقم جهازك أو حسابك الشخصي. تم إيقاف المفاتيح القديمة؛ يمكن للمشتركين السابقين التواصل عبر واتساب للحصول على مفتاح ZUG2 البديل مجاناً."
            },
        ]
    },
    {
        "version": "1.7.0",
        "date": "25 ديسمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "تصميم Cobalt Blue للوضع الفاتح والداكن — مظهر احترافي هادئ (#F6F8FC افتراضياً و#101828 داكن) مع تبديل فوري للمظهر، وتلميحات شفافة مستديرة، وقوائم منسدلة نظيفة بدون حواف خارجية."
            },
            {
                "type": "new",
                "text": "صفحة إعدادات مُعاد تنظيمها وشريط البحث السريع — تنقل ثابت بين الأقسام، وبطاقة حالة النظام الجانبية، وشريط حفظ يظهر عند التعديل فقط، مع شريط أزرار البحث السريع."
            },
            {
                "type": "new",
                "text": "تطوير تطبيق الويب وأدوات التقديم — شاشة ترحيب للمستخدمين الجدد، وتصدير حزمة ملفات PDF بصيغة ZIP، وإضافة شركات متعددة دفعة واحدة، وفلتر حداثة إعلانات Jobsuche، واستيراد قوائم الاستبعاد من Excel."
            },
            {
                "type": "improved",
                "text": "توحيد أبعاد صفحة الإرسال وإصلاحات الواجهة العربية — تعميم أبعاد 40:60 لجميع اللغات، وإصلاح قص النصوص واتجاه العرض في العربية وتوحيد بطاقات التحديث والترخيص."
            },
            {
                "type": "fixed",
                "text": "إزالة التكرارات عبر جميع المستخرجات وقاعدة البيانات — توحيد معرفات خرائط جوجل ومنع تكرار الشركات والإيميلات عبر جميع المستخرجات الستة مع ضغط تلقائي لقاعدة البيانات."
            },
        ]
    },
    {
        "version": "1.6.0",
        "date": "18 ديسمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "جولة تعليمية تفاعلية من 39 خطوة للمستخدمين الجدد — شرح مبسط خطوة بخطوة لكل زر وصفحة: لوحة التحكم، البحث، المراقبة، النتائج، الرسائل، متغيرات القالب {{...}}، الإرسال، مجموعة الحسابات، الإعدادات، السجلات والمساعدة."
            },
            {
                "type": "new",
                "text": "شرح متغيرات القالب ومجموعة الحسابات داخل التطبيق — ترجمة وشرح جميع أكواد {{...}} الـ15 في محرر القالب مع دليل مبسط داخل نافذة تدوير حسابات Gmail."
            },
            {
                "type": "improved",
                "text": "ترجمة شاملة لـ 4 لغات (العربية / الإنجليزية / الألمانية / الفرنسية) — إكمال ترجمة صفحات الإعدادات والرسائل والنتائج والإرسال ومحرر القوالب مع إبقاء اتجاه التطبيق من اليسار لليمين باللغة العربية."
            },
            {
                "type": "improved",
                "text": "تطوير تطبيق الويب والمزامنة السحابية — تحسينات كبيرة في لوحة الإرسال عبر الويب واستيراد Excel وتكامل Jobsuche."
            },
            {
                "type": "fixed",
                "text": "إصلاحات الواجهة والاستقرار — إصلاح قص نص زر إضافة الحساب وقص فقاعة الشرح واختفاء النص عند إغلاق محرر القالب."
            },
        ]
    },
    {
        "version": "1.5.3",
        "date": "1 ديسمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "خدمة استخراج بيانات المنشآت (FacilityFactsService) — استخراج النصوص النظيفة من المواقع وصفحات Impressum، وتصنيف نوع المنشأة، واستخراج جهة الاتصال الرسمية (Herr/Frau) مع حفظها في SQLite."
            },
            {
                "type": "new",
                "text": "دعم مصدر Pflegelando ونسخ البريد الفوري — إضافة دعم Pflegelando في النماذج والاستيراد والتصدير مع زر نسخ البريد السريع داخل لوحة تفاصيل العميل المعاد تصميمها."
            },
            {
                "type": "improved",
                "text": "توحيد التصميم الداكن والأخضر الزمردي — تعميم التصميم الهادئ المتناسق عبر جميع الصفحات، وموازنة أعمدة الإعدادات مع عرض حجم قاعدة البيانات، ودمج أزرار مراقب الإرسال في رأس الخطوة 3."
            },
            {
                "type": "improved",
                "text": "شريط النتائج الموحد وقائمة التصدير ولوحة التفاصيل — دمج العدادات والفلاتر المركزية والأزرار في صف واحد، وتوحيد قائمة التصدير بنمط FilterMenu، وتبسيط لوحة التفاصيل لتطابق خلفية التطبيق."
            },
            {
                "type": "improved",
                "text": "تحسينات محرر الخطابات وملفات PDF — بحث متدرج ومؤقت لقائمة العملاء، وتنظيف عنوان الشارع في خطابات التقديم DIN 5008، ومعالجة القوالب القديمة."
            },
            {
                "type": "fixed",
                "text": "إصلاح ذاكرة البحث وإعادة التحميل وتشغيل المتصفح — إصلاح اختصار Ctrl+R، وحفظ حالة نموذج البحث، وتهيئة ذاكرة النطاقات من SQLite، وتشغيل Playwright بأمان عبر قائمة المعاملات."
            },
        ]
    },
    {
        "version": "1.5.2",
        "date": "11 نوفمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "حارس مكافحة البريد العشوائي للنطاقات المؤسسية — إلغاء تكرار عناوين المستلمين التي تشترك في نفس نطاق الشركة تلقائياً أثناء الحملات، مع الحفاظ على عناوين البريد العام (Gmail، Outlook، GMX، إلخ) ومنع التواصل المكرر مع نفس المؤسسة."
            },
            {
                "type": "improved",
                "text": "سجلات تدوير المرسل الذكية — سجلات تبديل المرسل النشط أنظف تُظهر السعة اليومية المتبقية دون عدادات دورات زائدة."
            },
            {
                "type": "fixed",
                "text": "حل قوي لعنصر نائب التاريخ — تراجع إلى time.strftime إذا فشل استيراد datetime، مما يضمن عرض {{DATUM}} و {{DATE}} بشكل صحيح دائماً في الخطابات المولدة."
            },
            {
                "type": "fixed",
                "text": "إصلاح تهيئة مجمع المرسلين — اختيار المرسل الآمن من القيم الفارغة يمنع IndexError في المجمعات الفارغة ويمنع مراجع الحسابات القديمة أثناء التدوير."
            },
            {
                "type": "improved",
                "text": "تصفية رسائل البريد الإلكتروني غير الصالحة المحسّنة — الاستيراد وإلغاء التكرار يرفضان الآن صناديق البريد الإدارية والقانونية والمحاكم والامتثال (datenschutz، dsgvo، poststelle، billing، invoices، abuse، security، newsletters) باستخدام مطابقة البادئة واللاحقة للنطاق."
            },
            {
                "type": "improved",
                "text": "استبعاد نطاقات المحاكم والشرطة الألمانية — الرفض التلقائي لنطاقات *.justiz.*.de و *.polizei.*.de لمنع التواصل مع السلطات الرسمية."
            },
            {
                "type": "improved",
                "text": "تصفية صناديق دعم البوابات — حجب support@ و help@ و kundenservice@ و service@ على نطاقات لوحات الوظائف لتجنب الطرق المسدودة في مكتب المساعدة."
            },
            {
                "type": "improved",
                "text": "إصلاح شامل لخط أنابيب إلغاء التكرار — تنظيف ثلاثي المراحل: إزالة غير الصالحة/الإدارية → إلغاء تكرار النص الدقيق → إلغاء تكرار نطاق الشركة مع الترتيب حسب الدور (bewerbung > kontakt > info > عام)."
            },
            {
                "type": "improved",
                "text": "معاينة بطاقات Jobsuche قبل النقر — تقييم DOM بدون تكلفة يتخطى البطاقات التي تمت رؤيتها مسبقاً فوراً (0 ميلي ثانية مقابل ~8 ثوانٍ لكل بطاقة)، مع إلغاء تكرار ذكي قائم على الروابط عبر الصفحات."
            },
            {
                "type": "improved",
                "text": "محدّدات نتائج Jobsuche المحدثة — تم التحديث إلى article.ergebnisliste-item، li.ergebnisliste-item لاستهداف مستقر للبطاقات عبر تغييرات تخطيط Arbeitsagentur."
            },
            {
                "type": "improved",
                "text": "ذاكرة تخزين مؤقت لمواقع الشركات — تخزين مؤقت في الذاكرة يمنع الزحف المتكرر لنفس موقع صاحب العمل ضمن مهمة استخراج واحدة."
            },
            {
                "type": "improved",
                "text": "علم الاستمرارية المعلقة — منسق الاستخراج يضع في الطابور عملية استمرارية تابعة إذا وصلت دفعة جديدة بينما الكتابة السابقة قيد التنفيذ، مما يزيل تنافس قفل SQLite."
            },
            {
                "type": "improved",
                "text": "استمرارية نهائية مضمونة عند إكمال المهمة — استدعاء صريح متزامن لـ persist_current_job(sync=True) عند انتهاء المهمة يضمن عدم فقدان الدفعة الأخيرة أبداً."
            },
            {
                "type": "improved",
                "text": "مؤشرات حالة المراقب المباشرة —شارات LIVE / DONE / IDLE / ERROR فورية مع نقاط ملونة على صفحة المراقب لحالة المهمة بنظرة واحدة."
            },
            {
                "type": "improved",
                "text": "تحديث تلقائي لصفحة التحرير — التبديل إلى أو فتح تبويب التحرير يُطلق تحديثاً تلقائياً ليعكس أحدث تغييرات الملف الشخصي/مجمع المرسلين."
            },
        ]
    },
    {
        "version": "1.5.1",
        "date": "7 نوفمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "تصفية رسائل البريد الإلكتروني الإدارية والامتثال الموسعة — قائمة UNMONITORED_OR_ADMIN_PREFIXES الجديدة تحجب datenschutz، dsgvo، privacy، dpo، gdpr، poststelle، billing/invoice/rechnung/buchhaltung/finanzen، newsletter/bounce/feedback، وبادئات الخادم/الإدارة (hostmaster، webmaster، abuse، security، noc، spam) بالإضافة إلى أنماط noreply التقليدية."
            },
            {
                "type": "improved",
                "text": "مطابقة البادئة بنمط البدل — المرشحات الآن تلتقط متغيرات prefix.*، prefix-*، prefix_* (مثل datenschutz.berlin@، billing-support@) لتغطية شاملة."
            },
            {
                "type": "improved",
                "text": "استبعاد نطاقات المحاكم والشرطة الألمانية — الرفض التلقائي لنطاقات *.justiz.nrw.de، *.justiz.bayern.de، *.justiz.hessen.de، *.justiz.de، *.polizei.nrw.de، *.polizei.bayern.de، *.polizei.de."
            },
            {
                "type": "improved",
                "text": "تصفية صناديق دعم بوابات الوظائف — حجب support@، help@، kundenservice@، service@، admin@ على نطاقات لوحات الوظائف (jobboerse، jobportal، stellenportal، stellenmarkt)."
            },
            {
                "type": "improved",
                "text": "معاينة Jobsuche السريعة قبل النقر — قراءة evaluate() على مستوى DOM لنص/رابط البطاقة قبل النقر، متخطياً البطاقات المعالجة مسبقاً بتكلفة ~0 ميلي ثانية."
            },
            {
                "type": "improved",
                "text": "محدّدات بطاقات النتائج المستقرة — تم التحديث إلى article.ergebnisliste-item، li.ergebnisliste-item، article:has(a[href*=/jobsuche/jobdetail/]) لاستهداف قوي."
            },
            {
                "type": "improved",
                "text": "ذاكرة تخزين مؤقت لمواقع الشركات — ذاكرة تخزين مؤقت في الذاكرة لكل مهمة تتجنب إعادة الزحف لنفس موقع صاحب العمل عدة مرات."
            },
            {
                "type": "improved",
                "text": "إلغاء تكرار نطاقات الشركات أثناء الإرسال — يحجب رسائل البريد الإلكتروني المكررة التي تشترك في نفس نطاق الشركة (مع الحفاظ على البريد العام) مع ترتيب واعٍ للدور للاحتفاظ بالجهة الأكثر صلة (bewerbung > kontakt > info)."
            },
            {
                "type": "improved",
                "text": "تسجيل حماية النطاقات غير الصالحة — تسجيل صريح لـ Protected Sender Score عند تصفية النطاقات غير القابلة للوصول قبل الإرسال."
            },
            {
                "type": "improved",
                "text": "علم الاستمرارية المعلقة — المنسق يضع الكتابة المعلقة في الطابور عندما يكون SQLite مشغولاً، ثم يعيد التشغيل تلقائياً بعد اكتمال الكتابة الحالية."
            },
            {
                "type": "improved",
                "text": "استمرارية نهائية متزامنة مضمونة — إكمال المهمة يُطلق استمرارية متزامنة على القرص."
            },
            {
                "type": "improved",
                "text": "مؤشرات حالة المراقب المباشرة — شارات ملونة LIVE / DONE / IDLE على صفحة المراقب مع تحديثات فورية عند بدء المهمة، اكتمال، فشل، إلغاء، إيقاف مؤقت، استئناف، وحالات حد التجربة."
            },
            {
                "type": "improved",
                "text": "تحديث تلقائي لصفحة التحرير — فتح أو التبديل إلى تبويب التحرير يستدعي refresh() الآن لمزامنة حالة الملف الشخصي/مجمع المرسلين."
            },
        ]
    },
    {
        "version": "1.5.0",
        "date": "23 أكتوبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "نظام الملفات الشخصية المتعددة (Multi-Profile) — إمكانية إنشاء والتبديل الفوري بين ملفات تقديم متعددة لكل مهنة مع خطابات تقديم وإعدادات بريد إلكتروني منفصلة تماماً لكل ملف."
            },
            {
                "type": "new",
                "text": "مجمع حسابات البريد وتدوير الإرسال (Sender Pool) — توزيع حملات الإرسال تلقائياً بين عدة حسابات SMTP بالتناوب مع مراقبة حدود الإرسال وفحص جاهزية الخوادم."
            },
            {
                "type": "new",
                "text": "توليد ملفات التقديم (Bewerbung) بصيغة PDF ديناميكياً — تجميع حزم التقديم المتكاملة وفق معايير DIN 5008 ودمج السيرة الذاتية والشهادات آلياً وبدون تأخير."
            },
            {
                "type": "improved",
                "text": "تحسين تجربة العرض والملء التلقائي للشاشة على macOS — توافق مثالي مع أبعاد الشاشة عند بدء التشغيل على أنظمة الماك والاحتفاظ بحجم النافذة بدقة."
            },
            {
                "type": "improved",
                "text": "ترقية خطوط النظام وتحسينات الأداء — استخدام خطوط النظام الأصلية وتحديث مؤشرات الحالة والإغلاق الآمن للمهام دون تجميد الواجهة."
            },
        ]
    },
    {
        "version": "1.2.2",
        "date": "10 أكتوبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "fixed",
                "text": "توافق خرائط جوجل وتخطي نافذة الموافقة متعددة اللغات — ضبط لغة الواجهة إلى الألمانية تلقائياً وتجاوز نوافذ الموافقة بمختلف اللغات وتخطي الإطارات الفرعية (iframes)."
            },
            {
                "type": "improved",
                "text": "تحسين استخراج تفاصيل خرائط جوجل — دعم قراءة الموقع الإلكتروني والهاتف والعنوان مع الرجوع التلقائي لقائمة النتائج لضمان النقر على كافة البطاقات."
            },
            {
                "type": "fixed",
                "text": "إيقاف فوري وسلس للإرسال — فصل إغلاق اتصال خادم البريد في خيط خلفي لمنع تجميد واجهة المستخدم عند الضغط على إيقاف."
            },
            {
                "type": "improved",
                "text": "تسريع عداد تحميل جهات الاتصال — استعلام سريع وخفيف لحساب جهات الاتصال دون تحميل البيانات كاملة إلى الذاكرة الرئيسية."
            },
        ]
    },
    {
        "version": "1.2.0",
        "date": "26 سبتمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "عنصر نائب لعنوان الشركة ({{ADRESSE}}) — دعم استبدال عنوان وشارع الشركة في محرر الخطابات والبريد الإلكتروني مع إزالة الأسطر الفارغة تلقائياً."
            },
            {
                "type": "new",
                "text": "توليد فوري لملفات PDF للمراسلة — إنشاء خطابات التقديم المخصصة تلقائياً أثناء الإرسال لضمان عدم فقدان أي مرفقات أو مستندات مطلوبة."
            },
            {
                "type": "improved",
                "text": "تصدير جماعي متجاوب وإلغاء فوري — شريط تقدم دقيق للتصدير في صفحة التحرير مع استجابة فورية لزر الإلغاء وتخزين الشهادات لتسريع العملية."
            },
            {
                "type": "improved",
                "text": "منع تكرار المرفقات — آلية ذكية لمنع تكرار إرفاق السيرة الذاتية أو صفحة الغلاف في جميع أوضاع التصدير المختلفة."
            },
            {
                "type": "fixed",
                "text": "استقرار إشعارات التطبيق — إصلاح إغلاق إشعارات التوست وضمان اختفائها بسلاسة دون تعليق على الشاشة."
            },
        ]
    },
    {
        "version": "1.1.3",
        "date": "26 سبتمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "توليد فوري لملفات PDF للمراسلة — إنشاء خطابات التقديم المخصصة تلقائياً أثناء الإرسال لضمان عدم فقدان أي مرفقات أو مستندات مطلوبة."
            },
            {
                "type": "improved",
                "text": "تصدير جماعي متجاوب وإلغاء فوري — شريط تقدم دقيق للتصدير في صفحة التحرير مع استجابة فورية لزر الإلغاء وتخزين الشهادات المدمجة لتسريع العملية."
            },
            {
                "type": "improved",
                "text": "منع تكرار المرفقات — آلية ذكية لمنع تكرار إرفاق السيرة الذاتية أو صفحة الغلاف في جميع أوضاع التصدير المختلفة."
            },
            {
                "type": "fixed",
                "text": "استقرار إشعارات التطبيق — إصلاح إغلاق إشعارات التوست وضمان اختفائها بسلاسة دون تعليق على الشاشة."
            },
        ]
    },
    {
        "version": "1.1.2.2",
        "date": "15 سبتمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "fixed",
                "text": "إصلاح خطأ إشارة التحديث — حل مشكلة عدم تطابق وسائط update_available() التي كانت تسبب خطأ فادحاً عند التحقق من التحديثات."
            },
            {
                "type": "fixed",
                "text": "استيراد العملاء المحتملين — إصلاح خطأ TypeError عند استيراد البيانات من ملفات CSV وExcel والنصوص المنسوخة."
            },
            {
                "type": "fixed",
                "text": "استقرار شاشة قفل PIN — إصلاح خطأ استيراد QGridLayout وسمة اللغة في واجهة الأمان وإعدادات رمز المرور."
            },
            {
                "type": "improved",
                "text": "تحسين استقرار البحث والمحرر — تنظيف استدعاءات إشعارات التوست وإكمال استيرادات الواجهة الرسومية."
            },
        ]
    },
    {
        "version": "1.1.2 build 10",
        "date": "15 سبتمبر 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "تجربة تحديث البرامج داخل التطبيق — نافذة تفاعلية بنمط ماك لعرض ملاحظات الإصدار ونسبة التحميل المباشرة والتثبيت بنقرة واحدة."
            },
            {
                "type": "fixed",
                "text": "تهيئة لغة نافذة إضافة المستقبل يدوياً — إصلاح خطأ عدم العثور على سمة _language عند فتح النافذة."
            },
            {
                "type": "improved",
                "text": "محرك تحميل التحديثات — حماية تدفق التنزيل من غياب ترويسة طول المحتوى وتحسين معالجة التشغيل."
            },
        ]
    },
    {
        "version": "1.1.1",
        "date": "10 سبتمبر 2026",
        "label": "مستقر",
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "fixed",
                "text": "جسر حل كابتشا المتصفح الحقيقي (Headed CAPTCHA Solver) — إصلاح معالجة معاملات رد النداء لفتح نافذة المتصفح الحقيقي فوراً وإحضارها للمقدمة ومزامنة ملفات تعريف الارتباط بسلاسة عند ظهور الكابتشا في Jobsuche أو خرائط Google."
            },
            {
                "type": "fixed",
                "text": "معالجة خطأ الذاكرة SIGSEGV في مراقب العمليات — إزالة عمليات فحص إطارات العمليات غير الآمنة عبر الخيوط (sys._current_frames) على أجهزة Apple Silicon لضمان استقرار التطبيق بنسبة 100% ومنع الانهيار."
            },
            {
                "type": "improved",
                "text": "أداء سريع وخفيف لـ Asyncio و SQLite — التخلص من تتبع المكدس البطيء في نسخ الإصدارات الرسمية، واستعادة السرعة الأصلية وسلاسة الواجهة أثناء عمليات البحث والاستخراج المكثفة."
            },
            {
                "type": "fixed",
                "text": "محرك مقارنة الإصدارات الذكي للتحديثات — إعادة هندسة مقارن الإصدارات وفق المعايير الدقيقة لضمان اكتشاف الإصدارات التجريبية (Beta / RC) للإصدارات المستقرة الأحدث ومطالبة المستخدم بالترقية فوراً."
            },
            {
                "type": "new",
                "text": "نافذة إدارة المرفقات والشهادات (Zeugnisse) بتصميم Apple الاحترافي — إعادة بناء شاملة لنافذة المرفقات بأسلوب بطاقات macOS الفاخر، مع دعم إعادة الترتيب التفاعلي بالسحب والإفلات (Drag & Drop)، وحركات انسيابية، ومعاينة فورية للمستندات وحذف سهل."
            },
            {
                "type": "improved",
                "text": "توحيد حدود التجربة المجانية — رفع وتوحيد الحد التجريبي للمنصة بالكامل إلى 20 خطاب تقديم (Anschreiben) و20 بريداً إلكترونياً، مما يلغي التفاوت بين التصدير والإرسال."
            },
            {
                "type": "fixed",
                "text": "إصلاح إرفاق حزم الشهادات التلقائي — حل مشكلة إرفاق ملفات الشهادات (Zeugnisse) في ميزة التصدير والإرسال 'خطاب + سيرة ذاتية + شهادات'، لتتطابق أسماء الملفات ديناميكياً وتصل إلى المستلم بدقة."
            },
            {
                "type": "new",
                "text": "مستخرج وظائف وتدريب Azubiyo الذكي — إضافة محرك استخراج تلقائي متطور لمنصة Azubiyo مع دعم التصفح والتصفية حسب الموقع الجغرافي واستخراج بيانات التواصل المباشرة للشركات."
            },
        ],
    },
    {
        "version": "1.1.0 Beta6",
        "date": "10 سبتمبر 2026",
        "label": "تجريبي",
        "label_color": "#0A84FF",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "نظام إشعارات Toast بتصميم macOS الأصلي — تصميم بطاقة macOS عائمة أنيقة (#2C2C2E، نصف قطر 14px، حدود 0.5px، عرض 400px، بدون ظلال غير مرغوبة) مع شارات ملونة للأيقونات وخطوط محسّنة وموقع ثابت في الزاوية العلوية اليمنى مع حركات انسيابية."
            },
            {
                "type": "improved",
                "text": "بث مباشر لنتائج استخراج خرائط Google — الانتقال من التجميع المعلق إلى البث الفوري عبر asyncio.as_completed، مما يتيح ظهور العملاء المحتملين في الوقت الفعلي فور اكتشافهم دون تجميد واجهة المستخدم."
            },
            {
                "type": "improved",
                "text": "استخراج دقيق للمدينة والعناوين — يتم الآن ربط العملاء المحتملين المستخرجين من خرائط Google تلقائياً بالمدينة التي تم البحث عنها بدلاً من أسماء الأحياء الفرعية، مما يضمن تصنيفاً واضحاً ودقيقاً للعملاء."
            },
            {
                "type": "improved",
                "text": "حفظ مخصص ومظهر افتراضي لأعمدة النتائج — تم ضبط الأعمدة الافتراضية على النمط القياسي الأنيق (إظهار الشركة، المسمى الوظيفي، البريد، الهاتف، المدينة، المصدر؛ وإخفاء تاريخ البدء، ولينكد إن، والحالة، وتاريخ الاستخراج)، مع حفظ دائم لتفضيلات الأعمدة عبر جلسات التطبيق والتحديثات."
            },
            {
                "type": "fixed",
                "text": "إصلاح شريط البحث في جدول النتائج — حل مشكلة عدم استجابة شريط البحث في صفحة النتائج وتحديث نموذج التصفية لعرض النتائج المطابقة فورياً."
            },
            {
                "type": "fixed",
                "text": "تصحيح استيراد العملاء حسب آخر مدينة — زر 'من آخر مدينة' في صفحة التعديل يستورد الآن بشكل صحيح كافة العملاء التابعين للمدينة التي تم البحث فيها بدلاً من التقيد بحي أو منطقة فرعية واحدة."
            },
            {
                "type": "new",
                "text": "أداة ترخيص مستقلة وسريعة — ترقية أداة genk.py لتصبح مستقلة تماماً بدون أي مكتبات خارجية لتوليد مفاتيح PRO و Admin للعملاء بسهولة عبر سطر الأوامر أو الواجهة التفاعلية."
            },
        ],
    },
    {
        "version": "1.1.0 Beta5.1",
        "date": "15 أغسطس 2026",
        "label": "تم الإطلاق",
        "label_color": "#007AFF",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "دعم موسع لمتصفحات متعددة — ترقية محرك الأتمتة ليدعم أصلياً الكشف والتشغيل لمتصفحات Safari و Brave و Arc و Dia بالإضافة إلى إصدارات Chromium و WebKit."
            },
            {
                "type": "improved",
                "text": "تحديث تصميم مشروع Obsidian — إعادة تصميم شاملة لواجهة المستخدم لتتوافق مع إرشادات macOS Dark Mode (#1C1C1E) عبر جميع الصفحات."
            },
            {
                "type": "improved",
                "text": "توحيد حواف وحدود البطاقات — توحيد الإطارات والحدود لجميع البطاقات الكبيرة والصغيرة بلون رمادي شفاف متناسق 0.5px solid rgba(255, 255, 255, 0.1)."
            },
            {
                "type": "improved",
                "text": "تحسين نافذة التفعيل والترخيص — إعادة بناء النافذة بتأثير زجاجي أنيق، ومطابقة ألوان الأيقونات مع النصوص، مع زر تفعيل أخضر مميز وزر إعادة تعيين رمادي."
            },
            {
                "type": "improved",
                "text": "تحسين لوحة التحكم (Dashboard) — إعادة ترتيب الأزرار لتقديم زر الدعم 'Support Us' باللون الأخضر وإزالة أزرار التصدير الزائدة."
            },
            {
                "type": "improved",
                "text": "تحسين صفحة المراقبة (Monitor) — ربط الخلفية بلون Obsidian وإزالة الظلال الزائدة من البطاقات الداخلية لضمان مظهر مسطح ونظيف."
            },
            {
                "type": "improved",
                "text": "أمان الإجراءات الحساسة — تصميم أزرار حمراء واضحة للعمليات الحساسة (مثل مسح الرسائل المرسلة) لمنع فقدان البيانات."
            },
            {
                "type": "fixed",
                "text": "استقرار البحث المتتالي — حل مشكلة عدم القدرة على بدء بحث جديد بعد انتهاء البحث السابق دون إعادة تشغيل التطبيق، مع عزل حلقات الأحداث وإنهاء جلسات المتصفح في 5 ثوان كحد أقصى."
            },
            {
                "type": "fixed",
                "text": "عزل مرفقات صفحة الإرسال — المرفقات اليدوية في صفحة الإرسال معزولة تماماً الآن لمنع إرفاق خطابات تقديم (Anschreiben) قديمة بشكل تلقائي غير مرغوب فيه."
            },
            {
                "type": "fixed",
                "text": "حذف الملفات الملغاة في صفحة التعديل — حذف ملف التقديم في صفحة التعديل يقوم فورياً بإزالة النسخ المحفوظة على القرص لمنع إرسال ملفات محذوفة."
            },
            {
                "type": "fixed",
                "text": "إصلاح ظل قائمة سجل البحث في macOS — إزالة الظل المستطيل المشوه في نظام ماك، وجعل زر 'مسح السجل' في المنتصف بتصميم نصوص أنيق."
            },
            {
                "type": "fixed",
                "text": "تصفية رسائل التحذير المزعجة في السجل — تصفية تحذيرات PyPDF المتكررة للحفاظ على نظافة سجل النشاط المباشر."
            },
        ]
    },
    {
        "version": "1.1.0 Beta4",
        "date": "2 أغسطس 2026",
        "label": "تم الإصدار",
        "label_color": "#007AFF",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "استخراج صناع القرار بذكاء اصطناعي (NLP) — تعزيز الكشف عن الأشخاص المسؤولين لاستخراج أسماء محددة من المسميات الوظيفية الألمانية."
            },
            {
                "type": "new",
                "text": "التحقق من الدومين قبل الإرسال — يتحقق تلقائيًا من وجود الدومين قبل إرسال الرسائل لتصفية الإيميلات الميتة وحماية سمعة الإرسال."
            },
            {
                "type": "new",
                "text": "منع السكون في نظام ماك (WakeLock) — يمنع نظام الماك تلقائيًا من النوم أثناء مهام السحب الطويلة والإرسال الجماعي."
            },
            {
                "type": "new",
                "text": "دمج دليل Das Oertliche — تمت إضافة محرك سحب جديد وقوي لدليل الأعمال الألماني Das Örtliche، مما يتيح استخراج بيانات الأعمال المحلية مباشرة."
            },
            {
                "type": "new",
                "text": "استيراد الجداول الأصلية — إضافة زر مخصص '+' في صفحة التعديل، مما يتيح استيراد قوائم العملاء بصيغتي .xlsx و .csv بكل سهولة وفورية."
            },
            {
                "type": "improved",
                "text": "تخطيط البيانات الذكي — محرك الاستيراد يكتشف ويطابق العناوين (مثل GmBh، البريد الإلكتروني، الهاتف) ويدمجها بشكل مثالي في قاعدة البيانات المحلية."
            },
            {
                "type": "improved",
                "text": "التحيات الديناميكية والتخصيص — تقوم قوالب البريد الإلكتروني الآن بملء العناصر النائبة مثل {{Firma}} و {{Contact Person}} تلقائياً باستخدام البيانات المستخرجة من الجداول المستوردة."
            },
            {
                "type": "improved",
                "text": "واجهة سجلات ونتائج بنمط Apple — إعادة تصميم كاملة لصفحة السجلات (Logs) لتتميز بمظهر macOS الأصلي. إصلاح مشاكل النصوص في الشارات، وإضافة فلاتر وأزرار تصدير شفافة بقوائم منسدلة."
            },
            {
                "type": "improved",
                "text": "حماية الإجراءات المدمرة — تقديم تصميم جديد ومميز (أحمر صلب) للأزرار ذات المخاطر العالية مثل 'مسح المرسل' في صفحة الإرسال لمنع فقدان البيانات عن طريق الخطأ."
            },
            {
                "type": "fixed",
                "text": "استقرار ساحب خرائط جوجل — إصلاح مشاكل تكوين متصفح Playwright المخفي، مما يتيح للساحب تجاوز نوافذ الموافقة واستخراج القوائم في الخلفية بموثوقية."
            },
            {
                "type": "fixed",
                "text": "إصلاح خلل 'إعادة إنشاء الكل' — حل مشكلة مزامنة حاسمة في قاعدة البيانات حيث كانت جهات الاتصال المعدلة أو المستوردة تختفي من الشريط الجانبي عند النقر على 'إعادة إنشاء الكل'."
            }
        ]
    },
    {
        "version": "1.1.0 Beta 3",
        "date": "1 أغسطس 2026",
        "label": "تم الإصدار",
        "label_color": "#007AFF",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "استخراج بريد إلكتروني متعدد للأقسام والموظفين — يتيح الماسح المتقدم للمواقع التقاط كل بريد إلكتروني فريد لمديري الموارد البشرية والأقسام والموظفين من موقع صاحب العمل كعملاء مستقلين لضمان أوسع نطاق تواصل ممكن"
            },
            {
                "type": "new",
                "text": "محرك ذكي لمنع التكرار الفوري بين القوائم — تطبيق نظام تصفية فوري emitted_emails عبر محرك استخراج خرائط جوجل والتصفح التفاعلي، لاستبعاد القوائم المكررة للمستشفيات أو العيادات التي تشترك في نفس عنوان البريد الإلكتروني تلقائيًا"
            },
            {
                "type": "improved",
                "text": "درع تنظيف وحماية بيانات اعتماد SMTP — إضافة معالجة تلقائية لإزالة المسافات غير المرئية والرموز المخفية عند حفظ كلمات مرور تطبيقات Gmail وإعدادات الخادم، مما يمنع أعطال التشفير ascii codec نهائيًا"
            },
            {
                "type": "improved",
                "text": "حماية سمعة الراسل في طابور البث المباشر — تطوير نظام استيراد قائمة المستقبلين بفلترة تلقائية تمنع تكرار رسائل البريد الإلكتروني لنفس جهة العمل ضمن الحملة الواحدة لحماية النطاق من الحظر"
            },
            {
                "type": "improved",
                "text": "تحسين عداد طابور الإرسال وتقارير المراقبة — تحديث شاشة المراقبة وسجلات البث لتعكس العدد الدقيق للمستلمين الفريدين بوضوح تام عند استيراد البيانات من قاعدة البيانات"
            },
            {
                "type": "improved",
                "text": "تجميع ذكي لأسماء الشركات والنطاقات — إضافة خوارزميات مساعدة للتعرف التلقائي على المجموعات الطبية متعددة الأقسام ودمج المرشحين المتكررين قبل بدء الاستخراج"
            },
            {
                "type": "improved",
                "text": "تنقية متقدمة لأسماء المدن والمواقع — تحسين خوارزميات استخراج أسماء المدن والمواقع الألمانية (Coesfeld، Coesfeld-Lette) وإزالة الرموز الزائدة والضوضاء النحوية تلقائيًا"
            },
            {
                "type": "improved",
                "text": "تنظيف شامل للرموز والأحرف المخفية — إضافة تعقيم فوري لجميع حقول النصوص وقوائم المستقبلين لإزالة مسافات النسخ واللصق المخفية (\\xa0، \\u200b، \\ufeff)"
            },
            {
                "type": "improved",
                "text": "تحسين أداء واستهلاك الذاكرة لقاعدة بيانات SQLite — تحسين استجابة قاعدة البيانات المحلية للتعامل مع أكثر من 500 عميل بسلاسة فائقة وبحث فوري بدون استنزاف للذاكرة"
            },
            {
                "type": "fixed",
                "text": "إصلاح خطأ التقاط العناوين الملاحية 'Ergebnisse' في خرائط جوجل — معالجة خلل في استخراج XPath حيث كانت عناوين التصفح الألمانية ('Ergebnisse'، 'In der Nähe') تُستخرج خطأً كأسماء جهات عمل، لضمان أسماء شركات نقية 100%"
            },
            {
                "type": "fixed",
                "text": "حماية النوافذ ومؤقتات العرض على نظام macOS — تعزيز استقرار واجهة المستخدم بضمان تشغيل جميع النوافذ المنبثقة والإشعارات حصريًا على المسار الرئيسي (Main Thread) لمنع أي تعارض في نظام التشغيل"
            }
        ]
    },
    {
        "version": "1.1.0 Beta 2",
        "date": "1 يوليو 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "تسريع خرائط جوجل بنسبة 85% — إزالة تأخيرات مهلة 120 ثانية على العناصر المفقودة، مما قلل من وقت انتظار الاستخراج بشكل جذري"
            },
            {
                "type": "improved",
                "text": "توحيد واجهة النوافذ المنبثقة — إعادة كتابة نافذة إشعار التحديث لاستخدام تصميم macOS الجديد الفاخر والقابل للسحب"
            },
            {
                "type": "fixed",
                "text": "مثالية خطاب التقديم — ضبط محرك PDF لاستخدام خطوط بحجم 10pt بالضبط، وتباعد مفرد، وهوامش محسّنة بحيث تتسع خطابات Anschreiben دائمًا بشكل جميل في صفحة واحدة"
            }
        ]
    },
    {
        "version": "1.1.0 Beta",
        "date": "26 يونيو 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "تخصيص ديناميكي لخطاب التقديم — توليد خطابات تقديم مخصصة ومصاغة بذكاء لكل شركة تلقائياً وبكل احترافية"
            },
            {
                "type": "new",
                "text": "تصدير الدفعات بمرونة — يتخطى الحد اليومي عبر إرفاق سيرتك الذاتية الأصلية للعملاء المتبقين دون تعطيل سير العمل"
            },
            {
                "type": "new",
                "text": "تقييد البث الذكي — بث رسائل البريد يقوم تلقائياً بضبط الدفعة لتتناسب مع الحد المتبقي بدل حظر العملية بالكامل"
            },
            {
                "type": "improved",
                "text": "ترقية محرك Ausbildung — إعادة بناء محرك الاستخراج لدعم نطاقات البحث المستندة إلى الروابط والتمرير اللانهائي الحقيقي"
            },
            {
                "type": "improved",
                "text": "تسريع الاستخراج — تقليل كبير في وقت الانتظار من خلال إزالة التأخيرات القديمة وتحسين مهل المتصفح الذكية"
            },
            {
                "type": "improved",
                "text": "إزالة النوافذ المزعجة — إزالة نوافذ التفعيل المعرقلة من جميع وظائف التصدير واستبدالها بإشعارات أنيقة"
            },
            {
                "type": "improved",
                "text": "إعادة تصميم صفحة التحرير — إعادة كتابة واجهة المحرر لتحسين الاستجابة والالتزام بمظهر macOS الداكن الفاخر"
            },
            {
                "type": "fixed",
                "text": "دقة تعيين البيانات — حل مشكلة تقنية حيث كان اسم المدينة يظهر بالخطأ داخل حقل اسم الشركة في سجل النشاط"
            },
            {
                "type": "fixed",
                "text": "استقرار شريط التقدم — القضاء على خلل برمجي في صفحة المراقبة لضمان وصول شريط الاستخراج إلى 100% بدقة"
            },
            {
                "type": "fixed",
                "text": "تحسينات بصرية — إصلاح المربعات الداكنة خلف النصوص المنبثقة وحل مشكلة تجاوز وتداخل العناصر في صفحة الإعدادات"
            }
        ]
    },
    {
        "version": "1.0.94",
        "date": "30 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "تتبع رقم البناء الداخلي — أصبح لدى ZUGZWANG الآن رقم build منفصل حتى يمكن فرض إصلاحات بنفس رقم النسخة الظاهر عبر أداة التحديث"
            },
            {
                "type": "fixed",
                "text": "إعادة ضبط حالة الترقية — أول تشغيل بعد التحديث يجدد حالة الواجهة المحلية القديمة تلقائياً بدون المساس بالعملاء المستخرجين أو سجل الإرسال أو تفعيل Pro"
            },
            {
                "type": "fixed",
                "text": "تحرير قائمة المستلمين — محرر البريد داخل السطر أصبح يستخدم حقلاً معتماً بالكامل حتى لا يبقى النص القديم ظاهراً أثناء الكتابة"
            },
            {
                "type": "fixed",
                "text": "إضافة مستلم يدوياً — إدخال البريد اليدوي أصبح يستخدم نافذة داخلية منسجمة مع تصميم التطبيق بدل النافذة النظامية القديمة"
            },
        ]
    },
    {
        "version": "1.0.9b",
        "date": "22 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "ملفات تعريف المرسل — حفظ عدة هويات Gmail مع إكمال تلقائي فوري وملء تلقائي لكلمة مرور التطبيق"
            },
            {
                "type": "new",
                "text": "نافذة ترقية عند التشغيل — المستخدم التجريبي يرى الآن نافذة تفعيل عند بدء التطبيق مع مسار مباشر للترقية"
            },
            {
                "type": "improved",
                "text": "استمرارية مسودة البث — صفحة الإرسال تحفظ إعدادات SMTP وقائمة المستلمين والعنوان والمحتوى والفاصل الزمني والمرفقات حتى بعد تنظيف الكاش"
            },
            {
                "type": "improved",
                "text": "استقرار إرسال Gmail — كل مستلم في Gmail يستخدم الآن جلسة SMTP جديدة لتقليل انقطاعات Windows 10"
            },
            {
                "type": "improved",
                "text": "ذكاء التحديث — الإصدارات التطويرية مثل 1.0.9b لم تعد تعرض تنبيهات تحديث خاطئة عندما يكون GitHub ما زال على 1.0.9"
            },
            {
                "type": "improved",
                "text": "مرونة بحث خرائط Google — تمت إضافة مسار مباشر عبر رابط البحث عندما تفشل النسخة المجمعة في إرسال مربع بحث الخرائط"
            },
            {
                "type": "improved",
                "text": "استخراج فئة خرائط Google — أزرار نوع النشاط مثل 'Pflegeheim' و 'Plastischer Chirurg' تملأ الآن عمود الوظيفة / الفئة"
            },
            {
                "type": "fixed",
                "text": "استجابة الإيقاف — إيقاف البث اليدوي يقطع فترات الانتظار الطويلة فوراً بدل التعليق حتى ينتهي التأخير"
            },
            {
                "type": "fixed",
                "text": "تنظيف AppData المؤقت — إعادة ضبط الإعدادات المحلية القديمة بدون المساس بالعملاء المستخرجين أو بيانات SMTP أو مسودات الإرسال"
            },
            {
                "type": "fixed",
                "text": "موثوقية تنظيف الإعدادات — يتم تخطي ملفات السجل المقفلة بأمان ولم تعد عمليات SQLite تعمل على الخيط الرئيسي"
            },
            {
                "type": "fixed",
                "text": "استمرارية الترخيص — يتم الآن حفظ معرف الجهاز بشكل صحيح مع حفظ التفعيل فوراً حتى يبقى وضع Pro بعد إعادة تشغيل التطبيق"
            },
            {
                "type": "fixed",
                "text": "تحرير قائمة المستلمين — يمكن الآن تصحيح البريد الإلكتروني داخل صفحة الإرسال بالنقر المزدوج بدل الحذف ثم الإضافة من جديد"
            },
        ]
    },
    {
        "version": "1.0.9",
        "date": "20 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "تصفح صفحات Ausbildung.de — دعم التمرير اللانهائي لاستخراج عدد غير محدود من العملاء"
            },
            {
                "type": "fixed",
                "text": "مؤشرات التقدم — حل خلل في طابور التحديث كان يجعل المهام المكتملة تظهر عالقة عند 10%"
            },
            {
                "type": "fixed",
                "text": "دقة نطاق البحث — روابط البحث تتطابق الآن تماماً مع النطاق الجغرافي المحدد"
            },
        ]
    },
    {
        "version": "1.0.8",
        "date": "18 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "أداء الخيط الرئيسي — القضاء على تجمد الواجهة من 10 إلى 30 ثانية أثناء الاستخراج النشط"
            },
            {
                "type": "improved",
                "text": "استقرار قاعدة البيانات — نقل عمليات SQLite الثقيلة إلى عمال خلفية غير معرقلين"
            },
            {
                "type": "new",
                "text": "مظهر macOS الداكن 'Obsidian' — تم تطبيقه في جميع أنحاء التطبيق لتجربة متناسقة"
            },
            {
                "type": "improved",
                "text": "تحسين واجهة الإعدادات — تبسيط التخطيط وإزالة حقول تكوين البريد الإلكتروني الزائدة"
            },
        ]
    },
    {
        "version": "1.0.7",
        "date": "14 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "تتبع التواصل المستمر — يتخطى تلقائيًا رسائل البريد الإلكتروني المكررة عبر إعادة تشغيل التطبيق"
            },
            {
                "type": "improved",
                "text": "واجهة مراقب البث — استعادة المراقبة الأنيقة القائمة على البطاقات مع سجلات بنمط الكونسول"
            },
            {
                "type": "fixed",
                "text": "استقرار المحرك — تحصين الإشارات الخلفية لمنع تعطل 'حذف الإشارة' أثناء الإدخال/الإخراج"
            },
            {
                "type": "improved",
                "text": "التحكم في النشاط — إمكانية مسح السجل ونسخه لتحسين استكشاف الأخطاء وإصلاحها"
            },
        ]
    },
    {
        "version": "1.0.6",
        "date": "6 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "أداء مستخرج Azubiyo — تنفيذ استخراج الدفعات المتزامنة لأقصى سرعة"
            },
            {
                "type": "improved",
                "text": "موثوقية بيانات لوحة التحكم — مزامنة تسلسل بدء التشغيل لتحميل مثالي للعملاء والمقاييس"
            },
            {
                "type": "fixed",
                "text": "إصلاح تعطل سجل البحث — معالجة خطأ في واجهة المستخدم يتعلق بحقل نطاق البحث الجديد"
            },
            {
                "type": "fixed",
                "text": "إصلاح تهيئة لوحة التحكم — معالجة مشكلة تسببت في تعطل التطبيق عند بدء التشغيل"
            },
        ]
    },
    {
        "version": "1.0.4",
        "date": "4 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "زيادة الأداء 10-20 مرة — زحف متزامن للمواقع وتحسين محركات البحث في Jobsuche و Ausbildung"
            },
            {
                "type": "fixed",
                "text": "إلغاء تنبيهات CAPTCHA الخاطئة — يعتمد الآن على الرؤية الفعلية للعناصر"
            },
            {
                "type": "new",
                "text": "محرك الأمان عن بعد — دمج مفتاح الإيقاف الفوري وتنبيهات Discord"
            },
            {
                "type": "improved",
                "text": "استخراج أكثر سلاسة — إزالة فترات التأخير القديمة في جميع وحدات البحث"
            },
            {
                "type": "fixed",
                "text": "إصلاح تحذيرات لغة Python في مستخرجات Ausbildung و Azubiyo"
            },
        ]
    },
    {
        "version": "1.0.3",
        "date": "3 أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "improved",
                "text": "موثوقية سجل البحث — تظهر القائمة المنسدلة الآن في كل نقرة"
            },
            {
                "type": "improved",
                "text": "تعليمات توضيحية شاملة (Tooltips) في جميع أنحاء الصفحة"
            },
            {
                "type": "improved",
                "text": "تحسين النتائج — تغيير اسم عمود 'تاريخ النشر' إلى 'تاريخ البدء' (Beginn)"
            },
            {
                "type": "fixed",
                "text": "إصلاح خطأ التهيئة (RuntimeError) في صفحة البحث"
            },
            {
                "type": "fixed",
                "text": "معالجة أخطاء عرض لوحة التحكم وتداخل العناصر"
            },
        ]
    },
    {
        "version": "1.0.2",
        "date": "أبريل 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "سجل بحث ذكي — أعد تشغيل عمليات البحث السابقة على الفور"
            },
            {
                "type": "new",
                "text": "إشعارات منبثقة مباشرة لتقدم الاستخراج"
            },
            {
                "type": "new",
                "text": "سحب وإفلات لإعادة ترتيب قائمة المستلمين في صفحة الإرسال"
            },
            {
                "type": "improved",
                "text": "مستخرج Aubi-Plus الآن أسرع 10 مرات باستخدام تقنية الجلب داخل الصفحة"
            },
            {
                "type": "improved",
                "text": "إخفاء نوافذ ملفات تعريف الارتباط تلقائيًا — لا مزيد من الجلسات المحظورة"
            },
            {
                "type": "fixed",
                "text": "زري مسح البيانات وإعادة الضبط يعرضان الآن بشكل صحيح"
            },
            {
                "type": "fixed",
                "text": "صفحة الإعدادات لم تعد تخرج عن إطار العرض"
            },
        ]
    },
    {
        "version": "1.0.1",
        "date": "مارس 2026",
        "label": None,
        "label_color": None,
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "صفحة بث البريد الإلكتروني مع محرك SMTP للتسويق المباشر"
            },
            {
                "type": "new",
                "text": "مراقب التشغيل مع بث نشاط حي ومباشر"
            },
            {
                "type": "improved",
                "text": "جدول الإحصائيات مزود بفلاتر المصدر والمدينة"
            },
            {
                "type": "fixed",
                "text": "جلسة المتصفح لم تعد تتوقف عند قفل ملفات تعريف الارتباط"
            },
        ]
    },
    {
        "version": "1.0.0",
        "date": "فبراير 2026",
        "label": "الإصدار الأولي",
        "label_color": "#8E8E93",
        "type_labels": {
            "new": "جديد",
            "improved": "مُحسَّن",
            "fixed": "مُصلَّح",
            "removed": "مُزال"
        },
        "changes": [
            {
                "type": "new",
                "text": "النسخة الأولى — برامج استخراج Ausbildung.de + Aubi-Plus"
            },
            {
                "type": "new",
                "text": "استخراج تفاصيل مسارات العمل من خرائط جوجل"
            },
            {
                "type": "new",
                "text": "قاعدة بيانات متكاملة للعملاء المحتملين مع ميزة تصدير Excel"
            },
        ]
    }
]

# 1.5.3
