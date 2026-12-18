module.exports = async (page, out) => {
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const ready = async () => {
    await page.locator("#save:enabled").waitFor();
    await page.evaluate(() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve))));
  };
  const screenshot = name => page.screenshot({ path: out + name + ".png" });
  const tab = name => page.click('[data-tab="' + name + '"]');
  const download = async (id, name) => {
    const pending = page.waitForEvent("download");
    await page.click("#" + id);
    const file = await pending;
    assert(file.suggestedFilename().endsWith(name.slice(name.lastIndexOf("."))), "Wrong extension");
    await file.saveAs(out + name);
  };
  const timings = {};
  await ready();
  assert(await page.locator("#presets button").count() === 12, "Missing palettes");
  let renders = 0, words = 0, release, received;
  const held = new Promise(resolve => release = resolve);
  const captured = new Promise(resolve => received = resolve);
  page.on("request", r => { if (r.url().endsWith("/render")) renders++; });
  await page.route("**/api/words", async route => {
    const index = ++words;
    const response = await route.fetch();
    if (index === 1) {
      received();
      await held;
    }
    await route.fulfill({ response });
  });
  await page.locator(".hex").first().fill("#f2ecdf");
  await page.check("#bleed");
  await tab("words");
  await page.fill("#heading", "旧稿");
  await captured;
  assert(await page.isVisible("#stage canvas") && await page.isDisabled("#save"), "Lost preview or stale export");
  await page.fill("#label", "上海 · 外滩");
  await page.fill("#message", "愿你每一次抬头，\n都能认出这片星空。");
  for (const title of ["星", "星河", "星河 Shanghai"]) await page.fill("#heading", title);
  await ready();
  const before = await page.evaluate(() => document.querySelector("#stage canvas").toDataURL());
  const done = page.waitForResponse(r => r.url().endsWith("/words"));
  release();
  await done;
  await ready();
  assert(await page.evaluate(value => document.querySelector("#stage canvas").toDataURL() === value, before), "Old response repainted");
  assert(!renders && words === 2, "Unexpected sky request or missing debounce");
  await page.unroute("**/api/words");
  const start = Date.now();
  await page.fill("#heading", "星河 · Shanghai");
  await ready();
  timings.text = Date.now() - start;
  await screenshot("live");
  await tab("design");
  const compare = async () => {
    const start = Date.now();
    await page.click("#compare");
    await page.locator("#gallery canvas").nth(3).waitFor();
    return Date.now() - start;
  };
  timings.firstCompare = await compare();
  assert(renders === 3, "Comparison should reuse the current scene");
  await screenshot("compare");
  for (const [i, name] of ["Editorial", "Celestial", "Archive", "Museum"].entries()) {
    if (i) timings["compare" + i] = await compare();
    await page.getByRole("dialog").getByRole("button", {name}).click();
    await ready();
    assert((await page.innerText("#name")).includes(name), "Wrong layout");
    assert(await page.isChecked("#bleed"), "Bleed lost");
    await screenshot(name);
  }
  assert(renders === 3 && (await page.locator(".hex").first().inputValue()) === "#f2ecdf", "Scene or ink lost");
  await tab("words");
  await page.fill("#heading", "星".repeat(81));
  await page.locator("#notice").filter({hasText:"80"}).waitFor();
  assert(await page.isDisabled("#save") && await page.isVisible("#stage canvas"), "Invalid text leaked");
  await page.fill("#heading", "星河 · Shanghai");
  await ready();
  await tab("design");
  const snapshot = () => page.evaluate(() => document.querySelector("#stage canvas").toDataURL());
  const preview = await snapshot();
  await download("project", "Shanghai.starmap");
  const project = JSON.parse(require("node:fs").readFileSync(out + "Shanghai.starmap", "utf8"));
  assert(project.version === "1.9.0" && project.schema_version === "1.4", "Wrong project version");
  const opened = page.waitForResponse(r => r.url().endsWith("/render"));
  await page.setInputFiles("#file", out + "Shanghai.starmap");
  await opened;
  await ready();
  assert(await page.inputValue("#heading") === "星河 · Shanghai" &&
    await page.inputValue("#label") === "上海 · 外滩" &&
    await page.inputValue("#message") === "愿你每一次抬头，\n都能认出这片星空。" &&
    await page.isChecked("#bleed"), "Project mismatch");
  assert(await snapshot() === preview, "Preview changed on reopen");
  for (const fmt of ["SVG", "PNG", "PDF"]) {
    await page.selectOption("#format", fmt);
    const start = Date.now();
    await download("save", "Shanghai." + fmt.toLowerCase());
    timings[fmt] = Date.now() - start;
    await ready();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await compare();
  assert(await page.evaluate(() => [...document.querySelectorAll("#gallery canvas")].every(c => {
    const r = c.getBoundingClientRect();
    return r.width > 0 && r.left >= 0 && r.right <= innerWidth && r.bottom <= innerHeight;
  })), "Mobile gallery clipped");
  await screenshot("mobile");
  await page.click("#closeCompare");
  await tab("moment");
  await page.getByPlaceholder("时", {exact:true}).fill("12");
  assert(await page.isDisabled("#compare"), "Old observation still available");
  await page.click("#generate");
  await ready();
  assert(await page.isVisible("#daylight") && renders === 8, "Observation was not refreshed");
  return timings;
};
