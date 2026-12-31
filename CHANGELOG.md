# Changelog

All notable changes and technical release notes for ZUGZWANG are documented in this file.

## 2.0.1

### Windows Launch Fix, Gmail 587 -> 465 Fallback & Updater Fix
- **Windows Python 3.11 Startup Fix** — Removed backslash escapes inside f-string expressions in `src/core/pricing_config.py` so `ZUGZWANG.exe` launches cleanly on Python 3.11 builds.
- **Gmail SMTP 587 -> 465 Automatic Fallback** — Added automatic fallback to SSL port `465` (`SMTP_SSL`) with per-message fresh retry when networks block or time out `smtp.gmail.com:587` STARTTLS.
- **Updater Build Suffix Handling** — Fixed `src/services/update_service.py` to strip trailing build tags before base version comparison so installed builds never loop update notifications.

---

## 2.0.0

### New Brand Identity, One Light / Graphite Dark UI & Verification
- **ZUGZWANG 2.0.0 Brand Logo & Multi-Platform Icons** — Introduced the Cobalt Blue geometric `Z` + Emerald accent icon mark across desktop (`assets/icon.icns`, `assets/icon.ico`, `src/ui/assets/logo-mark.svg/.png`), Web companion (`/logo-mark.png`), and Landing Page (`docs/images/`).
- **One Light & Graphite Dark Design System** — Clean `#F5F5F5` light and `#141415` dark palettes, Google Sans typography, proxy-styled QSS buttons without clipping artifacts, and masked rounded table corners (`_RoundedResultsTable`).
- **Centralized 5-Tier Pricing & Permanent Free Banner** — Unified configurable offers (`Free 0 DH` at 5/day + social-share 20/day bonus, `Pro 1M 149 DH`, `Pro 3M 199 DH`, `Lifetime 399 DH`, and `Ultimate Pack 499 DH`) with separated ZUG2 Device Activation, local payment (`CIH Bank · Simple · Attijariwafa bank`), and strict RTL/LTR BiDi alignment.
- **Scraper Essentials & Aubi-Plus Fix** — Fixed `AubiPlusScraper` to match only `.result-container` offer cards with numeric listing IDs (`-\d+/?$`), verified across all 6 DACH portals and `WebsiteEmailCrawler`.

---

## 1.7.0

### Cobalt Blue Design System, Light Mode Default & Single-Scroll Settings
- **Dual Light & Dark Cobalt Blue Workspace** — Crisp white/slate light theme default (`#F6F8FC`) and deep navy dark mode (`#101828`), with instant theme switching, neutral slate toggles, flat borderless dropdown popups, and translucent Light/Dark tooltips (`GlassToolTip`).
- **Redesigned Single-Scroll Settings Page** — Sticky anchor navigator, 8/4 desktop grid with a read-only workspace/license status rail, conditional sticky bottom Save bar, and clear semantic cards (`Ready` / `Updates` / `Cache` / `Danger Zone`).
- **Search Step 2 Quick-Start Bar** — Full-width `RECENT` / `QUICK START` chip strip balancing `SUCHKRITERIEN` evenly with `SUCHOPTIONEN` when Offer Type is hidden.

### Web Companion Onboarding & Bewerbung Features
- **Guided First-Time Onboarding & Empty States** — Added `"Start your first application"` progress card on Home, `"Build your company list"` empty state in Companies, and clean A4 Cover Letter preview states (Empty / Loading / Error / Ready).
- **Batch Application & Targeting Upgrades** — Added DIN 5008 batch dossier `.zip` export, multi-row manual company entry sheet, `Jobsuche (BA)` freshness filter (`1` / `7` / `30` days), Excel (`.xlsx`) skip-list upload, HTML `B`/`I`/`U` email formatting buttons, and live sent-history search.

### Deduplication, Localization & Stability
- **Zero-Duplicate Scraper & Database Pipeline** — Canonical Google Maps Place CID deduplication (independent of viewport coordinates/zoom), unified `LeadDeduplicator` across all 6 scrapers (`Maps`, `Jobsuche`, `Ausbildung.de`, `Aubi-Plus`, `Azubiyo`, `Das Örtliche`), automatic SQLite compaction, and cross-source `ResultsTableModel` merging.
- **Send Dimensions & Arabic Polish** — Generalized `40:60` Send layout across `EN`/`DE`/`FR`/`AR`, fixed Arabic RTL/LTR truncation and spacing, and standardized semantic license/update cards.

