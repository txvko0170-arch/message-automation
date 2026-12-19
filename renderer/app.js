// Renderer logic: sidebar, page switching and language setting.
(function () {
  const I18N = window.OMNI_I18N;
  const ICONS = window.OMNI_ICONS;
  const APP_VERSION = "0.1.0";
  const LANG_KEY = "omni.language";

  const CHANNELS = [
    { id: "rubika", icon: "rubika", textKey: "rubikaPage" },
    { id: "telegram", icon: "telegram", textKey: "telegramPage" },
    { id: "whatsapp", icon: "whatsapp", textKey: "whatsappPage" }
  ];

  const state = {
    view: "rubika",
    language: loadLanguage()
  };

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

  function t(key) {
    return I18N[state.language][key] || key;
  }

  function applyDocumentLanguage() {
    const html = document.documentElement;
    html.lang = state.language;
    html.dir = state.language === "fa" ? "rtl" : "ltr";
    document.title = t("appName");
  }

  function renderSidebar() {
    const top = document.getElementById("channel-buttons");
    top.innerHTML = "";
    CHANNELS.forEach((ch) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "nav-btn" + (state.view === ch.id ? " active" : "");
      btn.dataset.view = ch.id;
      btn.title = t(ch.id);
      btn.setAttribute("aria-label", t(ch.id));
      btn.innerHTML =
        `<span class="icon">${ICONS[ch.icon]}</span><span>${t(ch.id)}</span>`;
      btn.addEventListener("click", () => setView(ch.id));
      top.appendChild(btn);
    });

    const gearBtn = document.getElementById("settings-btn");
    gearBtn.onclick = () => setView("settings");
    gearBtn.className = "nav-btn gear" + (state.view === "settings" ? " active" : "");
    gearBtn.title = t("settings");
    gearBtn.setAttribute("aria-label", t("settings"));
    gearBtn.innerHTML =
      `<span class="icon">${ICONS.gear}</span><span>${t("settings")}</span>`;
  }

  function renderContent() {
    const content = document.getElementById("content");
    if (state.view === "settings") {
      content.innerHTML = renderSettings();
      content.querySelectorAll("[data-lang]").forEach((btn) => {
        btn.addEventListener("click", () => {
          state.language = btn.dataset.lang;
          saveLanguage();
          renderAll();
        });
      });
      return;
    }

    const ch = CHANNELS.find((c) => c.id === state.view) || CHANNELS[0];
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

  function renderAll() {
    applyDocumentLanguage();
    renderSidebar();
    renderContent();
  }

  function setView(view) {
    state.view = view;
    renderSidebar();
    renderContent();
  }

  renderAll();
})();
