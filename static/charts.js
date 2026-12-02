(() => {
  "use strict";
  const d = JSON.parse(document.getElementById("chart-data").textContent),
    colors = ["#8997a8", "#3989c8", "#16836d", "#e58a42", "#9333ea", "#06b6d4"],
    fmt = new Intl.NumberFormat("de-DE", { maximumFractionDigits: 3 });
  const hidden = new Set();
  const legend = document.getElementById("legend");
  d.series.forEach((s, i) => {
    const l = document.createElement("label");
    l.style.display = "inline-block";
    const c = document.createElement("input");
    c.type = "checkbox";
    c.checked = true;
    c.onchange = () => {
      c.checked ? hidden.delete(i) : hidden.add(i);
      draw();
    };
    l.append(c, document.createTextNode(s.name));
    l.style.color = colors[i];
    legend.append(l);
  });
  function plot(id, values, labels, line) {
    const el = document.getElementById(id),
      w = Math.max(280, el.clientWidth),
      h = 320,
      ratio = devicePixelRatio || 1;
    el.width = w * ratio;
    el.height = h * ratio;
    const ctx = el.getContext("2d");
    ctx.scale(ratio, ratio);
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    ctx.fillStyle = dark ? "#243444" : "#ffffff";
    ctx.fillRect(0, 0, w, h);
    const ink = dark ? "#e7edf5" : "#203044";
    const left = 76,
      right = w - 15,
      top = 20,
      bottom = h - 55;
    const nums = values.flat().filter((v) => v !== null);
    const raw = Math.max(1, ...nums),
      min = line && nums.length ? Math.min(...nums) : 0,
      span = Math.max(1, raw - min),
      power = 10 ** Math.floor(Math.log10(span / 4)),
      tick =
        [1, 2, 2.5, 5, 10].map((v) => v * power).find((v) => v >= span / 4) ||
        power * 10,
      low = line ? Math.floor(min / tick) * tick : 0,
      max = Math.max(low + tick, Math.ceil(raw / tick) * tick);
    const step = (right - left) / Math.max(1, labels.length);
    const y = (v) => bottom - ((v - low) / (max - low)) * (bottom - top);
    ctx.font = "12px system-ui";
    ctx.textAlign = "right";
    for (let v = low; v <= max + tick / 100; v += tick) {
      ctx.strokeStyle = dark ? "#435568" : "#e0e6eb";
      ctx.beginPath();
      ctx.moveTo(left, y(v));
      ctx.lineTo(right, y(v));
      ctx.stroke();
      ctx.fillStyle = ink;
      ctx.fillText(fmt.format(v), left - 6, y(v) + 4);
    }
    const hits = [];
    ctx.textAlign = "center";
    labels.forEach((l, i) => {
      if (
        i %
          Math.max(
            1,
            Math.ceil(labels.length / Math.max(3, Math.floor(w / 65))),
          ) ===
        0
      ) {
        ctx.fillStyle = ink;
        ctx.fillText(l, left + (i + 0.5) * step, bottom + 20);
      }
    });
    values.forEach((vs, j) => {
      if (!line && hidden.has(j)) return;
      ctx.strokeStyle = ctx.fillStyle = colors[line ? 2 : j];
      let prev = null;
      vs.forEach((v, i) => {
        if (v === null) {
          prev = null;
          return;
        }
        const x = left + (i + 0.5) * step;
        if (line) {
          if (prev && !d.points[i].reset) {
            ctx.beginPath();
            ctx.moveTo(...prev);
            ctx.lineTo(x, y(v));
            ctx.stroke();
          }
          ctx.beginPath();
          ctx.arc(x, y(v), 4, 0, Math.PI * 2);
          ctx.fill();
          prev = [x, y(v)];
          hits.push({ x, y: y(v), v, label: labels[i] });
        } else {
          const bw = (step * 0.75) / values.length,
            bx = x - step * 0.375 + j * bw;
          ctx.fillRect(
            bx,
            y(v),
            Math.max(1, bw - 2),
            Math.max(0, bottom - y(v)),
          );
          hits.push({
            x: bx + bw / 2,
            y: y(v),
            v,
            label: labels[i] + " " + d.series[j].name,
          });
        }
      });
    });
    el.onpointermove = (e) => {
      const r = el.getBoundingClientRect(),
        x = e.clientX - r.left;
      const hit = hits.reduce(
        (a, b) => (!a || Math.abs(b.x - x) < Math.abs(a.x - x) ? b : a),
        null,
      );
      el.title = hit ? `${hit.label}: ${fmt.format(hit.v)} ${d.unit}` : "";
    };
    if (!nums.length) {
      ctx.fillStyle = ink;
      ctx.fillText("Keine auswertbaren Daten", w / 2, h / 2);
    }
  }
  function draw() {
    plot(
      "bars",
      d.series.map((s) => s.values),
      d.labels,
      false,
    );
    plot(
      "line",
      [d.points.map((p) => p.value)],
      d.points.map((p) => p.label.slice(8) + "." + p.label.slice(5, 7) + "."),
      true,
    );
  }
  window.addEventListener("resize", draw);
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", draw);
  document.querySelectorAll("[data-download]").forEach(
    (b) =>
      (b.onclick = () => {
        const a = document.createElement("a");
        a.download = b.dataset.download + ".png";
        a.href = document.getElementById(b.dataset.download).toDataURL();
        a.click();
      }),
  );
  draw();
})();