---

## 1.6.0

### Interactive New-User Onboarding & Template Guidance
- **39-Step Spotlight Walkthrough** — First-time users are guided click-by-click across Dashboard, Search, Monitor, Results (filter bar, table, import/export, queue), Letters (profile setup, template editor, auto-fill `{{VARIABLES}}`, PDF modes & document ordering, preview/regenerate/queue), Send (Gmail identity, App Password, Multi-Account Pool, test connection, subject/body/attachments, interval/batch safety, clean/purge, Send One/Send All), Settings, Logs, and Help.
- **In-App Variables & Sender Pool Explanations** — Added localized descriptions for all 15 `{{...}}` cover letter variables plus a plain-language helper banner inside the Template Editor and Multi-Account Sender Pool dialog.

### Full 4-Language Localization & RTL/LTR Polish
- **Zero-Gap Translation Parity (`en` / `de` / `fr` / `ar`)** — Completed all missing labels across Settings, Letters, Results, Send, Template Editor, and Sender Pool while enforcing a consistent Left-to-Right layout when running in Arabic.

### Web Companion, Sync & UI Fixes
- **Web Mailer & Cloud Sync Upgrades** — Improved Web Companion interface, cloud state sync, Excel/CSV import pipeline, and Jobsuche extraction.
- **UI Polishing Fixes** — Fixed Sender Pool `Add Account` button clipping, tour bubble height wrapping, and preserved the active cover letter text when exiting template edit mode.

---

## 1.5.3

### Unified Obsidian + Emerald UI Redesign
- **Consistent Obsidian & Emerald Design Language** — Applied the calm dark obsidian canvas paired with `#30D158` emerald accents across Dashboard, Search, Edit, Monitor, Broadcast Send, Settings, Logs, and utility dialogs while preserving dedicated action colors (`CHECK FOR UPDATES`, `SEND ALL TO QUEUE`).
- **Balanced Settings Workspace** — Expanded the Browser Engine panel (`3:1` against User Agents Pool) and added a live Database Size readout in Application Environment to anchor bottom actions evenly across all three columns.
- **Broadcast Monitor Header Integration** — Moved `READY` status, `SEND ONE`, `STOP`, `CLEAR ALL`, and `SEND ALL` controls into the Step 3 Broadcast Monitor header for faster campaign operation.

### Results Command Bar, Menus & Lead Inspector
- **Single-Row Top Command Bar** — Combined the unified counters strip (`Leads`, `Emails`, `Phones`), centered `#ResultsFilterBar` (`Search leads...`, inline filter chips, icon-only reset button), and action buttons (`IMPORT`, `EXPORT`, `ADD TO QUEUE`) into one aligned row.
- **Native FilterMenu Export Dropdown** — Switched the Export menu from `GlassMenu` to `FilterMenu` to match all filter dropdowns across the app.
- **Redesigned Lead Details Inspector** — Replaced stacked dark cards and monogram boxes with an app-matched transparent panel, compact editorial header, neutral `VISIT WEBSITE` and `COPY EMAIL` actions, hairline-divided selectable contact rows, and an anchored timestamp footer.

### Facility Intelligence, Cover Letters & Enrichment
- **Facility Facts Extraction (`FacilityFactsService`)** — Fetches up to 4 subpages per company website, converts HTML to clean plaintext, classifies care facility types (`stationaer`, `ambulant`, `tagespflege`, `krankenhaus`), parses formal `Herr`/`Frau` contacts from Impressum/Kontakt pages, and caches results in SQLite (`facility_text`).
- **DIN 5008 PDF & Editor Enhancements** — Added street-address deduplication (`clean_street_address`) for generated cover letters, debounced paginated search in the Edit lead list, legacy template cleanup, and `Pflegelando` source support across models and Excel/CSV import/export.

### Search Memory & Stability
- **Search History & Form Memory Fixes** — Fixed `Ctrl+R` 7-column search history unpack, history deduplication with synchronous load fallback, debounced Search form state persistence, and `FocusOut` save handling.
- **Persistent Crawl Memory & Process Safety** — Seeded `WebsiteEmailCrawler` from `app_memory.db` (`seed_memory`) across orchestrator and scrapers, updated Playwright CLI resolution (`_find_playwright_command`) to launch via argv cleanly, and hardened SQLite WAL connection closing in `ExportService` and `db_worker`.

