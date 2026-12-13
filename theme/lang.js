// Language switcher for the bilingual book.
//
// Injected through `output.html.additional-js` instead of overriding
// `theme/index.hbs`, so an mdBook upgrade does not silently break the menu bar:
// if the DOM moves, the button disappears (visible failure) rather than the
// whole page losing its markup.
//
// The language lives in the first path segment that is exactly "zh" or "en":
//   published:  /<repo>/zh/01-anatomy-of-a-failure/ ->  /<repo>/en/01-anatomy-of-a-failure/
//   local:      /zh/01-anatomy-of-a-failure/       ->  /en/01-anatomy-of-a-failure/
// Same code in both cases, which is why scripts/serve.sh serves book/ and not book/zh/.
(function () {
  "use strict";

  var OTHER = { zh: "en", en: "zh" };
  var LABEL = { zh: "EN", en: "\u4e2d\u6587" };
  var TITLE = { zh: "Read in English", en: "\u9605\u8bfb\u4e2d\u6587\u7248" };
  var STORAGE_KEY = "cbg-lang";

  function splitPath() {
    var parts = window.location.pathname.split("/");
    for (var i = 0; i < parts.length; i++) {
      if (parts[i] === "zh" || parts[i] === "en") {
        return { parts: parts, index: i };
      }
    }
    return null;
  }

  function currentLang() {
    var hit = splitPath();
    if (hit) {
      return hit.parts[hit.index];
    }
    // mdBook writes [book] language into <html lang>, so the label stays correct
    // even when the page is served without a language segment.
    var lang = (document.documentElement.lang || "").toLowerCase();
    return lang.indexOf("en") === 0 ? "en" : "zh";
  }

  function targetUrl(lang) {
    var hit = splitPath();
    if (!hit) {
      return null;
    }
    var parts = hit.parts.slice();
    parts[hit.index] = OTHER[lang];
    return parts.join("/") + window.location.search + window.location.hash;
  }

  function build() {
    var bar =
      document.querySelector("#mdbook-menu-bar .right-buttons") ||
      document.querySelector(".right-buttons") ||
      document.querySelector("#mdbook-menu-bar .left-buttons") ||
      document.querySelector("#mdbook-menu-bar");
    if (!bar) {
      return;
    }

    var lang = currentLang();
    var other = OTHER[lang];
    var href = targetUrl(lang);

    var a = document.createElement("a");
    a.id = "cbg-lang";
    a.className = "cbg-lang";
    a.textContent = LABEL[lang];
    a.setAttribute("hreflang", other);
    a.setAttribute("data-lang", other);
    a.setAttribute("title", TITLE[lang]);
    a.setAttribute("aria-label", TITLE[lang]);

    if (href) {
      a.setAttribute("href", href);
      a.addEventListener("click", function () {
        try {
          window.localStorage.setItem(STORAGE_KEY, other);
        } catch (e) {
          /* private mode: the link still works, only the memory is lost */
        }
      });
    } else {
      // No language segment in the URL - a single build served from its own root.
      // Hide the button instead of linking the reader into a 404.
      a.className += " cbg-lang-disabled";
      a.setAttribute(
        "title",
        "\u4ece book/ \u6839\u76ee\u5f55\u9884\u89c8\u624d\u80fd\u5207\u6362\uff1abash scripts/serve.sh"
      );
      a.removeAttribute("href");
      a.addEventListener("click", function (e) {
        e.preventDefault();
      });
    }

    bar.insertBefore(a, bar.firstChild);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", build);
  } else {
    build();
  }
})();
