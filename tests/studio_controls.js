const assert = require("node:assert/strict");

async function framing(page, out) {
  const artwork = () => page.locator("#stage canvas").evaluate(c => c.toDataURL());
  const original = await artwork();
  const readings = [];
  async function measure(name) {
    const value = await page.evaluate(() => {
      const rect = selector => {
        const {width, height} = document.querySelector(selector).getBoundingClientRect();
        return [width, height];
      };
      const stage = document.querySelector("#stage");
      const info = document.querySelector("#frameInfo");
      return {
        paper: document.querySelector("#size").value,
        stage: [stage.clientWidth, stage.clientHeight],
        canvas: rect("#stage canvas"), board: rect("#matBoard"), frame: rect("#mount"),
        label: document.querySelector("#matValue").textContent,
        info: info.getClientRects().length ? info.textContent : "",
        pressed: document.querySelector("#framed").getAttribute("aria-pressed")
      };
    });
    readings.push(value);
    console.log(name, JSON.stringify(value));
    await page.screenshot({path: out + name + ".png"});
  }
  await measure("plain");
  await page.click("#framed");
  await measure("mounted");
  await page.locator("#mat").fill("65");
  await measure("mat65");
  await page.click("#framed");
  await measure("restored");
  assert.ok(await artwork() === original, "Framing changed canvas pixels");
  for (const [i, mat] of [null, 40, 65, null].entries()) {
    const r = readings[i], mounted = mat !== null;
    assert.equal(r.paper, "A2");
    assert.deepEqual(r.stage, readings[0].stage);
    const [w, h] = r.stage;
    const scale = mounted ? Math.min((w-40)/740, (h-76)/1040) : Math.min((w-32)/420, (h-36)/594);
    const margin = mounted ? mat + 18 : 0;
    for (const [key, extra] of [["canvas",0], ["board",mat || 0], ["frame",margin]]) {
      [420,594].forEach((mm,j) => {
        const expected = (mm + 2*extra)*scale;
        assert.ok(Math.abs(r[key][j]-expected)<0.1, key+" expected "+expected+", got "+r[key][j]);
      });
    }
    assert.equal(r.pressed, String(mounted));
    if (mounted) assert.equal(r.label, mat+" mm");
    assert.equal(r.info, mounted ? "仅预览　外框 "+(420+2*margin)+" × "+(594+2*margin)+" mm" : "");
  }
}

async function picker(page, out) {
  const fields = page.locator("#picker input");
  const choose = name => page.locator("#numbers").getByRole("button",{name,exact:true}).click();
  const grid = async (title, count) => {
    assert.ok(await page.isVisible("#choices"));
    assert.equal(await page.locator("#numbers button").count(), count, title+" options");
    assert.equal(await page.textContent("#pickerTitle"), title);
  };
  const canvas = page.locator("#stage canvas");
  const before = await canvas.evaluate(c => c.toDataURL());
  await page.click('[data-tab="moment"]');
  await fields.nth(0).click();
  await page.screenshot({path:out+"years.png"});
  await grid("2020 – 2039",20);
  await page.click("#prevYears");
  await grid("2000 – 2019",20);
  await page.click("#nextYears");
  await grid("2020 – 2039",20);
  await choose("2023");
  await grid("月份",12);
  await choose("2 月");
  await grid("2023 年 2 月",28);
  await fields.nth(0).click();
  await choose("2024");
  await choose("2 月");
  await grid("2024 年 2 月",29);
  await page.screenshot({path:out+"leap.png"});
  await choose("29");
  await fields.nth(3).click();
  await grid("小时",24);
  await choose("21");
  await grid("分钟",60);
  await choose("07");
  await fields.nth(5).click();
  await grid("秒",60);
  await choose("34");
  assert.deepEqual(await fields.evaluateAll(nodes => nodes.map(n=>n.value)),["2024","02","29","21","07","34"]);
  assert.equal(await page.inputValue("#date"),"2024-02-29");
  assert.equal(await page.inputValue("#clock"),"21:07:34");
  assert.ok(await canvas.isHidden() && await page.isHidden("#choices"));
  const pending = page.waitForResponse(r => r.url().endsWith("/render"));
  await page.click("#generate");
  const response = await pending;
  assert.ok(response.ok());
  const {event} = response.request().postDataJSON();
  assert.equal(event.date,"2024-02-29");
  assert.equal(event.time,"21:07:34");
  await page.locator("#save:enabled").waitFor();
  await canvas.waitFor();
  assert.match(await page.textContent("#meta"), /2024\.02\.29\s+21:07:34/);
  assert.ok(await canvas.evaluate(c => c.toDataURL()) !== before, "Stale preview");
  await page.screenshot({path:out+"updated.png"});
}

module.exports = {framing, picker};
