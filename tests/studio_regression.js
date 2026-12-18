module.exports = async (page, out) => {
  const field = (key) => page.locator("#" + key);
  const tab = (key) => page.locator('[data-tab="' + key + '"]').click();
  const ready = () => page.locator("#save:enabled").waitFor();
  const assert = (ok, detail) => {
    if (!ok) throw Error(detail);
  };
  async function roundTrip() {
    const download = page.waitForEvent("download");
    await field("project").click();
    const path = await (await download).path();
    const opened = page.waitForResponse((r) => r.url().endsWith("/open"));
    await field("file").setInputFiles(path);
    await opened;
    await tab("moment");
    await field("place").fill("London");
    return Promise.all(["label", "heading", "message"].map((k) => field(k).inputValue()));
  }

  await ready();
  assert((await roundTrip()).join("") === "", "Example text survived city change");
  await field("project").click();
  await page.reload();
  await ready();
  await tab("words");
  await field("engravings").uncheck();
  assert(await field("labels").isHidden(), "Orphan engraving control");
  await field("engravings").check();
  assert(await field("labels").isVisible(), "Missing engraving control");
  await field("label").fill("上海外滩");
  await field("heading").fill("My Shanghai");
  await field("message").fill("一起看星星");
  assert((await roundTrip()).join("|") === "上海外滩|My Shanghai|一起看星星", "Custom text lost");

  await field("project").click();
  await page.reload();
  await ready();
  await tab("moment");
  await page.getByPlaceholder("时", {exact:true}).fill("12");
  await tab("design");
  await page.getByRole("button", {name:"Editorial"}).click();
  await ready();
  assert(await field("daylight").isVisible(), "Missing daylight hint");
  await tab("words");
  await field("heading").fill("Shanghai");
  await field("label").fill("星".repeat(80));
  assert(await field("generate").isHidden(), "Text should update automatically");
  await ready();
  await tab("design");
  await field("format").selectOption("SVG");
  await field("size").selectOption("A4");
  assert(await field("save").isDisabled(), "Small type exported");
  assert((await field("notice").innerText()).includes("8 pt"), "Missing print warning");
  await field("size").selectOption("A2");
  await ready();
  const download = page.waitForEvent("download");
  await field("save").click();
  assert((await download).suggestedFilename().endsWith(".svg"), "Missing SVG");
  return "Studio regression passed";
};