---

## 1.5.2

### Smart Sender Rotation & Anti-Spam Hardening
- **Anti-Spam Guard for Corporate Domains** — Automatic deduplication of recipient emails sharing the same company domain during broadcast campaigns, preserving public webmail addresses (Gmail, Outlook, GMX, etc.) while preventing multiple contacts from the same organization from receiving duplicate outreach.
- **Smart Sender Rotation Logging** — Cleaner active-sender switch logs showing remaining daily capacity without redundant turn counters.
- **Robust Date Placeholder Resolution** — Fallback to `time.strftime` if `datetime` import fails, guaranteeing `{{DATUM}}` and `{{DATE}}` always render correctly in generated letters.
- **Sender Pool Initialization Fix** — Null-safe sender selection prevents `IndexError` on empty pools and avoids stale account references during rotation.

### Email Quality & Deliverability
- **Enhanced Invalid Email Filtering** — Import and deduplication now reject administrative, legal, court, and compliance mailboxes (datenschutz, dsgvo, poststelle, billing, invoices, abuse, security, newsletters) using prefix and domain-suffix matching.
- **German Court & Police Domain Exclusion** — Automatic rejection of `*.justiz.*.de` and `*.polizei.*.de` domains to prevent outreach to official authorities.
- **Portal Support Inbox Filtering** — Blocks `support@`, `help@`, `kundenservice@`, `service@` on job-board domains to avoid helpdesk dead-ends.
- **Deduplication Pipeline Overhaul** — Three-pass cleaning: invalid/admin removal → exact-string dedup → corporate-domain dedup with role-aware ranking (bewerbung > kontakt > info > generic).

### Scraping Reliability
- **Jobsuche Pre-Click Card Preview** — Zero-cost DOM evaluation skips already-seen job cards instantly (0 ms vs ~8 s per card), with smart link-based deduplication across pagination.
- **Refined Jobsuche Result Selectors** — Updated to `article.ergebnisliste-item, li.ergebnisliste-item` for stable card targeting across Arbeitsagentur layout changes.
- **Company Website Cache** — In-memory caching prevents redundant website crawls for the same employer within a single scraping job.

### Persistence & Stability
- **Pending Persistence Flag** — Scraping orchestrator now queues a follow-up persistence run if a new batch arrives while the previous write is in-flight, eliminating SQLite lock contention.
- **Guaranteed Final Persist on Job Completion** — Explicit synchronous `persist_current_job(sync=True)` on job finish ensures the last batch is never lost.
- **Live Monitor State Indicators** — Real-time "LIVE / DONE / IDLE / ERROR" badges with color-coded dots on the Monitor page for at-a-glance job status.
- **Edit Page Auto-Refresh** — Switching to or opening the Edit tab now triggers an automatic refresh to reflect latest profile/sender changes.

---

## 1.5.1

### Email Quality & Deliverability
- **Expanded Administrative & Compliance Email Filtering** — New `UNMONITORED_OR_ADMIN_PREFIXES` list blocks datenschutz, dsgvo, privacy, dpo, gdpr, poststelle, billing/invoice/rechnung/buchhaltung/finanzen, newsletter/bounce/feedback, and server/admin prefixes (hostmaster, webmaster, abuse, security, noc, spam) in addition to classic noreply patterns.
- **Prefix-Wildcard Matching** — Filters now catch `prefix.*`, `prefix-*`, `prefix_*` variants (e.g., `datenschutz.berlin@`, `billing-support@`) for comprehensive coverage.
- **German Court & Police Domain Exclusion** — Automatic rejection of `*.justiz.nrw.de`, `*.justiz.bayern.de`, `*.justiz.hessen.de`, `*.justiz.de`, `*.polizei.nrw.de`, `*.polizei.bayern.de`, `*.polizei.de` domains.
- **Job Portal Support Inbox Filtering** — Blocks `support@`, `help@`, `kundenservice@`, `service@`, `admin@` on job-board domains (jobboerse, jobportal, stellenportal, stellenmarkt).

