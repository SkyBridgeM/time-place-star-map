const fs = require("node:fs");
const assert = require("node:assert/strict");

function parseJpegDims(buf) {
  let i = 2;
  while (i < buf.length) {
    if (buf[i] !== 0xff) break;
    const marker = buf[i + 1];
    const len = buf.readUInt16BE(i + 2);
    if (marker === 0xc0 || marker === 0xc2) {
      return { height: buf.readUInt16BE(i + 5), width: buf.readUInt16BE(i + 7) };
    }
    i += 2 + len;
  }
  return null;
}

module.exports = async (page, out) => {
  const ready = async () => {
    await page.locator("#save:enabled").waitFor();
    await page.evaluate(() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))));
  };

  await ready();

  // 1. Offline data status indicator should show ready
  await page.locator("#dataText").filter({ hasText: "离线就绪" }).waitFor();

  // 2. Compare -> select Celestial -> immediately export SVG -> verify embedded 5050x5050 JPEG
  await page.click("#compare");
  await page.locator("#gallery canvas").nth(3).waitFor();
  // Simulate eviction between the thumbnail and stage requests.
  let expired = 0;
  await page.route("**/studio/texture/*", route => {
    expired++;
    return route.fulfill({status:404, body:"expired"});
  }, {times:1});
  await page.getByRole("dialog").getByRole("button", { name: "Celestial" }).click();
  await ready();

  assert.equal(expired, 1);
  await page.selectOption("#format", "SVG");
  const svgPending = page.waitForEvent("download");
  await page.click("#save");
  const svgFile = await svgPending;
  const svgPath = out + "celestial-from-compare.svg";
  await svgFile.saveAs(svgPath);
  await ready();

  const svgText = fs.readFileSync(svgPath, "utf-8");
  const match = svgText.match(/href="data:image\/jpeg;base64,([^"]+)"/);
  assert.ok(match, "Celestial SVG missing embedded JPEG");
  const dims = parseJpegDims(Buffer.from(match[1], "base64"));
  assert.deepEqual(dims, { width: 5050, height: 5050 }, "Low-res preview polluted Celestial SVG");

  // A verified font-set change invalidates every cached edition.
  await page.evaluate(() => {
    window.qaStatus = null;
    return fetch("/studio/api/data-status").then(r => r.json()).then(info => {
      renderDataStatus(info);
      window.qaStatus = info;
    });
  });
  const repainted = page.waitForResponse(r => r.url().endsWith("/render"));
  await page.evaluate(() => {
    const info = window.qaStatus;
    renderDataStatus({...info, fonts:{...info.fonts, busy:true}});
    renderDataStatus(info);
    delete window.qaStatus;
  });
  await repainted;
  await ready();
  assert.equal(await page.evaluate(() => scenes.size), 1);

  // 3. Offline city lookup, Chinese suffix, homonymous disambiguation & private-address privacy
  const searchModes = [];
  page.on("request", (req) => {
    if (req.url().endsWith("/studio/api/search")) {
      try {
        searchModes.push(req.postDataJSON().mode);
      } catch {}
    }
  });

  await page.click('[data-tab="moment"]');
  const dateBefore = await page.inputValue("#date");
  const clockBefore = await page.inputValue("#clock");

  await page.fill("#place", "上海市");
  await page.click("#search");
  await page.locator("#results button", { hasText: "Asia/Shanghai" }).first().waitFor();

  await page.fill("#place", "巴黎");
  await page.click("#search");
  await page.locator("#results button", { hasText: "Europe/Paris" }).waitFor();
  await page.locator("#results button", { hasText: "America/Chicago" }).waitFor();
  await page.locator("#results button", { hasText: "Europe/Paris" }).click();
  assert.equal(await page.inputValue("#zone"), "Europe/Paris");
  assert.equal(await page.inputValue("#date"), dateBefore, "City pick altered date");
  assert.equal(await page.inputValue("#clock"), clockBefore, "City pick altered clock");

  // Private address must NOT auto-trigger online search
  await page.fill("#place", "上海市静安区某某路88号302室");
  await page.click("#search");
  await page.locator("#onlineSearch").waitFor();
  assert.ok(searchModes.every((m) => m === "offline"), "Private address leaked online: " + JSON.stringify(searchModes));

  await page.screenshot({ path: out + "v18-offline-search.png" });

  // 4. Switching font_style updates words live without a full /render
  await page.click('[data-tab="words"]');
  await page.selectOption("#fontStyle", "modern_sans");
  assert.equal(await page.inputValue("#fontStyle"), "modern_sans");

  return { svgDims: dims, offlineSearches: searchModes.length };
};
