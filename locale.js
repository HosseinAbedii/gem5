"use strict";

const labLanguage = (() => {
  const parameter = new URL(location.href).searchParams.get("lang");
  let saved;
  try { saved = localStorage.getItem("gem5-language"); } catch {}
  const code = [parameter, saved, "fa"].find(value => value === "fa" || value === "en");
  try { localStorage.setItem("gem5-language", code); } catch {}
  return code;
})();
const numberLocale = labLanguage === "en" ? "en-US" : "fa-IR";
document.documentElement.lang = labLanguage;
document.documentElement.dir = labLanguage === "en" ? "ltr" : "rtl";

function translateUI(source) {
  return labLanguage === "en" ? (globalThis.englishMessages[source] ?? source) : source;
}
function localizedURL(path) {
  if (!path.startsWith("/api/")) return path;
  const url = new URL(path, location.origin);
  url.searchParams.set("lang", labLanguage);
  return url.pathname + url.search;
}
function applyStaticLanguage() {
  document.title = translateUI(document.title);
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let node = walker.nextNode(); node; node = walker.nextNode()) {
    const source = node.nodeValue.trim();
    if (source) node.nodeValue = node.nodeValue.replace(source, () => translateUI(source));
  }
  for (const attr of ["aria-label", "placeholder", "title", "alt"]) {
    for (const node of document.querySelectorAll("[" + attr + "]")) {
      node.setAttribute(attr, translateUI(node.getAttribute(attr)));
    }
  }
  const button = document.getElementById("language-switch");
  const next = labLanguage === "fa" ? "en" : "fa";
  button.textContent = next === "en" ? "en" : "فا";
  button.setAttribute("aria-label", next === "en" ? "Switch to English" : "تغییر زبان به فارسی");
  button.title = next === "en" ? "تغییر زبان به انگلیسی" : "Switch to Persian";
  button.lang = next;
  button.addEventListener("click", () => {
    remember();
    const url = new URL(location.href);
    url.searchParams.set("lang", next);
    location.assign(url);
  });
}
applyStaticLanguage();
