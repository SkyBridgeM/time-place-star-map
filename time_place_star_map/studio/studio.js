const $ = (id) => document.getElementById(id),
  cv = document.querySelector("canvas"),
  ctx = cv.getContext("2d");
const editions = ["Museum", "Editorial", "Celestial", "Archive"];
const originals = [
  ["f6efdc", "183a30", "fff2ca", "162e24", "907243", "ffe6ac"],
  ["fcf7ee", "ce331e", "fff9e8", "ce331e", "24201b", "fff7ed"],
  ["061326", "24518d", "fffaea", "f6d7a1", "ffefd9", "b4e3ff"],
  ["06282b", "06282b", "ebfff9", "e0f4e7", "ffb360", "7fc3bc"],
];
const paletteNames = ["原色", "松烟", "青花", "陶红", "葡萄酒", "黑白"];
const palettes = [
  ["faf4e2", "15392e", "fff7de", "20382b", "835b26", "e9d4a0"],
  ["f3f4ef", "193765", "f0f8ff", "142848", "445593", "adc9eb"],
  ["fff4e6", "ac402a", "fff7dc", "982b17", "342523", "f9c993"],
  ["f4e8e6", "5f2239", "ffe8d8", "551c31", "6f4754", "e6afb4"],
  ["ffffff", "181818", "ffffff", "121212", "313131", "cacaca"],
];
const dark = [
  ["091c19", "226455", "fffae8", "efca85", "e2f3e8", "a4dcca"],
  ["06142d", "265694", "f1faff", "e4ebff", "8fcfff", "99bbec"],
  ["210e10", "a33e2d", "fff6ed", "ffc98f", "ffdfc5", "e5a68a"],
  ["1e0e23", "702d57", "fff8e3", "fbd3af", "f9e6ee", "e6a1c8"],
  ["101010", "515151", "ffffff", "f9f9f9", "e0e0e0", "a5a5a5"],
];
const labels = [
  ["纸色", "星盘", "星点", "主标题与寄语", "坐标与外圈", "版画与网格"],
  ["纸色", "星盘", "星点", "城市主标题", "正文", "连线"],
  ["背景", "星空基色", "星点", "标题与地名", "寄语与行星", "光环与银河"],
  ["纸色", "星盘", "星点", "标题与正文", "黄道与行星", "网格与刻度"],
];
const sizes = {
  A4: [210, 297],
  A3: [297, 420],
  A2: [420, 594],
  A1: [594, 841],
  "20 × 30 cm": [200, 300],
  "30 × 40 cm": [300, 400],
  "40 × 50 cm": [400, 500],
  "40 × 60 cm": [400, 600],
  "50 × 70 cm": [500, 700],
  "60 × 90 cm": [600, 900],
  自定义尺寸: null,
};
for (const [k, v] of Object.entries(sizes))
  $("size").add(
    new Option(
      k + (v && k.startsWith("A") ? "　" + v.join(" × ") + " mm" : ""),
      k,
    ),
  );
let id = 0,
  inks = originals.map((a) => a.slice()),
  serial = 0,
  selected = [0, 0, 0, 0],
  art = null,
  job = false;
$("size").value = "A2";

