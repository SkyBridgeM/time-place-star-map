const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require("playwright");
const controls = require("./studio_controls");

const suites = {
  controls: controls.framing,
  picker: controls.picker,
  regression: require("./studio_regression"),
  live: require("./studio_live"),
  reading: require("./studio_reading"),
  framing: require("./studio_framing"),
  v18: require("./studio_v18"),
};

async function main() {
  const root = path.resolve("qa-output/studio");
  fs.mkdirSync(root, {recursive:true});
  const run = fs.mkdtempSync(path.join(root,"run-"));
  console.log("Output", run);
  const browser = await chromium.launch({channel:process.env.STUDIO_CHANNEL || undefined});
  console.log("Browser", browser.version());
  try {
    for (const [name, test] of Object.entries(suites)) {
      const out = path.join(run,name) + path.sep;
      fs.mkdirSync(out);
      const page = await browser.newPage({viewport:{width:1440,height:960}, locale:"zh-CN"});
      page.setDefaultTimeout(60000);
      const errors = [];
      page.on("pageerror", error => errors.push(error));
      page.on("response", response => {
        if (response.status() >= 400 && response.url().includes("/studio/api/"))
          console.log(name, response.status(), response.url());
      });
      try {
        await page.goto(process.argv[2]);
        await page.locator("#save:enabled").waitFor();
        const result = await test(page,out);
        if (errors.length) throw new AggregateError(errors, name);
        console.log("PASS", name, result ?? "");
      } catch (error) {
        console.error("FAIL", name, error);
        await page.screenshot({path:out+"failure.png"});
        throw error;
      } finally {
        await page.close();
      }
    }
  } finally {
    await browser.close();
  }
}

main().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