### Scraping Reliability
- **Jobsuche Fast Pre-Click Preview** — DOM-level `evaluate()` reads card text/link before click, skipping already-processed cards at ~0 ms overhead.
- **Stable Result Card Selectors** — Updated to `article.ergebnisliste-item, li.ergebnisliste-item, article:has(a[href*="/jobsuche/jobdetail/"])` for robust targeting.
- **Company Website Cache** — Per-job in-memory cache avoids re-crawling the same employer website multiple times.

### Sending Engine
- **Anti-Spam Corporate Domain Deduplication** — During broadcast, filters out duplicate emails sharing the same corporate domain (preserving public webmail) with role-aware ranking to keep the most relevant contact (bewerbung > kontakt > info).
- **Invalid Domain Protection Logging** — Explicit "Protected Sender Score" log when unreachable domains are filtered pre-send.

### Persistence & Stability
- **Pending Persistence Flag** — Orchestrator marks pending writes when SQLite is busy, then auto-re-runs after current write completes.
- **Guaranteed Final Sync Persist** — Job completion triggers synchronous persistence to disk.

### UI & Monitoring
- **Live Monitor Status Indicators** — Color-coded "LIVE / DONE / IDLE" badges on the Monitor page with real-time updates on job start, complete, fail, cancel, pause, resume, and trial-limit states.
- **Edit Page Auto-Refresh** — Opening or switching to the Edit tab now calls `refresh()` to sync profile/sender pool state.

---

## 1.5.0

### Multi-Profile & Sender Pool Architecture
- **Multi-Profile Management System** — Create, customize, and switch between multiple candidate profiles on the fly. Each profile maintains isolated cover letter drafts, application dossier settings, subject lines, and email body templates.
- **Dynamic SMTP Sender Pool & Rotation** — Distribute outbound campaign volume across multiple authenticated SMTP sender accounts. Includes automated round-robin rotation, configurable hourly limits, live credential connection testing, and seamless failover.
- **Bewerbung PDF Dossier Engine** — Built-in dynamic compilation of full German application packets (`Deckblatt`, `Anschreiben`, `Lebenslauf`, `Zeugnisse`) following DIN 5008 standards directly into optimized PDF files.
- **macOS Window Geometry & Display Optimization** — Tailored desktop display logic for macOS that maximizes to the exact `availableGeometry()` on launch and seamlessly toggles between normal and maximized geometry.
- **Native Typography & UI Polish** — Implemented system font fallbacks (`-apple-system, BlinkMacSystemFont`), enhanced profile bar switching, and strengthened clean thread shutdown on exit.

---

## 1.2.2

### Scraper Reliability & Outreach Performance
- **Google Maps Locale & Multilingual Consent Bypass** — Added explicit `?hl=de` binding to prevent IP-based geolocation mismatch, alongside multi-lingual consent modal auto-dismissal (German, English, Arabic, French, Spanish) and nested iframe traversal.
- **Maps Detail Panel Navigation** — Enhanced extraction for authoritative headers, website links, addresses, and phone numbers with automated back-navigation to ensure subsequent search result cards remain active and clickable.
- **Responsive Email Broadcast Stop** — Decoupled active SMTP socket teardown into a background daemon thread, eliminating UI freezes when aborting email broadcasts.
- **Fast Lead Loading Counter** — Switched preview counter to a lightweight `COUNT(*)` SQL query, preventing main-thread lag when opening the Load Leads dialog.

---

## 1.2.0

### Editor & Outreach Polish
- **Company Address Placeholder (`{{ADRESSE}}`)** — Introduced full support for company address and street insertion across the Edit workspace placeholders sidebar, automated letter generation, and DIN 5008 default templates, complete with intelligent empty-line trimming.
- **Dynamic On-The-Fly PDF Application Pipeline** — Outbound email dispatches automatically compile tailored application packages and personalized cover letters on the fly if pre-exported PDFs are not present, ensuring candidates never deliver empty outreach emails.
- **Attachment Deduplication Engine** — Clean separation and file deduping guarantees that `Deckblatt`, `Lebenslauf`, and `Zeugnisse` are never attached redundantly across separate and bundled export modes.
- **Fail-Safe Batch Export & Cancellation** — Upgraded the Edit workspace batch exporter with responsive single-click cancellation, real-time index progress notifications, and cached certificate merging.
- **Fluid Toast Notification Lifecycle** — Robust dismissal animations and cleanup timers prevent notifications from hanging or persisting on screen.