const rgb = (h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
function getPalette(n) {
  return n ? (id >= 2 ? dark : palettes)[n - 1] : originals[id];
}
function ink(n) {
  return "#" + inks[id][n];
}
function palette(n) {
  dirty = true;
  inks[id] = getPalette(n).slice();
  selected[id] = n;
  controls();
  render();
}
function change(i, h) {
  dirty = true;
  inks[id][i] = h.toLowerCase();
  selected[id] = -1;
  refresh();
  render();
}
function refresh() {
  $("paletteName").textContent = paletteNames[selected[id]] || "自定义";
  document
    .querySelectorAll(".sw")
    .forEach((b, n) => b.classList.toggle("active", n === selected[id]));
}
function controls() {
  $("name").textContent = "0" + (id + 1) + "　" + editions[id];
  $("inks").replaceChildren();
  $("presets").replaceChildren();
  document
    .querySelectorAll(".tile")
    .forEach((b, n) => b.setAttribute("aria-pressed", id === n));
  paletteNames.forEach((n, j) => {
    let b = document.createElement("button");
    b.className = "sw";
    b.title = n;
    b.setAttribute("aria-label", n);
    b.onclick = () => palette(j);
    let v = getPalette(j);
    b.innerHTML =
      '<i style="background:linear-gradient(110deg,#' +
      v[0] +
      " 34%,#" +
      v[1] +
      " 34% 68%,#" +
      v[3] +
      ' 68%)"></i>';
    $("presets").append(b);
  });
  labels[id].forEach((l, i) => {
    let row = document.createElement("div");
    row.className = "ink";
    row.innerHTML =
      '<input type=color aria-label="' +
      l +
      '" value="' +
      ink(i) +
      '"><div><b>' +
      l +
      '</b><input aria-label="' +
      l +
      '色值" class=hex maxlength=7 pattern="#[0-9a-fA-F]{6}" value="' +
      ink(i) +
      '"></div>';
    let [picker, hex] = row.querySelectorAll("input");
    picker.oninput = () => {
      hex.value = picker.value;
      change(i, picker.value.slice(1));
    };
    hex.oninput = () => {
      let h = hex.value.replace(/^#/, "");
      if (/^[a-f0-9]{6}$/i.test(h)) {
        picker.value = "#" + h;
        hex.value = picker.value;
        change(i, h);
      }
    };
    hex.onblur = () => (hex.value = ink(i));
    $("inks").append(row);
  });
  refresh();
}
function dims() {
  return sizes[$("size").value] || [+$("w").value, +$("h").value];
}
function geometry() {
  let [w, h] = dims(),
    b = $("bleed").checked ? 3 : 0,
    s = Math.min(w / 420, h / 594);
  return { w, h, b, s, x: (w - 420 * s) / 2, y: (h - 594 * s) / 2 };
}
function contrast(a, b) {
  function L(h) {
    let [r, g, b] = rgb(h)
      .map((v) => v / 255)
      .map((x) => (x < 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  let x = L(a) + 0.05,
    y = L(b) + 0.05;
  return Math.max(x / y, y / x);
}
function check() {
  let { w, h, b } = geometry(),
    ok =
      w >= 180 &&
      w <= 800 &&
      h <= 1200 &&
      w / h >= 0.6 &&
      w / h <= 0.8 &&
      $("w").validity.valid &&
      $("h").validity.valid;
  if (sizes[$("size").value]) ok = true;
  $("custom").hidden = !!sizes[$("size").value];
  $("save").disabled = !ok || !art || job;
  $("physical").textContent = ok
    ? "PDF " +
      [w + b * 2, h + b * 2].map((x) => +x.toFixed(1)).join(" × ") +
      " mm"
    : "";
  $("status").textContent = ok ? w + " × " + h + " mm" : "尺寸待调整";
  const warnings = [];
  let c = inks[id];
  if (!ok)
    warnings.push("宽度 180–800 mm，高度不超过 1200 mm，宽高比 0.60–0.80。");
  else {
    if (id === 0 && contrast(c[1], c[5]) < 2)
      warnings.push("版画与星盘对比偏低。");
    if (contrast(c[1], c[2]) < 3) warnings.push("星点和星盘颜色太近。");
    if (
      contrast(c[0], c[3]) < 3 ||
      contrast(c[0], c[4]) < 3 ||
      (id === 0 && contrast(c[0], c[1]) < 3)
    )
      warnings.push("文字与纸色对比偏低。");
    if (id === 3 && contrast(c[1], c[4]) < 2)
      warnings.push("黄道线与星盘对比偏低。");
    if (w < 275 && (id === 0 || id === 3))
      warnings.push("小幅刻度较细，建议先打样。");
    if (id === 0 && w >= 500) warnings.push("大幅版画适合远观，建议局部打样。");
  }
  $("warnings").textContent = warnings.join(" ");
  return ok;
}
editions.forEach((name, n) => {
  let b = document.createElement("button");
  b.className = "tile";
  b.innerHTML = '<i style="background:#' + originals[n][1] + '"></i>' + name;
  b.onclick = () => {
    if (n !== id) {
      dirty = true;
      load(n);
    }
  };
  $("editions").append(b);
});
const roles = [
  {
    "#183a30": 1,
    "#12382d": 1,
    "#fff2ca": 2,
    "#162e24": 3,
    "#907243": 4,
    "#faf1d9": 2,
    "#ead5a4": 5,
    "#e9d5ab": 5,
    "#f3d192": 5,
  },
  { "#ce331e": 1, "#fff9e8": 2, "#fff7e4": 2, "#24201b": 4, "#fff7ed": 5 },
  {
    "#fffaea": 2,
    "#ffe4b5": 2,
    "#f6d7a1": 3,
    "#ffefd9": 4,
    "#ffdc99": 4,
    "#b4e3ff": 5,
  },
  {
    "#ebfff9": 2,
    "#e0f4e7": 3,
    "#ffb15e": 4,
    "#ffb360": 4,
    "#7fc3bc": 5,
    "#a0dad5": 5,
  },
];
function color(t, c) {
  let r = roles[id][c[0]];
  if (id === 1 && r === 1 && !t[3]) r = 3;
  if (id === 0 && r === 1 && t.low > 430 && inks[id][3] !== originals[id][3])
    return ink(3);
  if (inks[id][r] === originals[id][r]) return c[0];
  return ink(r);
}
function bitmap(t, full) {
  let key = inks[id].join() + full;
  if (key === t.key) return t.bitmap;
  let el = document.createElement("canvas"),
    w = (el.width = full ? t.im.width : Math.min(t.im.width, 1200)),
    h = (el.height = Math.round((w * t.im.height) / t.im.width));
  let c = el.getContext("2d");
  c.drawImage(t.im, 0, 0, w, h);
  let sky = rgb(inks[id][1]),
    accent = rgb(inks[id][5]),
    bg = rgb(inks[id][0]);
  let data = c.getImageData(0, 0, w, h),
    a = data.data;
  if (id === 0) {
    for (let j = 0; j < a.length; j += 4) {
      a[j + 3] = a[j];
      for (let k = 0; k < 3; k++) a[j + k] = accent[k];
    }
  } else {
    let same = inks[id].every(
      (v, i) => ![0, 1, 5].includes(i) || v === originals[id][i],
    );
    const delta = sky.map((v, k) => v - [36, 81, 141][k]),
      hi = accent.map((v, k) => v - [180, 227, 255][k]),
      base = bg.map((v, k) => v - [6, 19, 38][k]);
    for (let j = 0; j < a.length; j += 4) {
      const x = (((j / 4) % w) + 0.5) / w - 0.5,
        y = (Math.floor(j / 4 / w) + 0.5) / h - 0.5,
        r = x * x + y * y;
      if (r > 0.244) {
        for (let k = 0; k < 3; k++) a[j + k] = bg[k];
        continue;
      }
      if (same) continue;
      let l = Math.max(0, Math.min(1, (a[j + 1] - 19) / 62)),
        p = Math.min(1, Math.max(0, (a[j + 1] - 81) / 140));
      let outer = r > 0.1927;
      for (let k = 0; k < 3; k++)
        a[j + k] += outer
          ? base[k] * (1 - l) + hi[k] * l
          : delta[k] * (0.55 + 0.45 * l) * (1 - p) + hi[k] * p;
    }
  }
  c.putImageData(data, 0, 0);
  t.key = key;
  t.bitmap = el;
  return el;
}
function scene(out, full) {
  const { x, y, s } = geometry(),
    sx = 1 / s;
  if (id === 3) out.circle(210, 253, 172, ink(1), 1);
  for (let t of art) {
    if (t[0] === "dot") {
      out.circle(
        t[1],
        t[2],
        Math.max(t[3], 0.09 * sx),
        color(t, t[4]),
        t[4][1],
      );
      continue;
    }
    if (t[0] === "img") {
      out.image(t, bitmap(t, full));
      continue;
    }
    let [_, d, fill, edge, lw] = t;
    let dy = 0;
    if (
      y > 0 &&
      ((!edge && fill && t[5] === 20) || (edge && t[5] === 8 && +t.low > 450))
    ) {
      let n = +t.low;
      if (n < [44, 136, 41, 54][id]) dy = (-0.55 * y) / s;
      if (n > [438, 537, 449, 455][id]) dy = (0.55 * y) / s;
    }
    out.path(
      t,
      fill && [color(t, fill), fill[1]],
      edge && [color(t, edge), edge[1]],
      Math.max(lw, 0.115 * sx),
      dy,
    );
  }
}
let pending = 0;
function render() {
  if (!check() || !art) {
    cv.style.visibility = "hidden";
    return;
  }
  cv.style.visibility = "visible";
  cancelAnimationFrame(pending);
  pending = requestAnimationFrame(draw);
}
function draw() {
  if (!art || !check()) return;
  let { x, y, s, w, h } = geometry(),
    box = $("stage"),
    scale = Math.min((box.clientWidth - 32) / w, (box.clientHeight - 36) / h);
  cv.style.width = w * scale + "px";
  cv.style.height = h * scale + "px";
  cv.width = Math.round((2400 * w) / h);
  cv.height = 2400;
  let z = cv.height / h;
  ctx.fillStyle = ink(0);
  ctx.fillRect(0, 0, cv.width, cv.height);
  ctx.setTransform(z * s, 0, 0, z * s, z * x, z * y);
  scene(
    {
      circle(x, y, r, col, a) {
        ctx.beginPath();
        ctx.arc(x, y, r, 0, Math.PI * 2);
        ctx.fillStyle = col;
        ctx.globalAlpha = a;
        ctx.fill();
      },
      image(t, img) {
        ctx.globalAlpha = 1;
        ctx.drawImage(img, t[1], t[2], t[3], t[4]);
      },
      path(t, f, e, l, dy) {
        if (dy) ctx.translate(0, dy);
        if (f) {
          ctx.fillStyle = f[0];
          ctx.globalAlpha = f[1];
          ctx.fill(t.shape);
        }
        if (e) {
          ctx.lineWidth = l;
          ctx.strokeStyle = e[0];
          ctx.globalAlpha = e[1];
          ctx.stroke(t.shape);
        }
        if (dy) ctx.translate(0, -dy);
      },
    },
    false,
  );
}
const enc = new TextEncoder(),
  bytes = (s) => enc.encode(s),
  num = (n) => String(+n.toFixed(5));
function pdf() {
  const { w, h, s, x, y, b } = geometry(),
    u = 72 / 25.4,
    W = (w + 2 * b) * u,
    H = (h + 2 * b) * u;
  const colors = (h) =>
    rgb(h.slice(1))
      .map((v) => num(v / 255))
      .join(" ");
  let objs = [null, null, null, null],
    alphas = new Map(),
    pics = [],
    cmd = [];
  function alpha(a) {
    let n = Math.round(a * 100);
    if (!alphas.has(n)) {
      alphas.set(n, objs.length);
      objs.push(
        "<< /Type /ExtGState /ca " + n / 100 + " /CA " + n / 100 + " >>",
      );
    }
    return "/a" + n + " gs ";
  }
  function paint(col, a, stroke = false) {
    return alpha(a) + colors(col) + (stroke ? " RG " : " rg ");
  }
  cmd.push(
    paint(ink(0), 1) + "0 0 " + num(W) + " " + num(H) + " re f",
    num(s * u) +
      " 0 0 " +
      num(-s * u) +
      " " +
      num((x + b) * u) +
      " " +
      num(H - (y + b) * u) +
      " cm",
  );
  scene(
    {
      circle(x, y, r, col, a) {
        let k = r * 0.55228475;
        const p = (...vs) => vs.map(num).join(" ");
        cmd.push(
          paint(col, a) +
            p(x + r, y) +
            " m " +
            p(x + r, y + k, x + k, y + r, x, y + r) +
            " c " +
            p(x - k, y + r, x - r, y + k, x - r, y) +
            " c " +
            p(x - r, y - k, x - k, y - r, x, y - r) +
            " c " +
            p(x + k, y - r, x + r, y - k, x + r, y) +
            " c f",
        );
      },
      path(t, f, e, l, dy) {
        if (!t.ops)
          t.ops = t[1].replace(
            /([MLCZ])([^MLCZ]*)/g,
            (_, k, v) => v + " " + { M: "m", L: "l", C: "c", Z: "h" }[k] + " ",
          );
        if (dy) cmd.push("q 1 0 0 1 0 " + num(dy) + " cm");
        if (f) cmd.push(paint(...f) + t.ops + "f");
        if (e) cmd.push(paint(...e, true) + num(l) + " w " + t.ops + "S");
        if (dy) cmd.push("Q");
      },
      image(t, img) {
        let mask = "",
          key = "/im" + pics.length;
        if (id === 0) {
          const px = img
              .getContext("2d")
              .getImageData(0, 0, img.width, img.height).data,
            opacity = new Uint8Array(px.length / 4);
          for (let j = 0; j < opacity.length; j++) opacity[j] = px[4 * j + 3];
          mask = " /SMask " + objs.length + " 0 R ";
          objs.push([
            bytes(
              "<< /Type /XObject /Subtype /Image /Width " +
                img.width +
                " /Height " +
                img.height +
                " /ColorSpace /DeviceGray /BitsPerComponent 8 /Length " +
                opacity.length +
                " >>\nstream\n",
            ),
            opacity,
            bytes("\nendstream"),
          ]);
          const solid = document.createElement("canvas");
          solid.width = img.width;
          solid.height = img.height;
          let g = solid.getContext("2d");
          g.fillStyle = ink(5);
          g.fillRect(0, 0, img.width, img.height);
          img = solid;
        }
        let data = Uint8Array.from(
          atob(img.toDataURL("image/jpeg", 0.98).split(",")[1]),
          (c) => c.charCodeAt(0),
        );
        pics.push(key + " " + objs.length + " 0 R");
        objs.push([
          bytes(
            "<< /Type /XObject /Subtype /Image /Width " +
              img.width +
              " /Height " +
              img.height +
              " /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode " +
              mask +
              " /Length " +
              data.length +
              " >>\nstream\n",
          ),
          data,
          bytes("\nendstream"),
        ]);
        cmd.push(
          "q " +
            alpha(1) +
            [t[3], 0, 0, -t[4], t[1], t[2] + t[4]].map(num).join(" ") +
            " cm " +
            key +
            " Do Q",
        );
      },
    },
    true,
  );
  let stream = cmd.join("\n"),
    extent = "[0 0 " + num(W) + " " + num(H) + "]",
    trim = "[" + [b * u, b * u, W - b * u, H - b * u].map(num).join(" ") + "]";
  objs[1] =
    "<< /Type /Catalog /Pages 2 0 R /ViewerPreferences << /PrintScaling /None >> >>";
  objs[2] = "<< /Type /Pages /Kids [3 0 R] /Count 1 >>";
  objs[3] =
    "<< /Type /Page /Parent 2 0 R /MediaBox " +
    extent +
    " /TrimBox " +
    trim +
    " /BleedBox " +
    extent +
    " /Resources << /ExtGState << " +
    [...alphas].map(([a, n]) => "/a" + a + " " + n + " 0 R").join(" ") +
    " >> /XObject << " +
    pics.join(" ") +
    " >> >> /Contents " +
    objs.length +
    " 0 R >>";
  objs.push(
    "<< /Length " + stream.length + " >>\nstream\n" + stream + "\nendstream",
  );
  let parts = [],
    length = 0,
    xref = ["0000000000 65535 f "];
  function push(s) {
    if (typeof s === "string") s = bytes(s);
    parts.push(s);
    length += s.length;
  }
  push("%PDF-1.5\n%âãÏÓ\n");
  for (let n = 1; n < objs.length; n++) {
    xref.push(String(length).padStart(10, "0") + " 00000 n ");
    push(n + " 0 obj\n");
    if (Array.isArray(objs[n])) objs[n].forEach(push);
    else push(objs[n]);
    push("\nendobj\n");
  }
  push(
    "xref\n0 " +
      objs.length +
      "\n" +
      xref.join("\n") +
      "\ntrailer\n<< /Size " +
      objs.length +
      " /Root 1 0 R >>\nstartxref\n" +
      length +
      "\n%%EOF\n",
  );
  return new Blob(parts, { type: "application/pdf" });
}
function zoom() {
  let on = $("stage").classList.toggle("zoom");
  $("zoom").textContent = on ? "还原" : "放大";
  cv.style.transformOrigin = "50% 50%";
}
cv.onclick = $("zoom").onclick = zoom;
$("stage").onpointermove = (e) => {
  if (!$("stage").classList.contains("zoom")) return;
  let r = $("stage").getBoundingClientRect();
  cv.style.transformOrigin = [
    (e.clientX - r.x - r.width / 2) / cv.clientWidth,
    (e.clientY - r.y - r.height / 2) / cv.clientHeight,
  ]
    .map((n) => Math.max(0, Math.min(100, (0.5 + n) * 100)) + "%")
    .join(" ");
};
$("reset").onclick = () => palette(0);
let dirty = false,
  searchSeq = 0,
  timer,
  isDemo = false,
  offset = null;
const options = ["lines", "labels", "engravings", "moon", "sun"];
const fields = {
  date: "date",
  time: "clock",
  place: "place",
  display_place: "label",
  latitude: "lat",
  longitude: "lon",
  timezone: "zone",
  time_precision: "precision",
};
const sample = {
  event: {
    place: "Shanghai",
    display_place: "上海",
    latitude: 31.23,
    longitude: 121.47,
    timezone: "Asia/Shanghai",
    date: "2024-01-01",
    time: "20:00",
  },
  display_metadata: {
    title: "Shanghai",
    custom_message: "那天，我们一起抬头看星星。",
  },
};
function toast(msg) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = msg;
  timer = setTimeout(() => ($("toast").hidden = true), 4500);
}
function tab(name) {
  for (let b of document.querySelectorAll("[data-tab]")) {
    const on = b.dataset.tab === name;
    b.setAttribute("aria-pressed", on);
    $(b.dataset.tab).hidden = !on;
  }
  document.querySelector(".panels").scrollTop = 0;
}
document
  .querySelectorAll("[data-tab]")
  .forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
function updateMeta() {
  $("caption").textContent =
    (isDemo ? "示例 · " : "") +
    ($("label").value || $("place").value || "未设置地点");
  $("meta").textContent = [
    $("date").value.replaceAll("-", "."),
    $("clock").value,
    offset ? "UTC" + offset : "",
  ]
    .filter(Boolean)
    .join("　");
}
function clearArtwork(msg) {
  serial++;
  art = null;
  cv.style.visibility = "hidden";
  $("notice").textContent = msg;
  $("facts").textContent = "";
  $("generate").hidden = false;
  $("generate").disabled = false;
  $("exports").hidden = true;
  $("hint").textContent = "按观测地点和当地时间重新计算";
  updateMeta();
  check();
}
function edited(e) {
  dirty = true;
  const key = e.target.id;
  if (key === "heading" || key === "message") e.target.dataset.example = "";
  if (["date", "clock", "lat", "lon", "zone", "place", "label"].includes(key)) {
    for (const k of ["heading", "message"]) {
      if ($(k).dataset.example) $(k).value = "";
      $(k).dataset.example = "";
    }
  }
  if (key === "fold") offset = null;
  isDemo = false;
  if (["date", "clock", "place", "lat", "lon", "zone"].includes(key)) {
    $("fold").replaceChildren();
    $("ambiguous").hidden = true;
    offset = null;
  }
  if (["lat", "lon", "zone"].includes(key)) {
    searchSeq++;
    $("results").replaceChildren();
  }
  if (key === "place") {
    searchSeq++;
    $("results").replaceChildren();
    for (let k of ["lat", "lon", "zone"]) $(k).value = "";
    if (!$("label").dataset.manual) $("label").value = "";
  }
  if (key === "label") $("label").dataset.manual = $("label").value ? "1" : "";
  if (["lat", "lon"].includes(key)) $("zone").value = "";
  clearArtwork("设置已更改，点击「生成星图」更新预览。");
}
for (let el of document.querySelectorAll(
  "#moment input:not(#picker input),#moment select,#words input",
))
  el.addEventListener("input", edited);
for (let key of ["w", "h", "size", "bleed"])
  $(key).oninput = () => {
    dirty = true;
    render();
  };
function payload() {
  let event = {};
  for (let [key, field] of Object.entries(fields))
    event[key] = $(field).value.trim();
  for (let k of ["latitude", "longitude"])
    if (event[k] !== "") event[k] = +event[k];
  if ($("fold").value !== "") event.fold = +$("fold").value;
  if (offset) event.utc_offset = offset;
  return {
    event,
    heading:
      id === 2 && $("heading").dataset.example ? "" : $("heading").value.trim(),
    message: $("message").value,
    edition: editions[id].toLowerCase(),
    options: Object.fromEntries(options.map((k) => [k, $(k).checked])),
  };
}
async function api(operation, payload) {
  const res = await fetch("/studio/api/" + operation, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.headers.get("content-type")?.includes("json"))
    throw new Error("服务暂时不可用，请检查本地程序。");
  const obj = await res.json();
  if (!res.ok) throw new Error(obj.error || "请检查输入。");
  return obj;
}
$("search").onclick = async () => {
  let query = $("place").value.trim(),
    seq = ++searchSeq;
  if (!query) {
    toast("请先输入地名");
    return;
  }
  $("results").textContent = "正在查询…";
  try {
    const list = await api("search", { query });
    if (seq !== searchSeq) return;
    $("results").textContent = list.length
      ? "选择一个结果确认地点"
      : "没有匹配项，可以直接输入经纬度。";
    for (const v of list) {
      const b = document.createElement("button");
      b.textContent =
        v.display_name +
        " · " +
        v.latitude.toFixed(3) +
        ", " +
        v.longitude.toFixed(3);
      b.onclick = () => {
        edited({ target: $("place") });
        $("place").value = query;
        $("lat").value = v.latitude;
        $("lon").value = v.longitude;
        $("zone").value = v.timezone || "";
        updateMeta();
      };
      $("results").append(b);
    }
  } catch (e) {
    if (seq === searchSeq)
      $("results").textContent = "地名查询失败。可手动输入经纬度和时区。";
  }
};
$("place").onkeydown = (e) => {
  if (e.key === "Enter" && !e.isComposing) $("search").click();
};
function foldOptions(map, value) {
  $("ambiguous").hidden = !Object.keys(map).length;
  $("fold").replaceChildren(new Option("选择第一次或第二次", ""));
  for (let [k, v] of Object.entries(map))
    $("fold").add(new Option((+k ? "第二次" : "第一次") + " · UTC" + v, k));
  $("fold").value = value ?? "";
}
async function load(n) {
  if (job) return;
  if ($("stage").classList.contains("zoom")) zoom();
  id = n;
  if ($("heading").dataset.example)
    $("heading").value = id === 2 ? "" : sample.display_metadata.title;
  controls();
  clearArtwork("正在计算星位和排版…");
  for (let k of options)
    $(k).parentElement.hidden =
      (k === "lines" && id === 2) ||
      (k === "labels" && ![0, 3].includes(id)) ||
      (k === "engravings" && id !== 0);
  if (!picker.validate()) {
    tab("moment");
    $("notice").textContent = $("momentError").textContent;
    return;
  }
  const seq = serial,
    req = payload(),
    ev = req.event;
  if (
    !ev.date ||
    !ev.time ||
    !ev.place ||
    ev.latitude === "" ||
    ev.longitude === ""
  ) {
    $("notice").textContent = "填写日期、时间和地点，搜索确认或手动输入坐标。";
    tab("moment");
    return;
  }
  $("generate").disabled = true;
  try {
    const answer = await api("render", req);
    if (seq !== serial) return;
    foldOptions(answer.offsets, answer.fold);
    if (!answer.items) {
      tab("moment");
      $("notice").textContent = "这个时间出现两次，请选择对应的 UTC 偏移。";
      return;
    }
    for (let t of answer.items) {
      if (t[0] === "path") {
        t.shape = new Path2D(t[1]);
        t.low = t[1].match(/^M[^ ]+ ([0-9.-]+)/)?.[1];
      }
      if (t[0] === "img") {
        let im = new Image();
        im.src = t[5];
        await im.decode();
        t.im = im;
      }
    }
    if (seq !== serial) return;
    art = answer.items;
    offset = answer.offset;
    $("zone").value = answer.timezone;
    updateMeta();
    $("facts").textContent =
      answer.stars.toLocaleString() +
      " 颗恒星 · 星等 ≤ 6.5 · 北上东左 · " +
      answer.utc;
    $("hint").textContent =
      answer.stars.toLocaleString() +
      " 颗恒星 · " +
      ($("format").value === "PNG"
        ? "长边 2400 px · 无出血"
        : "RGB · 预览为裁切后的画面");
    $("notice").textContent = "";
    $("generate").hidden = true;
    $("exports").hidden = false;
    render();
  } catch (e) {
    if (seq === serial) $("notice").textContent = e.message;
  } finally {
    if (seq === serial) $("generate").disabled = false;
  }
}
$("generate").onclick = () => load(id);
function restore(c, demo = false) {
  const st = c.studio || {},
    ev = c.event || {},
    pr = c.print || {},
    dm = c.display_metadata || {};
  const index = editions.findIndex((s) => s.toLowerCase() === st.edition);
  const colors = st.inks || originals;
  if (
    !Array.isArray(colors) ||
    colors.length !== 4 ||
    !colors.every(
      (a) =>
        Array.isArray(a) &&
        a.length === 6 &&
        a.every((h) => typeof h === "string" && /^[a-f0-9]{6}$/i.test(h)),
    )
  )
    throw Error("项目中的颜色格式无效。");
  if (typeof pr.paper_size !== "string" && pr.paper_size != null)
    throw Error("项目尺寸无效。");
  if (st.edition && index === -1) throw Error("此版式需要更新的应用版本。");
  searchSeq++;
  $("results").replaceChildren();
  $("toast").hidden = true;
  isDemo = demo;
  dirty = false;
  for (const [k, f] of Object.entries(fields)) $(f).value = ev[k] ?? "";
  picker.restore();
  $("precision").value = ev.time_precision || "exact";
  $("heading").value = dm.title || "";
  $("message").value = dm.custom_message || "";
  for (const k of ["heading", "message"])
    $(k).dataset.example = demo ? "1" : "";
  $("format").value = "PDF";
  $("save").textContent = buttonText();
  $("label").dataset.manual =
    !demo && ev.display_place && ev.display_place !== ev.place ? "1" : "";
  offset = ev.utc_offset || null;
  foldOptions({}, null);
  if (ev.fold === 0 || ev.fold === 1) {
    $("fold").add(new Option(String(ev.fold), String(ev.fold)));
    $("fold").value = ev.fold;
  }
  for (let k of options) $(k).checked = st.options?.[k] ?? k !== "sun";
  $("w").value = pr.width_mm || 420;
  $("h").value = pr.height_mm || 594;
  $("size").value =
    Object.keys(sizes).find(
      (k) =>
        k.toLowerCase() === pr.paper_size?.toLowerCase() ||
        sizes[k]?.join(",") === [pr.width_mm, pr.height_mm].join(","),
    ) || (pr.width_mm ? "自定义尺寸" : "A2");
  $("bleed").checked = +pr.bleed_mm === 3;
  inks = colors.map((c) => c.slice());
  selected = inks.map((v, i) =>
    [originals[i], ...(i >= 2 ? dark : palettes)].findIndex(
      (a) => a.join() === v.join(),
    ),
  );
  tab("design");
  load(Math.max(index, 0));
}
function confirmReset() {
  return !dirty || confirm("有尚未下载保存的修改。要放弃这些修改吗？");
}
$("fresh").onclick = () => {
  if (confirmReset()) restore({});
};
$("open").onclick = () => $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  $("file").value = "";
  if (!file) return;
  try {
    if (file.size > 1000000) throw Error("项目文件过大。");
    const c = await api("open", { data: await file.text() });
    if (
      !c.studio &&
      !confirm(
        "这是旧版项目。导入时间、地点和文字并套用工作室设计？原文件将保持不变。",
      )
    )
      return;
    if (confirmReset()) restore(c);
  } catch (e) {
    toast(e.message);
  }
};
function fileName() {
  return (
    ($("place")
      .value.trim()
      .replace(/[^\p{L}\d_-]/gu, "-")
      .slice(0, 40) || "StarMap") +
    "-" +
    $("date").value +
    "-" +
    editions[id]
  );
}
function download(blob, suffix) {
  let link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = fileName() + suffix;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}
$("project").onclick = () => {
  if (!picker.validate()) {
    tab("moment");
    toast($("momentError").textContent);
    return;
  }
  if (!check()) {
    toast("请先修正尺寸。");
    return;
  }
  const { event, heading, message, edition, options } = payload(),
    { w, h, b } = geometry();
  let doc = {
    format: "time-place-star-map",
    version: "1.4.1",
    schema_version: "1.3.0",
    config: {
      event,
      display_metadata: { title: heading, custom_message: message },
      print: {
        paper_size: $("size").value.startsWith("A")
          ? $("size").value
          : "custom",
        width_mm: w,
        height_mm: h,
        bleed_mm: b,
      },
      studio: { edition, inks, options },
    },
  };
  download(
    new Blob([JSON.stringify(doc, null, 2)], {
      type: "application/octet-stream",
    }),
    ".starmap",
  );
  dirty = false;
  toast("已请求下载项目文件，可用「打开」恢复。");
};
window.onbeforeunload = (e) => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = "";
  }
};
function svg() {
  const { w, h, b, s, x, y } = geometry();
  const body = [
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
      (w + 2 * b) +
      'mm" height="' +
      (h + 2 * b) +
      'mm" viewBox="0 0 ' +
      (w + 2 * b) +
      " " +
      (h + 2 * b) +
      '"><rect width="100%" height="100%" fill="' +
      ink(0) +
      '"/><g transform="translate(' +
      (x + b) +
      " " +
      (y + b) +
      ") scale(" +
      s +
      ')">',
  ];
  scene(
    {
      circle(x, y, r, c, a) {
        body.push(
          '<circle cx="' +
            x +
            '" cy="' +
            y +
            '" r="' +
            r +
            '" fill="' +
            c +
            '" opacity="' +
            a +
            '"/>',
        );
      },
      path(t, f, e, l, dy) {
        body.push(
          '<path d="' +
            t[1] +
            '" transform="translate(0 ' +
            dy +
            ')" fill="' +
            (f?.[0] || "none") +
            '" fill-opacity="' +
            (f?.[1] ?? 1) +
            '" stroke="' +
            (e?.[0] || "none") +
            '" stroke-width="' +
            l +
            '" stroke-opacity="' +
            (e?.[1] ?? 1) +
            '"/>',
        );
      },
      image(t, img) {
        body.push(
          '<image x="' +
            t[1] +
            '" y="' +
            t[2] +
            '" width="' +
            t[3] +
            '" height="' +
            t[4] +
            '" href="' +
            img.toDataURL(id === 0 ? "image/png" : "image/jpeg", 0.98) +
            '"/>',
        );
      },
    },
    true,
  );
  body.push("</g></svg>");
  return new Blob(body, { type: "image/svg+xml" });
}
function buttonText() {
  return "导出 " + $("format").value + "　↓";
}
$("format").onchange = () => {
  $("save").textContent = buttonText();
  $("hint").textContent =
    $("format").value === "PNG"
      ? "长边 2400 px · 无出血"
      : "RGB · 预览为裁切后的画面";
};
$("save").onclick = async () => {
  if (!check() || job || !art) return;
  job = true;
  $("save").disabled = true;
  $("save").textContent = "正在生成…";
  try {
    const fmt = $("format").value,
      suffix =
        "-" +
        dims().join("x") +
        "mm" +
        ($("bleed").checked && fmt !== "PNG" ? "-bleed3" : "") +
        "." +
        fmt.toLowerCase();
    if (fmt === "PNG") {
      draw();
      download(await new Promise((r) => cv.toBlob(r)), suffix);
    } else download(fmt === "PDF" ? pdf() : svg(), suffix);
  } catch (e) {
    toast("导出失败：" + e.message);
  } finally {
    job = false;
    $("save").textContent = buttonText();
    check();
  }
};
new ResizeObserver(render).observe($("stage"));
// Keep the project format independent of the visible segmented editor.
function createMomentPicker() {
  const fields = [...document.querySelectorAll("#picker input")];
  const grid = $("numbers"),
    panel = $("choices");
  const pad = (n) => String(n).padStart(2, "0");
  const min = [1, 1, 1, 0, 0, 0];
  const clamp = (n, a, b) => Math.max(a, Math.min(n, b));
  let active = -1,
    startYear;
  const value = (i) => Number(fields[i].value);
  const today = new Date();
  function max(i) {
    if (i !== 2) return [9999, 12, null, 23, 59, 59][i];
    const y = value(0),
      m = value(1);
    if (m === 2)
      return y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0) ? 29 : 28;
    return [4, 6, 9, 11].includes(m) ? 30 : 31;
  }
  function valid(i) {
    const text = fields[i].value;
    return (
      text !== "" &&
      (i !== 0 || text.length === 4) &&
      value(i) >= min[i] &&
      value(i) <= max(i)
    );
  }
  function sync(i) {
    const date = i < 3;
    const target = date ? $("date") : $("clock");
    const parts = date
      ? [0, 1, 2]
      : fields[5].value === ""
        ? [3, 4]
        : [3, 4, 5];
    target.value = parts.every(valid)
      ? parts
          .map((k) => (k === 0 ? fields[k].value : pad(value(k))))
          .join(date ? "-" : ":")
      : "";
    target.dispatchEvent(new Event("input"));
    validate(false);
  }
  function validate(requireComplete = true) {
    let error = "";
    fields.forEach((el, i) => {
      const bad = el.value !== "" && !valid(i);
      el.setAttribute("aria-invalid", String(bad));
      if (bad && !error)
        error =
          i === 0
            ? "请输入四位年份。"
            : el.getAttribute("aria-label") +
              "的范围是 " +
              min[i] +
              "–" +
              max(i) +
              "。";
    });
    if (!error && requireComplete) {
      if (!$("date").value && fields.slice(0, 3).some((el) => el.value))
        error = "请补全年、月、日。";
      else if (!$("clock").value && fields.slice(3).some((el) => el.value))
        error = "请填入小时和分钟，秒可留空。";
    }
    $("momentError").textContent = error;
    return !error;
  }
  function close() {
    panel.hidden = true;
    fields.forEach((el) => el.classList.remove("current"));
    active = -1;
  }
  function draw() {
    const i = active;
    if (i < 0) return;
    grid.replaceChildren();
    $("prevYears").hidden = $("nextYears").hidden = i !== 0;
    $("collapse").hidden = i === 0;
    $("prevYears").disabled = startYear <= 1;
    $("nextYears").disabled = startYear + 19 >= 9999;
    const calendar = i === 2 && valid(0) && valid(1);
    $("pickerTitle").textContent =
      i === 0
        ? startYear + " – " + (startYear + 19)
        : calendar
          ? value(0) + " 年 " + value(1) + " 月"
          : fields[i].getAttribute("aria-label");
    grid.style.setProperty("--columns", [4, 4, 7, 6, 10, 10][i]);
    grid.toggleAttribute("data-dense", i >= 4);
    if (calendar) {
      const first = new Date(0);
      first.setUTCFullYear(value(0), value(1) - 1, 1);
      for (const name of "一二三四五六日") {
        const label = document.createElement("span");
        label.textContent = name;
        grid.append(label);
      }
      for (let j = 0; j < (first.getUTCDay() + 6) % 7; j++)
        grid.append(document.createElement("span"));
    }
    const first = i === 0 ? startYear : min[i],
      last = i === 0 ? startYear + 19 : max(i);
    for (let n = first; n <= last; n++) {
      const button = document.createElement("button");
      button.textContent = i === 1 ? n + " 月" : i >= 3 ? pad(n) : String(n);
      button.setAttribute("aria-pressed", String(valid(i) && value(i) === n));
      button.onclick = () => {
        write(i, n);
        if (i === 0 || i === 1 || i === 3)
          fields[i + 1].focus({ preventScroll: true });
        else close();
      };
      grid.append(button);
    }
  }
  function open(i) {
    if (active !== i) resetScroll();
    active = i;
    startYear = clamp(
      Math.floor((valid(0) ? value(0) : today.getFullYear()) / 20) * 20,
      1,
      9980,
    );
    fields.forEach((el, k) => el.classList.toggle("current", i === k));
    panel.hidden = false;
    draw();
    if (matchMedia("(max-width: 760px)").matches) {
      requestAnimationFrame(() => {
        if (panel.hidden) return;
        const overlap =
          panel.getBoundingClientRect().bottom +
          6 -
          document.querySelector(".actions").getBoundingClientRect().top;
        if (overlap > 0) window.scrollBy(0, overlap);
      });
    }
  }
  function page(count) {
    startYear = clamp(startYear + 20 * count, 1, 9980);
    draw();
  }
  $("prevYears").onclick = () => page(-1);
  $("nextYears").onclick = () => page(1);
  $("collapse").onclick = close;
  function write(i, n) {
    const formatted = String(n).padStart(fields[i].maxLength, "0");
    if (fields[i].value !== formatted) {
      fields[i].value = formatted;
      sync(i);
    }
  }
  function step(i, delta) {
    const base = valid(i)
      ? value(i)
      : [today.getFullYear(), today.getMonth() + 1, 1, 0, 0, 0][i];
    const count = max(i) - min[i] + 1;
    write(
      i,
      i === 0
        ? clamp(base + delta, 1, 9999)
        : min[i] + ((base - min[i] + delta + count) % count),
    );
    open(i);
    fields[i].select();
  }
  fields.forEach((el, i) => {
    el.onfocus = () => {
      open(i);
      el.select();
    };
    el.onclick = () => {
      if (active !== i) open(i);
      el.select();
    };
    el.onblur = () => {
      if (i && valid(i)) el.value = pad(value(i));
    };
    el.oninput = () => {
      el.value = el.value.replace(/\D/g, "");
      sync(i);
      open(i);
      if (el.value.length === el.maxLength && valid(i) && [0, 1, 3].includes(i))
        fields[i + 1].focus({ preventScroll: true });
    };
    el.onkeydown = (e) => {
      if (e.key === "Escape" || e.key === "Enter") {
        e.preventDefault();
        close();
        el.blur();
      } else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
        e.preventDefault();
        step(i, e.key === "ArrowUp" ? 1 : -1);
      } else if (i === 0 && ["PageUp", "PageDown"].includes(e.key)) {
        e.preventDefault();
        page(e.key === "PageUp" ? -1 : 1);
      }
    };
  });
  let distance = 0,
    lastTime = 0,
    previousDirection = 0;
  function resetScroll() {
    distance = lastTime = previousDirection = 0;
  }
  // Accumulate fine trackpad motion. Rapid consecutive notches step faster.
  $("picker").addEventListener(
    "wheel",
    (e) => {
      if (
        active < 0 ||
        e.ctrlKey ||
        !e.deltaY ||
        Math.abs(e.deltaX) > Math.abs(e.deltaY)
      )
        return;
      const paging = active === 0 && panel.contains(e.target);
      if (!paging) {
        if (e.target !== fields[active] || document.activeElement !== e.target)
          return;
      }
      e.preventDefault();
      const now = performance.now(),
        delta =
          e.deltaY * (e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 120 : 1);
      const fast =
        now - lastTime < 85 &&
        Math.sign(delta) === previousDirection &&
        Math.abs(delta) > 15;
      if (now - lastTime > 170 || distance * delta < 0) distance = 0;
      lastTime = now;
      previousDirection = Math.sign(delta);
      distance += delta;
      const threshold = paging ? 100 : 90;
      if (Math.abs(distance) < threshold) return;
      const dir = Math.sign(distance);
      distance %= threshold;
      if (paging) page(-dir);
      else step(active, -dir * (fast ? [3, 2, 2, 2, 3, 3][active] : 1));
    },
    { passive: false },
  );
  document.addEventListener("click", (e) => {
    if (!e.composedPath().includes($("picker"))) close();
  });
  $("picker").addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
  });
  return {
    validate,
    restore() {
      close();
      $("momentError").textContent = "";
      const values = [
        ...($("date").value || "--").split("-"),
        ...$("clock").value.split(":"),
      ];
      fields.forEach((el, i) => {
        el.value = values[i] || "";
        el.removeAttribute("aria-invalid");
      });
    },
  };
}
const picker = createMomentPicker();

restore(sample, true);
