// Renderer logic: sidebar, page switching, language and Rubika accounts.
(function () {
  const I18N = window.OMNI_I18N;
  const ICONS = window.OMNI_ICONS;
  const APP_VERSION = "0.6.0";
  const LANG_KEY = "omni.language";
  const RUBIKA_ACCOUNTS_KEY = "omni.rubika.accounts";
  const RUBIKA_ACTIVE_KEY = "omni.rubika.active";
  const AUTOMATIONS_KEY = "omni.rubika.automations";
  const CONTACT_LISTS_KEY = "omni.rubika.contactLists";
  const CONTACT_CATEGORIES_KEY = "omni.rubika.contactCategories";
  const RUBIKA_URL = "https://web.rubika.ir/";

  const AUTOMATION_ACTIONS = [
    { id: "clickText", params: ["selector"] },
    { id: "wait", params: ["seconds"] }
  ];

  const PARAM_FIELDS = {
    selector: { label: "paramSelector", placeholder: "paramSelectorPlaceholder", type: "text" },
    seconds: { label: "paramSeconds", placeholder: "", type: "number" }
  };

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
    managerOpen: false,
    devOpen: false,
    automationOpen: false,
    editingAutomationId: null,
    automations: [],
    picking: null,
    running: null,
    contactLists: [],
    categories: [],
    contactsOpen: false,
    editingListId: null,
    editingCategoryId: null,
    renamingListId: null,
    renamingCategoryId: null,
    importing: null,
    contactPicker: null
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

  // ---------- Automations ----------

  function makeId(prefix) {
    return prefix + Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
  }

  function loadAutomations() {
    const list = loadJson(AUTOMATIONS_KEY, []);
    const actionIds = AUTOMATION_ACTIONS.map(function (a) { return a.id; });
    state.automations = Array.isArray(list)
      ? list
          .filter(function (a) {
            return a && a.id && typeof a.name === "string" && Array.isArray(a.steps);
          })
          .map(function (a) {
            const steps = a.steps
              .filter(function (s) { return s && s.id; })
              .map(function (s) {
                const action = actionIds.indexOf(s.action) >= 0 ? s.action : actionIds[0];
                const params = defaultParams(action);
                if (action === s.action && s.params && typeof s.params === "object") {
                  Object.keys(params).forEach(function (k) {
                    if (typeof s.params[k] === "string") params[k] = s.params[k];
                  });
                }
                return {
                  id: s.id,
                  name: typeof s.name === "string" ? s.name : "",
                  action: action,
                  params: params
                };
              });
            return { id: a.id, name: a.name, steps: steps };
          })
      : [];
  }

  function saveAutomations() {
    saveJson(AUTOMATIONS_KEY, state.automations);
  }

  function actionMeta(id) {
    return AUTOMATION_ACTIONS.find(function (a) { return a.id === id; }) || AUTOMATION_ACTIONS[0];
  }

  function actionLabelKey(id) {
    return "action" + id.charAt(0).toUpperCase() + id.slice(1);
  }

  function defaultParams(actionId) {
    const params = {};
    actionMeta(actionId).params.forEach(function (key) {
      params[key] = key === "seconds" ? "5" : "";
    });
    return params;
  }

  function currentAutomation() {
    return (
      state.automations.find(function (a) { return a.id === state.editingAutomationId; }) || null
    );
  }

  function createAutomation(rawName) {
    const name = String(rawName || "").trim() || t("automationWord") + " " + (state.automations.length + 1);
    const auto = { id: makeId("a"), name: name, steps: [] };
    state.automations.push(auto);
    saveAutomations();
    state.automationOpen = true;
    state.editingAutomationId = auto.id;
    refreshDevPanel();
  }

  function deleteAutomation(id) {
    const auto = state.automations.find(function (a) { return a.id === id; });
    if (!auto) return;
    if (!window.confirm(t("deleteAutomationConfirm").replace("{name}", auto.name))) return;
    state.automations = state.automations.filter(function (a) { return a.id !== id; });
    if (state.editingAutomationId === id) state.editingAutomationId = null;
    saveAutomations();
    refreshDevPanel();
  }

  function moveStep(auto, index, delta) {
    const target = index + delta;
    if (target < 0 || target >= auto.steps.length) return;
    const tmp = auto.steps[index];
    auto.steps[index] = auto.steps[target];
    auto.steps[target] = tmp;
    saveAutomations();
    refreshDevPanel();
  }

  // ---------- Contact lists ----------

  function normalizeContact(raw) {
    if (!raw || typeof raw !== "object") return null;
    const name = String(raw.name || "").replace(/\s+/g, " ").trim();
    if (!name) return null;
    return {
      id: raw.id ? String(raw.id) : makeId("u"),
      name: name.slice(0, 120),
      username: String(raw.username || "").replace(/^@+/, "").trim().slice(0, 80),
      phone: String(raw.phone || "").trim().slice(0, 40)
    };
  }

  function contactKey(c) {
    return String((c && (c.username || c.phone || c.name)) || "").trim().toLowerCase();
  }

  function contactSubtitle(c) {
    if (c.username) return "@" + c.username;
    if (c.phone) return c.phone;
    return "";
  }

  function loadContactLists() {
    const rawLists = loadJson(CONTACT_LISTS_KEY, []);
    const rawCats = loadJson(CONTACT_CATEGORIES_KEY, []);
    const cats = [];
    const catIds = {};

    (Array.isArray(rawCats) ? rawCats : []).forEach(function (c) {
      if (!c || !c.id || typeof c.name !== "string") return;
      const id = String(c.id);
      if (catIds[id]) return;
      const contacts = Array.isArray(c.contacts) ? c.contacts : [];
      cats.push({ id: id, name: c.name, contacts: contacts.map(normalizeContact).filter(Boolean) });
      catIds[id] = true;
    });

    // v0.5.0 stored categories inside each list. Move them to the global list once.
    let migrated = false;
    const lists = (Array.isArray(rawLists) ? rawLists : [])
      .filter(function (l) { return l && l.id && typeof l.name === "string"; })
      .map(function (l) {
        let ids = [];
        if (Array.isArray(l.categoryIds)) {
          ids = l.categoryIds
            .map(String)
            .filter(function (id, i, arr) { return catIds[id] && arr.indexOf(id) === i; });
        } else if (Array.isArray(l.categories)) {
          migrated = true;
          l.categories.forEach(function (c) {
            if (!c || !c.id || typeof c.name !== "string") return;
            let id = String(c.id);
            if (catIds[id]) id = makeId("c");
            const contacts = Array.isArray(c.contacts) ? c.contacts : [];
            cats.push({ id: id, name: c.name, contacts: contacts.map(normalizeContact).filter(Boolean) });
            catIds[id] = true;
            ids.push(id);
          });
        }
        return { id: String(l.id), name: l.name, categoryIds: ids };
      });

    state.categories = cats;
    state.contactLists = lists;
    if (migrated) saveContactLists();
  }

  function saveContactLists() {
    saveJson(CONTACT_LISTS_KEY, state.contactLists);
    saveJson(CONTACT_CATEGORIES_KEY, state.categories);
  }

  function currentContactList() {
    return (
      state.contactLists.find(function (l) { return l.id === state.editingListId; }) || null
    );
  }

  function categoryById(id) {
    return state.categories.find(function (c) { return c.id === id; }) || null;
  }

  function currentCategory() {
    return categoryById(state.editingCategoryId);
  }

  function listCategories(list) {
    if (!list) return [];
    return list.categoryIds.map(categoryById).filter(Boolean);
  }

  function listContactCount(list) {
    return listCategories(list).reduce(function (sum, c) { return sum + c.contacts.length; }, 0);
  }

  function categoryListCount(catId) {
    return state.contactLists.filter(function (l) { return l.categoryIds.indexOf(catId) !== -1; }).length;
  }

  function createContactList(rawName) {
    const name = String(rawName || "").trim() || t("listWord") + " " + (state.contactLists.length + 1);
    const list = { id: makeId("l"), name: name, categoryIds: [] };
    state.contactLists.push(list);
    saveContactLists();
    state.contactsOpen = true;
    state.editingListId = list.id;
    state.editingCategoryId = null;
    state.renamingListId = null;
    state.renamingCategoryId = null;
    state.contactPicker = null;
    refreshDevPanel();
  }

  function renameContactList(id, rawName) {
    const list = state.contactLists.find(function (l) { return l.id === id; });
    if (!list) return;
    const name = String(rawName || "").trim();
    if (name) list.name = name.slice(0, 60);
    saveContactLists();
    refreshDevPanel();
  }

  function deleteContactList(id) {
    const list = state.contactLists.find(function (l) { return l.id === id; });
    if (!list) return;
    if (!window.confirm(t("deleteListConfirm").replace("{name}", list.name))) return;
    state.contactLists = state.contactLists.filter(function (l) { return l.id !== id; });
    if (state.editingListId === id) {
      state.editingListId = null;
      state.editingCategoryId = null;
      state.contactPicker = null;
    }
    if (state.renamingListId === id) state.renamingListId = null;
    saveContactLists();
    refreshDevPanel();
  }

  function createCategory(rawName, addToList) {
    const name = String(rawName || "").trim() || t("categoryWord") + " " + (state.categories.length + 1);
    const cat = { id: makeId("c"), name: name, contacts: [] };
    state.categories.push(cat);
    const list = currentContactList();
    if (addToList && list && list.categoryIds.indexOf(cat.id) === -1) {
      list.categoryIds.push(cat.id);
    }
    saveContactLists();
    refreshDevPanel();
  }

  function renameCategory(catId, rawName) {
    const cat = categoryById(catId);
    if (!cat) return;
    const name = String(rawName || "").trim();
    if (name) cat.name = name.slice(0, 60);
    saveContactLists();
    refreshDevPanel();
  }

  function addCategoryToList(list, catId) {
    if (!list || !categoryById(catId)) return;
    if (list.categoryIds.indexOf(catId) !== -1) return;
    list.categoryIds.push(catId);
    saveContactLists();
    refreshDevPanel();
  }

  function removeCategoryFromList(list, catId) {
    if (!list) return;
    list.categoryIds = list.categoryIds.filter(function (id) { return id !== catId; });
    if (state.editingCategoryId === catId) {
      state.editingCategoryId = null;
      state.contactPicker = null;
    }
    saveContactLists();
    refreshDevPanel();
  }

  function deleteCategory(catId) {
    const cat = categoryById(catId);
    if (!cat) return;
    if (!window.confirm(t("deleteCategoryConfirm").replace("{name}", cat.name))) return;
    state.categories = state.categories.filter(function (c) { return c.id !== catId; });
    state.contactLists.forEach(function (l) {
      l.categoryIds = l.categoryIds.filter(function (id) { return id !== catId; });
    });
    if (state.editingCategoryId === catId) {
      state.editingCategoryId = null;
      state.contactPicker = null;
    }
    if (state.renamingCategoryId === catId) state.renamingCategoryId = null;
    saveContactLists();
    refreshDevPanel();
  }

  function categoryHasContact(cat, contact) {
    const key = contactKey(contact);
    return cat.contacts.some(function (c) { return contactKey(c) === key; });
  }

  function addContactsToCategory(cat, rawList) {
    const existing = {};
    cat.contacts.forEach(function (c) { existing[contactKey(c)] = true; });
    let added = 0;
    (rawList || []).forEach(function (raw) {
      const contact = normalizeContact(raw);
      if (!contact) return;
      const key = contactKey(contact);
      if (!key || existing[key]) return;
      existing[key] = true;
      cat.contacts.push(contact);
      added++;
    });
    if (added) saveContactLists();
    return added;
  }

  function deleteContact(cat, contactId) {
    if (!cat) return;
    cat.contacts = cat.contacts.filter(function (c) { return c.id !== contactId; });
    saveContactLists();
    refreshDevPanel();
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

    // A full re-render removes the webview and the pick bars.
    state.picking = null;
    state.running = null;
    state.importing = null;
    state.contactPicker = null;
    hideRunBar();
    hideImportBar();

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
            <button type="button" class="topbar-btn icon-only${state.devOpen ? " active" : ""}" id="rubika-dev-btn" title="${t("developerMode")}" aria-label="${t("developerMode")}">
              ${ICONS.dev}
            </button>
          </div>
        </header>
        <div class="channel-body${state.managerOpen ? " manager-open" : ""}${state.devOpen ? " dev-open" : ""}">
          <div class="webview-wrap" id="rubika-web"></div>
          <div class="dev-area" id="rubika-dev">${state.devOpen ? renderDevPanel() : ""}</div>
          <div class="manager-slot" id="rubika-manager-slot">${state.managerOpen ? renderAccountManager() : ""}</div>
        </div>
      </div>`;

    const switcher = content.querySelector("#account-switcher");
    switcher.addEventListener("change", function () { switchRubikaAccount(switcher.value); });

    content.querySelector("#rubika-manage-btn").addEventListener("click", toggleManager);
    content.querySelector("#rubika-dev-btn").addEventListener("click", function () { setDevOpen(!state.devOpen); });

    const retryBtn = content.querySelector("#rubika-retry");
    if (retryBtn) {
      retryBtn.addEventListener("click", function () {
        state.rubikaStatus = "loading";
        mountRubikaWebview();
      });
    }

    if (state.managerOpen) bindAccountManager();
    if (state.devOpen) bindDevPanel();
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
    if (state.picking) cancelPicking();
    state.managerOpen = !state.managerOpen;
    if (state.managerOpen) {
      state.devOpen = false;
      state.automationOpen = false;
      state.editingAutomationId = null;
      state.contactsOpen = false;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.renamingListId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
      if (state.importing) cancelContactImport();
      const devBtn = document.getElementById("rubika-dev-btn");
      if (devBtn) devBtn.classList.remove("active");
      refreshDevPanel();
    }
    const body = document.querySelector(".channel-body");
    const btn = document.getElementById("rubika-manage-btn");
    if (body) {
      body.classList.toggle("manager-open", state.managerOpen);
      if (state.managerOpen) body.classList.remove("dev-open");
    }
    if (btn) btn.classList.toggle("active", state.managerOpen);
    refreshAccountManager();
  }

  // ---------- Developer mode / automation mode ----------

  function setDevOpen(open) {
    if (state.picking) cancelPicking();
    state.devOpen = open;
    if (!open) {
      state.automationOpen = false;
      state.editingAutomationId = null;
      state.contactsOpen = false;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.renamingListId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
      if (state.importing) cancelContactImport();
    } else {
      state.managerOpen = false;
      const managerBtn = document.getElementById("rubika-manage-btn");
      if (managerBtn) managerBtn.classList.remove("active");
      refreshAccountManager();
    }
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.toggle("dev-open", state.devOpen);
      if (state.devOpen) body.classList.remove("manager-open");
    }
    const btn = document.getElementById("rubika-dev-btn");
    if (btn) btn.classList.toggle("active", state.devOpen);
    refreshDevPanel();
  }

  function renderDevPanel() {
    if (!state.devOpen) return "";
    if (state.contactsOpen) {
      if (state.editingCategoryId) return renderCategoryView();
      if (state.editingListId) return renderListView();
      return renderContactsLists();
    }
    const auto = currentAutomation();
    if (state.automationOpen && auto) return renderAutomationEditor(auto);
    if (state.automationOpen) return renderAutomationList();
    return renderDevHome();
  }

  function renderDevHome() {
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${t("developerMode")}</div>
            <div class="manager-sub">${t("developerModeHint")}</div>
          </div>
          <button type="button" class="icon-btn" id="dev-close" title="${t("close")}" aria-label="${t("close")}">✕</button>
        </div>
        <div class="dev-section">
          <span class="dev-section-icon">${ICONS.dev}</span>
          <div class="dev-section-main">
            <div class="label">${t("automationMode")}</div>
            <div class="hint">${t("automationModeHint")}</div>
          </div>
          <button type="button" class="primary-btn" id="enter-automation">${t("enterAutomation")}</button>
        </div>
        <div class="dev-section">
          <span class="dev-section-icon">${ICONS.contacts}</span>
          <div class="dev-section-main">
            <div class="label">${t("contactsList")}</div>
            <div class="hint">${t("contactsModeHint")}</div>
          </div>
          <button type="button" class="primary-btn" id="enter-contacts">${t("enterContacts")}</button>
        </div>
      </div>`;
  }

  function renderRenameForm(kind, id, name) {
    return `
      <form class="auto-create rename-form" data-rename-form="${kind}" data-rename-id="${id}">
        <input type="text" data-rename-input maxlength="60" value="${escapeHtml(name)}" autocomplete="off" />
        <button type="submit" class="primary-btn">${t("save")}</button>
        <button type="button" class="row-btn" data-rename-cancel>${t("cancel")}</button>
      </form>`;
  }

  function renderContactsLists() {
    const lists = state.contactLists;
    const cats = state.categories;
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${t("contactsList")}</div>
            <div class="manager-sub">${t("contactsModeHint")}</div>
          </div>
          <button type="button" class="row-btn" id="contacts-back-dev">${t("back")}</button>
        </div>
        <div class="contacts-subhead"><div class="label">${t("listsTitle")}</div></div>
        <form class="auto-create" id="new-contact-list-form">
          <input type="text" id="new-contact-list-name" maxlength="60" placeholder="${t("listNamePlaceholder")}" autocomplete="off" />
          <button type="submit" class="primary-btn">+ ${t("newList")}</button>
        </form>
        ${lists.length === 0
          ? `<div class="auto-empty">${t("noLists")}</div>`
          : `<div class="auto-list">
              ${lists.map(function (l) {
                if (state.renamingListId === l.id) return renderRenameForm("list", l.id, l.name);
                return `
                <div class="automation-row" data-open-list="${l.id}" role="button" tabindex="0">
                  <span class="automation-icon">${ICONS.contacts}</span>
                  <div class="account-row-main">
                    <div class="account-row-name">${escapeHtml(l.name)}</div>
                    <div class="account-row-tag">${t("categoryCount").replace("{count}", l.categoryIds.length)} · ${t("contactCount").replace("{count}", listContactCount(l))}</div>
                  </div>
                  <button type="button" class="row-btn" data-rename-list="${l.id}">${t("rename")}</button>
                  <button type="button" class="row-btn danger" data-delete-list="${l.id}">${t("deleteAccount")}</button>
                </div>`;
              }).join("")}
            </div>`}
        <div class="contacts-subhead">
          <div class="label">${t("categoriesTitle")}</div>
          <div class="hint">${t("categoriesHint")}</div>
        </div>
        <form class="auto-create" id="new-category-form">
          <input type="text" id="new-category-name" maxlength="60" placeholder="${t("categoryNamePlaceholder")}" autocomplete="off" />
          <button type="submit" class="primary-btn">+ ${t("newCategory")}</button>
        </form>
        ${cats.length === 0
          ? `<div class="auto-empty">${t("noCategoriesHome")}</div>`
          : `<div class="auto-list">
              ${cats.map(function (c) {
                if (state.renamingCategoryId === c.id) return renderRenameForm("category", c.id, c.name);
                return `
                <div class="automation-row" data-open-category="${c.id}" role="button" tabindex="0">
                  <span class="automation-icon">${ICONS.folder}</span>
                  <div class="account-row-main">
                    <div class="account-row-name">${escapeHtml(c.name)}</div>
                    <div class="account-row-tag">${t("contactCount").replace("{count}", c.contacts.length)} · ${t("categoryListCount").replace("{count}", categoryListCount(c.id))}</div>
                  </div>
                  <button type="button" class="row-btn" data-rename-category="${c.id}">${t("rename")}</button>
                  <button type="button" class="row-btn danger" data-delete-category="${c.id}">${t("deleteAccount")}</button>
                </div>`;
              }).join("")}
            </div>`}
      </div>`;
  }

  function renderListView() {
    const list = currentContactList();
    if (!list) return renderContactsLists();
    const cats = listCategories(list);
    const available = state.categories.filter(function (c) { return list.categoryIds.indexOf(c.id) === -1; });
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${escapeHtml(list.name)}</div>
            <div class="manager-sub">${t("categoryCount").replace("{count}", cats.length)} · ${t("contactCount").replace("{count}", listContactCount(list))} · ${t("autoSaved")}</div>
          </div>
          <div class="dev-head-actions">
            <button type="button" class="row-btn" data-rename-list="${list.id}">${t("rename")}</button>
            <button type="button" class="row-btn" id="list-back-lists">${t("back")}</button>
          </div>
        </div>
        ${state.renamingListId === list.id ? renderRenameForm("list", list.id, list.name) : ""}
        <div class="contacts-subhead"><div class="label">${t("newCategory")}</div></div>
        <form class="auto-create" id="new-list-category-form">
          <input type="text" id="new-list-category-name" maxlength="60" placeholder="${t("categoryNamePlaceholder")}" autocomplete="off" />
          <button type="submit" class="primary-btn">+ ${t("newCategory")}</button>
        </form>
        ${available.length ? `
        <form class="auto-create" id="add-category-form">
          <select id="add-category-select" aria-label="${t("addExistingCategory")}">
            <option value="">${t("chooseCategory")}</option>
            ${available.map(function (c) {
              return `<option value="${c.id}">${escapeHtml(c.name)}</option>`;
            }).join("")}
          </select>
          <button type="submit" class="primary-btn">${t("addToThisList")}</button>
        </form>` : ""}
        ${cats.length === 0
          ? `<div class="auto-empty">${t("noCategories")}</div>`
          : `<div class="auto-list">
              ${cats.map(function (c) {
                if (state.renamingCategoryId === c.id) return renderRenameForm("category", c.id, c.name);
                return `
                <div class="automation-row" data-open-category="${c.id}" role="button" tabindex="0">
                  <span class="automation-icon">${ICONS.folder}</span>
                  <div class="account-row-main">
                    <div class="account-row-name">${escapeHtml(c.name)}</div>
                    <div class="account-row-tag">${t("contactCount").replace("{count}", c.contacts.length)}</div>
                  </div>
                  <button type="button" class="row-btn" data-rename-category="${c.id}">${t("rename")}</button>
                  <button type="button" class="row-btn danger" data-remove-category="${c.id}">${t("removeFromList")}</button>
                </div>`;
              }).join("")}
            </div>`}
      </div>`;
  }

  function renderCategoryView() {
    const list = currentContactList();
    const cat = currentCategory();
    if (!cat) return list ? renderListView() : renderContactsLists();
    const picker = state.contactPicker && state.contactPicker.categoryId === cat.id ? state.contactPicker : null;
    if (picker) return renderContactPicker(cat, picker);
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${escapeHtml(cat.name)}</div>
            <div class="manager-sub">${list ? escapeHtml(list.name) + " · " : ""}${t("contactCount").replace("{count}", cat.contacts.length)} · ${t("autoSaved")}</div>
          </div>
          <div class="dev-head-actions">
            <button type="button" class="row-btn" data-rename-category="${cat.id}">${t("rename")}</button>
            <button type="button" class="primary-btn" id="import-contacts-btn">${t("importFromRubika")}</button>
            <button type="button" class="row-btn" id="category-back-list">${t("back")}</button>
          </div>
        </div>
        ${state.renamingCategoryId === cat.id ? renderRenameForm("category", cat.id, cat.name) : ""}
        ${cat.contacts.length === 0
          ? `<div class="auto-empty">${t("noContacts")}</div>`
          : `<div class="auto-list">
              ${cat.contacts.map(function (c) {
                const sub = contactSubtitle(c);
                return `
                <div class="contact-row">
                  <span class="account-avatar small">${escapeHtml(initialOf(c.name))}</span>
                  <div class="account-row-main">
                    <div class="account-row-name">${escapeHtml(c.name)}</div>
                    ${sub ? `<div class="account-row-tag">${escapeHtml(sub)}</div>` : ""}
                  </div>
                  <button type="button" class="row-btn danger" data-delete-contact="${c.id}">${t("deleteAccount")}</button>
                </div>`;
              }).join("")}
            </div>`}
      </div>`;
  }

  function renderContactPicker(cat, picker) {
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${t("importSelectTitle")}</div>
            <div class="manager-sub">${escapeHtml(cat.name)} · ${t("contactCount").replace("{count}", picker.contacts.length)}</div>
          </div>
          <button type="button" class="row-btn" id="contact-pick-cancel">${t("cancel")}</button>
        </div>
        <div class="contact-pick-tools">
          <input type="search" id="contact-pick-search" placeholder="${t("importSearchPlaceholder")}" autocomplete="off" />
          <button type="button" class="row-btn" id="contact-pick-all">${t("importSelectAll")}</button>
          <button type="button" class="row-btn" id="contact-pick-none">${t("importClearAll")}</button>
        </div>
        <div class="auto-list" id="contact-pick-list">
          ${picker.contacts.map(function (c, i) {
            const already = categoryHasContact(cat, c);
            const sub = contactSubtitle(c);
            const searchText = (c.name + " " + (c.username || "") + " " + (c.phone || "")).toLowerCase();
            return `
            <label class="contact-pick-row${already ? " already" : ""}" data-pick-row data-search="${escapeHtml(searchText)}">
              <input type="checkbox" data-contact-pick="${i}"${already ? " disabled" : ""} />
              <span class="account-avatar small">${escapeHtml(initialOf(c.name))}</span>
              <span class="contact-pick-main">
                <span class="account-row-name">${escapeHtml(c.name)}</span>
                ${sub ? `<span class="account-row-tag">${escapeHtml(sub)}</span>` : ""}
              </span>
              ${already ? `<span class="picked-note">${t("importAlready")}</span>` : ""}
            </label>`;
          }).join("")}
        </div>
        <div class="auto-empty" id="contact-pick-empty" hidden>${t("noContactResults")}</div>
        <button type="button" class="primary-btn import-add-btn" id="contact-pick-add" disabled>${t("importAddSelected").replace("{count}", 0)}</button>
      </div>`;
  }

  function renderAutomationList() {
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${t("automationTitle")}</div>
            <div class="manager-sub">${t("automationModeHint")}</div>
          </div>
          <button type="button" class="row-btn" id="automation-back-dev">${t("back")}</button>
        </div>
        <form class="auto-create" id="new-automation-form">
          <input type="text" id="new-automation-name" maxlength="60" placeholder="${t("automationNamePlaceholder")}" autocomplete="off" />
          <button type="submit" class="primary-btn">+ ${t("newAutomation")}</button>
        </form>
        ${state.automations.length === 0
          ? `<div class="auto-empty">${t("noAutomations")}</div>`
          : `<div class="auto-list">
              ${state.automations.map(function (a) {
                return `
                <div class="automation-row" data-open-automation="${a.id}" role="button" tabindex="0">
                  <span class="automation-icon">${ICONS.dev}</span>
                  <div class="account-row-main">
                    <div class="account-row-name">${escapeHtml(a.name)}</div>
                    <div class="account-row-tag">${t("stepCount").replace("{count}", a.steps.length)}</div>
                  </div>
                  <button type="button" class="play-btn" data-run-automation="${a.id}" title="${t("runAutomation")}" aria-label="${t("runAutomation")}">${ICONS.play}<span>${t("runAutomation")}</span></button>
                  <button type="button" class="row-btn danger" data-delete-automation="${a.id}">${t("deleteAccount")}</button>
                </div>`;
              }).join("")}
            </div>`}
      </div>`;
  }

  function renderStepFields(step) {
    return actionMeta(step.action).params.map(function (key) {
      const field = PARAM_FIELDS[key];
      const value = escapeHtml(step.params[key] || "");
      if (key === "selector") {
        const note = step.params.label
          ? `<span class="picked-note">${t("pickedElement").replace("{text}", escapeHtml(step.params.label))}</span>`
          : `<span class="picked-note muted">${t("pickEmptyHint")}</span>`;
        return `
          <div class="field">
            <span>${t(field.label)}</span>
            <div class="pick-row">
              <input type="text" data-param="selector" value="${value}" placeholder="${t(field.placeholder)}" dir="ltr" spellcheck="false" />
              <button type="button" class="pick-btn" data-pick-step title="${t("pickElement")}" aria-label="${t("pickElement")}">${ICONS.pick}<span>${t("pickElement")}</span></button>
            </div>
            ${note}
          </div>`;
      }
      if (field.type === "textarea") {
        return `<label class="field"><span>${t(field.label)}</span><textarea rows="2" data-param="${key}" placeholder="${t(field.placeholder)}">${value}</textarea></label>`;
      }
      return `<label class="field"><span>${t(field.label)}</span><input type="${field.type}"${field.type === "number" ? ' min="1"' : ""} data-param="${key}" value="${value}" placeholder="${field.placeholder ? t(field.placeholder) : ""}" /></label>`;
    }).join("");
  }

  function renderStepCard(step, index, total) {
    return `
      <div class="flow-connector"></div>
      <div class="step-card" data-step="${step.id}">
        <div class="step-head">
          <span class="step-badge">${index + 1}</span>
          <select class="step-action-select" data-step-action aria-label="${t("action")}">
            ${AUTOMATION_ACTIONS.map(function (a) {
              return `<option value="${a.id}"${a.id === step.action ? " selected" : ""}>${t(actionLabelKey(a.id))}</option>`;
            }).join("")}
          </select>
          <div class="step-tools">
            <button type="button" class="mini-btn" data-step-up title="${t("moveUp")}" aria-label="${t("moveUp")}"${index === 0 ? " disabled" : ""}>↑</button>
            <button type="button" class="mini-btn" data-step-down title="${t("moveDown")}" aria-label="${t("moveDown")}"${index === total - 1 ? " disabled" : ""}>↓</button>
            <button type="button" class="mini-btn danger" data-step-delete title="${t("deleteStep")}" aria-label="${t("deleteStep")}">✕</button>
          </div>
        </div>
        <div class="step-params">
          <label class="field"><span>${t("stepName")}</span><input type="text" data-step-name value="${escapeHtml(step.name || "")}" placeholder="${t("stepNamePlaceholder")}" maxlength="60" autocomplete="off" /></label>
          ${renderStepFields(step)}
        </div>
      </div>`;
  }

  function renderAutomationEditor(auto) {
    return `
      <div class="dev-wrap">
        <div class="dev-head">
          <div>
            <div class="manager-title">${escapeHtml(auto.name)}</div>
            <div class="manager-sub">${t("stepCount").replace("{count}", auto.steps.length)} · ${t("autoSaved")}</div>
          </div>
          <div class="dev-head-actions">
            <button type="button" class="play-btn" id="run-automation-btn" title="${t("runAutomation")}" aria-label="${t("runAutomation")}">${ICONS.play}<span>${t("runAutomation")}</span></button>
            <button type="button" class="row-btn" id="automation-back-list">${t("back")}</button>
          </div>
        </div>
        <div class="flow">
          <div class="flow-node"><span class="flow-dot"></span>${t("start")}</div>
          ${auto.steps.map(function (s, i) { return renderStepCard(s, i, auto.steps.length); }).join("")}
          <div class="flow-connector"></div>
          ${auto.steps.length === 0 ? `<div class="flow-empty">${t("noSteps")}</div>` : ""}
          <button type="button" class="add-step-btn" id="add-step-btn">+ ${t("addStep")}</button>
        </div>
      </div>`;
  }

  function refreshDevPanel() {
    const dev = document.getElementById("rubika-dev");
    if (!dev) return;
    dev.innerHTML = renderDevPanel();
    if (state.devOpen) bindDevPanel();
  }

  function bindDevPanel() {
    const dev = document.getElementById("rubika-dev");
    if (!dev) return;

    const closeBtn = dev.querySelector("#dev-close");
    if (closeBtn) closeBtn.addEventListener("click", function () { setDevOpen(false); });

    const enterBtn = dev.querySelector("#enter-automation");
    if (enterBtn) enterBtn.addEventListener("click", function () {
      state.automationOpen = true;
      state.contactsOpen = false;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.contactPicker = null;
      refreshDevPanel();
    });

    const enterContacts = dev.querySelector("#enter-contacts");
    if (enterContacts) enterContacts.addEventListener("click", function () {
      state.contactsOpen = true;
      state.automationOpen = false;
      state.editingAutomationId = null;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.contactPicker = null;
      refreshDevPanel();
    });

    const backDev = dev.querySelector("#automation-back-dev");
    if (backDev) backDev.addEventListener("click", function () {
      state.automationOpen = false;
      state.editingAutomationId = null;
      refreshDevPanel();
    });

    const backList = dev.querySelector("#automation-back-list");
    if (backList) backList.addEventListener("click", function () {
      state.editingAutomationId = null;
      refreshDevPanel();
    });

    const form = dev.querySelector("#new-automation-form");
    if (form) form.addEventListener("submit", function (e) {
      e.preventDefault();
      const input = dev.querySelector("#new-automation-name");
      createAutomation(input ? input.value : "");
    });

    dev.querySelectorAll("[data-open-automation]").forEach(function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest("[data-delete-automation]") || e.target.closest("[data-run-automation]")) return;
        state.editingAutomationId = row.dataset.openAutomation;
        refreshDevPanel();
      });
    });

    dev.querySelectorAll("[data-delete-automation]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        deleteAutomation(btn.dataset.deleteAutomation);
      });
    });

    dev.querySelectorAll("[data-run-automation]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        const auto = state.automations.find(function (a) { return a.id === btn.dataset.runAutomation; });
        if (auto) runAutomation(auto);
      });
    });

    if (state.editingAutomationId) bindAutomationEditor(dev);
    if (state.contactsOpen) bindContactsPanel(dev);
  }

  function updatePickCount(dev, picker) {
    const count = picker.contacts.filter(function (_c, i) { return picker.selected[i]; }).length;
    const btn = dev.querySelector("#contact-pick-add");
    if (!btn) return;
    btn.textContent = t("importAddSelected").replace("{count}", count);
    btn.disabled = count === 0;
  }

  function bindContactsPanel(dev) {
    const backDev = dev.querySelector("#contacts-back-dev");
    if (backDev) backDev.addEventListener("click", function () {
      state.contactsOpen = false;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.renamingListId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
      refreshDevPanel();
    });

    const listForm = dev.querySelector("#new-contact-list-form");
    if (listForm) listForm.addEventListener("submit", function (e) {
      e.preventDefault();
      const input = dev.querySelector("#new-contact-list-name");
      createContactList(input ? input.value : "");
    });

    dev.querySelectorAll("[data-open-list]").forEach(function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest("button")) return;
        state.editingListId = row.dataset.openList;
        state.editingCategoryId = null;
        state.renamingListId = null;
        state.renamingCategoryId = null;
        state.contactPicker = null;
        refreshDevPanel();
      });
    });

    dev.querySelectorAll("[data-rename-list]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        state.renamingListId = btn.dataset.renameList;
        state.renamingCategoryId = null;
        refreshDevPanel();
      });
    });

    dev.querySelectorAll("[data-delete-list]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        deleteContactList(btn.dataset.deleteList);
      });
    });

    const backLists = dev.querySelector("#list-back-lists");
    if (backLists) backLists.addEventListener("click", function () {
      state.editingListId = null;
      state.editingCategoryId = null;
      state.renamingListId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
      refreshDevPanel();
    });

    const catForm = dev.querySelector("#new-category-form");
    if (catForm) catForm.addEventListener("submit", function (e) {
      e.preventDefault();
      const input = dev.querySelector("#new-category-name");
      createCategory(input ? input.value : "", false);
    });

    const listCatForm = dev.querySelector("#new-list-category-form");
    if (listCatForm) listCatForm.addEventListener("submit", function (e) {
      e.preventDefault();
      const input = dev.querySelector("#new-list-category-name");
      createCategory(input ? input.value : "", true);
    });

    const addCatForm = dev.querySelector("#add-category-form");
    if (addCatForm) addCatForm.addEventListener("submit", function (e) {
      e.preventDefault();
      const sel = dev.querySelector("#add-category-select");
      if (sel && sel.value) addCategoryToList(currentContactList(), sel.value);
    });

    dev.querySelectorAll("[data-open-category]").forEach(function (row) {
      row.addEventListener("click", function (e) {
        if (e.target.closest("button")) return;
        state.editingCategoryId = row.dataset.openCategory;
        state.renamingCategoryId = null;
        state.contactPicker = null;
        refreshDevPanel();
      });
    });

    dev.querySelectorAll("[data-rename-category]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        state.renamingCategoryId = btn.dataset.renameCategory;
        state.renamingListId = null;
        refreshDevPanel();
      });
    });

    dev.querySelectorAll("[data-remove-category]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        removeCategoryFromList(currentContactList(), btn.dataset.removeCategory);
      });
    });

    dev.querySelectorAll("[data-delete-category]").forEach(function (btn) {
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        deleteCategory(btn.dataset.deleteCategory);
      });
    });

    dev.querySelectorAll("[data-rename-form]").forEach(function (form) {
      form.addEventListener("submit", function (e) {
        e.preventDefault();
        const input = form.querySelector("[data-rename-input]");
        const value = input ? input.value : "";
        const id = form.dataset.renameId;
        if (form.dataset.renameForm === "list") {
          state.renamingListId = null;
          renameContactList(id, value);
        } else {
          state.renamingCategoryId = null;
          renameCategory(id, value);
        }
      });
    });

    dev.querySelectorAll("[data-rename-cancel]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        state.renamingListId = null;
        state.renamingCategoryId = null;
        refreshDevPanel();
      });
    });

    const backList = dev.querySelector("#category-back-list");
    if (backList) backList.addEventListener("click", function () {
      state.editingCategoryId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
      refreshDevPanel();
    });

    const importBtn = dev.querySelector("#import-contacts-btn");
    if (importBtn) importBtn.addEventListener("click", startContactImport);

    dev.querySelectorAll("[data-delete-contact]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        deleteContact(currentCategory(), btn.dataset.deleteContact);
      });
    });

    const picker = state.contactPicker;
    if (!picker) return;

    const cancel = dev.querySelector("#contact-pick-cancel");
    if (cancel) cancel.addEventListener("click", function () {
      state.contactPicker = null;
      refreshDevPanel();
    });

    const search = dev.querySelector("#contact-pick-search");
    if (search) search.addEventListener("input", function () {
      const q = String(search.value || "").trim().toLowerCase();
      let visible = 0;
      dev.querySelectorAll("[data-pick-row]").forEach(function (row) {
        const hide = !!q && row.dataset.search.indexOf(q) === -1;
        row.hidden = hide;
        if (!hide) visible++;
      });
      const empty = dev.querySelector("#contact-pick-empty");
      if (empty) empty.hidden = visible !== 0;
    });

    const setAll = function (checked) {
      dev.querySelectorAll("[data-contact-pick]").forEach(function (box) {
        if (box.disabled) return;
        box.checked = checked;
        picker.selected[box.dataset.contactPick] = checked;
      });
      updatePickCount(dev, picker);
    };
    const allBtn = dev.querySelector("#contact-pick-all");
    if (allBtn) allBtn.addEventListener("click", function () { setAll(true); });
    const noneBtn = dev.querySelector("#contact-pick-none");
    if (noneBtn) noneBtn.addEventListener("click", function () { setAll(false); });

    dev.querySelectorAll("[data-contact-pick]").forEach(function (box) {
      box.addEventListener("change", function () {
        picker.selected[box.dataset.contactPick] = box.checked;
        updatePickCount(dev, picker);
      });
    });

    const addBtn = dev.querySelector("#contact-pick-add");
    if (addBtn) addBtn.addEventListener("click", function () {
      const cat = currentCategory();
      if (!cat || cat.id !== picker.categoryId) return;
      const chosen = picker.contacts.filter(function (_c, i) { return !!picker.selected[i]; });
      if (!chosen.length) return;
      addContactsToCategory(cat, chosen);
      state.contactPicker = null;
      refreshDevPanel();
    });
  }

  function bindAutomationEditor(dev) {
    const auto = currentAutomation();
    if (!auto) return;

    const runBtn = dev.querySelector("#run-automation-btn");
    if (runBtn) runBtn.addEventListener("click", function () { runAutomation(auto); });

    const addBtn = dev.querySelector("#add-step-btn");
    if (addBtn) addBtn.addEventListener("click", function () {
      auto.steps.push({ id: makeId("s"), name: "", action: "clickText", params: defaultParams("clickText") });
      saveAutomations();
      refreshDevPanel();
    });

    dev.querySelectorAll(".step-card").forEach(function (card, index) {
      const step = auto.steps[index];
      if (!step) return;

      const nameInput = card.querySelector("[data-step-name]");
      if (nameInput) nameInput.addEventListener("input", function () {
        step.name = nameInput.value;
        saveAutomations();
      });

      const select = card.querySelector("[data-step-action]");
      if (select) select.addEventListener("change", function () {
        step.action = select.value;
        step.params = defaultParams(step.action);
        saveAutomations();
        refreshDevPanel();
      });

      card.querySelectorAll("[data-param]").forEach(function (input) {
        input.addEventListener("input", function () {
          step.params[input.dataset.param] = input.value;
          saveAutomations();
        });
      });

      const pickBtn = card.querySelector("[data-pick-step]");
      if (pickBtn) pickBtn.addEventListener("click", function () { startPicking(step); });

      const up = card.querySelector("[data-step-up]");
      if (up) up.addEventListener("click", function () { moveStep(auto, index, -1); });
      const down = card.querySelector("[data-step-down]");
      if (down) down.addEventListener("click", function () { moveStep(auto, index, 1); });
      const del = card.querySelector("[data-step-delete]");
      if (del) del.addEventListener("click", function () {
        auto.steps.splice(index, 1);
        saveAutomations();
        refreshDevPanel();
      });
    });
  }

  // ---------- Automation runner ----------

  function sleep(ms) {
    return new Promise(function (resolve) { setTimeout(resolve, ms); });
  }

  function clickInWebview(wv, selector) {
    const code =
      "(function(){var sel=" + JSON.stringify(String(selector || "")) + ";" +
      "var el=null;try{el=document.querySelector(sel);}catch(e){return {ok:false};}" +
      "if(!el)return {ok:false};" +
      "try{el.scrollIntoView({block:'center'});}catch(e){}" +
      "try{el.click();}catch(e){return {ok:false};}" +
      "return {ok:true};})()";
    try {
      return Promise.resolve(wv.executeJavaScript(code, true)).then(
        function (r) { return !!(r && r.ok); },
        function () { return false; }
      );
    } catch (e) {
      return Promise.resolve(false);
    }
  }

  function showRunBar(text) {
    const body = document.querySelector(".channel-body");
    if (!body) return;
    let bar = document.getElementById("run-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "run-bar";
      bar.className = "pick-bar run-bar";
      bar.innerHTML =
        `<span class="pick-bar-dot"></span><span class="pick-bar-text" id="run-bar-text"></span>` +
        `<button type="button" class="row-btn" id="run-stop">${t("stopRun")}</button>`;
      body.appendChild(bar);
      bar.querySelector("#run-stop").addEventListener("click", cancelRun);
    }
    const txt = bar.querySelector("#run-bar-text");
    if (txt) txt.textContent = text || "";
  }

  function hideRunBar() {
    const bar = document.getElementById("run-bar");
    if (bar) bar.remove();
  }

  function restoreAfterRun() {
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("running");
      if (state.devOpen) body.classList.add("dev-open");
    }
    hideRunBar();
    if (state.devOpen) refreshDevPanel();
  }

  function cancelRun() {
    if (!state.running) return;
    state.running = null;
    restoreAfterRun();
  }

  function failRun(run, index, reason) {
    if (state.running !== run) return;
    state.running = null;
    restoreAfterRun();
    window.alert(t("runError").replace("{index}", index + 1).replace("{reason}", reason));
  }

  async function runAutomation(auto) {
    if (state.running) return;
    if (!isDesktop()) {
      window.alert(t("runDesktopOnly"));
      return;
    }
    if (!auto.steps.length) {
      window.alert(t("runNoSteps"));
      return;
    }
    if (state.picking) cancelPicking();

    let wv = rubikaWebview();
    if (!wv) {
      mountRubikaWebview();
      wv = rubikaWebview();
    }
    if (!wv) return;

    const run = { autoId: auto.id };
    state.running = run;
    if (state.managerOpen) {
      state.managerOpen = false;
      const mBtn = document.getElementById("rubika-manage-btn");
      if (mBtn) mBtn.classList.remove("active");
    }
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("dev-open", "manager-open");
      body.classList.add("running");
    }
    showRunBar(t("runStarting"));

    await whenWebviewReady(wv);

    const total = auto.steps.length;
    for (let i = 0; i < total; i++) {
      if (state.running !== run) return;
      const step = auto.steps[i];
      const actionName = t(actionLabelKey(step.action));
      showRunBar(
        t("runBarStep")
          .replace("{index}", i + 1)
          .replace("{total}", total)
          .replace("{action}", step.name || actionName)
      );

      if (step.action === "wait") {
        const secs = Math.max(0, Number(step.params.seconds) || 0);
        const end = Date.now() + secs * 1000;
        while (Date.now() < end) {
          if (state.running !== run) return;
          await sleep(Math.min(200, Math.max(0, end - Date.now())));
        }
        continue;
      }

      if (step.action === "clickText") {
        if (!step.params.selector) {
          failRun(run, i, t("runReasonNoSelector"));
          return;
        }
        const ok = await clickInWebview(wv, step.params.selector);
        if (state.running !== run) return;
        if (!ok) {
          failRun(run, i, t("runReasonNotFound"));
          return;
        }
        await sleep(400);
        continue;
      }

      failRun(run, i, t("runReasonUnsupported"));
      return;
    }

    if (state.running !== run) return;
    state.running = null;
    showRunBar(t("runDone"));
    setTimeout(function () {
      if (state.running) return;
      restoreAfterRun();
    }, 1400);
  }

  // ---------- Import contacts from the Rubika page ----------

  function hideImportBar() {
    const bar = document.getElementById("contact-import-bar");
    if (bar) bar.remove();
  }

  function showImportBar() {
    const body = document.querySelector(".channel-body");
    if (!body) return;
    let bar = document.getElementById("contact-import-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "contact-import-bar";
      bar.className = "pick-bar import-bar";
      bar.innerHTML =
        `<span class="pick-bar-dot"></span><span class="pick-bar-text" id="import-bar-text"></span>` +
        `<button type="button" class="primary-btn" id="import-grab">${t("importGrab")}</button>` +
        `<button type="button" class="row-btn" id="import-cancel">${t("cancel")}</button>`;
      body.appendChild(bar);
      bar.querySelector("#import-grab").addEventListener("click", grabContacts);
      bar.querySelector("#import-cancel").addEventListener("click", cancelContactImport);
    }
    const txt = bar.querySelector("#import-bar-text");
    if (txt) txt.textContent = t("importBarHint");
  }

  function startContactImport() {
    if (state.importing) return;
    if (!isDesktop()) {
      window.alert(t("importDesktopOnly"));
      return;
    }
    const cat = currentCategory();
    if (!cat) return;
    if (state.picking) cancelPicking();
    let wv = rubikaWebview();
    if (!wv) {
      mountRubikaWebview();
      wv = rubikaWebview();
    }
    if (!wv) return;

    state.importing = { categoryId: cat.id, busy: false };
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("dev-open", "manager-open");
      body.classList.add("importing");
    }
    showImportBar();
  }

  async function grabContacts() {
    const session = state.importing;
    if (!session || session.busy) return;
    const wv = rubikaWebview();
    if (!wv) {
      cancelContactImport();
      return;
    }
    session.busy = true;
    const grabBtn = document.getElementById("import-grab");
    const barText = document.getElementById("import-bar-text");
    if (grabBtn) grabBtn.disabled = true;
    if (barText) barText.textContent = t("importReading");

    await whenWebviewReady(wv);
    if (state.importing !== session) return;

    const fn = window.omniExtractContacts;
    if (typeof fn !== "function") {
      finishContactImport(null);
      return;
    }
    let result = null;
    try {
      result = await wv.executeJavaScript("(" + fn.toString() + ")()", true);
    } catch (e) {
      result = null;
    }
    if (state.importing !== session) return;
    finishContactImport(result);
  }

  function endContactImport() {
    state.importing = null;
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("importing");
      if (state.devOpen) body.classList.add("dev-open");
    }
    hideImportBar();
  }

  function cancelContactImport() {
    if (!state.importing) return;
    endContactImport();
    if (state.devOpen) refreshDevPanel();
  }

  function finishContactImport(result) {
    if (!state.importing) return;
    const session = state.importing;
    endContactImport();

    const contacts =
      result && result.ok && Array.isArray(result.contacts)
        ? result.contacts.map(normalizeContact).filter(Boolean)
        : [];
    if (!result) {
      window.alert(t("importFailed"));
      if (state.devOpen) refreshDevPanel();
      return;
    }
    if (!contacts.length) {
      window.alert(t("importNoContacts"));
      if (state.devOpen) refreshDevPanel();
      return;
    }
    const cat = currentCategory();
    if (!cat || cat.id !== session.categoryId) {
      if (state.devOpen) refreshDevPanel();
      return;
    }
    state.contactPicker = { categoryId: cat.id, contacts: contacts, selected: {} };
    if (state.devOpen) refreshDevPanel();
  }

  // ---------- Element picker (pick a button from the Rubika page) ----------

  function rubikaWebview() {
    return document.querySelector("#rubika-web webview");
  }

  function showPickBar() {
    const body = document.querySelector(".channel-body");
    if (!body) return;
    let bar = document.getElementById("pick-bar");
    if (!bar) {
      bar = document.createElement("div");
      bar.id = "pick-bar";
      bar.className = "pick-bar";
      bar.innerHTML =
        `<span class="pick-bar-dot"></span><span class="pick-bar-text">${t("pickHint")}</span>` +
        `<button type="button" class="row-btn" id="pick-cancel">${t("cancel")}</button>`;
      body.appendChild(bar);
      bar.querySelector("#pick-cancel").addEventListener("click", cancelPicking);
    }
  }

  function hidePickBar() {
    const bar = document.getElementById("pick-bar");
    if (bar) bar.remove();
  }

  function whenWebviewReady(wv) {
    return new Promise(function (resolve) {
      if (typeof wv.isLoading !== "function" || !wv.isLoading()) {
        resolve();
        return;
      }
      let settled = false;
      const done = function () {
        if (settled) return;
        settled = true;
        wv.removeEventListener("did-stop-loading", done);
        clearTimeout(timer);
        resolve();
      };
      const timer = setTimeout(done, 15000);
      wv.addEventListener("did-stop-loading", done);
    });
  }

  function startPicking(step) {
    if (state.picking) return;
    if (!isDesktop()) {
      window.alert(t("pickDesktopOnly"));
      return;
    }
    let wv = rubikaWebview();
    if (!wv) {
      mountRubikaWebview();
      wv = rubikaWebview();
    }
    if (!wv) return;

    state.picking = { stepId: step.id };
    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("dev-open");
      body.classList.add("picking");
    }
    showPickBar();

    whenWebviewReady(wv).then(function () {
      if (!state.picking || state.picking.stepId !== step.id) return;
      const fn = window.omniPickElement;
      if (typeof fn !== "function") {
        finishPicking(null);
        return;
      }
      let request;
      try {
        request = wv.executeJavaScript("(" + fn.toString() + ")()", true);
      } catch (e) {
        finishPicking(null);
        return;
      }
      Promise.resolve(request).then(
        function (result) { finishPicking(result); },
        function () { finishPicking(null); }
      );
    });
  }

  function cancelPicking() {
    if (!state.picking) return;
    const wv = rubikaWebview();
    if (wv && typeof wv.executeJavaScript === "function") {
      try {
        Promise.resolve(
          wv.executeJavaScript("window.__omniPicker && window.__omniPicker.cancel && window.__omniPicker.cancel()")
        ).catch(function () {});
      } catch (e) {}
    }
    finishPicking({ cancelled: true });
  }

  function finishPicking(result) {
    if (!state.picking) return;
    const stepId = state.picking.stepId;
    state.picking = null;

    const body = document.querySelector(".channel-body");
    if (body) {
      body.classList.remove("picking");
      if (state.devOpen) body.classList.add("dev-open");
    }
    hidePickBar();

    if (result === null) {
      window.alert(t("pickFailed"));
    } else if (result && !result.cancelled && result.selector) {
      const auto = currentAutomation();
      const step = auto && auto.steps.find(function (s) { return s.id === stepId; });
      if (step) {
        step.params.selector = result.selector;
        step.params.label = result.label || result.tagName || "";
        saveAutomations();
      }
    }
    if (state.devOpen) refreshDevPanel();
  }

  function renderAll() {
    applyDocumentLanguage();
    renderSidebar();
    renderContent();
  }

  function setView(view) {
    state.view = view;
    if (view !== "rubika") {
      state.managerOpen = false;
      state.devOpen = false;
      state.automationOpen = false;
      state.editingAutomationId = null;
      state.contactsOpen = false;
      state.editingListId = null;
      state.editingCategoryId = null;
      state.renamingListId = null;
      state.renamingCategoryId = null;
      state.contactPicker = null;
    }
    renderSidebar();
    renderContent();
  }

  loadRubikaAccounts();
  loadAutomations();
  loadContactLists();
  renderAll();

  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    if (state.picking) {
      e.preventDefault();
      cancelPicking();
    } else if (state.importing) {
      e.preventDefault();
      cancelContactImport();
    } else if (state.running) {
      e.preventDefault();
      cancelRun();
    }
  });
})();
