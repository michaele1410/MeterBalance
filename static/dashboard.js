(() => {
  "use strict";
  const d = JSON.parse(document.getElementById("dashboard-data").textContent),
    fmt = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 2 });
  const windows = new WeakMap();
  function draw(
    el,
    series,
    labels,
    unit,
    line = false,
    points = [],
    names = null,
  ) {
    if (!el) return;
    const state = windows.get(el);
    if (state) {
      state.total = labels.length;
      const n = labels.length;
      state.size = Math.min(n, Math.max(1, state.size || n));
      state.start = Math.max(0, Math.min(state.start, n - state.size));
      state.update();
      const end = state.start + state.size;
      series = series.map((v) => v.slice(state.start, end));
      labels = labels.slice(state.start, end);
      points = points.slice(state.start, end);
    }
    const w = el.clientWidth,
      h = el.clientHeight;
    if (!w || !h) return;
    const ratio = devicePixelRatio || 1;
    el.width = w * ratio;
    el.height = h * ratio;
    const ctx = el.getContext("2d");
    ctx.scale(ratio, ratio);
    const dark = matchMedia("(prefers-color-scheme: dark)").matches,
      ink = dark ? "#b9c9d8" : "#60748a",
      accent =
        getComputedStyle(el).getPropertyValue("--accent").trim() || "#176b87";
    ctx.fillStyle = dark ? "#243444" : "#fff";
    ctx.fillRect(0, 0, w, h);
    const nums = series.flat().filter(Number.isFinite);
    ctx.font = "11px system-ui";
    if (!nums.length) {
      ctx.fillStyle = ink;
      ctx.textAlign = "center";
      ctx.fillText("Keine Messdaten für diesen Zeitraum", w / 2, h / 2);
      return;
    }
    const left = 53,
      right = w - 12,
      top = 12,
      bottom = h - 28;
    let low = Math.min(0, ...nums),
      high = Math.max(0, ...nums);
    if (line) {
      low = Math.min(...nums);
      high = Math.max(...nums);
    }
    if (high === low) {
      high += 1;
      low -= 1;
    }
    const raw = (high - low) / 4,
      power = 10 ** Math.floor(Math.log10(raw)),
      tick = [1, 2, 2.5, 5, 10].map((v) => v * power).find((v) => v >= raw);
    low = Math.floor(low / tick) * tick;
    high = Math.ceil(high / tick) * tick;
    const y = (v) => bottom - ((v - low) / (high - low)) * (bottom - top),
      step = (right - left) / Math.max(1, labels.length),
      hits = [];
    ctx.textAlign = "right";
    for (let v = low; v <= high + tick / 100; v += tick) {
      ctx.strokeStyle = dark ? "#435568" : "#e5ebf1";
      ctx.beginPath();
      ctx.moveTo(left, y(v));
      ctx.lineTo(right, y(v));
      ctx.stroke();
      ctx.fillStyle = ink;
      ctx.fillText(fmt.format(v), left - 5, y(v) + 4);
    }
    ctx.textAlign = "center";
    labels.forEach((l, i) => {
      if (
        i %
          Math.max(
            1,
            Math.ceil(labels.length / Math.max(2, Math.floor(w / 35))),
          ) ===
        0
      ) {
        ctx.fillStyle = ink;
        ctx.fillText(
          /^\d{4}-\d{2}$/.test(l)
            ? l.slice(5) + "/" + l.slice(2, 4)
            : /^\d{2}\/\d{4}$/.test(l)
              ? l.slice(0, 3) + l.slice(5)
              : l,
          left + (i + 0.5) * step,
          h - 8,
        );
      }
    });
    series.forEach((vs, j) => {
      ctx.fillStyle = ctx.strokeStyle = j === 0 ? accent : "#a4b2c2";
      let prev = null;
      vs.forEach((v, i) => {
        if (!Number.isFinite(v)) {
          prev = null;
          return;
        }
        const x = left + (i + 0.5) * step;
        if (line) {
          if (prev && !points[i].reset) {
            ctx.beginPath();
            ctx.moveTo(...prev);
            ctx.lineTo(x, y(v));
            ctx.stroke();
          }
          ctx.beginPath();
          ctx.arc(x, y(v), 3, 0, Math.PI * 2);
          ctx.fill();
          prev = [x, y(v)];
          hits.push({ x, y: y(v), v, label: points[i].label });
        } else {
          const bw = Math.min(42, (step * 0.8) / series.length),
            bx = x - (bw * series.length) / 2 + j * bw;
          ctx.fillRect(
            bx,
            Math.min(y(v), y(0)),
            Math.max(1, bw - 2),
            Math.max(1, Math.abs(y(v) - y(0))),
          );
          hits.push({
            x: bx + bw / 2,
            y: y(v),
            v,
            label:
              labels[i] +
              " " +
              (names ? names[j] : j === 0 ? "Auswahl" : "Vorjahreszeitraum"),
          });
        }
      });
    });
    el.onpointermove = (e) => {
      const r = el.getBoundingClientRect(),
        x = e.clientX - r.left,
        y = e.clientY - r.top;
      const hit = hits.reduce(
        (a, b) =>
          !a || Math.hypot(b.x - x, b.y - y) < Math.hypot(a.x - x, a.y - y)
            ? b
            : a,
        null,
      );
      el.title = hit ? `${hit.label}: ${fmt.format(hit.v)} ${unit}` : "";
    };
  }
  function fit(el, w) {
    if (!el || !el.clientWidth || !el.clientHeight) return;
    const width = el.clientWidth,
      height = el.clientHeight,
      r = devicePixelRatio || 1;
    el.width = width * r;
    el.height = height * r;
    const c = el.getContext("2d");
    c.scale(r, r);
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    c.fillStyle = dark ? "#243444" : "#fff";
    c.fillRect(0, 0, width, height);
    const base = Number(w.diagnostics.base),
      slope = Number(w.diagnostics.slope),
      maxX = Math.max(1, ...w.points.map((p) => p.degree)),
      maxY = Math.max(1, base + slope * maxX, ...w.points.map((p) => p.heat));
    const x = (v) => 45 + (v / maxX) * (width - 60),
      y = (v) => height - 28 - (v / maxY) * (height - 45);
    c.font = "11px system-ui";
    c.fillStyle = dark ? "#b9c9d8" : "#60748a";
    c.strokeStyle = c.fillStyle;
    for (let i = 0; i <= 4; i++) {
      const a = (maxX * i) / 4,
        b = (maxY * i) / 4;
      c.fillText(fmt.format(a), x(a) - 8, height - 8);
      c.fillText(fmt.format(b), 2, y(b) + 4);
    }
    c.strokeStyle = "#c55330";
    c.beginPath();
    c.moveTo(x(0), y(base));
    c.lineTo(x(maxX), y(base + slope * maxX));
    c.stroke();
    c.fillStyle = dark ? "#60c1df" : "#176780";
    w.points.forEach((p) => {
      c.beginPath();
      c.arc(x(p.degree), y(p.heat), 3, 0, Math.PI * 2);
      c.fill();
    });
    el.onpointermove = (e) => {
      const b = el.getBoundingClientRect(),
        p = w.points.reduce(
          (a, p) =>
            !a ||
            Math.hypot(
              x(p.degree) - e.clientX + b.left,
              y(p.heat) - e.clientY + b.top,
            ) <
              Math.hypot(
                x(a.degree) - e.clientX + b.left,
                y(a.heat) - e.clientY + b.top,
              )
              ? p
              : a,
          null,
        );
      el.title = p
        ? `${p.label}: ${fmt.format(p.degree)} Heizgradtage, ${fmt.format(p.heat)} ${w.unit}`
        : "";
    };
  }
  function refresh() {
    (d.weather || []).forEach((w, i) => {
      fit(document.getElementById("weather-fit-" + i), w);
      const labels = w.points.map((p) => p.label.slice(5));
      draw(
        document.getElementById("weather-heat-" + i),
        [w.points.map((p) => p.heat)],
        labels,
        w.unit,
        false,
        [],
        ["Wärme"],
      );
      draw(
        document.getElementById("weather-temp-" + i),
        [w.points.map((p) => p.temp)],
        labels,
        "°C",
        false,
        [],
        ["Temperatur"],
      );
    });
    const months = d.moneyLabels;
    (d.money || []).forEach((m, i) =>
      draw(
        document.getElementById("money-" + i),
        [m.map((v) => v.cost), m.map((v) => v.advance)],
        months,
        "€",
        false,
        [],
        ["Betrag", "Abschlag"],
      ),
    );
    [
      "generation",
      "load",
      "grid_import",
      "grid_export",
      "charge",
      "discharge",
      "self_use",
      "autonomy",
    ].forEach((k) =>
      draw(
        document.getElementById("energy-" + k),
        [
          months.map((_, i) => {
            const e = (d.energy || []).find((e) => e.label === months[i]);
            return e && e[k] != null ? Number(e[k]) : null;
          }),
        ],
        months,
        ["self_use", "autonomy"].includes(k) ? "%" : "kWh",
        false,
        [],
        [""],
      ),
    );
    (d.curves || []).forEach((v, i) => {
      if (v)
        draw(
          document.getElementById("forecast-" + i),
          [d.money[i].map((x) => x.cost), v],
          months,
          "€",
          false,
          [],
          ["Erfasst", "Prognose"],
        );
    });
    (d.cards || []).forEach((c) =>
      draw(
        document.getElementById("chart-" + c.id),
        c.previous.values.some(Number.isFinite)
          ? [c.current.values, c.previous.values]
          : [c.current.values],
        d.labels,
        c.unit,
      ),
    );
    if (d.selected && d.cards && d.cards.length) {
      const c = d.cards[0];
      draw(
        document.getElementById("reading-chart"),
        [c.points.map((p) => p.value)],
        c.points.map((p) => p.label.slice(8) + "." + p.label.slice(5, 7)),
        c.unit,
        true,
        c.points,
      );
    }
  }
  window.addEventListener("resize", refresh);
  matchMedia("(prefers-color-scheme: dark)").addEventListener(
    "change",
    refresh,
  );
  document.querySelectorAll("[data-download]").forEach(
    (b) =>
      (b.onclick = () => {
        const a = document.createElement("a");
        a.download = b.dataset.download + ".png";
        a.href = document.getElementById(b.dataset.download).toDataURL();
        a.click();
      }),
  );
  const toggle = document.getElementById("view-toggle");
  if (toggle) {
    const apply = (on) => {
      document
        .querySelector(".analytics-dashboard")
        .classList.toggle("table-view", on);
      toggle.setAttribute("aria-pressed", String(on));
      toggle.textContent = on ? "Diagrammansicht" : "Tabellenansicht";
      document
        .querySelectorAll(".dash-card details")
        .forEach((x) => (x.open = on));
      if (!on) refresh();
    };
    toggle.onclick = () =>
      apply(toggle.getAttribute("aria-pressed") !== "true");
  }
  document.querySelectorAll("canvas.dash-chart").forEach((el) => {
    const b = document.createElement("button");
    b.type = "button";
    b.textContent = "Vergrößern";
    b.className = "chart-expand";
    el.after(b);
    b.onclick = () => {
      const p = el.closest("article");
      p.classList.toggle("chart-expanded");
      b.textContent = p.classList.contains("chart-expanded")
        ? "Verkleinern"
        : "Vergrößern";
      refresh();
    };
    if (!el.id.startsWith("weather-fit-")) {
      const controls = document.createElement("div");
      controls.className = "chart-zoom";
      const state = { start: 0, size: 0, total: 0 };
      windows.set(el, state);
      const make = (label, action) => {
        const x = document.createElement("button");
        x.type = "button";
        x.className = "chart-expand";
        x.textContent = label;
        x.onclick = () => {
          action();
          refresh();
        };
        controls.append(x);
        return x;
      };
      const zin = make("Zoom +", () => {
        const old = state.size;
        state.size = Math.max(1, Math.ceil(old / 2));
        state.start += Math.floor((old - state.size) / 2);
      });
      const zout = make("Zoom −", () => {
        const old = state.size;
        state.size = Math.min(state.total, old * 2);
        state.start -= Math.floor((state.size - old) / 2);
      });
      const prev = make("← Früher", () => {
        state.start -= Math.max(1, Math.floor(state.size / 2));
      });
      const next = make("Später →", () => {
        state.start += Math.max(1, Math.floor(state.size / 2));
      });
      const reset = make("Gesamt", () => {
        state.start = 0;
        state.size = state.total;
      });
      const info = document.createElement("span");
      info.setAttribute("aria-live", "polite");
      controls.append(info);
      state.update = () => {
        zin.disabled = state.size <= 1;
        zout.disabled = reset.disabled = state.size >= state.total;
        prev.disabled = state.start <= 0;
        next.disabled = state.start + state.size >= state.total;
        info.textContent = state.total
          ? `${state.start + 1}–${state.start + state.size} / ${state.total}`
          : "Keine Werte";
      };
      b.after(controls);
    }
    const full = document.createElement("button");
    full.type = "button";
    full.textContent = "Vollbild";
    full.className = "chart-expand";
    b.after(full);
    full.onclick = async () => {
      try {
        if (document.fullscreenElement) await document.exitFullscreen();
        else if (el.requestFullscreen) await el.requestFullscreen();
        else b.click();
      } catch (e) {
        b.click();
      }
    };
  });
  document.addEventListener("fullscreenchange", refresh);
  refresh();
})();