---

## 1.1.3

### PDF Generation & Sending Pipeline
- **Dynamic On-The-Fly PDF Application Pipeline** — Outbound email dispatches now generate tailored application packages and personalized cover letters on the fly if pre-exported PDFs are not present, ensuring candidates never deliver empty outreach emails.
- **Attachment Deduplication Engine** — Clean separation and file deduping guarantees that `Deckblatt`, `Lebenslauf`, and `Zeugnisse` are never attached redundantly across separate and bundled export modes.
- **Fail-Safe Batch Export & Cancellation** — Upgraded the Edit workspace batch exporter with responsive single-click cancellation, real-time index progress notifications, and cached certificate merging.
- **Fluid Toast Notification Lifecycle** — Robust dismissal animations and cleanup timers prevent notifications from hanging or persisting on screen.

---

## 1.1.2 (Build 10)

### In-App Update Engine
- **Full In-App Software Update Workflow** — Integrated a complete in-app modal experience for discovering, previewing, and installing updates without forcing external browser redirects. Features live progress percentage, release notes viewer, and automated handoff to the platform updater.
- **Dynamic Settings Card State** — The Settings update card automatically switches to a prominent "UPDATE NOW" call-to-action when updates are detected, and shows active verification details when running the latest build.
- **Resilient HTTP Download Stream** — Hardened update asset streaming against non-standard or missing `Content-Length` headers, preventing unexpected download exceptions.

### UI & Bug Fixes
- **Manual Recipient Localization Resolution** — Fixed `AttributeError: 'ManualRecipientDialog' object has no attribute '_language'` when opening the manual recipient dialog in the Send tab.
- **Native Pro-Apple Attachments & Zeugnisse Dialog** — Re-architected certificate management with an interactive macOS card modal, featuring drag-and-drop reordering, fluid physics animations, instant PDF previewing, and inline document removal.
- **Redesigned macOS Toast Notification System** — Introduced a floating native macOS card (`#2C2C2E`, 14px radius, 0.5px border, 400px fixed width, zero shadow) with role-colored badges, clean typography, smooth physics animations, and persistent top-right window anchoring.
- **Edit Workspace Visual Polish & Signature Cleanliness** — Modernized the editor layout with refined typography and spacing, streamlined profile and sender credential cards, and ensured signature previews and rendered letter identities remain pristine without template message bleed.
- **FilterMenu Scroll Area & Typography** — Integrated `QScrollArea` inside `FilterMenu` to enable fluid scrolling for large city/source lists, removed horizontal scrollbar clutter, and increased table font size by 2px for improved data density and readability.
- **Settings Card Typography Polish** — Increased font size of settings cards titles from 10px to 12px, enforced PT Root UI font with uppercase transform for consistent card headers, and corrected button style factory references.

### Sending Engine & Attachments
- **Fail-Proof Lead PDF & Attachment Pipeline** — Overhauled email message construction with case-insensitive and wildcard recipient lead queries, fuzzy PDF candidate matching in the exports directory, and direct fallback to loaded Lebenslauf to completely eliminate `FileNotFoundError` during campaign dispatches.
- **Non-Destructive Multi-Attachment Delivery** — Manual attachments added in the Send tab now safely complement dynamically generated lead cover letters and dossiers instead of suppressing them.
- **Dynamic On-The-Fly Certificate Merging** — In `letter_cv_certs` mode, certificates are automatically compiled in-memory from saved settings if pre-rendered Zeugnisse files are not present on disk, ensuring certificates are never dropped.
- **Safe Sent-PDF Lifecycle Management** — Rebuilt cleanup routines to prevent premature deletion of company files when multiple leads from the same organization exist in the sending queue.
- **Unified Outreach Trial Quota** — Standardized trial limits across the platform to 20 Anschreiben cover letters and 20 email deliveries, eliminating quota discrepancies between exports and campaign outreach.
- **Email Sender Toast Notification Integration** — Corrected `InfoBarPosition` import and anchor references in `email_sender_page.py` ensuring non-blocking delivery status popups.

