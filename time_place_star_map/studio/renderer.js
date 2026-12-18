// Live preview and editable SVG. The file renderer uses the same design table.
const rgb = (h) => [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16));
function editionPalette(id, n) {
  return n ? (id >= 2 ? dark : palettes)[n - 1] : originals[id];
}

function printGeometry(w, h, b) {
  const s = Math.min(w / 420, h / 594);
  return { w, h, b, s, x: (w - 420 * s) / 2, y: (h - 594 * s) / 2 };
}
async function decodeImage(src) {
  let im = new Image();
  im.src = src;
  await im.decode();
  return im;
}
async function prepare(items, tier = "preview") {
  for (let t of items) {
    if (t[0] === "path" && !t.shape) {
      t.shape = new Path2D(t[1]);
      t.low = t[1].match(/^M[^ ]+ ([0-9.-]+)/)?.[1];
    }
    if (t[0] === "img") {
      if (t[7]) {
        if (tier === "print") {
          if (!t.fullIm) {
            t.fullIm = await decodeImage(t[7]);
            t.key = null;
          }
          if (!t.previewIm) t.previewIm = t.fullIm;
          t.im = t.fullIm;
        } else if (tier === "preview") {
          if (!t.previewIm) {
            t.previewIm = await decodeImage(t[6] || t[5]);
            t.key = null;
          }
          t.im = t.previewIm;
        } else {
          if (!t.thumbIm && !t.previewIm && !t.fullIm) {
            t.thumbIm = await decodeImage(t[5]);
            t.key = null;
          }
          t.im = t.previewIm || t.fullIm || t.thumbIm;
        }
      } else if (!t.im) {
        t.im = await decodeImage(t[5]);
        t.fullIm = t.im;
      }
    }
  }
}
function artworkRenderer(id, inks, art, layout) {
  const geometry = () => layout;
  function ink(n) {
    return "#" + inks[id][n];
  }
  function color(t, c) {
    let r = roles[id][c[0]];
    if (id === 1 && r === 1 && !t[3]) r = 3;
    if (id === 0 && r === 1 && t.low > 430 && inks[id][3] !== originals[id][3])
      return ink(3);
    if (inks[id][r] === originals[id][r]) return c[0];
    return ink(r);
  }
  function bitmap(t, full) {
    let src = full
      ? t.fullIm || (!t[7] ? t.im : null)
      : t.previewIm || t.fullIm || t.thumbIm || t.im;
    if (!src) throw Error("高清银河纹理尚未就绪，请重试导出。");
    let key = src.width + "x" + src.height + ":" + inks[id].join() + ":" + full;
    if (key === t.key) return t.bitmap;
    let el = document.createElement("canvas"),
      w = (el.width = full ? src.width : Math.min(src.width, 1200)),
      h = (el.height = Math.round((w * src.height) / src.width));
    let c = el.getContext("2d");
    c.drawImage(src, 0, 0, w, h);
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

  function paint(cv, pixels) {
    const ctx = cv.getContext("2d");
    const { w, h, x, y, s } = layout;
    cv.width = Math.round((pixels * w) / h);
    cv.height = pixels;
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
      pixels > 2400,
    );
  }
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

  return { paint, svg };
}
