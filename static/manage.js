(() => {
  const s = document.getElementById("meter-picker");
  if (!s) return;
  const panels = [...document.querySelectorAll(".meter-panel")];
  function show() {
    panels.forEach((p) => (p.hidden = p.id !== s.value));
    try {
      localStorage.setItem("mb-meter", s.value);
    } catch (e) {}
  }
  let saved = location.hash.slice(1);
  try {
    saved = saved || localStorage.getItem("mb-meter");
  } catch (e) {}
  if ([...s.options].some((o) => o.value === saved)) s.value = saved;
  s.addEventListener("change", show);
  show();
})();
for (const f of document.querySelectorAll(".tariff-form")) {
  const update = () => {
    const v = (k) => f.elements[k].value;
    const n = (k) => Number(v(k).replace(",", "."));
    const energy = { Wh: 0.001, kWh: 1, MWh: 1000 };
    const unit = f.dataset.unit;
    const out = [];
    for (const k of ["rate", "base", "wastewater", "capacity"]) {
      if (!f.elements[k] || !v(k).trim()) continue;
      let x = n(k);
      if (v(k + "_currency") === "ct") x /= 100;
      if (v(k + "_tax") === "net") {
        const taxField =
          k === "wastewater" && v("wastewater_vat").trim()
            ? "wastewater_vat"
            : "vat";
        if (!v(taxField).trim() || n(taxField) < 0 || n(taxField) > 100) {
          out.push("MwSt. prüfen");
          continue;
        }
        x *= 1 + n(taxField) / 100;
      }
      if (k === "rate" && v("rate_unit") !== unit)
        x *= energy[unit] / energy[v("rate_unit")];
      if (k === "capacity" && v("capacity_scope") === "kw") {
        if (!v("capacity_kw").trim() || n("capacity_kw") <= 0) {
          out.push("Anschlussleistung prüfen");
          continue;
        }
        x *= n("capacity_kw");
      }
      if (["base", "capacity"].includes(k) && v(k + "_period") === "year")
        x /= 12;
      out.push(
        Number.isFinite(x) && x >= 0
          ? x.toLocaleString("de-DE", {
              minimumFractionDigits: 2,
              maximumFractionDigits: ["base", "capacity"].includes(k) ? 2 : 8,
            }) +
              " €/" +
              (["base", "capacity"].includes(k) ? "Monat" : unit) +
              " brutto"
          : "Preis prüfen",
      );
    }
    f.querySelector(".price-preview").textContent = out.join(" · ");
  };
  f.addEventListener("input", update);
  f.addEventListener("change", update);
  update();
}
