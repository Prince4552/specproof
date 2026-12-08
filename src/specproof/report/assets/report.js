(function () {
  var rows = Array.prototype.slice.call(document.querySelectorAll("tr.row"));
  var verdict = "all";
  var sev = document.getElementById("f-sev");
  var by = document.getElementById("f-by");
  var q = document.getElementById("f-q");
  var shown = document.getElementById("f-count");

  function apply() {
    var text = (q.value || "").toLowerCase();
    var n = 0;
    rows.forEach(function (r) {
      var ok = (verdict === "all" || r.dataset.verdict === verdict) &&
        (!sev.value || r.dataset.severity === sev.value) &&
        (!by.value || r.dataset.by === by.value) &&
        (!text || r.dataset.search.indexOf(text) >= 0);
      r.hidden = !ok;
      var d = document.getElementById(r.dataset.detail);
      if (!ok && d) { d.hidden = true; r.classList.remove("open"); }
      if (ok) { n++; }
    });
    shown.textContent = n + " of " + rows.length + " shown";
  }

  Array.prototype.forEach.call(document.querySelectorAll(".filters button"), function (b) {
    b.addEventListener("click", function () {
      verdict = b.dataset.verdict;
      Array.prototype.forEach.call(document.querySelectorAll(".filters button"), function (x) {
        x.classList.toggle("on", x === b);
      });
      apply();
    });
  });
  [sev, by].forEach(function (el) { el.addEventListener("change", apply); });
  q.addEventListener("input", apply);
  rows.forEach(function (r) {
    r.addEventListener("click", function () {
      var d = document.getElementById(r.dataset.detail);
      d.hidden = !d.hidden;
      r.classList.toggle("open", !d.hidden);
    });
  });
  apply();
})();
