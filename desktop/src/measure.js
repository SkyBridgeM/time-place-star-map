// Compiled only into the private DMG. Drive the same UI and IPC as a user.
(async () => {
  const wait = ms => invoke("wait", { ms });
  const invoke = (action, args = {}) =>
    window.__TAURI_INTERNALS__.invoke("document_io", { action, args });
  const assert = (ok, name) => { if (!ok) throw Error(name); };
  const ready = async n => {
    for (let i = 0; i < 600; i++) {
      if (!hostBridge.busy && !updating && !job && art && !$("save").disabled &&
          id === n && $("heading").value === "Southern Sky") return;
      await wait(25);
    }
    throw Error("preview " + n + " " + $("notice").textContent + " " + $("toast").textContent);
  };
  const change = (field, value, type = "input") => {
    $(field).value = value;
    $(field).dispatchEvent(new Event(type));
  };
  try {
    await ready(2);
    await invoke("preview");
    await wait(3400);
    await studioAction("saveAs");
    assert(await invoke("saved"), "saveAs");
    change("message", "愿你每次抬头，都能找到回家的星光。");
    await ready(2);
    await studioAction("save");
    const snapshot = () => JSON.stringify(projectDocument(), (_, value) =>
      value && typeof value === "object" && !Array.isArray(value)
        ? Object.fromEntries(Object.entries(value).sort(([a], [b]) => a.localeCompare(b))) : value);
    const expected = snapshot();
    await studioAction("fresh");
    assert(!$("heading").value && !art, "reset");
    await studioAction("open");
    await ready(2);
    assert(snapshot() === expected, "round trip");
    const tiles = [...document.querySelectorAll(".tile")];
    assert(tiles.length === 8 && new Set(tiles.map(b => b.offsetTop)).size === 2, "grid");
    let originalExported = false;
    for (const n of [2, 2, 4, 5, 6, 7, 0, 1, 3]) {
      tiles[n].click();
      await ready(n);
      if (n === 2 && selected[2] === 0 && originalExported) {
        $("presets").children[1].click();
        await ready(n);
      }
      for (const fmt of ["SVG", "PNG", "PDF"]) {
        change("format", fmt, "change");
        await $("save").onclick();
        assert(["已导出文件。", "Exported."].includes($("toast").textContent), $("toast").textContent);
      }
      originalExported = true;
    }
    tiles[2].click();
    await ready(2);
    $("presets").children[0].click();
    await ready(2);
    change("format", "PDF", "change");
    draw();
    await wait(200);
    await invoke("shot");
    await wait(400);
    for (let n = 0; n < 8; n++) {
      tiles[n].click();
      await ready(n);
      for (let j = 0; j < 12; j++) {
        $("presets").children[j].click();
        await ready(n);
        draw();
        const pixel = cv.getContext("2d").getImageData(0, 0, 1, 1).data;
        assert(rgb(editionPalette(n, j)[0]).every((v, k) => pixel[k] === v), "paper " + n + "/" + j);
        assert(selected[n] === j && scenes.get(n).signature === signature(payload()), "scene");
      }
      change("message", "一同仰望\nUnder the stars\n第三行");
      change("language", ["zh", "en", "both", "classic"][n % 4], "change");
      await ready(n);
      change("fontStyle", ["calligraphy", "modern_sans", "classic_serif", "default"][n % 4], "change");
      await ready(n);
      $("moon").click();
      $("generate").click();
      await ready(n);
      $("zoom").click();
      assert($("stage").classList.contains("zoom"), "zoom");
      $("zoom").click();
      await invoke("row", { index: n });
    }
    await $("compare").onclick();
    assert(document.querySelectorAll("#gallery canvas").length === 8, "gallery");
    $("closeCompare").click();
    await invoke("matrix");
    dirty = false;
    await invoke("done");
  } catch (e) {
    await invoke("fail", {error: String(e), stack: e.stack});
  }
})();
