(() => {
  const root = document.documentElement;
  const nav = document.querySelector("#preview-nav");
  const tabs = Array.from(nav.querySelectorAll("[data-view]"));
  const languageSwitch = document.querySelector("#language-switch");
  const translatedText = Array.from(document.querySelectorAll("[data-en]"), (element) => ({
    element,
    fa: element.textContent,
    en: element.dataset.en,
  }));

  const views = tabs.map((tab) => {
    const id = tab.dataset.view;
    const panel = document.getElementById(id);
    const image = panel.querySelector("img");
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", id);
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    return {
      id,
      tab,
      panel,
      image,
      mobile: panel.querySelector("source"),
      fullImageLink: panel.querySelector(".image-link"),
      alt: { fa: image.alt, en: image.dataset.enAlt },
    };
  });

  function selectView(id) {
    for (const view of views) {
      const current = view.id === id;
      view.tab.setAttribute("aria-selected", String(current));
      view.tab.tabIndex = current ? 0 : -1;
      view.panel.hidden = !current;
    }
  }

  function showView(id, focusTab = false) {
    const view = views.find((item) => item.id === id);
    if (!view) return;
    if (location.hash !== "#" + id) {
      history.pushState(null, "", "#" + id);
    }
    selectView(id);
    if (focusTab) view.tab.focus();
  }

  const mobileViewport = matchMedia("(max-width: 40rem)");
  const navLabels = { fa: nav.getAttribute("aria-label"), en: nav.dataset.enLabel };
  const pageTitles = {
    fa: document.title,
    en: "Computer Architecture Lab demo | gem5 Lab",
  };

  function updateFullImageLinks() {
    for (const view of views) {
      view.fullImageLink.href = mobileViewport.matches ? view.mobile.srcset : view.image.src;
    }
  }

  function setLanguage(language) {
    root.lang = language;
    root.dir = language === "en" ? "ltr" : "rtl";
    document.title = pageTitles[language];
    for (const item of translatedText) item.element.textContent = item[language];
    nav.setAttribute("aria-label", navLabels[language]);
    for (const view of views) {
      view.image.alt = view.alt[language];
      view.mobile.srcset = "./screens/" + language + "-" + view.id + "-mobile.webp";
      view.image.src = "./screens/" + language + "-" + view.id + ".webp";
    }
    updateFullImageLinks();
    languageSwitch.lang = language === "en" ? "fa" : "en";
    languageSwitch.textContent = language === "en" ? "فا" : "en";
    languageSwitch.setAttribute("aria-label", language === "en" ? "تغییر زبان به فارسی" : "Switch to English");
  }

  function restoreRoute() {
    const language = new URLSearchParams(location.search).get("lang") === "en" ? "en" : "fa";
    if (root.lang !== language) setLanguage(language);
    const id = location.hash.slice(1);
    if (views.some((view) => view.id === id)) selectView(id);
    if (!id) selectView("cpu");
  }

  nav.setAttribute("role", "tablist");
  tabs.forEach((tab, index) => {
    tab.addEventListener("click", (event) => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      showView(tab.dataset.view);
    });

    tab.addEventListener("keydown", (event) => {
      const step = root.dir === "rtl" ? -1 : 1;
      const next = {
        ArrowRight: index + step,
        ArrowLeft: index - step,
        Home: 0,
        End: tabs.length - 1,
      }[event.key];
      if (event.key === " ") {
        event.preventDefault();
        showView(tab.dataset.view);
      } else if (typeof next === "number") {
        event.preventDefault();
        const target = tabs[(next + tabs.length) % tabs.length];
        showView(target.dataset.view, true);
      }
    });
  });

  languageSwitch.addEventListener("click", () => {
    const next = root.lang === "en" ? "fa" : "en";
    const url = new URL(location.href);
    if (next === "en") url.searchParams.set("lang", "en");
    else url.searchParams.delete("lang");
    history.replaceState(null, "", url);
    setLanguage(next);
  });

  root.dataset.gallery = "";
  selectView("cpu");
  restoreRoute();
  updateFullImageLinks();
  languageSwitch.hidden = false;
  window.addEventListener("hashchange", restoreRoute);
  mobileViewport.addEventListener("change", updateFullImageLinks);
})();