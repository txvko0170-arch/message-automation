// Renderer logic: sidebar, page switching, language and Rubika accounts.
(function () {
  const I18N = window.OMNI_I18N;
  const ICONS = window.OMNI_ICONS;
  const APP_VERSION = "0.2.1";
  const LANG_KEY = "omni.language";
  const RUBIKA_ACCOUNTS_KEY = "omni.rubika.accounts";
  const RUBIKA_ACTIVE_KEY = "omni.rubika.active";
  const RUBIKA_URL = "https://web.rubika.ir/";

  const CHANNELS = [
    { id: "rubika", icon: "rubika", textKey: "rubikaPage" },
    { id: "telegram", icon: "telegram", textKey: "telegramPage" },
    { id: "whatsapp", icon: "whatsapp", textKey: "whatsappPage" }
  ];

  const state = {
    view: "rubika",
    language: loadLanguage(),
    rubikaAccounts: [],
    rubikaActiveId: null,
    rubikaStatus: "loading",
    managerOpen: false
  };

  // ---------- Helpers ----------

  function loadLanguage() {
    try {
      const saved = localStorage.getItem(LANG_KEY);
      if (saved === "fa" || saved === "en") return saved;
    } catch (e) {}
    return "fa";
  }

  function saveLanguage() {
    try {
      localStorage.setItem(LANG_KEY, state.language);
    } catch (e) {}
  }

  function loadJson(key, fallback) {
    try {
      const raw = localStorage.getItem(key);
      if (raw) return JSON.parse(raw);
    } catch (e) {}
    return fallback;
  }

  function saveJson(key, value) {
    try {
      localStorage.setItem(key, JSON.stringify(value));
    } catch (e) {}
  }

  function t(key) {
    return I18N[state.language][key] || key;
  }

  function isDesktop() {
    return !!(window.omni && window.omni.isDesktop);
  }

  function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function initialOf(name) {
    const chars = Array.from(String(name || "").trim());
    return chars.length ? chars[0].toUpperCase() : "?";
  }

  // ---------- Rubika accounts ----------

  function makeAccount(name) {
    const id = Date.now().toString(36) + Math.random().toString(36).slice(2, 7);
    return { id: id, name: name, partition: "persist:rubika-" + id };
  }

  function saveActiveAccount() {
    try {
      localStorage.setItem(RUBIKA_ACTIVE_KEY, state.rubikaActiveId || "");
    } catch (e) {}
  }

  function loadRubikaAccounts() {
    let list = loadJson(RUBIKA_ACCOUNTS_KEY, null);
    if (!Array.isArray(list) || !list.length) {
      list = [makeAccount(t("defaultAccountName"))];
      saveJson(RUBIKA_ACCOUNTS_KEY, list);
    }
    list = list.filter(function (a) {
      return a && a.id && a.partition && typeof a.name === "string";
    });
    if (!list.length) {
      list = [makeAccount(t("defaultAccountName"))];
      saveJson(RUBIKA_ACCOUNTS_KEY, list);
    }
    state.rubikaAccounts = list;

    let activeId = null;
    try {
      activeId = localStorage.getItem(RUBIKA_ACTIVE_KEY);
    } catch (e) {}
    if (!list.some(function (a) { return a.id === activeId; })) {
      activeId = list[0].id;
    }
    state.rubikaActiveId = activeId;
    saveActiveAccount();
  }

  function activeRubikaAccount() {
    return (
      state.rubikaAccounts.find(function (a) { return a.id === state.rubikaActiveId; }) ||
      state.rubikaAccounts[0]
    );
  }

  function nextAccountName() {
    return t("accountWord") + " " + (state.rubikaAccounts.length + 1);
  }

  function switchRubikaAccount(id) {
    if (!state.rubikaAccounts.some(function (a) { return a.id === id; })) return;
    if (state.rubikaActiveId === id) return;
    state.rubikaActiveId = id;
    saveActiveAccount();
    state.rubikaStatus = "loading";
    renderContent();
  }

  function addRubikaAccount(rawName) {
    const name = String(rawName || "").trim() || nextAccountName();
    const account = makeAccount(name);
    state.rubikaAccounts.push(account);
    saveJson(RUBIKA_ACCOUNTS_KEY, state.rubikaAccounts);
    state.rubikaActiveId = account.id;
    saveActiveAccount();
    state.rubikaStatus = "loading";
    renderContent();
  }

  function deleteRubikaAccount(id) {
    if (state.rubikaAccounts.length <= 1) return;
    const account = state.rubikaAccounts.find(function (a) { return a.id === id; });
    if (!account) return;
    if (!window.confirm(t("deleteConfirm").replace("{name}", account.name))) return;

    state.rubikaAccounts = state.rubikaAccounts.filter(function (a) { return a.id !== id; });
    saveJson(RUBIKA_ACCOUNTS_KEY, state.rubikaAccounts);

    const wasActive = state.rubikaActiveId === id;
    if (wasActive) {
      state.rubikaActiveId = state.rubikaAccounts[0].id;
      saveActiveAccount();
      state.rubikaStatus = "loading";
    }

    Promise.resolve()
      .then(function () {
        if (window.omni && typeof window.omni.clearPartition === "function") {
          return window.omni.clearPartition(account.partition);
        }
      })
      .catch(function () {})
      .then(function () {
        if (wasActive) {
          renderContent();
        } else {
          refreshAccountManager();
        }
      });
  }

  // ---------- Rendering ----------

  function applyDocumentLanguage() {
    const html = document.documentElement;
    html.lang = state.language;
    html.dir = state.language === "fa" ? "rtl" : "ltr";
    document.title = t("appName");
  }

  function renderSidebar() {
    const top = document.getElementById("channel-buttons");
    top.innerHTML = "";
    CHANNELS.forEach(function (ch) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "nav-btn" + (state.view === ch.id ? " active" : "");
      btn.dataset.view = ch.id;
      btn.title = t(ch.id);
      btn.setAttribute("aria-label", t(ch.id));
      btn.innerHTML =
        `<span class="icon">${ICONS[ch.icon]}</span><span>${t(ch.id)}</span>`;
      btn.addEventListener("click", function () { setView(ch.id); });
      top.appendChild(btn);
    });

    const gearBtn = document.getElementById("settings-btn");
    gearBtn.onclick = function () { setView("settings"); };
    gearBtn.className = "nav-btn gear" + (state.view === "settings" ? " active" : "");
    gearBtn.title = t("settings");
    gearBtn.setAttribute("aria-label", t("settings"));
    gearBtn.innerHTML =
      `<span class="icon">${ICONS.gear}</span><span>${t("settings")}</span>`;
  }

  function renderContent() {
    const content = document.getElementById("content");
    content.classList.toggle("fill", state.view === "rubika");

    if (state.view === "settings") {
      content.innerHTML = renderSettings();
      content.querySelectorAll("[data-lang]").forEach(function (btn) {
        btn.addEventListener("click", function () {
          state.language = btn.dataset.lang;
          saveLanguage();
          renderAll();
        });
      });
      return;
    }

    if (state.view === "rubika") {
      renderRubika();
      return;
    }

    const ch = CHANNELS.find(function (c) { return c.id === state.view; }) || CHANNELS[0];
    content.innerHTML = `
      <div class="page">
        <div class="page-icon">${ICONS[ch.icon]}</div>
        <h2 class="page-title">${t(ch.id)}</h2>
        <p class="page-text">${t(ch.textKey)}</p>
      </div>`;
  }

  function renderSettings() {
    const isFa = state.language === "fa";
    return `
      <div class="settings">
        <h1>${t("settingsTitle")}</h1>
        <p class="subtitle">${t("appName")}</p>

        <div class="card">
          <div>
            <div class="label">${t("language")}</div>
            <div class="hint">${t("languageHint")}</div>
          </div>
          <div class="segmented" role="group" aria-label="${t("language")}">
            <button type="button" data-lang="fa" class="${isFa ? "active" : ""}">${t("persian")}</button>
            <button type="button" data-lang="en" class="${!isFa ? "active" : ""}">${t("english")}</button>
          </div>
        </div>

        <div class="card">
          <div>
            <div class="label">${t("about")}</div>
            <div class="hint">${t("aboutText").replace("{version}", APP_VERSION)}</div>
          </div>
        </div>
      </div>`;
  }

  // ---------- Rubika page ----------

  function statusKey(status) {
    if (status === "loaded") return "statusLoaded";
    if (status === "failed") return "statusFailed";
    return "statusLoading";
  }

  function renderRubika() {
    const content = document.getElementById("content");
    const active = activeRubikaAccount();
    const accounts = state.rubikaAccounts;
    const desktop = isDesktop();

    content.innerHTML = `
      <div class="channel-view">
        <header class="topbar">
          <div class="account-current">
            <span class="account-avatar">${escapeHtml(initialOf(active.name))}</span>
            <div class="account-meta">
              <span class="account-caption">${t("currentAccount")}</span>
              <span class="account-name">${escapeHtml(active.name)}</span>
            </div>
            ${desktop ? `
            <span class="status status-${state.rubikaStatus}" id="rubika-status">
              <span class="status-dot"></span>
              <span class="status-text">${t(statusKey(state.rubikaStatus))}</span>
            </span>
            <button type="button" class="retry-btn" id="rubika-retry"${state.rubikaStatus === "failed" ? "" : " hidden"}>${t("retry")}</button>` : ""}
          </div>
          <div class="topbar-actions">
            <label class="switcher">
              <span class="switcher-label">${t("switchAccount")}</span>
              <select id="account-switcher" aria-label="${t("switchAccount")}">
                ${accounts.map(function (a) {
                  return `<option value="${a.id}"${a.id === active.id ? " selected" : ""}>${escapeHtml(a.name)}</option>`;
                }).join("")}
              </select>
            </label>
            <button type="button" class="topbar-btn${state.managerOpen ? " active" : ""}" id="rubika-manage-btn" title="${t("accountManager")}">
              ${ICONS.gear}<span>${t("accountManager")}</span>
            </button>
          </div>
        </header>
        <div class="channel-body${state.managerOpen ? " manager-open" : ""}">
          <div class="webview-wrap" id="rubika-web"></div>
          <div class="manager-slot" id="rubika-manager-slot">${state.managerOpen ? renderAccountManager() : ""}</div>
        </div>
      </div>`;

    const switcher = content.querySelector("#account-switcher");
    switcher.addEventListener("change", function () { switchRubikaAccount(switcher.value); });

    content.querySelector("#rubika-manage-btn").addEventListener("click", toggleManager);

    const retryBtn = content.querySelector("#rubika-retry");
    if (retryBtn) {
      retryBtn.addEventListener("click", function () {
        state.rubikaStatus = "loading";
        mountRubikaWebview();
      });
    }

    if (state.managerOpen) bindAccountManager();
    mountRubikaWebview();
  }

  function setRubikaStatus(status) {
    state.rubikaStatus = status;
    const el = document.getElementById("rubika-status");
    if (el) {
      el.className = "status status-" + status;
      const txt = el.querySelector(".status-text");
      if (txt) txt.textContent = t(statusKey(status));
    }
    const retry = document.getElementById("rubika-retry");
    if (retry) retry.hidden = status !== "failed";
  }

  function mountRubikaWebview() {
    const wrap = document.getElementById("rubika-web");
    if (!wrap) return;
    wrap.innerHTML = "";
    const account = activeRubikaAccount();

    if (!isDesktop()) {
      wrap.innerHTML = `
        <div class="web-fallback">
          <div class="page-icon">${ICONS.rubika}</div>
          <h3>${t("rubikaLoginTitle")}</h3>
          <p>${t("desktopOnly")}</p>
          <p class="web-fallback-url">${RUBIKA_URL}</p>
        </div>`;
      return;
    }

    let failed = false;
    const wv = document.createElement("webview");
    wv.className = "webview";
    wv.setAttribute("partition", account.partition);
    wv.setAttribute("allowpopups", "");
    wv.setAttribute("useragent", navigator.userAgent.replace(/ Electron\/\S+/, ""));

    wv.addEventListener("did-start-loading", function () {
      failed = false;
      setRubikaStatus("loading");
    });
    wv.addEventListener("did-fail-load", function (e) {
      if (e && (e.isMainFrame === false || e.errorCode === -3)) return;
      failed = true;
      setRubikaStatus("failed");
    });
    wv.addEventListener("did-stop-loading", function () {
      if (!failed) setRubikaStatus("loaded");
    });

    wv.setAttribute("src", RUBIKA_URL);
    wrap.appendChild(wv);
  }

  function renderAccountManager() {
    const active = activeRubikaAccount();
    const accounts = state.rubikaAccounts;
    const onlyOne = accounts.length <= 1;
    return `
      <aside class="manager" aria-label="${t("accountManager")}">
        <div class="manager-head">
          <div>
            <div class="manager-title">${t("accountManager")}</div>
            <div class="manager-sub">${t("accountManagerHint")}</div>
          </div>
          <button type="button" class="icon-btn" id="manager-close" title="${t("close")}" aria-label="${t("close")}">✕</button>
        </div>
        <div class="manager-list">
          ${accounts.map(function (a) {
            const isActive = a.id === active.id;
            return `
            <div class="account-row${isActive ? " active" : ""}" data-account="${a.id}">
              <span class="account-avatar small">${escapeHtml(initialOf(a.name))}</span>
              <div class="account-row-main">
                <div class="account-row-name">${escapeHtml(a.name)}</div>
                ${isActive ? `<div class="account-row-tag">${t("activeAccount")}</div>` : ""}
              </div>
              <button type="button" class="row-btn danger" data-delete="${a.id}"${onlyOne ? " disabled" : ""}>${t("deleteAccount")}</button>
            </div>`;
          }).join("")}
        </div>
        <form class="manager-add" id="add-account-form">
          <input type="text" id="new-account-name" maxlength="40" placeholder="${t("accountNamePlaceholder")}" autocomplete="off" />
          <button type="submit" class="primary-btn">${t("addAccount")}</button>
        </form>
        ${onlyOne ? `<div class="manager-note">${t("lastAccountNote")}</div>` : ""}
      </aside>`;
  }

  function bindAccountManager() {
    const slot = document.getElementById("rubika-manager-slot");
    if (!slot) return;

    const closeBtn = slot.querySelector("#manager-close");
    if (closeBtn) closeBtn.addEventListener("click", toggleManager);

    slot.querySelectorAll("[data-account]").forEach(function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest("[data-delete]")) return;
        if (row.dataset.account !== state.rubikaActiveId) switchRubikaAccount(row.dataset.account);
      });
    });

    slot.querySelectorAll("[data-delete]").forEach(function (btn) {
      btn.addEventListener("click", function () { deleteRubikaAccount(btn.dataset.delete); });
    });

    const form = slot.querySelector("#add-account-form");
    if (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        const input = slot.querySelector("#new-account-name");
        addRubikaAccount(input ? input.value : "");
      });
    }
  }

  function refreshAccountManager() {
    const slot = document.getElementById("rubika-manager-slot");
    if (!slot) return;
    slot.innerHTML = state.managerOpen ? renderAccountManager() : "";
    if (state.managerOpen) bindAccountManager();
  }

  function toggleManager() {
    state.managerOpen = !state.managerOpen;
    const body = document.querySelector(".channel-body");
    const btn = document.getElementById("rubika-manage-btn");
    if (body) body.classList.toggle("manager-open", state.managerOpen);
    if (btn) btn.classList.toggle("active", state.managerOpen);
    refreshAccountManager();
  }

  function renderAll() {
    applyDocumentLanguage();
    renderSidebar();
    renderContent();
  }

  function setView(view) {
    state.view = view;
    if (view !== "rubika") state.managerOpen = false;
    renderSidebar();
    renderContent();
  }

  loadRubikaAccounts();
  renderAll();
})();
