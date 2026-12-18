// Only injected for the opt-in packaged acceptance run. No external scripts.
(async () => {
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const ready = async () => {
    for (let i = 0; i < 600; i++) {
      if (!hostBridge.busy && !updating && !job && art && !$("save").disabled &&
          $("heading").value === "Southern Sky") return;
      await wait(50);
    }
    throw Error("preview");
  };
  try {
    await ready();
    await hostBridge.call("preview");
    await wait(5000);
    await studioAction("saveAs");
    if (!await hostBridge.call("saved")) throw Error("saveAs");
    await studioAction("save");
    await studioAction("fresh");
    if ($("heading").value) throw Error("reset");
    await studioAction("open");
    await ready();
    for (const format of ["SVG", "PNG", "PDF"]) {
      $("format").value = format;
      await $("save").onclick();
    }
    await hostBridge.call("done");
  } catch {
    await window.__TAURI_INTERNALS__.invoke("document_io", {action:"fail",args:{}});
  }
})();
