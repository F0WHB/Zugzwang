(() => {
  "use strict";

  const SMTP_PRESETS = {
    gmail: { host: "smtp.gmail.com", port: 587, starttls: true, ssl: false },
    outlook: { host: "smtp.office365.com", port: 587, starttls: true, ssl: false },
    gmx: { host: "mail.gmx.net", port: 587, starttls: true, ssl: false },
    webde: { host: "smtp.web.de", port: 587, starttls: true, ssl: false },
    ionos: { host: "smtp.ionos.de", port: 587, starttls: true, ssl: false },
  };

  const EMAIL_PRESETS = {
    ausbildung: {
      subject: "Bewerbung um einen Ausbildungsplatz als {{BERUF}}",
      body: "{{ANREDE}}\n\nmit großem Interesse bewerbe ich mich bei {{FIRMA}} um einen Ausbildungsplatz als {{BERUF}}.\n\nIm Anhang erhalten Sie meine vollständigen Bewerbungsunterlagen (Lebenslauf, Anschreiben und Zeugnisse). Über eine Einladung zu einem persönlichen Gespräch freue ich mich sehr.\n\nMit freundlichen Grüßen\n{{SENDER_NAME}}",
    },
    initiativ: {
      subject: "Initiativbewerbung als {{BERUF}} — {{SENDER_NAME}}",
      body: "{{ANREDE}}\n\ngerne möchte ich Ihr Team bei {{FIRMA}} als {{BERUF}} unterstützen.\n\nDurch meine Motivation, Zuverlässigkeit und Lernbereitschaft bringe ich mich schnell in neue Abläufe ein. Meine Bewerbungsunterlagen finden Sie im Anhang.\n\nÜber eine kurze Rückmeldung freue ich mich sehr.\n\nMit freundlichen Grüßen\n{{SENDER_NAME}}",
    },
    kurz: {
      subject: "Bewerbung als {{BERUF}}",
      body: "{{ANREDE}}\n\nanbei sende ich Ihnen meine Bewerbung als {{BERUF}} bei {{FIRMA}}.\n\nAlle Unterlagen befinden sich im PDF-Anhang. Über ein Gespräch freue ich mich sehr.\n\nMit freundlichen Grüßen\n{{SENDER_NAME}}",
    },
    followup: {
      subject: "Kurze Nachfrage: Bewerbung als {{BERUF}}",
      body: "{{ANREDE}}\n\nvor Kurzem habe ich Ihnen meine Bewerbung als {{BERUF}} zugesandt und wollte mich freundlich erkundigen, ob meine Unterlagen bei Ihnen eingegangen sind.\n\nFür Rückfragen stehe ich Ihnen jederzeit gerne zur Verfügung.\n\nMit freundlichen Grüßen\n{{SENDER_NAME}}",
    },
  };

  const LETTER_PRESETS = {
    pflege:
      "{{SENDER_NAME}}\n{{SENDER_ADDRESS}}\n{{SENDER_CITY}}\n{{SENDER_EMAIL}} | {{SENDER_PHONE}}\n\n{{FIRMA}}\n{{EMPFAENGER_ZEILE}}\n{{ADRESSE}}\n{{PLZ}} {{ORT}}\n\n{{SENDER_CITY}}, {{DATUM}}\n\nBewerbung als {{BERUF}}\n\n{{ANREDE}}\n\nmit großem Interesse bewerbe ich mich bei {{FIRMA}} als {{BERUF}}.\n\nIn meiner bisherigen praktischen Tätigkeit habe ich gelernt, auch in anspruchsvollen Situationen ruhig, sorgfältig und teamorientiert zu arbeiten. Besonders wichtig sind mir ein respektvoller Umgang mit Patientinnen und Patienten sowie eine zuverlässige Dokumentation.\n\nÜber eine Einladung zu einem persönlichen Kennenlernen freue ich mich sehr.\n\nMit freundlichen Grüßen\n\n{{SENDER_NAME}}",
    ausbildung:
      "{{SENDER_NAME}}\n{{SENDER_ADDRESS}}\n{{SENDER_CITY}}\n{{SENDER_EMAIL}} | {{SENDER_PHONE}}\n\n{{FIRMA}}\n{{EMPFAENGER_ZEILE}}\n{{ADRESSE}}\n{{PLZ}} {{ORT}}\n\n{{SENDER_CITY}}, {{DATUM}}\n\nBewerbung um einen Ausbildungsplatz als {{BERUF}}\n\n{{ANREDE}}\n\nmit großer Motivation bewerbe ich mich bei {{FIRMA}} um einen Ausbildungsplatz als {{BERUF}}.\n\nIch bin lernbereit, zuverlässig und arbeite gerne im Team. Es reizt mich besonders, praktische Abläufe von Grund auf zu erlernen und Ihr Team tatkräftig zu unterstützen.\n\nÜber die Möglichkeit, mich persönlich vorzustellen, freue ich mich sehr.\n\nMit freundlichen Grüßen\n\n{{SENDER_NAME}}",
    buero:
      "{{SENDER_NAME}}\n{{SENDER_ADDRESS}}\n{{SENDER_CITY}}\n{{SENDER_EMAIL}} | {{SENDER_PHONE}}\n\n{{FIRMA}}\n{{EMPFAENGER_ZEILE}}\n{{ADRESSE}}\n{{PLZ}} {{ORT}}\n\n{{SENDER_CITY}}, {{DATUM}}\n\nBewerbung als {{BERUF}}\n\n{{ANREDE}}\n\ngerne möchte ich Ihre Organisation bei {{FIRMA}} als {{BERUF}} unterstützen.\n\nStrukturierte Arbeitsweise, sichere Korrespondenz sowie ein souveräner Umgang mit modernen digitalen Werkzeugen zählen zu meinen Stärken.\n\nÜber eine Einladung zu einem persönlichen Gespräch freue ich mich sehr.\n\nMit freundlichen Grüßen\n\n{{SENDER_NAME}}",
  };

  const state = {
    app: null,
    settings: {},
    pool: [],
    attachments: { deckblatt: "", lebenslauf: "", signature: "", zeugnisse: [], extra: [] },
    queue: [],
    leads: [],
    selectedLead: null,
    searchResults: [],
    lastLogId: 0,
    pollTimer: null,
    broadcastActive: false,
    autosaveTimer: null,
    paperTimer: null,
    authRequired: false,
    booted: false,
    dirtyPending: false,
    saveSeq: 0,
    confirmTimers: {},
    savedPdfLeadId: "",
  };

  const $ = (id) => document.getElementById(id);

  function esc(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  let toastTimer = null;
  function showToast(msg, isError = false) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.toggle("error", Boolean(isError));
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 3800);
  }

  function updateWorkspaceSummary(overrideText = "") {
    const lbl = $("workspaceMenuLabel");
    const dot = $("workspaceStatusDot");
    const items = state.queue || [];
    const pending = items.filter((i) => i.status === "pending").length;
    if (dot) {
      dot.classList.remove("success", "warn");
      if (state.dirtyPending || $("saveStatePill")?.classList.contains("dirty")) {
        dot.classList.add("warn");
      } else if (pending > 0 || state.broadcastActive) {
        dot.classList.add("success");
      }
    }
    if (!lbl) return;
    if (overrideText) {
      lbl.textContent = overrideText;
    } else if (state.broadcastActive) {
      lbl.textContent = "Sending…";
    } else if (pending > 0) {
      lbl.textContent = `${pending} pending`;
    } else {
      lbl.textContent = "Workspace ready";
    }
  }

  function setSaveState(mode) {
    const pill = $("saveStatePill");
    if (!pill) return;
    if (mode === true || mode === "saving") {
      pill.textContent = "Saving…";
      pill.classList.add("dirty");
    } else if (mode === "error") {
      pill.textContent = "Save error";
      pill.classList.add("dirty");
    } else {
      pill.textContent = "Synced";
      pill.classList.remove("dirty");
    }
    updateWorkspaceSummary();
  }

  async function api(path, options = {}) {
    const opts = { credentials: "same-origin", ...options };
    if (opts.json !== undefined) {
      opts.method = opts.method || "POST";
      opts.headers = { "Content-Type": "application/json", ...(opts.headers || {}) };
      opts.body = JSON.stringify(opts.json);
      delete opts.json;
    }
    const resp = await fetch(path, opts);
    if (resp.status === 401) {
      showAuthOverlay(true);
      const errData = await resp.json().catch(() => ({}));
      throw new Error(errData.error || "Authentication required");
    }
    const data = await resp.json().catch(() => ({}));
    if (!resp.ok || data.ok === false) {
      throw new Error(data.error || data.message || `Request failed (${resp.status})`);
    }
    return data;
  }

  function applyAuthOverlayMode(multiuser, hasAccounts = true) {
    state.multiuser = Boolean(multiuser);
    $("authModeTabs")?.classList.toggle("hidden", !state.multiuser);
    $("authEmailWrap")?.classList.toggle("hidden", !state.multiuser);
    if ($("authEmailInput")) $("authEmailInput").required = state.multiuser;
    if (state.multiuser) {
      const defTab = hasAccounts ? "signin" : "register";
      setAuthFormMode(state.authTab || defTab);
    } else {
      if ($("authSubtitle")) $("authSubtitle").textContent = "Enter workspace PIN to unlock";
      if ($("authPassLabel")) $("authPassLabel").textContent = "Passcode / PIN";
      if ($("authSubmitBtn")) $("authSubmitBtn").textContent = "Unlock Workspace";
    }
  }

  function setAuthFormMode(mode) {
    const isReg = mode === "register";
    state.authTab = isReg ? "register" : "signin";
    document.querySelectorAll("[data-auth-mode]").forEach((b) => b.classList.toggle("active", b.dataset.authMode === state.authTab));
    if ($("authSubtitle")) {
      $("authSubtitle").textContent = isReg
        ? "Create your private workspace (20 free emails/day)"
        : "Sign in to your ZUGZWANG workspace";
    }
    if ($("authPassLabel")) $("authPassLabel").textContent = isReg ? "Create Password (min 6 chars)" : "Password";
    if ($("pinInput")) $("pinInput").autocomplete = isReg ? "new-password" : "current-password";
    if ($("authSubmitBtn")) $("authSubmitBtn").textContent = isReg ? "Create Free Account" : "Sign In";
    $("authError")?.classList.add("hidden");
  }

  function showAuthOverlay(show) {
    const ov = $("authOverlay");
    ov.classList.toggle("hidden", !show);
    ov.setAttribute("aria-hidden", show ? "false" : "true");
    if (show) {
      $("authError").classList.add("hidden");
      setTimeout(() => (state.multiuser ? $("authEmailInput") : $("pinInput"))?.focus(), 40);
    }
  }

  function openModal(id) {
    const el = $(id);
    if (!el) return;
    el.classList.remove("hidden");
    el.setAttribute("aria-hidden", "false");
  }

  function closeModal(id) {
    const el = $(id);
    if (!el) return;
    el.classList.add("hidden");
    el.setAttribute("aria-hidden", "true");
    if (id === "policyUpdateModal") {
      try { localStorage.setItem("zugzwang_policy_darija_v171", "1"); } catch (_) {}
    }
  }

  function maybeShowPolicyUpdateModal() {
    if (state.policyNoticeChecked) return;
    if (state.security?.is_activated) {
      state.policyNoticeChecked = true;
      return;
    }
    const authHidden = $("authOverlay")?.classList.contains("hidden");
    if (!authHidden) return;
    state.policyNoticeChecked = true;
    let dismissed = false;
    try { dismissed = localStorage.getItem("zugzwang_policy_darija_v171") === "1"; } catch (_) {}
    if (!dismissed) {
      openModal("policyUpdateModal");
    }
  }

  // ── Provider, Identity & Settings ──────────────────────────────────────────

  function setProviderUI(provider) {
    const p = (provider === "resend" || provider === "brevo") ? provider : "smtp";
    document.querySelectorAll(".seg-btn[data-provider]").forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.provider === p);
    });
    $("smtpFields").classList.toggle("hidden", p !== "smtp");
    $("resendFields").classList.toggle("hidden", p !== "resend");
    $("brevoFields")?.classList.toggle("hidden", p !== "brevo");

    if (p === "brevo") {
      if ($("brevoFromInput")?.value) $("smtpUserInput").value = $("brevoFromInput").value;
      if ($("brevoKeyInput")?.value) $("smtpPassInput").value = $("brevoKeyInput").value;
    } else if (p === "resend") {
      if ($("resendFromInput")?.value) $("smtpUserInput").value = $("resendFromInput").value;
      if ($("resendKeyInput")?.value) $("smtpPassInput").value = $("resendKeyInput").value;
    } else if (state.settings) {
      if (state.settings.email_smtp_user !== undefined) $("smtpUserInput").value = state.settings.email_smtp_user || "";
      if (state.settings.email_smtp_pass !== undefined) $("smtpPassInput").value = state.settings.email_smtp_pass || "";
    }

    syncQuickProviderSelect();
    updateIdentitySummary();
  }

  function activeProvider() {
    const btn = document.querySelector(".seg-btn[data-provider].active");
    return btn ? btn.dataset.provider : "smtp";
  }

  function syncQuickProviderSelect() {
    const sel = $("quickProviderSelect");
    if (!sel) return;
    const prov = activeProvider();
    if (prov === "resend" || prov === "brevo") {
      sel.value = prov;
      return;
    }
    const host = ($("smtpHostInput").value || "").trim().toLowerCase();
    const match = Object.entries(SMTP_PRESETS).find(([, p]) => p.host === host);
    sel.value = match ? match[0] : "custom";
  }

  function updateIdentitySummary() {
    const provider = activeProvider();
    const host = ($("smtpHostInput").value || "smtp.gmail.com").trim();
    const port = $("smtpPortInput").value || "587";
    const activePoolCount = (state.pool || []).filter((a) => a.is_enabled !== false).length;

    if (provider === "brevo") {
      $("providerSummaryText").textContent = "BREVO.COM (HTTPS:443)";
      $("quickUserLabel").textContent = "Verified Sender Email";
      $("quickPassLabel").textContent = "Brevo API Key";
      $("metaHost").textContent = "api.brevo.com";
      $("metaPort").textContent = "443";
      $("metaTls").textContent = "HTTPS";
    } else if (provider === "resend") {
      $("providerSummaryText").textContent = "RESEND.COM (HTTPS:443)";
      $("quickUserLabel").textContent = "Verified From Email";
      $("quickPassLabel").textContent = "Resend API Key";
      $("metaHost").textContent = "api.resend.com";
      $("metaPort").textContent = "443";
      $("metaTls").textContent = "HTTPS";
    } else {
      $("providerSummaryText").textContent = `${host.toUpperCase()}:${port}`;
      $("quickUserLabel").textContent = "Your Email Address";
      $("quickPassLabel").textContent = "App Password";
      $("metaHost").textContent = host;
      $("metaPort").textContent = String(port);
      const tlsOn = $("smtpStarttlsCheck").checked || $("smtpSslCheck").checked;
      $("metaTls").textContent = tlsOn ? "Enabled" : "Plain";
    }

    $("openPoolBtn").textContent = `Extra Accounts (${activePoolCount})`;
    $("metaPool").textContent = activePoolCount > 1 ? `${activePoolCount} rotating` : (activePoolCount === 1 ? "1 account" : "Primary");
    renderReadinessBar();
  }

  function renderReadinessBar() {
    const bar = $("sendReadinessBar");
    if (!bar) return;
    const provider = activeProvider();
    const hasPool = (state.pool || []).some((a) => a.is_enabled !== false);
    const hasCreds = provider === "brevo"
      ? Boolean($("brevoKeyInput")?.value.trim() || $("smtpPassInput")?.value.trim())
      : (provider === "resend"
        ? Boolean($("resendKeyInput")?.value.trim() || $("smtpPassInput")?.value.trim())
        : Boolean(($("smtpUserInput")?.value.trim() && $("smtpPassInput")?.value.trim()) || hasPool));
    const pending = (state.queue || []).filter((i) => i.status === "pending").length;
    const autoPdf = Boolean($("autoPdfCheck")?.checked);
    const exportMode = $("pdfExportModeSelect")?.value || "full";
    const attCount = ((state.attachments?.deckblatt ? 1 : 0) + (state.attachments?.lebenslauf ? 1 : 0) + (state.attachments?.zeugnisse?.length || 0));

    bar.innerHTML = `
      <button type="button" class="ready-pill ${hasCreds ? "" : "warn"}" data-ready-act="account">
        ${hasCreds ? `✓ Email Ready: ${esc($("smtpUserInput")?.value.trim() || provider.toUpperCase())}` : "1. Add Email &amp; App Password"}
      </button>
      <button type="button" class="ready-pill ${pending > 0 ? "" : "warn"}" data-ready-act="queue">
        ${pending > 0 ? `✓ Send List: ${pending} ready` : "2. Find or Add Companies →"}
      </button>
      <button type="button" class="ready-pill ${autoPdf ? "" : "warn"}" data-ready-act="letter">
        ${autoPdf ? `✓ Cover Letter PDF ON (${exportMode === "letter_only" ? "Letter Only" : "Full PDF"})` : "3. PDF Letter Off (Click to set up)"} ${attCount ? `· ${attCount} file(s)` : ""}
      </button>`;
  }

  function populateSettings(s) {
    state.settings = s || {};
    const provider = s.delivery_provider || "smtp";

    $("smtpHostInput").value = s.email_smtp_host || "";
    $("smtpPortInput").value = s.email_smtp_port || 587;
    $("smtpStarttlsCheck").checked = s.email_use_starttls !== false;
    $("smtpSslCheck").checked = Boolean(s.email_use_ssl);

    $("resendKeyInput").value = s.resend_api_key || "";
    $("resendFromInput").value = s.sender_email || s.email_smtp_user || "";
    if ($("brevoKeyInput")) $("brevoKeyInput").value = s.brevo_api_key || "";
    if ($("brevoFromInput")) $("brevoFromInput").value = s.sender_email || s.email_smtp_user || "";

    $("smtpUserInput").value = (provider === "resend" || provider === "brevo")
      ? (s.sender_email || s.email_smtp_user || "")
      : (s.email_smtp_user || "");
    $("smtpPassInput").value = provider === "brevo"
      ? (s.brevo_api_key || "")
      : (provider === "resend" ? (s.resend_api_key || "") : (s.email_smtp_pass || ""));

    $("fromNameInput").value = s.email_from_name || s.sender_name || "";
    $("replyToInput").value = s.email_reply_to || "";
    $("intervalInput").value = s.email_interval || "45";
    $("batchSizeInput").value = s.batch_size || 50;
    if ($("autoPauseCheck")) $("autoPauseCheck").checked = Boolean(s.auto_pause_enabled);
    if ($("autoPauseEveryInput")) $("autoPauseEveryInput").value = s.auto_pause_every || 50;
    if ($("autoPauseMinsInput")) $("autoPauseMinsInput").value = s.auto_pause_minutes || 30;
    if ($("autoPauseModeSelect")) $("autoPauseModeSelect").value = s.auto_pause_mode || "fixed";
    if ($("skipSentCheck")) $("skipSentCheck").checked = s.skip_sent_enabled !== false;
    if ($("skipScopeSelect")) $("skipScopeSelect").value = s.skip_sent_scope || "all";
    if ($("skipDomainsInput")) $("skipDomainsInput").value = s.skip_domains_text || "";
    if ($("letterStyleSelect")) $("letterStyleSelect").value = s.letter_style || "classic";

    $("emailSubjectInput").value = s.email_subject || "";
    $("emailBodyInput").value = s.email_body || "";
    $("htmlBodyCheck").checked = Boolean(s.email_body_html);
    $("autoPdfCheck").checked = Boolean(s.auto_generate_pdf);

    $("profNameInput").value = s.sender_name || s.email_from_name || "";
    $("profEmailInput").value = s.sender_email || s.email_smtp_user || "";
    $("profPhoneInput").value = s.sender_phone || "";
    $("profAddrInput").value = s.sender_address || "";
    $("profCityInput").value = s.sender_city || "";
    $("profBerufInput").value = s.sender_beruf || "Pflegefachkraft (m/w/d)";
    $("pdfExportModeSelect").value = s.bewerbung_export_mode || "full";
    $("letterTemplateInput").value = s.letter_template || "";
    if ($("rotationModeSelect")) {
      $("rotationModeSelect").value = s.email_rotation_mode || "pairs";
    }
    if ($("discoveryPathsInput")) {
      $("discoveryPathsInput").value = s.discovery_paths || "";
    }
    if ($("domainBlacklistInput")) {
      $("domainBlacklistInput").value = s.domain_blacklist || "";
    }
    try {
      const parsedOrder = JSON.parse(s.bewerbung_doc_order || '["deckblatt","anschreiben","lebenslauf","zeugnisse"]');
      state.docOrder = Array.isArray(parsedOrder) && parsedOrder.length ? parsedOrder : ["deckblatt", "anschreiben", "lebenslauf", "zeugnisse"];
    } catch {
      state.docOrder = ["deckblatt", "anschreiben", "lebenslauf", "zeugnisse"];
    }
    renderDocOrder();

    setProviderUI(provider);
    renderSearchHistory(s.recent_searches || []);

    if (!state.booted) {
      applyUIState(s.ui_state || {}, s.last_search_results || []);
      state.booted = true;
    }
  }

  function renderSearchHistory(items) {
    const strip = $("searchHistoryChips");
    if (!strip) return;
    const seen = new Set();
    const list = [];
    for (const it of (items || [])) {
      const k = String(it.query || "").trim().toLowerCase();
      if (!k || seen.has(k)) continue;
      seen.add(k);
      list.push(it);
      if (list.length >= 6) break;
    }
    if (!list.length) {
      strip.innerHTML = "";
      strip.classList.add("hidden");
      return;
    }
    strip.classList.remove("hidden");
    strip.innerHTML = `<span class="label-cap" style="margin-right:2px;">Recent</span>` + list.map((it, idx) => `
      <button type="button" class="history-chip" data-hist-idx="${idx}" title="Re-fill search parameters">
        <span>${esc(it.query || "Search")}</span>
        <span class="muted tiny">(${it.count || 0})</span>
      </button>`).join("");
    state.recentSearches = list;
  }

  function setPdfViewMode(mode) {
    const m = (mode === "embed" || mode === "obsidian") ? mode : "paper";
    document.querySelectorAll("[data-pdf-view]").forEach((b) => b.classList.toggle("active", b.dataset.pdfView === m));
    const wrap = $("paperPreviewWrap");
    if (wrap) {
      wrap.classList.toggle("paper-obsidian", m === "obsidian");
      wrap.querySelector(".a4-sheet")?.classList.toggle("a4-obsidian", m === "obsidian");
    }
    if (state.previewState === "ready") {
      if (wrap) wrap.classList.toggle("hidden", m === "embed");
      if ($("pdfFrame")) $("pdfFrame").classList.toggle("hidden", m !== "embed");
      if ($("mobilePdfOpenBar")) $("mobilePdfOpenBar").classList.toggle("hidden", m !== "embed");
    }
  }

  const SUN_ICON = `<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="4.5"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/></svg>`;
  const MOON_ICON = `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`;

  function applyTheme(theme, persist = false) {
    const t = theme === "dark" ? "dark" : "light";
    document.documentElement.dataset.theme = t;
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", t === "light" ? "#F6F8FC" : "#101828");
    try {
      localStorage.setItem("zugzwang_web_theme", t);
    } catch (_) {}
    const btn = $("themeToggleBtn");
    if (btn) {
      const label = t === "light" ? "Dark mode" : "Light mode";
      btn.innerHTML = `<span id="themeToggleLabel">${label}</span>${t === "light" ? MOON_ICON : SUN_ICON}`;
      btn.title = t === "light" ? "Switch to dark mode" : "Switch to light mode";
      btn.setAttribute("aria-label", btn.title);
    }
    if (persist) scheduleAutosave(true);
  }

  function collectUIState() {
    return {
      theme: document.documentElement.dataset.theme === "light" ? "light" : "dark",
      active_tab: document.querySelector(".tab.active")?.dataset.tab || "dashboard",
      quick_add_draft: $("quickAddInput")?.value || "",
      queue_filter: $("queueFilterInput")?.value || "",
      queue_status: document.querySelector(".st-chip.active")?.dataset.qstatus || "all",
      email_preset: $("emailPresetSelect")?.value || "",
      letter_preset: $("letterPresetSelect")?.value || "",
      leads_search: $("leadsSearchInput")?.value || "",
      leads_source: $("leadsSourceFilter")?.value || "",
      leads_email_filter: $("leadsEmailFilter")?.value || "has",
      search_mode: document.querySelector("[data-search-mode].active")?.dataset.searchMode || "jobsuche",
      search_job: $("searchJobInput")?.value || "",
      search_city: $("searchCityInput")?.value || "",
      search_offer: $("searchOfferSelect")?.value || "Arbeit",
      search_radius: $("searchRadiusSelect")?.value || "25",
      search_max: $("searchMaxInput")?.value || "30",
      search_email_only: $("searchEmailOnlyCheck")?.checked ?? false,
      crawl_urls: $("crawlUrlsInput")?.value || "",
      crawl_auto_queue: $("crawlAutoQueueCheck")?.checked ?? true,
      pdf_lead_id: $("pdfLeadSelect")?.value || "",
      pdf_view: document.querySelector("[data-pdf-view].active")?.dataset.pdfView || "obsidian",
    };
  }

  const SEARCH_MODE_META = {
    jobsuche: {
      heading: "Arbeitsagentur (Recommended)",
      desc: "Searches official German job openings and automatically finds company contact emails.",
      kwLabel: "What job are you looking for? *",
      placeholder: "Pflegefachkraft",
      btn: "Find Jobs",
      showOffer: true,
      showRadius: true,
      endpoint: "/api/search-jobsuche",
    },
    ausbildung: {
      heading: "Ausbildung.de Apprenticeships",
      desc: "Searches apprenticeships & dual studies on Ausbildung.de and checks company sites for emails.",
      kwLabel: "Apprenticeship / Job *",
      placeholder: "Pflegefachmann, Fachinformatiker…",
      btn: "Find Apprenticeships",
      showOffer: false,
      showRadius: true,
      endpoint: "/api/search-ausbildung",
    },
    aubiplus: {
      heading: "Aubi-Plus.de Apprenticeships",
      desc: "Searches apprenticeships on Aubi-Plus.de around your chosen city and finds contact emails.",
      kwLabel: "Apprenticeship / Job *",
      placeholder: "Pflegefachmann, Fachinformatiker…",
      btn: "Search Aubi-Plus",
      showOffer: false,
      showRadius: true,
      endpoint: "/api/search-aubiplus",
    },
    azubiyo: {
      heading: "Azubiyo.de Apprenticeships",
      desc: "Searches training spots & dual programs on Azubiyo and extracts company emails.",
      kwLabel: "Apprenticeship / Keyword *",
      placeholder: "Pflege, Kaufmann, IT…",
      btn: "Search Azubiyo",
      showOffer: false,
      showRadius: false,
      endpoint: "/api/search-azubiyo",
    },
    dasoertliche: {
      heading: "Local German Phonebook (Das Örtliche)",
      desc: "Finds local companies with phone numbers, addresses, and websites, then fetches contact emails.",
      kwLabel: "Business Type *",
      placeholder: "Pflegedienst, Apotheke…",
      btn: "Find Local Businesses",
      showOffer: false,
      showRadius: false,
      endpoint: "/api/search-dasoertliche",
    },
    maps: {
      heading: "Maps Search (Nearby Businesses)",
      desc: "Finds nearby clinics, shops, and businesses from local directories and crawls their email.",
      kwLabel: "Business / Place *",
      placeholder: "Pflegedienst, Bäckerei, Klinik…",
      btn: "Search Nearby",
      showOffer: false,
      showRadius: false,
      endpoint: "/api/search-maps",
    },
    multi: {
      heading: "Search All Portals Together",
      desc: "Searches all selected websites one by one, removes duplicate companies, and gathers emails.",
      kwLabel: "Job / Apprenticeship Keyword *",
      placeholder: "Pflegefachmann, Bäckerei…",
      btn: "Search Selected Sites",
      showOffer: true,
      showRadius: true,
      endpoint: "/api/search-multi",
    },
    crawler: {
      heading: "Get Emails From Websites",
      desc: "Paste company website links below and ZUGZWANG will automatically find their contact emails.",
      isCrawl: true,
    },
  };

  function applySearchModeUI(mode) {
    const m = SEARCH_MODE_META[mode] ? mode : "jobsuche";
    const meta = SEARCH_MODE_META[m];
    document.querySelectorAll("[data-search-mode]").forEach((b) => b.classList.toggle("active", b.dataset.searchMode === m));
    const isCrawl = Boolean(meta.isCrawl);
    $("multiSourceWrap")?.classList.toggle("hidden", m !== "multi");
    $("jobSearchForm")?.classList.toggle("hidden", isCrawl);
    $("crawlSitesForm")?.classList.toggle("hidden", !isCrawl);
    $("searchSourceHeading").textContent = meta.heading;
    $("searchSourceDesc").textContent = meta.desc;
    if (isCrawl) return;
    $("searchOfferWrap")?.classList.toggle("hidden", !meta.showOffer);
    $("searchRadiusWrap")?.classList.toggle("hidden", !meta.showRadius);
    $("searchPublishedWrap")?.classList.toggle("hidden", m !== "jobsuche");
    $("searchKeywordLabel").textContent = meta.kwLabel;
    $("searchJobInput").placeholder = meta.placeholder;
    $("runSearchBtn").textContent = meta.btn;
  }

  function applyUIState(ui, lastResults) {
    if (!ui || typeof ui !== "object") ui = {};
    applyTheme(ui.theme || document.documentElement.dataset.theme || "light");
    if (ui.quick_add_draft !== undefined && $("quickAddInput")) $("quickAddInput").value = ui.quick_add_draft;
    if (ui.queue_filter !== undefined && $("queueFilterInput")) $("queueFilterInput").value = ui.queue_filter;
    if (ui.queue_status) {
      document.querySelectorAll(".st-chip[data-qstatus]").forEach((b) => b.classList.toggle("active", b.dataset.qstatus === ui.queue_status));
    }
    if (ui.email_preset !== undefined && $("emailPresetSelect")) $("emailPresetSelect").value = ui.email_preset;
    if (ui.letter_preset !== undefined && $("letterPresetSelect")) $("letterPresetSelect").value = ui.letter_preset;

    if (ui.leads_search !== undefined && $("leadsSearchInput")) $("leadsSearchInput").value = ui.leads_search;
    if (ui.leads_source !== undefined && $("leadsSourceFilter")) $("leadsSourceFilter").value = ui.leads_source;
    if ($("leadsEmailFilter")) {
      const ef = ui.leads_email_filter || (ui.leads_email_only === false ? "all" : "has");
      $("leadsEmailFilter").value = ef;
    }

    if (ui.search_mode) applySearchModeUI(ui.search_mode);
    if (ui.search_job !== undefined && $("searchJobInput")) $("searchJobInput").value = ui.search_job;
    if (ui.search_city !== undefined && $("searchCityInput")) $("searchCityInput").value = ui.search_city;
    if (ui.search_offer !== undefined && $("searchOfferSelect")) $("searchOfferSelect").value = ui.search_offer;
    if (ui.search_radius !== undefined && $("searchRadiusSelect")) $("searchRadiusSelect").value = String(ui.search_radius);
    if (ui.search_max !== undefined && $("searchMaxInput")) $("searchMaxInput").value = String(ui.search_max);
    if (ui.search_email_only !== undefined && $("searchEmailOnlyCheck")) $("searchEmailOnlyCheck").checked = Boolean(ui.search_email_only);
    if (ui.crawl_urls !== undefined && $("crawlUrlsInput")) $("crawlUrlsInput").value = ui.crawl_urls;
    if (ui.crawl_auto_queue !== undefined && $("crawlAutoQueueCheck")) $("crawlAutoQueueCheck").checked = Boolean(ui.crawl_auto_queue);

    if (Array.isArray(lastResults) && lastResults.length) {
      state.searchResults = lastResults;
      renderSearchResults();
    }

    setPdfViewMode(ui.pdf_view || "paper");
    if (ui.pdf_lead_id !== undefined && $("pdfLeadSelect")) {
      state.savedPdfLeadId = ui.pdf_lead_id;
    }

    if (ui.active_tab && ui.active_tab !== "dashboard" && $(`tab-${ui.active_tab}`)) {
      setTimeout(() => switchTab(ui.active_tab, true), 0);
    }
  }

  function collectSettings() {
    const provider = activeProvider();
    const quickUser = $("smtpUserInput").value.trim();
    const quickPass = $("smtpPassInput").value;
    const resendFrom = $("resendFromInput").value.trim() || quickUser;
    const resendKey = $("resendKeyInput").value.trim() || (provider === "resend" ? quickPass.trim() : "");
    const brevoFrom = ($("brevoFromInput")?.value.trim() || "") || quickUser;
    const brevoKey = ($("brevoKeyInput")?.value.trim() || "") || (provider === "brevo" ? quickPass.trim() : "");

    return {
      delivery_provider: provider,
      resend_api_key: resendKey,
      brevo_api_key: brevoKey,
      email_smtp_host: $("smtpHostInput").value.trim(),
      email_smtp_port: parseInt($("smtpPortInput").value, 10) || 587,
      email_smtp_user: provider === "smtp" ? quickUser : (state.settings.email_smtp_user || quickUser),
      email_smtp_pass: provider === "smtp" ? quickPass : (state.settings.email_smtp_pass || ""),
      email_use_starttls: $("smtpStarttlsCheck").checked,
      email_use_ssl: $("smtpSslCheck").checked,
      email_from_name: $("fromNameInput").value.trim(),
      email_reply_to: $("replyToInput").value.trim(),
      email_interval: $("intervalInput").value.trim() || "45",
      email_rotation_mode: $("rotationModeSelect")?.value || "pairs",
      batch_size: parseInt($("batchSizeInput").value, 10) || 50,
      auto_pause_enabled: Boolean($("autoPauseCheck")?.checked),
      auto_pause_every: parseInt($("autoPauseEveryInput")?.value, 10) || 50,
      auto_pause_minutes: parseInt($("autoPauseMinsInput")?.value, 10) || 30,
      auto_pause_mode: $("autoPauseModeSelect")?.value || "fixed",
      skip_sent_enabled: $("skipSentCheck") ? Boolean($("skipSentCheck").checked) : true,
      skip_sent_scope: $("skipScopeSelect")?.value || "all",
      skip_domains_text: $("skipDomainsInput")?.value || "",
      letter_style: $("letterStyleSelect")?.value || "classic",
      email_subject: $("emailSubjectInput").value,
      email_body: $("emailBodyInput").value,
      email_body_html: $("htmlBodyCheck").checked,
      auto_generate_pdf: $("autoPdfCheck").checked,
      bewerbung_export_mode: $("pdfExportModeSelect").value,
      bewerbung_doc_order: JSON.stringify(state.docOrder || ["deckblatt", "anschreiben", "lebenslauf", "zeugnisse"]),
      letter_template: $("letterTemplateInput").value,
      sender_name: $("profNameInput").value.trim() || $("fromNameInput").value.trim(),
      sender_email: provider === "brevo" ? brevoFrom : (provider === "resend" ? resendFrom : ($("profEmailInput").value.trim() || quickUser)),
      sender_phone: $("profPhoneInput").value.trim(),
      sender_address: $("profAddrInput").value.trim(),
      sender_city: $("profCityInput").value.trim(),
      sender_beruf: $("profBerufInput").value.trim(),
      discovery_paths: $("discoveryPathsInput")?.value.trim() || "impressum, kontakt, contact, karriere, jobs, bewerbung",
      domain_blacklist: $("domainBlacklistInput")?.value.trim() || "",
      ui_state: collectUIState(),
    };
  }

  async function saveAllSettings(silent = false, refreshInputs = true, quiet = false) {
    const seq = ++state.saveSeq;
    if (!quiet) setSaveState("saving");
    state.dirtyPending = false;
    try {
      const payload = collectSettings();
      try { localStorage.setItem("zugzwang_web_ui", JSON.stringify(payload.ui_state || {})); } catch {}
      const data = await api("/api/settings", { json: payload });
      state.settings = data.settings || state.settings;
      if (refreshInputs) {
        populateSettings(data.settings);
      } else {
        updateIdentitySummary();
      }
      if (seq === state.saveSeq) setSaveState("synced");
      if (!silent) showToast("Settings saved");
    } catch (err) {
      if (seq === state.saveSeq) setSaveState("error");
      throw err;
    }
  }

  function scheduleAutosave(quiet = false) {
    if (!quiet) setSaveState("saving");
    state.dirtyPending = true;
    clearTimeout(state.autosaveTimer);
    state.autosaveTimer = setTimeout(() => {
      saveAllSettings(true, false, quiet).catch(() => {});
    }, 250);
  }

  function flushPendingOnExit() {
    if (!state.dirtyPending) return;
    state.dirtyPending = false;
    try {
      const payload = collectSettings();
      localStorage.setItem("zugzwang_web_ui", JSON.stringify(payload.ui_state || {}));
      fetch("/api/settings", {
        method: "POST",
        credentials: "same-origin",
        keepalive: true,
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }).catch(() => {});
    } catch {}
  }

  // ── Queue, Pool, Attachments ───────────────────────────────────────────────

  function queueStatusMap() {
    const map = new Map();
    (state.queue || []).forEach((q) => {
      if (q.email) map.set(String(q.email).trim().toLowerCase(), q.status || "pending");
    });
    return map;
  }

  function armConfirm(btn, label, fn) {
    const id = btn.id || label;
    if (btn.dataset.armed === "1") {
      clearTimeout(state.confirmTimers[id]);
      btn.dataset.armed = "";
      btn.textContent = btn.dataset.origLabel || label;
      return fn();
    }
    btn.dataset.origLabel = btn.dataset.origLabel || btn.textContent;
    btn.dataset.armed = "1";
    btn.textContent = `Confirm ${btn.dataset.origLabel}?`;
    clearTimeout(state.confirmTimers[id]);
    state.confirmTimers[id] = setTimeout(() => {
      btn.dataset.armed = "";
      btn.textContent = btn.dataset.origLabel || label;
    }, 3200);
  }

  function renderQueue() {
    const list = $("queueList");
    const items = state.queue || [];
    const pending = items.filter((i) => i.status === "pending").length;
    const sent = items.filter((i) => i.status === "sent").length;
    const failed = items.filter((i) => i.status === "failed").length;

    $("queueStatusPill").textContent = `${pending} pending`;
    $("queueCountText").textContent = String(items.length);
    $("cntPending").textContent = String(pending);
    $("cntSent").textContent = String(sent);
    $("cntFailed").textContent = String(failed);
    $("retryFailedBtn").classList.toggle("hidden", failed === 0);
    $("queueFilterRow")?.classList.toggle("hidden", items.length === 0);
    updateWorkspaceSummary();
    renderReadinessBar();

    if ($("stopBtn").disabled) {
      $("broadcastSummary").textContent = `Idle · ${pending} pending, ${sent} sent, ${failed} failed`;
    }

    const qFilter = ($("queueFilterInput").value || "").trim().toLowerCase();
    const qStatus = document.querySelector(".st-chip.active")?.dataset.qstatus || "all";
    const visible = items.filter((i) => {
      if (qStatus !== "all" && (i.status || "pending") !== qStatus) return false;
      if (!qFilter) return true;
      return `${i.email} ${i.company_name || ""} ${i.job_title || ""} ${i.city || ""}`.toLowerCase().includes(qFilter);
    });

    if (!visible.length) {
      list.innerHTML = items.length
        ? `<div class="queue-empty">No recipients match "${esc(qFilter)}".</div>`
        : `<div class="queue-empty">No recipients yet. Find companies under Find jobs, or paste email addresses above.</div>`;
      return;
    }

    list.innerHTML = visible.map((item) => {
      const badgeClass = `badge-${item.status || "pending"}`;
      const meta = [item.company_name, item.job_title, item.city].filter(Boolean).join(" · ");
      const errNote = item.error ? ` — ${item.error}` : "";
      return `
        <div class="queue-item" data-preview-email="${esc(item.email)}" title="Click to preview personalized email">
          <div class="queue-main">
            <div class="queue-email">${esc(item.email)}</div>
            <div class="queue-meta">${esc(meta || "Direct recipient")}${esc(errNote)}</div>
          </div>
          <div class="row-xs">
            ${item.previously_sent ? `<span class="badge-status badge-warn" title="Previously sent in an earlier campaign">PREV SENT</span>` : ""}
            <span class="badge-status ${badgeClass}">${esc(item.status || "pending")}</span>
            ${item.status === "failed" ? `<button type="button" class="btn btn-ghost btn-xs" data-requeue-email="${esc(item.email)}" title="Reset to pending">Retry</button>` : ""}
            <button type="button" class="btn btn-ghost btn-xs" data-rm-email="${esc(item.email)}" title="Remove">×</button>
          </div>
        </div>`;
    }).join("");
  }

  function renderAttachments() {
    const att = state.attachments || {};
    $("slotDeckblatt").textContent = att.deckblatt || "None uploaded";
    $("slotLebenslauf").textContent = att.lebenslauf || "None uploaded";
    if ($("slotSignature")) {
      $("slotSignature").textContent = att.signature || "Optional — embedded into DIN 5008 PDFs";
    }
    if ($("clearSignatureBtn")) {
      $("clearSignatureBtn").classList.toggle("hidden", !att.signature);
    }

    const sigUrl = att.signature ? `/api/attachments/signature/image?t=${Date.now()}` : "";
    if ($("signatureThumb")) {
      $("signatureThumb").classList.toggle("hidden", !att.signature);
      if (att.signature) $("signatureThumb").src = sigUrl;
    }
    if ($("paperSigWrap") && $("paperSigImg")) {
      $("paperSigWrap").classList.toggle("hidden", !att.signature);
      if (att.signature) $("paperSigImg").src = sigUrl;
    }

    const attachedNames = [];
    if (att.deckblatt) attachedNames.push(`Deckblatt: ${att.deckblatt}`);
    if (att.lebenslauf) attachedNames.push(`CV: ${att.lebenslauf}`);
    (att.zeugnisse || []).forEach((n) => attachedNames.push(n));
    (att.extra || []).forEach((n) => attachedNames.push(n));

    const autoPdfOn = Boolean($("autoPdfCheck")?.checked);
    const chipsHtml = [];
    if (autoPdfOn) {
      chipsHtml.push(`<span class="chip" style="border-color:rgba(16,185,129,0.4);color:var(--emerald);">Auto-PDF: DIN 5008</span>`);
    } else if (attachedNames.length) {
      chipsHtml.push(`<span class="chip" style="border-color:rgba(245,158,11,0.4);color:var(--warn);">Auto-PDF OFF (Anschreiben skipped)</span>`);
    }
    if (att.signature) chipsHtml.push(`<span class="chip">Signature: ${esc(att.signature)}</span>`);
    attachedNames.forEach((n) => chipsHtml.push(`<span class="chip">${esc(n)}</span>`));

    $("openAttachBtn").textContent = `Attachments (${attachedNames.length})`;
    $("inlineAttachChips").innerHTML = chipsHtml.length
      ? chipsHtml.join("")
      : `<span class="muted tiny">No files uploaded yet</span>`;

    const delDeck = document.querySelector('[data-del-kind="deckblatt"]');
    const delCv = document.querySelector('[data-del-kind="lebenslauf"]');
    if (delDeck) delDeck.classList.toggle("hidden", !att.deckblatt);
    if (delCv) delCv.classList.toggle("hidden", !att.lebenslauf);

    const renderChips = (containerId, files, kind) => {
      const el = $(containerId);
      if (!files || !files.length) {
        el.innerHTML = `<span class="muted tiny">None uploaded</span>`;
        return;
      }
      el.innerHTML = files.map((name) => `
        <span class="chip">
          <span>${esc(name)}</span>
          <button type="button" data-del-kind="${esc(kind)}" data-del-file="${esc(name)}" title="Remove">×</button>
        </span>`).join("");
    };

    renderChips("listZeugnisse", att.zeugnisse, "zeugnis");
    renderChips("listExtra", att.extra, "extra");
  }

  function renderPool() {
    const pool = state.pool || [];
    updateIdentitySummary();
    const list = $("poolList");
    if (!pool.length) {
      list.innerHTML = `<div class="queue-empty">No pool accounts yet. Add extra SMTP/Gmail accounts above to rotate automatically.</div>`;
      return;
    }
    list.innerHTML = pool.map((acc) => `
      <div class="queue-item">
        <div class="queue-main">
          <div class="queue-email">${esc(acc.email)}</div>
          <div class="queue-meta">${esc(acc.name || "No display name")} · Sent today: ${acc.sent_today || 0}/${acc.daily_limit || 100}</div>
        </div>
        <div class="row-xs">
          <label class="checkbox-row">
            <input type="checkbox" data-pool-toggle="${esc(acc.id)}" ${acc.is_enabled !== false ? "checked" : ""} />
            <span class="tiny">Active</span>
          </label>
          <button type="button" class="btn btn-ghost btn-xs text-danger" data-pool-del="${esc(acc.id)}">Remove</button>
        </div>
      </div>`).join("");
  }

  function populatePdfRecipientDropdown() {
    const sel = $("pdfLeadSelect");
    if (!sel) return;
    const prev = sel.value;
    const options = [`<option value="">Sample / First Lead</option>`];
    const seen = new Set();
    (state.queue || []).forEach((q) => {
      if (q.lead_id && !seen.has(q.lead_id)) {
        seen.add(q.lead_id);
        options.push(`<option value="${esc(q.lead_id)}">${esc(q.company_name || q.email)}</option>`);
      }
    });
    (state.leads || []).slice(0, 40).forEach((l) => {
      if (l.id && !seen.has(l.id)) {
        seen.add(l.id);
        options.push(`<option value="${esc(l.id)}">${esc(l.company_name || l.email || l.city)}</option>`);
      }
    });
    sel.innerHTML = options.join("");
    const want = prev || state.savedPdfLeadId;
    if (want && Array.from(sel.options).some((o) => o.value === want)) {
      sel.value = want;
      state.savedPdfLeadId = "";
    }
  }

  // ── Live Broadcast & Colorized Log ─────────────────────────────────────────

  function appendLogEntries(entries) {
    const box = $("logConsole");
    entries.forEach((entry) => {
      state.lastLogId = Math.max(state.lastLogId, entry.id);
      const line = document.createElement("div");
      line.className = `log-line log-${entry.level || "INFO"}`;
      line.textContent = `[${entry.ts}] [${entry.level}] ${entry.message}`;
      box.appendChild(line);
    });
    box.scrollTop = box.scrollHeight;
  }

  function formatCountdown(secs) {
    const s = Math.max(0, Math.floor(secs || 0));
    const h = Math.floor(s / 3600);
    const m = Math.floor((s % 3600) / 60);
    const rem = s % 60;
    if (h > 0) return `${h}h ${m}m`;
    if (m > 0) return `${m}m ${rem}s`;
    return `${rem}s`;
  }

  function renderActiveTasks(tasks) {
    const list = tasks || [];
    const btn = $("activeJobsBtn");
    if (btn) {
      btn.classList.toggle("hidden", list.length === 0);
      if ($("activeTasksCount")) $("activeTasksCount").textContent = String(list.length);
    }
    const modalList = $("jobsModalList");
    if (modalList) {
      modalList.innerHTML = list.length
        ? list.map((t) => `
          <div class="queue-item" style="cursor:default;">
            <div class="queue-main">
              <div class="queue-email">${esc(t.label)}</div>
              <div class="queue-meta">${esc((t.kind || "").toUpperCase())} · ${esc(t.started_at || "")}</div>
            </div>
            <button type="button" class="btn btn-danger-tint btn-xs" data-cancel-task="${esc(t.id)}">Stop</button>
          </div>`).join("")
        : `<div class="queue-empty">No background tasks or scheduled broadcasts active right now.</div>`;
    }
  }

  function updateBroadcastUI(st) {
    const running = Boolean(st.running);
    const paused = Boolean(st.paused);
    const sched = st.scheduled || null;
    $("sendAllBtn").disabled = running;
    $("sendOneBtn").disabled = running;
    $("stopBtn").disabled = !running;
    $("stopBtn").classList.toggle("hidden", !running);
    const badge = $("monitorStateBadge");
    if (running && paused) {
      badge.textContent = "PAUSED";
      badge.className = "state-badge paused";
    } else if (running) {
      badge.textContent = "SENDING";
      badge.className = "state-badge sending";
    } else if (sched) {
      badge.textContent = "SCHEDULED";
      badge.className = "state-badge scheduled";
    } else {
      badge.textContent = "READY";
      badge.className = "state-badge";
    }

    const schedStrip = $("scheduleStatusStrip");
    if (schedStrip) {
      schedStrip.classList.toggle("hidden", !sched || running);
      if (sched && $("scheduleStatusText")) {
        $("scheduleStatusText").textContent = `Scheduled for ${sched.run_at_iso} (in ${formatCountdown(st.scheduled_in_sec)})`;
      }
    }

    const total = st.total || 0;
    const done = st.done || 0;
    const pct = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : 0;
    $("progressBar").style.width = `${pct}%`;

    $("broadcastSummary").textContent = running && paused
      ? `Auto-pause resting (${formatCountdown(st.pause_remaining_sec)} left) · ${done}/${total}`
      : running
        ? `Sending… ${done}/${total} (${st.session_sent} sent, ${st.session_failed} failed)`
        : `Idle · ${st.queue_pending} pending, ${st.queue_sent} sent, ${st.queue_failed} failed`;

    renderActiveTasks(st.active_tasks || []);

    if (Array.isArray(st.logs) && st.logs.length) {
      appendLogEntries(st.logs);
    }
  }

  async function pollBroadcastStatus() {
    try {
      const st = await api(`/api/broadcast/status?since=${state.lastLogId}`);
      updateBroadcastUI(st);
      if (st.running) {
        state.broadcastActive = true;
        clearTimeout(state.pollTimer);
        state.pollTimer = setTimeout(pollBroadcastStatus, 1000);
      } else if (st.scheduled) {
        clearTimeout(state.pollTimer);
        state.pollTimer = setTimeout(pollBroadcastStatus, 5000);
      } else if (state.pollTimer || state.broadcastActive) {
        state.pollTimer = null;
        state.broadcastActive = false;
        await refreshState();
        if (st.done > 0) {
          showToast(`Broadcast finished: ${st.session_sent || 0} sent, ${st.session_failed || 0} failed`, (st.session_failed || 0) > 0 && !(st.session_sent || 0));
        }
      }
    } catch {
      state.pollTimer = null;
      state.broadcastActive = false;
    }
  }

  async function refreshState() {
    const data = await api("/api/state");
    state.app = data.app;
    state.authRequired = Boolean(data.auth_required);
    $("versionBadge").textContent = `v${data.app?.version || "2.0.0"}`;
    $("logoutBtn").classList.toggle("hidden", !state.authRequired);
    const leadsCount = Number(data.leads_count || 0);
    state.totalLeads = leadsCount;
    $("leadsCountBadge").textContent = String(leadsCount);
    $("leadsCountBadge").classList.toggle("hidden", leadsCount === 0);

    state.pool = data.pool || [];
    state.attachments = data.attachments || {};
    state.queue = data.queue || [];
    if ($("openHistoryBtn")) {
      $("openHistoryBtn").textContent = `Sent history (${data.history_count || 0})`;
    }
    populateSettings(data.settings || {});
    setSaveState(false);

    renderQueue();
    renderPool();
    renderAttachments();
    populatePdfRecipientDropdown();
    if (!hasLetterProfileReady()) {
      setPreviewState("empty");
    } else if ($("tab-letters")?.classList.contains("active")) {
      refreshPdfPreview();
    }
    if (data.security) {
      state.security = data.security;
      if (data.security.multiuser !== undefined) applyAuthOverlayMode(data.security.multiuser);
      renderSecurityUI(data.security);
    }
    if (data.status) {
      updateBroadcastUI(data.status);
      if ((data.status.running || data.status.scheduled) && !state.pollTimer) {
        state.pollTimer = setTimeout(pollBroadcastStatus, data.status.running ? 1000 : 5000);
      }
    }
    if ($("tab-dashboard")?.classList.contains("active")) {
      loadDashboard().catch(() => {});
    }
    maybeShowPolicyUpdateModal();
  }

  function renderSecurityUI(sec) {
    if (!sec) return;
    const isMulti = Boolean(sec.multiuser);
    const pinEnabled = isMulti || Boolean(sec.pin_enabled);
    state.authRequired = pinEnabled;
    if ($("logoutBtn")) {
      $("logoutBtn").classList.toggle("hidden", !pinEnabled);
      $("logoutBtn").textContent = isMulti ? "Sign Out" : "Lock";
      $("logoutBtn").title = isMulti && sec.user_email ? `Signed in as ${sec.user_email}` : "";
    }
    if ($("authModeBadge")) {
      $("authModeBadge").textContent = isMulti
        ? "Account Isolated"
        : (sec.pin_enabled ? (sec.pin_mode === "custom" ? "Custom PIN" : "PIN Protected") : "Open (No PIN)");
      $("authModeBadge").className = `badge-status ${pinEnabled ? "badge-sent" : "badge-pending"}`;
    }
    $("workspacePinSection")?.classList.toggle("hidden", isMulti);
    $("accountOwnerBanner")?.classList.toggle("hidden", !isMulti);
    if (isMulti && $("accountOwnerEmail")) {
      $("accountOwnerEmail").textContent = sec.user_email || sec.workspace_id || "—";
    }
    if ($("pinStatusText")) {
      $("pinStatusText").textContent = pinEnabled
        ? (sec.pin_mode === "custom" ? "Custom workspace PIN active" : "Server PIN active")
        : "No PIN set — open access";
    }
    $("secCurrentPinWrap")?.classList.toggle("hidden", !pinEnabled);
    $("clearPinBtn")?.classList.toggle("hidden", !(pinEnabled && !sec.env_pin_active));

    if ($("secMachineId")) {
      $("secMachineId").textContent = sec.machine_id || "—";
    }
    if ($("secIdLabel")) {
      $("secIdLabel").textContent = sec.id_label || "ID";
    }
    const idVal = sec.machine_id || "";
    const cfg = window.ZUGZWANG_PRICING_CONFIG;
    const waProHref = cfg
      ? cfg.buildWhatsappUrl("pro", `${idVal}${sec.user_email ? ` (${sec.user_email})` : ""}`)
      : `https://wa.me/212663007212?text=${encodeURIComponent(
          `Salam, bghit n-bda m3a ZUGZWANG PRO (199 DH / 3 mois). ${sec.id_label || "ID"}: ${idVal}`
        )}`;
    const wa1mHref = cfg
      ? cfg.buildWhatsappUrl("pro_1m", `${idVal}${sec.user_email ? ` (${sec.user_email})` : ""}`)
      : `https://wa.me/212663007212?text=${encodeURIComponent(
          `Salam, bghit ZUGZWANG PRO 1M (149 DH / mois). ${sec.id_label || "ID"}: ${idVal}`
        )}`;
    const waLifeHref = cfg
      ? cfg.buildWhatsappUrl("lifetime", `${idVal}${sec.user_email ? ` (${sec.user_email})` : ""}`)
      : `https://wa.me/212663007212?text=${encodeURIComponent(
          `Salam, bghit ZUGZWANG LIFETIME (399 DH). ${sec.id_label || "ID"}: ${idVal}`
        )}`;
    const waPackHref = cfg
      ? cfg.buildWhatsappUrl("pack", `${idVal}${sec.user_email ? ` (${sec.user_email})` : ""}`)
      : `https://wa.me/212663007212?text=${encodeURIComponent(
          `Salam, bghit ZUGZWANG ULTIMATE PACK (499 DH — Pro Lifetime + Full Bewerbung Pack). ${sec.id_label || "ID"}: ${idVal}`
        )}`;
    if ($("waOrder1mLink")) {
      $("waOrder1mLink").href = wa1mHref;
    }
    if ($("waOrderProLink")) {
      $("waOrderProLink").href = waProHref;
    }
    if ($("waOrderLifetimeLink")) {
      $("waOrderLifetimeLink").href = waLifeHref;
    }
    if ($("policyWaLink")) {
      $("policyWaLink").href = waProHref;
    }
    if ($("policyModalIdLabel")) {
      $("policyModalIdLabel").textContent = sec.id_label || "Account ID";
    }
    if ($("policyModalAccountId")) {
      $("policyModalAccountId").textContent = idVal || "—";
    }
    if ($("waOrderPackLink")) {
      $("waOrderPackLink").href = waPackHref;
    }
    renderWebPricingModal(idVal, sec.user_email || "");
    const active = Boolean(sec.is_activated);
    if ($("licenseStateBadge")) {
      $("licenseStateBadge").textContent = active ? (sec.license_plan || "Pro Activated") : "Trial Mode (5/day)";
      $("licenseStateBadge").className = `badge-status ${active ? "badge-sent" : "badge-pending"}`;
    }
    if ($("trialQuotasRow")) {
      if (active) {
        $("trialQuotasRow").innerHTML = `
          <div class="quota-pill"><span class="muted">Searches</span><strong>Unlimited</strong></div>
          <div class="quota-pill"><span class="muted">PDFs</span><strong>Unlimited</strong></div>
          <div class="quota-pill"><span class="muted">Emails</span><strong>Unlimited</strong></div>`;
      } else {
        const s = sec.trial_search || { used: 0, total: 5 };
        const p = sec.trial_pdf || { used: 0, total: 5 };
        const e = sec.trial_email || { used: 0, total: 5 };
        $("trialQuotasRow").innerHTML = `
          <div class="quota-pill"><span class="muted">Searches</span><strong>${s.used} / ${s.total}</strong></div>
          <div class="quota-pill"><span class="muted">PDFs</span><strong>${p.used} / ${p.total}</strong></div>
          <div class="quota-pill"><span class="muted">Emails</span><strong>${e.used} / ${e.total}</strong></div>`;
      }
    }
    $("secLicenseActivateWrap")?.classList.toggle("hidden", active);
    if ($("secLicenseActivatedInfo")) {
      $("secLicenseActivatedInfo").classList.toggle("hidden", !active);
      if (active) {
        $("secLicenseActivatedInfo").textContent = `Activated (${sec.license_plan || "Pro"} · ${sec.license_key_masked || "ZUG2-••••"}) — all daily limits removed.`;
      }
    }
  }

  function renderWebPricingModal(accountId, userEmail) {
    const cfg = window.ZUGZWANG_PRICING_CONFIG;
    if (!cfg) return;
    const badge = $("policyLaunchBadge");
    if (badge) {
      const show = Boolean(cfg.launchOffer && cfg.launchOffer.enabled);
      badge.classList.toggle("hidden", !show);
      if (show) badge.textContent = cfg.launchOffer.badge || "عرض الإطلاق";
    }
    if ($("policyModalTitle")) $("policyModalTitle").textContent = cfg.headline;
    if ($("policyModalSubhead")) $("policyModalSubhead").textContent = cfg.subheadline;
    if ($("policySavingsCopy")) $("policySavingsCopy").textContent = cfg.savingsExplanation;
    if ($("policyPayMethods") && Array.isArray(cfg.paymentMethods)) {
      $("policyPayMethods").textContent = cfg.paymentMethods.join(" · ");
    }
    const idCtx = accountId ? `${accountId}${userEmail ? ` (${userEmail})` : ""}` : "";
    if ($("policyBenefitsRow") && Array.isArray(cfg.coreBenefits)) {
      $("policyBenefitsRow").innerHTML = cfg.coreBenefits
        .map(
          (b) =>
            `<div class="pricing-web-benefit"><span class="pricing-web-benefit-check">✓</span><span>${esc(b)}</span></div>`
        )
        .join("");
    }
    if ($("policyPlansGrid") && Array.isArray(cfg.plans)) {
      $("policyPlansGrid").innerHTML = cfg.plans
        .map((plan) => {
          const isPro = Boolean(plan.featured);
          const isFree = plan.id === "free";
          const pill = plan.badge ? `<span class="pricing-web-pill">${esc(plan.badge)}</span>` : "";
          const sav = plan.savings ? `<div class="pricing-web-savings">${esc(plan.savings)}</div>` : "";
          const feats = (plan.features || [])
            .map((f) => `<li><span style="color:var(--success);font-weight:700;">✓</span><span>${esc(f)}</span></li>`)
            .join("");
          const ctaHtml = isFree
            ? `<button type="button" class="btn btn-secondary btn-sm" data-close-modal="policyUpdateModal" style="width:100%;justify-content:center;">${esc(plan.cta)}</button>`
            : `<a class="btn ${isPro ? "btn-primary" : "btn-secondary"} btn-sm" href="${cfg.buildWhatsappUrl(plan.id, idCtx)}" target="_blank" rel="noopener noreferrer" style="width:100%;justify-content:center;">${esc(plan.cta)}</a>`;
          return `
            <div class="pricing-web-card ${isPro ? "is-featured" : ""}">
              <div class="pricing-web-card-head">
                <span class="pricing-web-plan-tag" dir="ltr">${esc(plan.name)}</span>
                ${pill}
              </div>
              <div class="pricing-web-price" dir="ltr">${plan.price} ${esc(plan.currency)}</div>
              <div class="pricing-web-period">${esc(plan.period)}</div>
              ${sav}
              <ul class="pricing-web-features">${feats}</ul>
              ${ctaHtml}
            </div>`;
        })
        .join("");
      $("policyPlansGrid").querySelectorAll("[data-close-modal]").forEach((btn) => {
        btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
      });
    }
    if ($("policyUltimatePackSlot") && cfg.ultimatePack) {
      const pack = cfg.ultimatePack;
      const chips = (pack.features || [])
        .map((f) => `<span class="pricing-web-pack-chip"><span style="color:var(--success);">✓</span> ${esc(f)}</span>`)
        .join("");
      $("policyUltimatePackSlot").innerHTML = `
        <div class="pricing-web-pack">
          <div>
            <div class="pricing-web-pack-head">
              <span class="pricing-web-pack-tag" dir="ltr">${esc(pack.name)}</span>
              <span class="pricing-web-pack-badge">${esc(pack.badge)}</span>
              <span class="pricing-web-pack-sub">${esc(pack.subtitle)}</span>
            </div>
            <p class="pricing-web-pack-desc">${esc(pack.description)}</p>
            <div class="pricing-web-pack-chips">${chips}</div>
          </div>
          <div class="pricing-web-pack-aside">
            <div class="pricing-web-pack-price" dir="ltr">${pack.price} ${esc(pack.currency)}</div>
            <span class="muted tiny">${esc(pack.period)}</span>
            <a class="pricing-web-pack-btn" href="${cfg.buildWhatsappUrl("pack", idCtx)}" target="_blank" rel="noopener noreferrer">${esc(pack.cta)}</a>
          </div>
        </div>`;
    }
    if ($("policyCompareList") && Array.isArray(cfg.comparison)) {
      $("policyCompareList").innerHTML = cfg.comparison
        .map(
          (c) =>
            `<div class="row-xs" style="justify-content:space-between;border-bottom:1px solid var(--border);padding:3px 0;">
              <span>${esc(c.label)}</span>
              <span><span class="muted">${esc(c.free)}</span> → <strong style="color:var(--success);">${esc(c.pro)}</strong></span>
            </div>`
        )
        .join("");
    }
    const pro1mPlan = cfg.plans.find((p) => p.id === "pro_1m");
    const proPlan = cfg.plans.find((p) => p.id === "pro");
    const lifePlan = cfg.plans.find((p) => p.id === "lifetime");
    const packPlan = cfg.ultimatePack;
    if ($("secLicensePlansLine") && pro1mPlan && proPlan && lifePlan && packPlan) {
      $("secLicensePlansLine").innerHTML = `<strong>Maroc (${esc(cfg.paymentMethods.join(" · "))}):</strong> FREE <strong>0 DH</strong> (5/يوم) · 1M <strong>${pro1mPlan.price} DH</strong> · 3M <strong>${proPlan.price} DH</strong> · LIFETIME <strong>${lifePlan.price} DH</strong> · ULTIMATE PACK <strong>${packPlan.price} DH</strong>`;
    }
    if ($("waOrder1mLink") && pro1mPlan) $("waOrder1mLink").textContent = `${pro1mPlan.cta} (${pro1mPlan.price} DH)`;
    if ($("waOrderProLink") && proPlan) $("waOrderProLink").textContent = `${proPlan.cta} (${proPlan.price} DH)`;
    if ($("waOrderLifetimeLink") && lifePlan) $("waOrderLifetimeLink").textContent = `${lifePlan.cta} (${lifePlan.price} DH)`;
    if ($("waOrderPackLink") && packPlan) $("waOrderPackLink").textContent = `${packPlan.cta} (${packPlan.price} DH)`;
  }

  // ── Leads & Detail Inspector ───────────────────────────────────────────────

  async function loadLeads() {
    const q = $("leadsSearchInput").value.trim();
    const source = $("leadsSourceFilter").value;
    const ef = $("leadsEmailFilter")?.value || "has";
    const params = new URLSearchParams({
      q,
      source,
      email_filter: ef,
      has_email: ef === "has" ? "1" : "0",
      limit: "300",
    });
    const data = await api(`/api/leads?${params.toString()}`);
    state.leads = data.leads || [];
    const total = Number(data.total_leads ?? state.leads.length);
    state.totalLeads = total;
    $("leadsCountBadge").textContent = String(total);
    $("leadsCountBadge").classList.toggle("hidden", total === 0);
    $("statLeadsTotal").textContent = `${state.leads.length} companies`;
    $("statLeadsEmail").textContent = `${state.leads.filter((l) => l.email).length} emails`;
    $("statLeadsPhone").textContent = `${state.leads.filter((l) => l.phone).length} phones`;
    populatePdfRecipientDropdown();
    if (!hasLetterProfileReady()) {
      setPreviewState("empty");
    } else if ($("tab-letters")?.classList.contains("active")) {
      refreshPdfPreview();
    }
    renderLeadsTable();
  }

  function showLeadInspector(lead) {
    state.selectedLead = lead;
    document.querySelectorAll("#leadsTableBody tr").forEach((tr) => {
      tr.classList.toggle("selected", tr.dataset.leadId === lead.id);
    });
    $("inspectorEmpty").classList.add("hidden");
    $("inspectorBody").classList.remove("hidden");

    const name = lead.company_name || "Unknown Company";
    $("inspMonogram").textContent = name.trim().charAt(0).toUpperCase() || "Z";
    $("inspCompany").textContent = name;
    $("inspJob").textContent = lead.job_title || "—";
    $("inspSourceBadge").textContent = lead.source_type || "import";
    $("inspCitySmall").textContent = lead.city ? `· ${lead.city}` : "";
    $("inspEmail").textContent = lead.email || "—";
    $("inspPhone").textContent = lead.phone || "—";
    $("inspContact").textContent = lead.contact_person || "—";
    $("inspWebsite").textContent = lead.website || "—";
    $("inspAddress").textContent = [lead.address, lead.postal_code, lead.city].filter(Boolean).join(", ") || "—";

    const visit = $("inspVisitBtn");
    if (lead.website) {
      visit.href = lead.website.startsWith("http") ? lead.website : `https://${lead.website}`;
      visit.classList.remove("hidden");
    } else {
      visit.href = "#";
      visit.classList.add("hidden");
    }
    $("inspCopyEmailBtn").disabled = !lead.email;
    $("inspQueueBtn").disabled = !lead.email;
    $("inspEditForm").classList.add("hidden");
  }

  function clearLeadInspector() {
    state.selectedLead = null;
    $("inspectorBody").classList.add("hidden");
    $("inspectorEmpty").classList.remove("hidden");
  }

  function renderLeadsTable() {
    const body = $("leadsTableBody");
    const hasAnyCompanies = (state.totalLeads ?? state.leads.length) > 0;
    $("leadsEmptyOnboarding")?.classList.toggle("hidden", hasAnyCompanies);
    $("leadsWorkspace")?.classList.toggle("hidden", !hasAnyCompanies);
    if (!hasAnyCompanies) {
      clearLeadInspector();
      return;
    }
    if ($("selectAllLeads")) $("selectAllLeads").checked = false;
    if (!state.leads.length) {
      body.innerHTML = `<tr><td colspan="7" class="muted" style="text-align:center;padding:28px;">No companies match your current filters. Adjust your search or email filter above.</td></tr>`;
      clearLeadInspector();
      return;
    }
    const qMap = queueStatusMap();
    body.innerHTML = state.leads.map((lead) => {
      const qst = lead.email ? qMap.get(String(lead.email).trim().toLowerCase()) : "";
      const qBadge = qst
        ? ` <span class="badge-status ${qst === "sent" ? "badge-sent" : (qst === "failed" ? "badge-failed" : "badge-queued")}">${esc(qst === "pending" ? "QUEUED" : qst.toUpperCase())}</span>`
        : "";
      return `
      <tr data-lead-id="${esc(lead.id)}">
        <td><input type="checkbox" class="lead-check" aria-label="Select ${esc(lead.company_name || "company")}" value="${esc(lead.id)}" /></td>
        <td title="${esc(lead.company_name || "")}"><strong>${esc(lead.company_name || "—")}</strong>${qBadge}</td>
        <td data-empty="${lead.job_title ? "0" : "1"}" title="${esc(lead.job_title || "")}">${esc(lead.job_title || "—")}</td>
        <td class="text-emerald mono small" data-empty="${lead.email ? "0" : "1"}" title="${esc(lead.email || "")}">${esc(lead.email || "—")}</td>
        <td data-empty="${lead.phone ? "0" : "1"}">${esc(lead.phone || "—")}</td>
        <td data-empty="${lead.city ? "0" : "1"}">${esc(lead.city || "—")}</td>
        <td><span class="badge-status badge-pending">${esc(lead.source_type || "import")}</span></td>
        <td class="mob-more-cell">
          <details class="mob-lead-more">
            <summary>More details</summary>
            <div class="mob-lead-more-body">
              ${lead.city ? `<div><strong>City:</strong> ${esc(lead.city)}</div>` : ""}
              ${lead.phone ? `<div><strong>Phone:</strong> ${esc(lead.phone)}</div>` : ""}
              ${lead.contact_person ? `<div><strong>Contact:</strong> ${esc(lead.contact_person)}</div>` : ""}
              ${lead.website ? `<div><strong>Website:</strong> ${esc(lead.website)}</div>` : ""}
              <div><button type="button" class="btn btn-secondary btn-xs mob-open-insp">Open full profile</button></div>
            </div>
          </details>
        </td>
      </tr>`;
    }).join("");

    const stillHere = state.selectedLead && state.leads.find((l) => l.id === state.selectedLead.id);
    showLeadInspector(stillHere || state.leads[0]);
  }

  function renderSearchResults() {
    const list = $("searchResultsList");
    const pager = $("searchResultsPager");
    const items = state.searchResults || [];
    const emailOnly = $("searchEmailOnlyCheck").checked;
    const withEmail = items.filter((x) => x.email);
    const shown = emailOnly ? withEmail : items;
    const qMap = queueStatusMap();
    const limit = state.searchRenderLimit || 20;

    if ($("searchResultsWrap")) $("searchResultsWrap").classList.toggle("hidden", items.length === 0);
    if ($("searchEmptyGuide")) $("searchEmptyGuide").classList.toggle("hidden", items.length > 0);
    $("searchResultsBar").classList.toggle("hidden", items.length === 0);
    if ($("jumpToSendBtn")) {
      const anyQueued = withEmail.some((x) => qMap.has(String(x.email).trim().toLowerCase()));
      $("jumpToSendBtn").classList.toggle("hidden", !anyQueued);
    }
    $("searchSummaryText").textContent = `${items.length} result(s) found (${withEmail.length} include contact email)`;

    if (!shown.length) {
      list.innerHTML = `<div class="queue-empty">No matching search results.</div>`;
      if (pager) pager.classList.add("hidden");
      return;
    }

    const visible = shown.slice(0, limit);
    list.innerHTML = visible.map((r) => {
      const cleanDesc = (r.description || "").replace(/[*_`#]+/g, "").replace(/\s+/g, " ").trim();
      const qst = r.email ? qMap.get(String(r.email).trim().toLowerCase()) : "";
      const qLabel = qst === "pending" ? "✓ In Queue" : (qst ? `Re-queue (${qst})` : "+ Queue");
      const qBtnClass = qst === "pending" ? "btn btn-secondary btn-xs" : "btn btn-primary btn-xs";
      return `
      <div class="result-card">
        <div>
          <strong>${esc(r.job_title || "Position")}</strong>
          <div class="small">${esc(r.company_name || "Unknown employer")}</div>
          <div class="muted tiny">${esc([r.postal_code, r.city].filter(Boolean).join(" "))}</div>
          <div style="margin-top:4px;">${r.email ? `<code data-copy-email="${esc(r.email)}" style="cursor:pointer;" title="Click to copy email">${esc(r.email)}</code>` : `<span class="muted tiny">No email exposed on listing</span>`}</div>
          ${cleanDesc ? `<div class="result-desc" style="margin-top:6px;">${esc(cleanDesc)}</div>` : ""}
        </div>
        <div class="result-actions">
          ${r.email
            ? `<button type="button" class="${qBtnClass}" data-search-queue="${esc(r.id)}" data-search-email="${esc(r.email)}" data-qst="${esc(qst)}">${qLabel}</button>`
            : (r.id && r.website ? `<button type="button" class="btn btn-secondary btn-xs" data-search-enrich="${esc(r.id)}">Find Email</button>` : "")}
          <button type="button" class="btn btn-secondary btn-xs" data-search-pdf="${esc(r.id)}">PDF Preview</button>
          ${r.website ? `<a href="${esc(r.website)}" target="_blank" rel="noopener" class="btn btn-ghost btn-xs">Open Listing</a>` : ""}
        </div>
      </div>`;
    }).join("");

    if (pager) {
      const remaining = shown.length - visible.length;
      if (remaining > 0) {
        pager.classList.remove("hidden");
        pager.innerHTML = `
          <button id="searchShowMoreBtn" type="button" class="btn btn-secondary btn-sm">Show 20 More (${remaining} left)</button>
          <button id="searchShowAllBtn" type="button" class="btn btn-ghost btn-sm">Show All (${shown.length})</button>`;
        $("searchShowMoreBtn")?.addEventListener("click", () => {
          state.searchRenderLimit = (state.searchRenderLimit || 20) + 20;
          renderSearchResults();
        });
        $("searchShowAllBtn")?.addEventListener("click", () => {
          state.searchRenderLimit = shown.length + 100;
          renderSearchResults();
        });
      } else {
        pager.classList.add("hidden");
        pager.innerHTML = "";
      }
    }
  }

  // ── Previews & Helper Actions ──────────────────────────────────────────────

  async function openEmailPreview(email = "", leadId = "") {
    try {
      const res = await api("/api/preview-email", {
        json: {
          email,
          lead_id: leadId,
          subject: $("emailSubjectInput").value,
          body: $("emailBodyInput").value,
        },
      });
      const rec = res.recipient || {};
      $("previewToVal").textContent = rec.email || "Sample recipient";
      $("previewSubjVal").textContent = res.subject || "(No subject)";
      $("previewBodyVal").textContent = res.body || "";
      const att = state.attachments || {};
      const attItems = [];
      if ($("autoPdfCheck").checked) attItems.push("DIN 5008 PDF (auto)");
      if (att.deckblatt) attItems.push(att.deckblatt);
      if (att.lebenslauf) attItems.push(att.lebenslauf);
      (att.zeugnisse || []).forEach((n) => attItems.push(n));
      (att.extra || []).forEach((n) => attItems.push(n));
      $("previewAttachVal").textContent = attItems.length ? attItems.join(", ") : "None";
      $("previewTargetMeta").textContent = rec.company_name
        ? `${rec.company_name} · ${rec.job_title || ""}`
        : "Using sample recipient data";

      const isQueued = Boolean(email);
      const editBox = $("previewEditBox");
      editBox.classList.toggle("hidden", !isQueued);
      if (isQueued) {
        $("prevEditCompany").value = rec.company_name || "";
        $("prevEditContact").value = rec.contact_person || "";
        $("prevEditJob").value = rec.job_title || "";
        $("prevEditCity").value = rec.city || "";
        $("prevApplyEditBtn").onclick = async () => {
          const resUp = await api("/api/queue/update", {
            json: {
              email: rec.email,
              company_name: $("prevEditCompany").value,
              contact_person: $("prevEditContact").value,
              job_title: $("prevEditJob").value,
              city: $("prevEditCity").value,
            },
          });
          state.queue = resUp.queue || [];
          renderQueue();
          await openEmailPreview(rec.email);
          showToast("Recipient personalization updated");
        };
      }

      $("previewOpenPdfBtn").onclick = () => {
        const lid = rec.lead_id ? `?lead_id=${encodeURIComponent(rec.lead_id)}` : "";
        window.open(`/api/letter/preview.pdf${lid}`, "_blank");
      };
      openModal("previewEmailModal");
    } catch (err) {
      showToast(err.message, true);
    }
  }

  function insertAtCursor(textarea, token) {
    const start = textarea.selectionStart ?? textarea.value.length;
    const end = textarea.selectionEnd ?? textarea.value.length;
    textarea.value = textarea.value.slice(0, start) + token + textarea.value.slice(end);
    textarea.focus();
    textarea.selectionStart = textarea.selectionEnd = start + token.length;
    scheduleAutosave();
  }

  // ── Event Wiring ───────────────────────────────────────────────────────────

  function renderDocOrder() {
    const el = $("docOrderList");
    if (!el) return;
    const labels = { deckblatt: "Deckblatt", anschreiben: "Anschreiben", lebenslauf: "Lebenslauf", zeugnisse: "Zeugnisse" };
    const order = state.docOrder || ["deckblatt", "anschreiben", "lebenslauf", "zeugnisse"];
    el.innerHTML = order.map((k, idx) => `
      <span class="doc-pill">
        <span>${idx + 1}. ${esc(labels[k] || k)}</span>
        <button type="button" data-move-doc="${idx}" data-dir="-1" ${idx === 0 ? "disabled" : ""} title="Move left">◀</button>
        <button type="button" data-move-doc="${idx}" data-dir="1" ${idx === order.length - 1 ? "disabled" : ""} title="Move right">▶</button>
      </span>`).join("");
  }

  async function loadDashboard() {
    const d = await api("/api/dashboard");
    const totalLeads = Number(d.total_leads || 0);
    const queuePending = Number(d.queue_pending || 0);
    const queueTotal = queuePending + Number(d.queue_sent || 0) + Number(d.queue_failed || 0);
    const historyTotal = Number(d.history_total || 0);
    const searches = d.recent_searches || [];
    const hasActivity = totalLeads > 0 || queueTotal > 0 || historyTotal > 0 || searches.length > 0;

    $("dashOnboardingCard")?.classList.toggle("hidden", hasActivity);
    $("dashActiveView")?.classList.toggle("hidden", !hasActivity);

    if (!hasActivity) {
      const letterReady = hasLetterProfileReady();
      document.querySelectorAll("#dashProgressList .tracker-step").forEach((el) => {
        const key = el.dataset.stepKey;
        const done = key === "letter" && letterReady;
        const active = key === "search";
        el.classList.toggle("done", done);
        el.classList.toggle("active", active);
      });
      return;
    }

    $("dashTotalLeads").textContent = String(totalLeads);
    const pct = totalLeads ? Math.round(((d.with_email || 0) / totalLeads) * 100) : 0;
    $("dashWithEmail").textContent = `${d.with_email || 0} with email (${pct}%) · ${d.with_phone || 0} phone`;
    $("dashQueuePending").textContent = String(queuePending);
    $("dashQueueStatus").textContent = `${d.queue_sent || 0} sent · ${d.queue_failed || 0} failed`;
    $("dashHistoryTotal").textContent = String(historyTotal);
    const poolLimit = Number(d.pool_daily_limit || 0);
    $("dashPoolUsage").textContent = poolLimit ? `${d.pool_sent_today || 0} / ${poolLimit}` : "Primary";
    $("dashPoolActive").textContent = d.pool_active ? `${d.pool_active} active pool account(s)` : "Primary email account";
    if ($("flowLeadsMeta")) $("flowLeadsMeta").textContent = `${totalLeads} saved (${d.with_email || 0} with email)`;
    if ($("flowSendMeta")) $("flowSendMeta").textContent = `${queuePending} ready to send`;
    if ($("flowLetterMeta")) $("flowLetterMeta").textContent = hasLetterProfileReady() ? ($("autoPdfCheck")?.checked ? "PDF attachment enabled" : "Cover letter ready") : "Add profile details";
    if ($("storagePathLabel") && d.data_dir) {
      const lbl = $("storagePathLabel");
      if (d.cloud_sync === "supabase" && d.sync_ok) {
        lbl.textContent = `Cloud disk active · Supabase "${d.sync_bucket || "zugzwang-data"}" (${d.restored_files || 0} restored, ${d.uploaded_files || 0} synced)`;
        lbl.style.color = "";
      } else if (d.cloud_sync === "supabase") {
        lbl.textContent = `Supabase sync error: ${d.sync_error || "Verify SUPABASE_URL & service_role/sb_secret key (not anon)"}`;
        lbl.style.color = "var(--danger, #f87171)";
      } else {
        lbl.textContent = `Ephemeral local disk (${d.data_dir}) — set SUPABASE_URL + SUPABASE_SERVICE_KEY to persist`;
        lbl.style.color = "";
      }
    }
    if (d.security) {
      renderSecurityUI(d.security);
    } else if ($("authModeBadge")) {
      $("authModeBadge").textContent = d.auth_enabled ? "PIN Protected" : "Local Mode (No PIN)";
      $("authModeBadge").className = `badge-status ${d.auth_enabled ? "badge-sent" : "badge-pending"}`;
    }

    const srcEntries = Object.entries(d.sources || {});
    $("dashSourcesList").innerHTML = srcEntries.length
      ? srcEntries.map(([src, cnt]) => `
        <span class="chip">${esc(src.toUpperCase())}: <strong>${cnt}</strong></span>`).join("")
      : `<div class="muted small">No leads yet. Run a search, crawl websites, or import a file.</div>`;

    if ($("dashSearchList")) {
      const searches = d.recent_searches || [];
      state.dashSearches = searches;
      $("dashSearchList").innerHTML = searches.length
        ? searches.map((item, idx) => `
          <div class="queue-item" data-dash-search="${idx}" title="Click to load this search in Find &amp; Crawl">
            <div class="queue-main">
              <div class="queue-email">${esc(item.query || "Search")}</div>
              <div class="queue-meta">${esc((item.source || "").toUpperCase())} · ${item.count || 0} found · ${item.found_emails || 0} email(s)</div>
            </div>
            <span class="muted tiny">${esc(item.ts || "")}</span>
          </div>`).join("")
        : `<div class="queue-empty">No recent searches yet. Try Find &amp; Crawl.</div>`;
    }

    if ($("dashActivityLog")) {
      const logs = d.recent_logs || [];
      $("dashActivityLog").innerHTML = logs.length
        ? logs.slice().reverse().map((l) => `
          <div class="activity-row">
            <span class="activity-dot"></span>
            <span class="activity-time">${esc(l.ts || "")}</span>
            <span class="activity-msg">${esc(l.message || "")}</span>
          </div>`).join("")
        : `<div class="muted small">System ready. Activity will stream here live.</div>`;
    }

    const recents = d.recent_history || [];
    $("dashRecentList").innerHTML = recents.length
      ? recents.map((h) => `
        <div class="queue-item" style="cursor:default;">
          <div class="queue-main">
            <div class="queue-email">${esc(h.email)}</div>
            <div class="queue-meta">${esc(h.company_name || h.subject || "")}</div>
          </div>
          <span class="muted tiny">${esc(h.sent_at || "")}</span>
        </div>`).join("")
      : `<div class="queue-empty">No outreach sent yet from ZUGZWANG Web.</div>`;
  }

  function switchTab(target, skipSave = false) {
    $("workspaceMenuPanel")?.classList.add("hidden");
    $("workspaceMenuBtn")?.setAttribute("aria-expanded", "false");
    document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === target));
    document.querySelectorAll(".tab-panel").forEach((p) => p.classList.toggle("active", p.id === `tab-${target}`));
    if (!skipSave && state.booted) scheduleAutosave(true);
    if (target === "dashboard") {
      loadDashboard().catch((err) => showToast(err.message, true));
    }
    if (target === "leads") {
      loadLeads().catch((err) => showToast(err.message, true));
    }
    if (target === "letters") {
      refreshPdfPreview($("pdfLeadSelect").value);
    }
    if (target === "settings") {
      loadDashboard().catch(() => {});
    }
  }

  function initTabs() {
    document.querySelectorAll(".tab[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.tab));
    });
    document.querySelectorAll("[data-jump-tab]").forEach((btn) => {
      btn.addEventListener("click", () => switchTab(btn.dataset.jumpTab));
    });
  }

  function hasLetterProfileReady() {
    return Boolean($("profNameInput")?.value.trim() && $("letterTemplateInput")?.value.trim());
  }

  function setPreviewState(mode, errMsg = "") {
    state.previewState = mode;
    const isReady = mode === "ready";
    const embedMode = document.querySelector("[data-pdf-view].active")?.dataset.pdfView === "embed";
    $("previewEmptyState")?.classList.toggle("hidden", mode !== "empty");
    $("previewLoadingState")?.classList.toggle("hidden", mode !== "loading");
    $("previewErrorState")?.classList.toggle("hidden", mode !== "error");
    if (errMsg && $("previewErrorMsg")) $("previewErrorMsg").textContent = errMsg;

    $("paperPreviewWrap")?.classList.toggle("hidden", !isReady || embedMode);
    $("pdfFrame")?.classList.toggle("hidden", !isReady || !embedMode);
    $("mobilePdfOpenBar")?.classList.toggle("hidden", !isReady || !embedMode);

    const hint = isReady ? "" : "Complete your profile name and cover letter first";
    if ($("copyLetterBtn")) {
      $("copyLetterBtn").disabled = !isReady;
      $("copyLetterBtn").title = hint || "Copy personalized letter text";
    }
    ["openPdfLink", "openLetterOnlyPdfLink", "mobilePdfOpenLink"].forEach((id) => {
      const link = $(id);
      if (!link) return;
      link.classList.toggle("is-disabled", !isReady);
      link.setAttribute("aria-disabled", isReady ? "false" : "true");
      link.title = hint || "Open generated PDF in a new tab";
    });
  }

  async function refreshPdfPreview(leadId = "") {
    if (!hasLetterProfileReady()) {
      if ($("paperTargetSubtitle")) {
        $("paperTargetSubtitle").textContent = "Complete your profile details and letter template to preview.";
      }
      setPreviewState("empty");
      return;
    }

    setPreviewState("loading");
    if (state.dirtyPending) {
      clearTimeout(state.autosaveTimer);
      await saveAllSettings(true, false, true).catch(() => {});
    }
    const id = leadId || $("pdfLeadSelect")?.value || "";
    const qs = id ? `lead_id=${encodeURIComponent(id)}&t=${Date.now()}` : `t=${Date.now()}`;
    $("openPdfLink").href = `/api/letter/preview.pdf${id ? `?lead_id=${encodeURIComponent(id)}` : ""}`;
    if ($("openLetterOnlyPdfLink")) {
      $("openLetterOnlyPdfLink").href = `/api/letter/preview.pdf?letter_only=1${id ? `&lead_id=${encodeURIComponent(id)}` : ""}`;
    }
    if ($("mobilePdfOpenLink")) {
      $("mobilePdfOpenLink").href = `/api/letter/preview.pdf${id ? `?lead_id=${encodeURIComponent(id)}` : ""}`;
    }

    const embedMode = document.querySelector("[data-pdf-view].active")?.dataset.pdfView === "embed";
    if (embedMode) {
      const frame = $("pdfFrame");
      if (frame) {
        frame.onload = () => setPreviewState("ready");
        frame.onerror = () => setPreviewState("error", "Could not load PDF preview. Try again.");
        frame.src = `/api/letter/preview.pdf?${qs}`;
      }
      return;
    }

    try {
      const data = await api(`/api/letter/preview-data${id ? `?lead_id=${encodeURIComponent(id)}` : ""}`);
      const rec = data.recipient || {};
      $("paperTargetSubtitle").textContent = rec.company_name
        ? `Preview for ${rec.company_name}${rec.city ? ` (${rec.city})` : ""}`
        : "Review your formatted A4 cover letter before sending.";
      const senderLeft = [data.sender_name, data.sender_address, data.sender_city].filter(Boolean).join(" · ");
      const senderRight = [data.sender_email, data.sender_phone].filter(Boolean).join(" · ");
      $("paperSenderHeader").innerHTML = `<span>${esc(senderLeft || "Applicant profile")}</span><span>${esc(senderRight)}</span>`;
      $("paperReturnLine").textContent = senderLeft || "";
      $("paperBody").textContent = data.rendered_text || "";
      setPreviewState("ready");
    } catch (err) {
      setPreviewState("error", err.message || "Preview unavailable. Please check your letter settings and try again.");
    }
  }

  function bindEvents() {
    initTabs();
    applyTheme(document.documentElement.dataset.theme || "light");
    if ($("searchAdvFilters")) {
      $("searchAdvFilters").open = window.innerWidth >= 769;
    }
    document.querySelectorAll(".sample-search-chip[data-sample-job]").forEach((chip) => {
      chip.addEventListener("click", () => {
        if ($("searchJobInput")) $("searchJobInput").value = chip.dataset.sampleJob || "";
        if ($("searchCityInput")) $("searchCityInput").value = chip.dataset.sampleCity || "";
        scheduleAutosave();
        $("searchJobInput")?.focus();
      });
    });
    const wrap = $("workspaceMenuWrap");
    const menuBtn = $("workspaceMenuBtn");
    const menuPanel = $("workspaceMenuPanel");
    if (menuBtn && menuPanel) {
      menuBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        const open = menuPanel.classList.toggle("hidden") === false;
        menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
      });
      document.addEventListener("click", (e) => {
        if (wrap && !wrap.contains(e.target)) {
          menuPanel.classList.add("hidden");
          menuBtn.setAttribute("aria-expanded", "false");
        }
      });
    }

    $("emptyAddCompanyBtn")?.addEventListener("click", () => openModal("manualLeadModal"));
    $("emptyCompleteProfileBtn")?.addEventListener("click", () => {
      document.querySelector('[data-letter-pane="profile"]')?.click();
      setTimeout(() => $("profNameInput")?.focus(), 40);
    });
    $("retryPreviewBtn")?.addEventListener("click", () => refreshPdfPreview($("pdfLeadSelect")?.value || ""));

    $("themeToggleBtn")?.addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      applyTheme(next, true);
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        $("workspaceMenuPanel")?.classList.add("hidden");
        $("workspaceMenuBtn")?.setAttribute("aria-expanded", "false");
        document.querySelectorAll(".modal-backdrop:not(.hidden)").forEach((m) => {
          if (m.id !== "authOverlay") closeModal(m.id);
        });
      }
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop && backdrop.id !== "authOverlay") {
          closeModal(backdrop.id);
        }
      });
    });

    document.querySelectorAll("[data-close-modal]").forEach((btn) => {
      btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
    });

    $("policyModalAckBtn")?.addEventListener("click", () => closeModal("policyUpdateModal"));
    $("policyModalGoLicenseBtn")?.addEventListener("click", () => {
      closeModal("policyUpdateModal");
      switchTab("settings");
      setTimeout(() => $("secLicenseKeyInput")?.focus(), 80);
    });

    document.querySelectorAll("[data-auth-mode]").forEach((btn) => {
      btn.addEventListener("click", () => setAuthFormMode(btn.dataset.authMode));
    });

    $("authForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      $("authError").classList.add("hidden");
      try {
        if (state.multiuser) {
          const email = $("authEmailInput")?.value.trim() || "";
          const password = $("pinInput").value;
          const endpoint = state.authTab === "register" ? "/api/auth/register" : "/api/auth/login";
          await api(endpoint, { json: { email, password } });
          if ($("authEmailInput")) $("authEmailInput").value = "";
        } else {
          await api("/api/auth/login", { json: { pin: $("pinInput").value } });
        }
        $("pinInput").value = "";
        showAuthOverlay(false);
        await refreshState();
        showToast(state.multiuser ? "Signed in" : "Unlocked");
      } catch (err) {
        $("authError").textContent = err.message;
        $("authError").classList.remove("hidden");
      }
    });

    $("logoutBtn").addEventListener("click", async () => {
      await api("/api/auth/logout", { method: "POST" }).catch(() => {});
      if (state.multiuser) {
        setAuthFormMode("signin");
      }
      showAuthOverlay(true);
    });

    $("openDeliveryModalBtn").addEventListener("click", () => openModal("deliveryModal"));
    $("openAttachBtn").addEventListener("click", () => openModal("attachmentsModal"));
    $("previewEmailBtn").addEventListener("click", () => openEmailPreview());

    $("togglePassVisBtn").addEventListener("click", () => {
      const inp = $("smtpPassInput");
      inp.type = inp.type === "password" ? "text" : "password";
    });

    // Bidirectional sync for Identity across Send & Letters tabs
    let prevFromName = $("fromNameInput").value;
    $("fromNameInput").addEventListener("input", () => {
      const val = $("fromNameInput").value;
      if ($("profNameInput") && (!$("profNameInput").value.trim() || $("profNameInput").value === prevFromName)) {
        $("profNameInput").value = val;
      }
      prevFromName = val;
    });
    $("profNameInput").addEventListener("input", () => {
      const val = $("profNameInput").value;
      if (!$("fromNameInput").value.trim() || $("fromNameInput").value === prevFromName) {
        $("fromNameInput").value = val;
      }
      prevFromName = val;
    });

    // Bidirectional sync for Resend / Brevo quick fields & autosave triggers
    $("smtpUserInput").addEventListener("input", () => {
      const val = $("smtpUserInput").value;
      if (activeProvider() === "resend") $("resendFromInput").value = val;
      if (activeProvider() === "brevo" && $("brevoFromInput")) $("brevoFromInput").value = val;
      if ($("profEmailInput") && (!$("profEmailInput").value.trim())) $("profEmailInput").value = val;
      renderReadinessBar();
      scheduleAutosave();
    });
    $("smtpPassInput").addEventListener("input", () => {
      if (activeProvider() === "resend") $("resendKeyInput").value = $("smtpPassInput").value;
      if (activeProvider() === "brevo" && $("brevoKeyInput")) $("brevoKeyInput").value = $("smtpPassInput").value;
      renderReadinessBar();
      scheduleAutosave();
    });
    $("resendFromInput").addEventListener("input", () => {
      if (activeProvider() === "resend") $("smtpUserInput").value = $("resendFromInput").value;
      renderReadinessBar();
      scheduleAutosave();
    });
    $("resendKeyInput").addEventListener("input", () => {
      if (activeProvider() === "resend") $("smtpPassInput").value = $("resendKeyInput").value;
      renderReadinessBar();
      scheduleAutosave();
    });
    $("brevoFromInput")?.addEventListener("input", () => {
      if (activeProvider() === "brevo") $("smtpUserInput").value = $("brevoFromInput").value;
      renderReadinessBar();
      scheduleAutosave();
    });
    $("brevoKeyInput")?.addEventListener("input", () => {
      if (activeProvider() === "brevo") $("smtpPassInput").value = $("brevoKeyInput").value;
      renderReadinessBar();
      scheduleAutosave();
    });

    [
      "smtpHostInput", "smtpPortInput", "smtpStarttlsCheck", "smtpSslCheck",
      "fromNameInput", "replyToInput", "emailSubjectInput", "emailBodyInput",
      "intervalInput", "batchSizeInput", "autoPdfCheck", "htmlBodyCheck",
      "profNameInput", "profEmailInput", "profPhoneInput", "profBerufInput",
      "profAddrInput", "profCityInput", "pdfExportModeSelect", "letterTemplateInput", "letterStyleSelect",
      "autoPauseCheck", "autoPauseEveryInput", "autoPauseMinsInput", "autoPauseModeSelect",
      "skipSentCheck", "skipScopeSelect", "skipDomainsInput",
      "quickAddInput", "queueFilterInput", "emailPresetSelect", "letterPresetSelect",
      "leadsSearchInput", "leadsSourceFilter", "leadsEmailFilter",
      "searchJobInput", "searchCityInput", "searchOfferSelect", "searchRadiusSelect", "searchMaxInput", "searchEmailOnlyCheck",
      "crawlUrlsInput", "crawlAutoQueueCheck", "pdfLeadSelect",
      "discoveryPathsInput", "domainBlacklistInput",
    ].forEach((id) => {
      const el = $(id);
      if (!el) return;
      const evt = (el.type === "checkbox" || el.tagName === "SELECT") ? "change" : "input";
      el.addEventListener(evt, () => {
        scheduleAutosave();
        if (id === "autoPdfCheck") {
          renderAttachments();
          renderReadinessBar();
        }
        if (id.startsWith("prof") || id === "letterTemplateInput" || id === "pdfExportModeSelect" || id === "letterStyleSelect") {
          clearTimeout(state.paperTimer);
          state.paperTimer = setTimeout(() => {
            if (document.querySelector("#tab-letters.active")) refreshPdfPreview();
          }, 950);
        }
      });
    });

    window.addEventListener("pagehide", flushPendingOnExit);
    window.addEventListener("beforeunload", flushPendingOnExit);

    // Find & Replace inside Cover Letter Template
    function updateFrCount() {
      const needle = $("frFindInput")?.value || "";
      const text = $("letterTemplateInput")?.value || "";
      const out = $("frMatchCount");
      if (!out) return;
      if (!needle) {
        out.textContent = "";
        return;
      }
      const lowerText = text.toLowerCase();
      const lowerNeedle = needle.toLowerCase();
      let count = 0;
      let pos = 0;
      while ((pos = lowerText.indexOf(lowerNeedle, pos)) !== -1) {
        count += 1;
        pos += lowerNeedle.length;
      }
      out.textContent = count === 1 ? "1 match" : `${count} matches`;
    }

    if ($("toggleFindReplaceBtn") && $("findReplaceBar")) {
      $("toggleFindReplaceBtn").addEventListener("click", () => {
        const bar = $("findReplaceBar");
        bar.classList.toggle("hidden");
        if (!bar.classList.contains("hidden")) {
          $("frFindInput")?.focus();
          updateFrCount();
        }
      });
      $("frCloseBtn")?.addEventListener("click", () => $("findReplaceBar").classList.add("hidden"));
      $("frFindInput")?.addEventListener("input", updateFrCount);
      $("frNextBtn")?.addEventListener("click", () => {
        const ta = $("letterTemplateInput");
        const needle = $("frFindInput").value;
        if (!ta || !needle) return;
        const lower = ta.value.toLowerCase();
        const startFrom = ta.selectionEnd || 0;
        let idx = lower.indexOf(needle.toLowerCase(), startFrom);
        if (idx === -1) idx = lower.indexOf(needle.toLowerCase(), 0);
        if (idx === -1) {
          showToast("No match found", true);
          return;
        }
        ta.focus();
        ta.setSelectionRange(idx, idx + needle.length);
        updateFrCount();
      });
      $("frReplaceBtn")?.addEventListener("click", () => {
        const ta = $("letterTemplateInput");
        const needle = $("frFindInput").value;
        const repl = $("frReplaceInput").value;
        if (!ta || !needle) return;
        const sel = ta.value.slice(ta.selectionStart, ta.selectionEnd);
        if (sel.toLowerCase() === needle.toLowerCase()) {
          const pos = ta.selectionStart;
          ta.value = ta.value.slice(0, pos) + repl + ta.value.slice(ta.selectionEnd);
          ta.setSelectionRange(pos + repl.length, pos + repl.length);
        } else {
          const idx = ta.value.toLowerCase().indexOf(needle.toLowerCase(), ta.selectionStart || 0);
          const hit = idx !== -1 ? idx : ta.value.toLowerCase().indexOf(needle.toLowerCase(), 0);
          if (hit === -1) return;
          ta.value = ta.value.slice(0, hit) + repl + ta.value.slice(hit + needle.length);
          ta.setSelectionRange(hit + repl.length, hit + repl.length);
        }
        scheduleAutosave();
        updateFrCount();
        refreshPdfPreview();
      });
      $("frReplaceAllBtn")?.addEventListener("click", () => {
        const ta = $("letterTemplateInput");
        const needle = $("frFindInput").value;
        const repl = $("frReplaceInput").value;
        if (!ta || !needle) return;
        const escRx = needle.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
        const rx = new RegExp(escRx, "gi");
        const matches = (ta.value.match(rx) || []).length;
        if (!matches) {
          showToast("No matches to replace", true);
          return;
        }
        ta.value = ta.value.replace(rx, () => repl);
        scheduleAutosave();
        updateFrCount();
        refreshPdfPreview();
        showToast(`Replaced ${matches} occurrence(s)`);
      });
    }

    if ($("searchHistoryChips")) {
      $("searchHistoryChips").addEventListener("click", (e) => {
        const btn = e.target.closest("[data-hist-idx]");
        if (!btn) return;
        const item = (state.recentSearches || [])[parseInt(btn.dataset.histIdx, 10)];
        if (!item) return;
        const src = item.source === "dasoertliche" ? "dasoertliche" : "jobsuche";
        applySearchModeUI(src);
        const parts = String(item.query || "").split(" · ");
        if ($("searchJobInput")) $("searchJobInput").value = (parts[0] || "").trim();
        if ($("searchCityInput")) $("searchCityInput").value = (parts[1] || "").trim();
        scheduleAutosave();
        showToast("Search parameters loaded");
      });
    }

    document.querySelectorAll("[data-pdf-view]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const mode = btn.dataset.pdfView;
        setPdfViewMode(mode);
        scheduleAutosave(true);
        await refreshPdfPreview();
      });
    });

    if ($("letterPresetSelect")) {
      $("letterPresetSelect").addEventListener("change", async (e) => {
        const key = e.target.value;
        if (!key || !LETTER_PRESETS[key]) return;
        $("letterTemplateInput").value = LETTER_PRESETS[key];
        scheduleAutosave();
        await saveAllSettings(true, false).catch(() => {});
        refreshPdfPreview();
        showToast("Letter template applied");
      });
    }

    if ($("copyLetterBtn")) {
      $("copyLetterBtn").addEventListener("click", async () => {
        const txt = $("paperBody")?.textContent || $("letterTemplateInput")?.value || "";
        if (!txt.trim()) return;
        await navigator.clipboard?.writeText(txt).catch(() => {});
        showToast("Cover letter copied");
      });
    }

    $("quickProviderSelect").addEventListener("change", async (e) => {
      const val = e.target.value;
      if (val === "resend" || val === "brevo") {
        setProviderUI(val);
      } else {
        setProviderUI("smtp");
        if (SMTP_PRESETS[val]) {
          const p = SMTP_PRESETS[val];
          $("smtpHostInput").value = p.host;
          $("smtpPortInput").value = p.port;
          $("smtpStarttlsCheck").checked = p.starttls;
          $("smtpSslCheck").checked = p.ssl;
          $("smtpPresetSelect").value = val;
        }
      }
      updateIdentitySummary();
      await saveAllSettings(true, false).catch(() => {});
    });

    document.querySelectorAll(".var-chip[data-var]").forEach((chip) => {
      chip.addEventListener("click", () => insertAtCursor($("emailBodyInput"), chip.dataset.var));
    });
    document.querySelectorAll(".var-chip[data-letter-var]").forEach((chip) => {
      chip.addEventListener("click", () => insertAtCursor($("letterTemplateInput"), chip.dataset.letterVar));
    });

    document.querySelectorAll(".seg-btn[data-provider]").forEach((btn) => {
      btn.addEventListener("click", () => setProviderUI(btn.dataset.provider));
    });

    $("smtpPresetSelect").addEventListener("change", (e) => {
      const p = SMTP_PRESETS[e.target.value];
      if (!p) return;
      $("smtpHostInput").value = p.host;
      $("smtpPortInput").value = p.port;
      $("smtpStarttlsCheck").checked = p.starttls;
      $("smtpSslCheck").checked = p.ssl;
      syncQuickProviderSelect();
      updateIdentitySummary();
    });

    $("emailPresetSelect").addEventListener("change", (e) => {
      const p = EMAIL_PRESETS[e.target.value];
      if (!p) return;
      $("emailSubjectInput").value = p.subject;
      $("emailBodyInput").value = p.body;
      scheduleAutosave();
      showToast("Template applied");
    });

    $("sendTestEmailBtn").addEventListener("click", async () => {
      const btn = $("sendTestEmailBtn");
      btn.disabled = true;
      btn.textContent = "Sending Test…";
      try {
        const res = await api("/api/send-test", { json: collectSettings() });
        showToast(res.message || "Test email delivered");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "Send Test Email";
      }
    });

    function renderHistoryItems(items) {
      const q = ($("historySearchInput")?.value || "").trim().toLowerCase();
      const list = (items || []).filter((h) => {
        if (!q) return true;
        return `${h.email || ""} ${h.company_name || ""} ${h.job_title || ""} ${h.subject || ""}`.toLowerCase().includes(q);
      });
      $("historyList").innerHTML = list.length
        ? list.map((h) => `
          <div class="queue-item" style="cursor:default;">
            <div class="queue-main">
              <div class="queue-email">${esc(h.email)}</div>
              <div class="queue-meta">${esc([h.company_name, h.job_title, h.subject].filter(Boolean).join(" · "))}</div>
            </div>
            <div class="row-xs">
              <span class="badge-status badge-sent">${esc((h.provider || "smtp").toUpperCase())}</span>
              <span class="muted tiny">${esc(h.sent_at || "")}</span>
            </div>
          </div>`).join("")
        : `<div class="queue-empty">${items?.length ? "No applications match your filter." : "No sent outreach recorded yet."}</div>`;
    }

    $("openHistoryBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/history");
        state.historyItems = res.history || [];
        renderHistoryItems(state.historyItems);
        openModal("historyModal");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("historySearchInput")?.addEventListener("input", () => {
      renderHistoryItems(state.historyItems || []);
    });

    $("clearHistoryBtn").addEventListener("click", async () => {
      await api("/api/history/clear", { json: {} });
      $("historyList").innerHTML = `<div class="queue-empty">No sent outreach recorded yet.</div>`;
      $("openHistoryBtn").textContent = "Sent history (0)";
      await refreshState();
      showToast("Outreach history cleared");
    });

    $("saveSettingsBtn").addEventListener("click", async () => {
      try {
        await saveAllSettings(false);
        closeModal("deliveryModal");
      } catch (e) {
        showToast(e.message, true);
      }
    });
    $("saveComposerBtn").addEventListener("click", () => saveAllSettings(false).catch((e) => showToast(e.message, true)));
    $("saveLetterBtn").addEventListener("click", async () => {
      try {
        await saveAllSettings(false);
        refreshPdfPreview();
      } catch (e) {
        showToast(e.message, true);
      }
    });
    $("refreshPreviewBtn").addEventListener("click", async () => {
      await saveAllSettings(true, false).catch(() => {});
      refreshPdfPreview();
    });
    $("pdfLeadSelect").addEventListener("change", () => refreshPdfPreview());

    async function runConnectionTest(btn) {
      const orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = "TESTING…";
      try {
        const res = await api("/api/test-connection", { json: collectSettings() });
        $("connStatusLabel").textContent = "Connected";
        $("connDotWrap").classList.remove("error");
        showToast(res.message || "Connection verified");
      } catch (err) {
        $("connStatusLabel").textContent = "Error";
        $("connDotWrap").classList.add("error");
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    }

    $("testConnBtn").addEventListener("click", () => runConnectionTest($("testConnBtn")));
    $("modalTestConnBtn").addEventListener("click", () => runConnectionTest($("modalTestConnBtn")));

    // Queue actions
    async function submitQuickAdd() {
      const text = $("quickAddInput").value.trim();
      if (!text) return;
      try {
        const res = await api("/api/queue/add-text", { json: { text } });
        $("quickAddInput").value = "";
        state.queue = res.queue || [];
        renderQueue();
        showToast(`Added ${res.added} recipient(s)`);
      } catch (err) {
        showToast(err.message, true);
      }
    }

    $("quickAddBtn").addEventListener("click", submitQuickAdd);
    $("quickAddInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") {
        e.preventDefault();
        submitQuickAdd();
      }
    });
    $("queueFilterInput").addEventListener("input", renderQueue);
    document.querySelectorAll(".st-chip[data-qstatus]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll(".st-chip[data-qstatus]").forEach((b) => b.classList.toggle("active", b === btn));
        renderQueue();
      });
    });

    $("queueList").addEventListener("click", async (e) => {
      const rqBtn = e.target.closest("[data-requeue-email]");
      if (rqBtn) {
        try {
          const res = await api("/api/queue/requeue", { json: { email: rqBtn.dataset.requeueEmail } });
          state.queue = res.queue || [];
          renderQueue();
          showToast(`Reset ${rqBtn.dataset.requeueEmail} to pending`);
        } catch (err) {
          showToast(err.message, true);
        }
        return;
      }
      const rmBtn = e.target.closest("[data-rm-email]");
      if (rmBtn) {
        try {
          const res = await api("/api/queue/remove", { json: { email: rmBtn.dataset.rmEmail } });
          state.queue = res.queue || [];
          renderQueue();
          if (document.querySelector("#tab-leads.active")) renderLeadsTable();
          if (document.querySelector("#tab-search.active")) renderSearchResults();
        } catch (err) {
          showToast(err.message, true);
        }
        return;
      }
      const row = e.target.closest("[data-preview-email]");
      if (row) {
        openEmailPreview(row.dataset.previewEmail);
      }
    });

    $("dedupQueueBtn").addEventListener("click", async () => {
      try {
        const res = await api("/api/queue/deduplicate", { json: {} });
        state.queue = res.queue || [];
        renderQueue();
        const st = res.stats || {};
        showToast(`Kept ${st.after}: removed ${st.exact_removed} exact, ${st.domain_removed} same-company duplicates`);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("retryFailedBtn").addEventListener("click", async () => {
      const res = await api("/api/queue/retry-failed", { json: {} });
      state.queue = res.queue || [];
      renderQueue();
      showToast("Reset failed recipients to pending");
    });

    $("purgeSentBtn").addEventListener("click", async () => {
      const res = await api("/api/queue/purge-sent", { json: {} });
      state.queue = res.queue || [];
      renderQueue();
      showToast("Purged sent recipients");
    });

    $("clearQueueBtn").addEventListener("click", () => {
      if (!(state.queue || []).length) return showToast("Queue is already empty");
      armConfirm($("clearQueueBtn"), "CLEAR ALL", async () => {
        const res = await api("/api/queue/clear", { json: {} });
        state.queue = res.queue || [];
        renderQueue();
        renderSearchResults();
        if (document.querySelector("#tab-leads.active")) renderLeadsTable();
        showToast("Queue cleared");
      });
    });

    $("copyLogBtn").addEventListener("click", async () => {
      await navigator.clipboard?.writeText($("logConsole").innerText || "").catch(() => {});
      showToast("Logs copied");
    });

    $("clearLogBtn").addEventListener("click", async () => {
      await api("/api/logs/clear", { json: {} }).catch(() => {});
      $("logConsole").innerHTML = "";
    });

    async function uploadLeadsFile(file, alsoQueue) {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("also_queue", alsoQueue ? "1" : "0");
      const res = await api("/api/leads/import", { method: "POST", body: fd });
      await refreshState();
      if (document.querySelector('#tab-leads.active')) await loadLeads();
      showToast(`Imported ${res.imported} leads (${res.queued} queued)`);
    }

    $("queueImportInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (file) uploadLeadsFile(file, true).catch((err) => showToast(err.message, true));
      e.target.value = "";
    });

    const queueBox = $("queueList");
    queueBox.addEventListener("dragover", (e) => {
      e.preventDefault();
      queueBox.classList.add("drag-over");
    });
    queueBox.addEventListener("dragleave", () => queueBox.classList.remove("drag-over"));
    queueBox.addEventListener("drop", (e) => {
      e.preventDefault();
      queueBox.classList.remove("drag-over");
      const file = e.dataTransfer?.files?.[0];
      if (file) uploadLeadsFile(file, true).catch((err) => showToast(err.message, true));
    });

    $("leadsImportInput").addEventListener("change", (e) => {
      const file = e.target.files?.[0];
      if (file) uploadLeadsFile(file, false).catch((err) => showToast(err.message, true));
      e.target.value = "";
    });

    // Attachments
    if ($("signatureUploadInput")) {
      $("signatureUploadInput").addEventListener("change", async (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        const fd = new FormData();
        fd.append("kind", "signature");
        fd.append("file", file);
        try {
          const res = await api("/api/attachments/upload", { method: "POST", body: fd });
          state.attachments = res.attachments;
          renderAttachments();
          refreshPdfPreview();
          showToast(`Signature uploaded: ${file.name}`);
        } catch (err) {
          showToast(err.message, true);
        } finally {
          e.target.value = "";
        }
      });
    }

    document.querySelectorAll("[data-upload-kind]").forEach((input) => {
      input.addEventListener("change", async (e) => {
        const file = e.target.files?.[0];
        if (!file) return;
        const fd = new FormData();
        fd.append("kind", input.dataset.uploadKind);
        fd.append("file", file);
        try {
          const res = await api("/api/attachments/upload", { method: "POST", body: fd });
          state.attachments = res.attachments;
          renderAttachments();
          showToast(`Uploaded ${file.name}`);
        } catch (err) {
          showToast(err.message, true);
        } finally {
          e.target.value = "";
        }
      });
    });

    document.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-del-kind]");
      if (!btn) return;
      try {
        const res = await api("/api/attachments/delete", {
          json: { kind: btn.dataset.delKind, filename: btn.dataset.delFile || "" },
        });
        state.attachments = res.attachments;
        renderAttachments();
      } catch (err) {
        showToast(err.message, true);
      }
    });

    // Pool modal
    $("openPoolBtn").addEventListener("click", () => openModal("poolModal"));
    $("poolAddForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        const res = await api("/api/pool/add", {
          json: {
            name: $("poolName").value.trim(),
            email: $("poolEmail").value.trim(),
            password: $("poolPass").value,
            daily_limit: parseInt($("poolLimit").value, 10) || 100,
          },
        });
        state.pool = res.pool || [];
        $("poolAddForm").reset();
        $("poolLimit").value = "100";
        renderPool();
        showToast("Pool account added");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("poolList").addEventListener("change", async (e) => {
      const cb = e.target.closest("[data-pool-toggle]");
      if (!cb) return;
      const res = await api("/api/pool/toggle", {
        json: { id: cb.dataset.poolToggle, enabled: cb.checked },
      });
      state.pool = res.pool || [];
      renderPool();
    });

    $("poolList").addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-pool-del]");
      if (!btn) return;
      const res = await api("/api/pool/delete", { json: { id: btn.dataset.poolDel } });
      state.pool = res.pool || [];
      renderPool();
    });

    // Broadcast controls
    function flashInvalid(el) {
      if (!el) return;
      el.classList.add("field-invalid");
      el.focus();
      setTimeout(() => el.classList.remove("field-invalid"), 2500);
    }

    async function startBroadcast(sendOne) {
      const unsent = (state.queue || []).filter((q) => q.status !== "sent");
      if (!unsent.length) {
        flashInvalid($("quickAddInput"));
        showToast("Queue is empty — add emails or queue leads first", true);
        return;
      }
      const provider = activeProvider();
      const hasPool = (state.pool || []).some((a) => a.is_enabled !== false);
      if (provider === "resend") {
        if (!$("resendKeyInput").value.trim() && !$("smtpPassInput").value.trim()) {
          flashInvalid($("smtpPassInput"));
          showToast("Enter your Resend API Key before sending", true);
          return;
        }
      } else if (!hasPool && (!$("smtpUserInput").value.trim() || !$("smtpPassInput").value.trim())) {
        flashInvalid(!$("smtpUserInput").value.trim() ? $("smtpUserInput") : $("smtpPassInput"));
        showToast("Enter Sender Identity & App Password (or add a Sender Pool account)", true);
        return;
      }
      try {
        await saveAllSettings(true, false, true);
        state.broadcastActive = true;
        const res = await api("/api/broadcast/start", {
          json: { send_one: sendOne, batch_size: parseInt($("batchSizeInput").value, 10) || 0 },
        });
        showToast(res.message || "Sending started");
        await pollBroadcastStatus();
      } catch (err) {
        state.broadcastActive = false;
        showToast(err.message, true);
      }
    }

    $("sendAllBtn").addEventListener("click", () => startBroadcast(false));
    $("sendOneBtn").addEventListener("click", () => startBroadcast(true));
    $("stopBtn").addEventListener("click", async () => {
      const res = await api("/api/broadcast/stop", { json: {} });
      showToast(res.message || "Stopping…");
    });

    // Schedule, Skip Rules & Active Processes
    $("scheduleBroadcastBtn")?.addEventListener("click", async () => {
      const dtVal = $("scheduleAtInput")?.value || "";
      if (!dtVal) {
        showToast("Choose a date and time first", true);
        $("scheduleAtInput")?.focus();
        return;
      }
      try {
        await saveAllSettings(true, false, true);
        const res = await api("/api/broadcast/schedule", {
          json: {
            run_at: dtVal,
            batch_size: parseInt($("batchSizeInput").value, 10) || 0,
          },
        });
        showToast(res.message || "Broadcast scheduled");
        if (res.status) updateBroadcastUI(res.status);
        clearTimeout(state.pollTimer);
        state.pollTimer = setTimeout(pollBroadcastStatus, 3000);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("cancelScheduleBtn")?.addEventListener("click", async () => {
      try {
        const res = await api("/api/broadcast/schedule-cancel", { json: {} });
        if (res.status) updateBroadcastUI(res.status);
        showToast("Scheduled broadcast cancelled");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("openSkipModalBtn")?.addEventListener("click", () => openModal("skipModal"));
    $("saveSkipRulesBtn")?.addEventListener("click", async () => {
      try {
        await saveAllSettings(false, false);
        closeModal("skipModal");
      } catch (err) {
        showToast(err.message, true);
      }
    });
    $("skipFileInput")?.addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const fd = new FormData();
        fd.append("file", file);
        const res = await api("/api/skip-rules/import", { method: "POST", body: fd });
        const tokens = res.entries || [];
        const cur = ($("skipDomainsInput")?.value || "").trim();
        const merged = Array.from(new Set([...(cur ? cur.split(/[\r\n,;]+/).map((s) => s.trim()).filter(Boolean) : []), ...tokens]));
        if ($("skipDomainsInput")) $("skipDomainsInput").value = merged.join("\n");
        showToast(`Loaded ${tokens.length} exclusion entries from ${file.name}`);
      } catch (err) {
        showToast(err.message, true);
      } finally {
        e.target.value = "";
      }
    });

    document.querySelectorAll("[data-fmt-tag]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ta = $("emailBodyInput");
        if (!ta) return;
        const tag = btn.dataset.fmtTag;
        const start = ta.selectionStart ?? ta.value.length;
        const end = ta.selectionEnd ?? ta.value.length;
        const sel = ta.value.slice(start, end) || "text";
        const wrapped = `<${tag}>${sel}</${tag}>`;
        ta.value = ta.value.slice(0, start) + wrapped + ta.value.slice(end);
        ta.focus();
        ta.setSelectionRange(start + tag.length + 2, start + tag.length + 2 + sel.length);
        if ($("htmlBodyCheck") && !$("htmlBodyCheck").checked) {
          $("htmlBodyCheck").checked = true;
          showToast("Formatted HTML enabled");
        }
        scheduleAutosave();
      });
    });

    async function downloadDossiersZip(btn, ids = []) {
      if (!hasLetterProfileReady()) {
        showToast("Complete your profile name and cover letter first", true);
        switchTab("letters");
        return;
      }
      const orig = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Generating ZIP…";
      try {
        const resp = await fetch("/api/letter/export-zip", {
          method: "POST",
          credentials: "same-origin",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            ids,
            filename_pattern: $("zipPatternInput")?.value.trim() || "Bewerbung_{{FIRMA}}",
            letter_only: $("pdfExportModeSelect")?.value === "letter_only",
          }),
        });
        if (!resp.ok) {
          const err = await resp.json().catch(() => ({}));
          throw new Error(err.error || "Failed to generate PDF pack");
        }
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = "ZUGZWANG_Bewerbungen.zip";
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        showToast("Application PDF pack downloaded");
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = orig;
      }
    }

    $("exportBatchZipBtn")?.addEventListener("click", () => {
      const checked = Array.from(document.querySelectorAll(".lead-check:checked")).map((c) => c.value);
      downloadDossiersZip($("exportBatchZipBtn"), checked);
    });
    $("lettersBatchZipBtn")?.addEventListener("click", () => {
      downloadDossiersZip($("lettersBatchZipBtn"), []);
    });

    $("activeJobsBtn")?.addEventListener("click", async () => {
      try {
        const res = await api("/api/jobs");
        renderActiveTasks(res.tasks || []);
        openModal("jobsModal");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("jobsModalList")?.addEventListener("click", async (e) => {
      const btn = e.target.closest("[data-cancel-task]");
      if (!btn) return;
      try {
        const res = await api("/api/tasks/cancel", { json: { id: btn.dataset.cancelTask } });
        renderActiveTasks(res.tasks || []);
        await refreshState();
        showToast("Task stopped");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    // Leads & Inspector
    let leadsDebounce = null;
    $("leadsSearchInput").addEventListener("input", () => {
      clearTimeout(leadsDebounce);
      leadsDebounce = setTimeout(() => loadLeads().catch(() => {}), 220);
    });
    $("leadsSourceFilter").addEventListener("change", () => loadLeads().catch(() => {}));
    $("leadsEmailFilter").addEventListener("change", () => loadLeads().catch(() => {}));

    $("selectAllLeads").addEventListener("change", (e) => {
      document.querySelectorAll(".lead-check").forEach((cb) => { cb.checked = e.target.checked; });
    });

    $("leadsTableBody").addEventListener("click", (e) => {
      if (e.target.type === "checkbox") return;
      if (e.target.closest("details.mob-lead-more") && !e.target.closest(".mob-open-insp")) return;
      const row = e.target.closest("tr[data-lead-id]");
      if (!row) return;
      const found = state.leads.find((l) => l.id === row.dataset.leadId);
      if (found) {
        showLeadInspector(found);
        if (window.innerWidth <= 1080) {
          $("leadInspector")?.scrollIntoView({ behavior: "smooth", block: "start" });
        }
      }
    });

    if ($("mobBackToLeadsBtn")) {
      $("mobBackToLeadsBtn").addEventListener("click", () => {
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }
    if ($("mobJumpMonitorBtn")) {
      $("mobJumpMonitorBtn").addEventListener("click", () => {
        document.querySelector(".monitor-card")?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    if ($("mobJumpPreviewBtn")) {
      $("mobJumpPreviewBtn").addEventListener("click", () => {
        $("paperPreviewWrap")?.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    }
    if ($("queueStatusPill")) {
      $("queueStatusPill").style.cursor = "pointer";
      $("queueStatusPill").addEventListener("click", () => {
        $("workspaceMenuPanel")?.classList.add("hidden");
        $("workspaceMenuBtn")?.setAttribute("aria-expanded", "false");
        switchTab("send");
        setTimeout(() => document.querySelector(".monitor-card")?.scrollIntoView({ behavior: "smooth", block: "start" }), 60);
      });
    }
    if ($("dashSearchList")) {
      $("dashSearchList").addEventListener("click", (e) => {
        const row = e.target.closest("[data-dash-search]");
        if (!row) return;
        const item = (state.dashSearches || [])[parseInt(row.dataset.dashSearch, 10)];
        if (!item) return;
        const src = (item.source || "").toLowerCase().includes("örtliche") ? "dasoertliche" : "jobsuche";
        applySearchModeUI(src);
        const parts = String(item.query || "").split(" · ");
        if ($("searchJobInput")) $("searchJobInput").value = (parts[0] || "").trim();
        if ($("searchCityInput")) $("searchCityInput").value = (parts[1] || "").trim();
        switchTab("search");
        showToast("Search parameters loaded");
      });
    }

    // Progressive-disclosure drawer toggles + Queue/Log view switcher
    const bindToggleDrawer = (btnId, panelId) => {
      const btn = $(btnId);
      const panel = $(panelId);
      if (!btn || !panel) return;
      btn.addEventListener("click", () => {
        const open = panel.classList.contains("hidden");
        panel.classList.toggle("hidden", !open);
        btn.setAttribute("aria-expanded", open ? "true" : "false");
      });
    };
    bindToggleDrawer("toggleAccountPanelBtn", "accountAdvancedBar");
    bindToggleDrawer("toggleComposerMoreBtn", "composerMorePanel");
    bindToggleDrawer("toggleMonitorOptsBtn", "monitorOptionsPanel");
    bindToggleDrawer("toggleLeadsMoreBtn", "leadsMorePanel");

    document.querySelectorAll("[data-mon-pane]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.monPane;
        document.querySelectorAll("[data-mon-pane]").forEach((b) => b.classList.toggle("active", b === btn));
        $("queuePane")?.classList.toggle("hidden", mode !== "queue");
        $("logPane")?.classList.toggle("hidden", mode !== "log");
      });
    });

    document.querySelectorAll("[data-letter-pane]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const mode = btn.dataset.letterPane;
        document.querySelectorAll("[data-letter-pane]").forEach((b) => b.classList.toggle("active", b === btn));
        $("lettersEditorPane")?.classList.toggle("hidden", mode !== "editor");
        $("lettersProfilePane")?.classList.toggle("hidden", mode !== "profile");
      });
    });

    if ($("sendReadinessBar")) {
      $("sendReadinessBar").addEventListener("click", (e) => {
        const pill = e.target.closest("[data-ready-act]");
        if (!pill) return;
        const act = pill.dataset.readyAct;
        if (act === "account") {
          const target = !$("smtpUserInput").value.trim() ? $("smtpUserInput") : $("smtpPassInput");
          target?.focus();
        } else if (act === "queue") {
          const pending = (state.queue || []).filter((i) => i.status === "pending").length;
          if (pending > 0) {
            document.querySelector(".monitor-card")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
          } else {
            switchTab("search");
          }
        } else if (act === "letter") {
          switchTab("letters");
        }
      });
    }

    document.querySelectorAll("[data-copy-el]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const text = $(btn.dataset.copyEl)?.textContent || "";
        if (text && text !== "—") {
          await navigator.clipboard?.writeText(text).catch(() => {});
          showToast("Copied to clipboard");
        }
      });
    });

    $("inspCopyEmailBtn").addEventListener("click", async () => {
      const email = state.selectedLead?.email;
      if (email) {
        await navigator.clipboard?.writeText(email).catch(() => {});
        showToast("Email copied");
      }
    });

    $("inspQueueBtn").addEventListener("click", async () => {
      if (!state.selectedLead) return;
      const email = String(state.selectedLead.email || "").trim().toLowerCase();
      const qst = email ? queueStatusMap().get(email) : "";
      if (qst && qst !== "pending") {
        const res = await api("/api/queue/requeue", { json: { email } });
        state.queue = res.queue || [];
        renderQueue();
        renderLeadsTable();
        showToast(`Re-queued ${state.selectedLead.company_name || email}`);
        return;
      }
      const res = await api("/api/queue/add-leads", { json: { ids: [state.selectedLead.id] } });
      state.queue = res.queue || [];
      renderQueue();
      renderLeadsTable();
      showToast(
        res.added
          ? `Queued ${state.selectedLead.company_name || state.selectedLead.email}`
          : "Already in Send Queue",
      );
    });

    $("inspPdfBtn").addEventListener("click", () => {
      if (!state.selectedLead) return;
      window.open(`/api/letter/preview.pdf?lead_id=${encodeURIComponent(state.selectedLead.id)}`, "_blank");
    });

    $("inspToggleEditBtn").addEventListener("click", () => {
      if (!state.selectedLead) return;
      const form = $("inspEditForm");
      const show = form.classList.contains("hidden");
      form.classList.toggle("hidden", !show);
      if (show) {
        $("inspEditCompany").value = state.selectedLead.company_name || "";
        $("inspEditJob").value = state.selectedLead.job_title || "";
        $("inspEditEmail").value = state.selectedLead.email || "";
        $("inspEditPhone").value = state.selectedLead.phone || "";
        $("inspEditContact").value = state.selectedLead.contact_person || "";
        $("inspEditWebsite").value = state.selectedLead.website || "";
        $("inspEditCity").value = state.selectedLead.city || "";
      }
    });

    $("inspCancelEditBtn").addEventListener("click", () => $("inspEditForm").classList.add("hidden"));

    $("inspEditForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      if (!state.selectedLead) return;
      try {
        const res = await api("/api/leads/update", {
          json: {
            id: state.selectedLead.id,
            company_name: $("inspEditCompany").value,
            job_title: $("inspEditJob").value,
            email: $("inspEditEmail").value,
            phone: $("inspEditPhone").value,
            contact_person: $("inspEditContact").value,
            website: $("inspEditWebsite").value,
            city: $("inspEditCity").value,
          },
        });
        state.selectedLead = res.lead;
        $("inspEditForm").classList.add("hidden");
        await loadLeads();
        showToast("Lead updated");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("inspDeleteBtn").addEventListener("click", async () => {
      if (!state.selectedLead) return;
      await api("/api/leads/delete", { json: { ids: [state.selectedLead.id] } });
      await loadLeads();
      showToast("Lead deleted");
    });

    $("deleteSelectedLeadsBtn").addEventListener("click", async () => {
      const ids = Array.from(document.querySelectorAll(".lead-check:checked")).map((cb) => cb.value);
      if (!ids.length) {
        showToast("Select leads to delete first", true);
        return;
      }
      const res = await api("/api/leads/delete", { json: { ids } });
      await loadLeads();
      showToast(`Deleted ${res.deleted} lead(s)`);
    });

    $("queueAllLeadsBtn").addEventListener("click", async () => {
      const ids = (state.leads || []).filter((l) => l.email).map((l) => l.id);
      if (!ids.length) {
        showToast("No visible leads have an email", true);
        return;
      }
      const res = await api("/api/queue/add-leads", { json: { ids } });
      state.queue = res.queue || [];
      renderQueue();
      renderLeadsTable();
      const already = ids.length - (res.added || 0);
      showToast(
        res.added
          ? (already > 0 ? `Queued ${res.added} new lead(s) (${already} already in queue)` : `Queued ${res.added} lead(s)`)
          : `All ${ids.length} visible lead(s) are already in queue`,
      );
    });

    $("queueSelectedLeadsBtn").addEventListener("click", async () => {
      const ids = Array.from(document.querySelectorAll(".lead-check:checked")).map((cb) => cb.value);
      if (!ids.length) {
        showToast("Select at least one lead first", true);
        return;
      }
      try {
        const res = await api("/api/queue/add-leads", { json: { ids } });
        state.queue = res.queue || [];
        renderQueue();
        renderLeadsTable();
        const already = ids.length - (res.added || 0);
        showToast(
          res.added
            ? (already > 0 ? `Queued ${res.added} lead(s) (${already} already in queue)` : `Queued ${res.added} lead(s)`)
            : `Selected lead(s) already in queue (${state.queue.length} total)`,
        );
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("enrichLeadsBtn").addEventListener("click", async () => {
      const btn = $("enrichLeadsBtn");
      const selectedIds = Array.from(document.querySelectorAll(".lead-check:checked")).map((cb) => cb.value);
      btn.disabled = true;
      btn.textContent = "Crawling…";
      try {
        const res = await api("/api/leads/enrich", { json: { ids: selectedIds.length ? selectedIds : null } });
        await loadLeads();
        showToast(`Checked ${res.checked} site(s), extracted ${res.enriched} new email(s)`);
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "Enrich Emails";
      }
    });

    $("crawlSitesForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const urls = $("crawlUrlsInput").value.trim();
      if (!urls) return;
      const btn = $("runCrawlBtn");
      btn.disabled = true;
      btn.textContent = "Extracting…";
      try {
        const res = await api("/api/crawl-websites", {
          json: { urls, also_queue: $("crawlAutoQueueCheck").checked },
        });
        state.searchRenderLimit = 20;
        state.searchResults = res.leads || [];
        renderSearchResults();
        await refreshState();
        showToast(`Crawled ${res.count} site(s): ${res.found_emails} email(s) found`);
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = "Extract Website Emails";
      }
    });

    $("docOrderList").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-move-doc]");
      if (!btn) return;
      const idx = parseInt(btn.dataset.moveDoc, 10);
      const dir = parseInt(btn.dataset.dir, 10);
      const next = idx + dir;
      const arr = [...(state.docOrder || [])];
      if (next < 0 || next >= arr.length) return;
      [arr[idx], arr[next]] = [arr[next], arr[idx]];
      state.docOrder = arr;
      renderDocOrder();
      scheduleAutosave();
    });

    $("rotationModeSelect").addEventListener("change", scheduleAutosave);
    $("settingsOpenDeliveryBtn").addEventListener("click", () => openModal("deliveryModal"));
    $("settingsOpenPoolBtn").addEventListener("click", () => openModal("poolModal"));
    $("settingsOpenAttachBtn").addEventListener("click", () => openModal("attachmentsModal"));

    $("savePinBtn")?.addEventListener("click", async () => {
      const current_pin = $("secCurrentPinInput")?.value || "";
      const new_pin = $("secNewPinInput")?.value || "";
      try {
        const res = await api("/api/security/pin", {
          json: { action: "set", current_pin, new_pin },
        });
        if ($("secCurrentPinInput")) $("secCurrentPinInput").value = "";
        if ($("secNewPinInput")) $("secNewPinInput").value = "";
        if (res.security) renderSecurityUI(res.security);
        showToast("Workspace PIN updated");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("clearPinBtn")?.addEventListener("click", async () => {
      const current_pin = $("secCurrentPinInput")?.value || "";
      try {
        const res = await api("/api/security/pin", {
          json: { action: "clear", current_pin },
        });
        if ($("secCurrentPinInput")) $("secCurrentPinInput").value = "";
        if (res.security) renderSecurityUI(res.security);
        showToast("Custom PIN removed");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("copyMachineIdBtn")?.addEventListener("click", async () => {
      const mid = $("secMachineId")?.textContent?.trim() || "";
      if (!mid || mid === "—") return;
      await navigator.clipboard?.writeText(mid).catch(() => {});
      showToast(`Copied Machine ID: ${mid}`);
    });

    $("activateLicenseBtn")?.addEventListener("click", async () => {
      const key = $("secLicenseKeyInput")?.value.trim() || "";
      if (!key) {
        showToast("Enter your ZUG2-... license key", true);
        return;
      }
      try {
        const res = await api("/api/security/license", { json: { license_key: key } });
        if ($("secLicenseKeyInput")) $("secLicenseKeyInput").value = "";
        if (res.security) renderSecurityUI(res.security);
        showToast(res.message || "License activated");
      } catch (err) {
        showToast(err.message, true);
      }
    });

    $("clearAllLeadsBtn").addEventListener("click", () => {
      armConfirm($("clearAllLeadsBtn"), "Wipe Leads Database", async () => {
        const res = await api("/api/leads/clear", { json: {} });
        await refreshState();
        await loadLeads().catch(() => {});
        showToast(`Cleared ${res.cleared} lead(s)`);
      });
    });

    $("restoreBackupInput").addEventListener("change", async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      try {
        const text = await file.text();
        const parsed = JSON.parse(text);
        const res = await api("/api/backup/restore", { json: parsed });
        await refreshState();
        showToast(`Restored ${res.leads} leads and ${res.queue} queued items`);
      } catch (err) {
        showToast(err.message || "Invalid backup file", true);
      } finally {
        e.target.value = "";
      }
    });

    const resetManualRows = () => {
      const wrap = $("manualRowsWrap");
      if (!wrap) return;
      const cards = wrap.querySelectorAll("[data-manual-row]");
      cards.forEach((c, idx) => {
        if (idx > 0) c.remove();
        else c.querySelectorAll("input").forEach((inp) => { inp.value = ""; });
      });
    };

    $("openManualLeadBtn").addEventListener("click", () => {
      resetManualRows();
      openModal("manualLeadModal");
    });

    $("addManualRowBtn")?.addEventListener("click", () => {
      const wrap = $("manualRowsWrap");
      const first = wrap?.querySelector("[data-manual-row]");
      if (!wrap || !first) return;
      const clone = first.cloneNode(true);
      clone.querySelectorAll("input").forEach((inp) => {
        inp.value = "";
        inp.removeAttribute("required");
      });
      const removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "btn btn-danger-tint btn-xs";
      removeBtn.style.marginTop = "10px";
      removeBtn.textContent = "Remove row";
      removeBtn.addEventListener("click", () => clone.remove());
      clone.appendChild(removeBtn);
      wrap.appendChild(clone);
    });

    $("manualLeadForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const cards = Array.from(document.querySelectorAll("#manualRowsWrap [data-manual-row]"));
      const rows = cards.map((card) => {
        const row = {};
        card.querySelectorAll("input[name]").forEach((inp) => {
          row[inp.name] = inp.value.trim();
        });
        return row;
      }).filter((r) => r.company_name || r.email);
      const alsoQueue = Boolean(e.target.querySelector('input[name="also_queue"]')?.checked);
      try {
        const res = await api("/api/leads/manual-batch", { json: { rows, also_queue: alsoQueue } });
        resetManualRows();
        closeModal("manualLeadModal");
        await refreshState();
        await loadLeads();
        showToast(`Saved ${res.count || rows.length} company(ies)`);
      } catch (err) {
        showToast(err.message, true);
      }
    });

    // Find & Crawl tab (Jobs + Local Directory switcher)
    document.querySelectorAll("[data-search-mode]").forEach((btn) => {
      btn.addEventListener("click", () => {
        applySearchModeUI(btn.dataset.searchMode);
        scheduleAutosave();
      });
    });

    $("jobSearchForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const mode = document.querySelector("[data-search-mode].active")?.dataset.searchMode || "jobsuche";
      const btn = $("runSearchBtn");
      const origText = btn.textContent;
      btn.disabled = true;
      btn.textContent = "Searching…";
      try {
        const kwVal = $("searchJobInput").value.trim();
        const cityVal = $("searchCityInput").value.trim();
        const radVal = parseInt($("searchRadiusSelect").value, 10) || 25;
        const maxVal = parseInt($("searchMaxInput").value, 10) || 25;
        const meta = SEARCH_MODE_META[mode] || SEARCH_MODE_META.jobsuche;
        let payload;
        if (mode === "multi") {
          const picked = Array.from(document.querySelectorAll(".multi-src-cb:checked")).map((cb) => cb.value);
          payload = {
            sources: picked,
            keyword: kwVal,
            city: cityVal,
            offer_type: $("searchOfferSelect").value,
            radius: radVal,
            max_results: maxVal,
            crawl_websites: true,
            domain_hint: $("searchDomainHintInput")?.value.trim() || "",
          };
        } else if (mode === "jobsuche") {
          const pubDays = parseInt($("searchPublishedSelect")?.value || "0", 10) || 0;
          payload = { job_title: kwVal, city: cityVal, offer_type: $("searchOfferSelect").value, radius: radVal, max_results: maxVal, published_days: pubDays };
        } else {
          payload = { keyword: kwVal, city: cityVal, radius: radVal, max_results: maxVal, crawl_websites: true };
        }
        const res = await api(meta.endpoint, { json: payload });
        state.searchRenderLimit = 20;
        state.searchResults = res.leads || [];
        renderSearchResults();
        await refreshState();
        $("searchResultsWrap")?.scrollIntoView({ behavior: "smooth", block: "nearest" });
        showToast(`Found ${res.count} result(s)`);
      } catch (err) {
        showToast(err.message, true);
      } finally {
        btn.disabled = false;
        btn.textContent = origText;
      }
    });

    $("searchEmailOnlyCheck").addEventListener("change", () => {
      state.searchRenderLimit = 20;
      renderSearchResults();
    });
    if ($("jumpToSendBtn")) {
      $("jumpToSendBtn").addEventListener("click", () => switchTab("send"));
    }

    $("searchResultsList").addEventListener("click", async (e) => {
      const copyEl = e.target.closest("[data-copy-email]");
      if (copyEl) {
        await navigator.clipboard?.writeText(copyEl.dataset.copyEmail).catch(() => {});
        showToast(`Copied ${copyEl.dataset.copyEmail}`);
        return;
      }
      const qBtn = e.target.closest("[data-search-queue]");
      if (qBtn) {
        const qst = qBtn.dataset.qst || "";
        const email = qBtn.dataset.searchEmail || "";
        if (qst && qst !== "pending" && email) {
          const res = await api("/api/queue/requeue", { json: { email } });
          state.queue = res.queue || [];
          renderQueue();
          renderSearchResults();
          showToast(`Re-queued ${email}`);
          return;
        }
        const res = await api("/api/queue/add-leads", { json: { ids: [qBtn.dataset.searchQueue] } });
        state.queue = res.queue || [];
        renderQueue();
        renderSearchResults();
        showToast(res.added ? `Added ${res.added} recipient to queue` : "Already in Send Queue");
        return;
      }
      const enrichBtn = e.target.closest("[data-search-enrich]");
      if (enrichBtn) {
        const lid = enrichBtn.dataset.searchEnrich;
        enrichBtn.disabled = true;
        enrichBtn.textContent = "Crawling…";
        try {
          const res = await api("/api/leads/enrich", { json: { ids: [lid] } });
          if (res.enriched > 0) {
            const leadsRes = await api("/api/leads?email_filter=has&limit=300");
            const updated = (leadsRes.leads || []).find((l) => l.id === lid);
            if (updated) {
              const target = (state.searchResults || []).find((r) => r.id === lid);
              if (target) {
                target.email = updated.email;
                if (updated.contact_person) target.contact_person = updated.contact_person;
              }
            }
            renderSearchResults();
            showToast(`Found email: ${updated?.email || "extracted"}`);
          } else {
            enrichBtn.disabled = false;
            enrichBtn.textContent = "No email found";
            showToast("No contact email found on employer website", true);
          }
        } catch (err) {
          enrichBtn.disabled = false;
          enrichBtn.textContent = "Find Email";
          showToast(err.message, true);
        }
        return;
      }
      const pBtn = e.target.closest("[data-search-pdf]");
      if (pBtn) {
        window.open(`/api/letter/preview.pdf?lead_id=${encodeURIComponent(pBtn.dataset.searchPdf)}`, "_blank");
      }
    });

    $("queueSearchResultsBtn").addEventListener("click", async () => {
      const ids = (state.searchResults || []).filter((r) => r.email && r.id).map((r) => r.id);
      if (!ids.length) {
        showToast("No results had a direct contact email", true);
        return;
      }
      const res = await api("/api/queue/add-leads", { json: { ids } });
      state.queue = res.queue || [];
      renderQueue();
      renderSearchResults();
      const already = ids.length - (res.added || 0);
      showToast(
        res.added
          ? (already > 0 ? `Added ${res.added} recipient(s) (${already} already in queue)` : `Added ${res.added} recipient(s) to queue`)
          : `All ${ids.length} matching email(s) are already in your Send Queue`,
      );
    });
  }

  async function boot() {
    renderWebPricingModal("", "");
    bindEvents();
    try {
      const auth = await api("/api/auth/status");
      applyAuthOverlayMode(Boolean(auth.multiuser), auth.has_accounts !== false);
      state.authRequired = Boolean(auth.auth_required);
      if (auth.auth_required && !auth.authenticated) {
        showAuthOverlay(true);
        return;
      }
      await refreshState();
    } catch (err) {
      showToast(err.message || "Failed to load workspace", true);
    }
  }

  document.addEventListener("DOMContentLoaded", boot);
})();
