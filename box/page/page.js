// Collections: the theme, and finding things in a collection. Without scripts, the page still shows everything.
(function () {
  "use strict";
  var device = window.matchMedia ? window.matchMedia("(prefers-color-scheme: dark)") : { matches: false };
  var chosen = null;

  // The box's menu (Front Desk) calls this when someone changes the theme: "light", "dark", or "auto".
  window.setPageTheme = function (theme) {
    chosen = theme;
    var dark = theme === "dark" || (theme !== "light" && device.matches);
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
  };
  // Before anything is drawn, so a dark page doesn't flash white.
  var kept = null;
  try { kept = window.localStorage.getItem("front-desk-theme"); } catch (e) { /* private mode */ }
  window.setPageTheme(kept);
  if (device.addEventListener) device.addEventListener("change", function () { window.setPageTheme(chosen); });

  // Small and capital letters, and accents, don't matter.
  function plain(text) {
    return text.toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }

  document.addEventListener("DOMContentLoaded", function () {
    var box = document.getElementById("find");
    if (!box) return;
    var found = document.getElementById("found");
    var sections = Array.prototype.map.call(document.querySelectorAll("section"), function (section) {
      return { element: section, items: Array.prototype.map.call(section.querySelectorAll("li"), function (li) {
        return { element: li, words: plain(li.getAttribute("data-words")) };
      }) };
    });
    function find() {
      var words = plain(box.value).split(/\s+/).filter(Boolean);
      var count = 0;
      sections.forEach(function (section) {
        var here = 0;
        section.items.forEach(function (item) {
          var match = words.every(function (word) { return item.words.indexOf(word) >= 0; });
          item.element.hidden = !match;
          if (match) here++;
        });
        section.element.hidden = !here;
        count += here;
      });
      found.textContent = !words.length ? "" : count ? count + (count === 1 ? " item" : " items")
        : "Nothing in this collection matches.";
    }
    box.addEventListener("input", find);
    box.parentNode.hidden = false;
    find();     // a browser can bring back what was typed before
  });
})();
