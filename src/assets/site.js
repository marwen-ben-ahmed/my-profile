(function () {
  var root = document.documentElement;
  var button = document.querySelector("[data-theme-toggle]");
  if (button) {
    button.hidden = false;
    button.addEventListener("click", function () {
      var dark = root.dataset.theme
        ? root.dataset.theme === "dark"
        : matchMedia("(prefers-color-scheme: dark)").matches;
      root.dataset.theme = dark ? "light" : "dark";
      try { localStorage.setItem("theme", root.dataset.theme); } catch (e) {}
    });
  }

  // Flux de données : sur grand écran, une étape à la fois. Sans JavaScript, toutes restent visibles.
  document.querySelectorAll("[data-flow]").forEach(function (list) {
    var steps = Array.prototype.slice.call(list.children);
    var tabs = document.createElement("div");
    tabs.className = "flow-tabs";
    function show(n) {
      steps.forEach(function (li, i) {
        li.classList.toggle("on", i === n);
        if (i === n) tabs.children[i].setAttribute("aria-current", "step");
        else tabs.children[i].removeAttribute("aria-current");
      });
    }
    steps.forEach(function (li, i) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = li.querySelector("h3").textContent;
      b.addEventListener("click", function () { show(i); });
      b.addEventListener("keydown", function (e) {
        var n = i + (e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0);
        if (n !== i && steps[n]) { show(n); tabs.children[n].focus(); }
      });
      tabs.append(b);
    });
    list.before(tabs);
    show(0);
  });
})();