### PDF Generation & Reliability
- **Safe XML Character Escaping in ReportLab** — Resolved ReportLab `Paragraph` parser crashes caused by unescaped XML/HTML entities (`&`, `<`, `>`, tags, and placeholders like `<br>`, `<Ansprechpartner>`, `GmbH & Co. KG`) via strict `_safe_xml()` escaping.
- **Robust Canvas Fallback Renderer** — Integrated a resilient ReportLab Canvas fallback so document generation never crashes or swallows PDFs during batch export.
- **Live In-Flight Editor State Synchronization** — Active in-flight editor text is automatically captured during batch exports for the currently selected lead, guaranteeing unsaved edits are never lost.
- **Watchdog Memory Fault Resolution** — Eliminated unsafe cross-thread stack frame inspections (`sys._current_frames`) on Apple Silicon / macOS ARM64 to guarantee complete runtime stability.
- **Zero-Lag Asyncio & SQLite Performance** — Removed runtime frame inspection overhead from release builds, restoring native C-speed execution and fluid responsiveness during high-throughput scraping runs.
- **Smart Update Version Comparison Engine** — Re-engineered version comparator to strict SemVer standards, ensuring pre-release versions reliably detect and prompt for stable upgrade releases.

### Scraping Engine
- **Headed CAPTCHA Solver Bridge** — Fixed event callback parameter handling so the real browser window launches immediately, focuses in front, and synchronizes cookies seamlessly when security challenges appear on Jobsuche or Google Maps.
- **Jobsuche Scraper Re-Architecture** — Major extraction overhaul of `jobsuche_scraper.py` with multi-tier API/DOM fallback paths, enhanced deep detail extraction, and robust pagination handling.
- **Google Maps Real-Time Scraper Streaming** — Re-architected lead extraction from blocking batches to concurrent streaming via `asyncio.as_completed`, displaying discovered leads in the UI instantly without freezing.
- **Website Crawler Deep Enrichment** — Enhanced `website_crawler.py` with expanded heuristic discovery for careers, imprint, and direct contact endpoints.

---

## 1.1.0 Beta5.1

### UI
- **Project Obsidian UI Overhaul** — Full aesthetic refactor aligning the entire application (Settings, Dashboard, Monitor, Edit) with Apple macOS System Preferences dark theme standards (`#1C1C1E`).
- **Unified Component Outlines** — Standardized all card borders (SectionCards and small metric cards) to a consistent, subtle `0.5px solid rgba(255, 255, 255, 0.1)` across all views.
- **Activation & Licensing Dialog Polish** — Rebuilt with native glassmorphism styling, synchronized button icon colors with label typography, dedicated grey 'Reset to Trial', and vibrant green 'Activate' CTA.
- **Dashboard Action Hierarchy** — Streamlined dashboard controls with a primary green 'Support Us' action and removed redundant export triggers.
- **Monitor Page Seamless Integration** — Background linked directly to the global Obsidian palette, removing clunky inner card shadows for a clean flat surface.
- **Destructive Action Safety** — Distinct solid red warning buttons for high-risk operations (such as 'Purge Sent') to prevent inadvertent data loss.
- **Search History Dropdown macOS Ghost Shadow** — Eliminated the rectangular bounding box on macOS transparent popups; redesigned 'Clear History' into a clean, centered text-link.
- **macOS Apple Dock Icon Polish** — Scaled down squircle icon to 82% canvas width with standard Apple Dock padding to match the exact visual weight and dimensions of native macOS app icons.
- **Edit Page Redesign** — Comprehensive rewrite of the editor UI for better responsiveness, cleaner spacing, and strict adherence to the premium macOS dark theme.
- **Visual Polish** — Fixed dark artifacting behind popup text and resolved UI layout overflows across the Settings and Email Sender pages.
- **Intrusive Popup Removal** — Removed hard-blocking 'Activate Pro' dialogs from all export and email functions, replacing them with elegant non-blocking banners.
- **Recipient Queue Inline Editing & Manual Add Dialog** — Added solid in-row editor rendering for recipient modifications and a custom-styled manual recipient addition dialog.

### Scraping Engine
- **Azubiyo & Das Örtliche Scrapers** — New extraction engines tailored for dual study programs and local German regional directories.
- **Ausbildung.de Pagination & Engine Upgrade** — Rebuilt extraction engine supporting robust URL-based radius parameters and true infinite-scroll pagination for limitless lead extraction.
- **Radius Accuracy** — Search URLs precisely match their configured catchment area across all data sources.
- **Smart Decision-Maker NLP Extraction** — Automatically detects and extracts German names from role titles (*Pflegedienstleitung*, *Ansprechpartner für Bewerbungen*, *HR Manager*) across Impressum and team pages.
- **Multi-Email Extraction with Zero Duplicates** — Scraper captures unique department and employee email addresses from employer websites while dropping duplicate email addresses across listings.
- **Extended Multi-Browser Engine** — Overhauled browser automation with native detection and execution support for Safari, Brave, Arc, Dia, and custom Chromium/WebKit installations.
- **Scraping Latency Optimizations** — Reduced search latency by stripping out legacy hardcoded delays and streamlining intelligent browser timeouts.
- **Jobsuche Filter & CAPTCHA Recovery** — Strengthened Jobsuche filter, radius, Detailansicht, and Kontakt/CAPTCHA recovery behavior with duplicate headed CAPTCHA solver suppression and cleaner per-job shutdown handling.
- **Packaged Google Maps Search Fallback** — Hardened search fallback mechanisms for Google Maps extraction in standalone bundled environments.

### Sending Engine
- **Gmail Anti-Lockdown Protection** — Comprehensive SMTP throttling engine featuring a safe 45s+ velocity floor, human-like randomized jitter (+5-18s), automatic 2.5-minute micro-batch coffee breaks every 12 emails, and smart 5-minute backoff on server rate-limit and throttling responses (codes 421, 450, 451, 452, 550).
- **Send Tab Attachment Isolation** — Manually attached files in the Send tab are strictly isolated, preventing unexpected Anschreiben PDFs from being automatically merged into outbound emails.
- **Pre-Send DNS Domain Verification** — Verifies recipient email domain DNS resolution before sending campaigns to filter out dead or unreachable domains and protect sender reputation.
- **Always-On HTML Email Styling & Inline Signature Embedding** — Automatically formats outbound emails with crisp paragraphs, clean bullet lists, German grammar placeholder replacements (*'in Ihrer Einrichtung'*), and embeds handwritten blue signatures inline at the bottom of the message.
- **Dynamic Anschreiben Personalization** — Generates tailored, personalized cover letters for every individual lead in the campaign queue.
- **Auto-Clamped Broadcasting & Fail-Forward Exports** — Mass email broadcasts automatically clamp to remaining quotas, seamlessly falling back to raw uploaded resumes when daily custom PDF limits are reached without halting the workflow.
- **Sender Profiles with Autofill** — Saved Gmail identities and credentials with automatic profile switching and field auto-fill.
- **Message-Aware Resend Logic** — Resend logic allows sending to the same email address when the message content has changed while preventing accidental exact duplicates.
- **Fresh-Session Delivery Hardening** — Establishes fresh, isolated SMTP sessions per recipient to ensure delivery reliability.

### Reliability & Storage
- **Automated Sent-PDF & Attachment Disk Cleanup** — Automatically deletes company-specific generated cover letters from disk immediately after SMTP delivery confirmation to keep export directories slim while permanently preserving uploaded CV templates and lead spreadsheets; deleting an uploaded PDF in the editor immediately purges raw copies and cached batch PDFs from disk.
- **macOS Sleep Prevention (`WakeLock`)** — Automatically prevents Mac and Windows systems from sleeping during long scraping jobs, PDF batch generation, and email outreach broadcasts.
- **Consecutive Multi-Search Reliability** — Eliminates the need to restart the application between consecutive searches through isolated worker event loops and bounded 5-second browser session teardowns.
- **Atomic Settings Persistence & State Recovery** — Atomic settings persistence with backup recovery for license state, SMTP setup, send drafts, sender profiles, and machine ID recovery from local hardware files.
- **One-Time Upgrade State Migration** — Safely resets stale cached local UI/app state across version updates while strictly preserving scraped leads, sent-email history, drafts, and Pro activation.
- **Internal App Build Tracking** — Independent build version tracking allowing hotfix deployments even when visible release strings remain identical.
- **Telemetry Noise Reduction** — Aggressively filtered low-level PyPDF warning noise ('Ignoring wrong pointing object') and internal startup traces from user activity streams.
- **Startup Resource Optimization** — Reduced startup and dashboard refresh pressure to improve Google Maps launch responsiveness and avoid false temporary freeze behavior.

<!-- 1.7.0 -->
