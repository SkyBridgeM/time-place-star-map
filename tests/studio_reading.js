module.exports = async (page, out) => {
  const ready = () => page.locator("#save:enabled").waitFor();
  const tab = name => page.click('[data-tab="' + name + '"]');
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const download = async (id, name) => {
    const pending = page.waitForEvent("download");
    await page.click("#" + id);
    await (await pending).saveAs(out + name);
  };
  const open = async file => {
    const render = page.waitForResponse(r => r.url().endsWith("/render"));
    await page.setInputFiles("#file", file);
    await render;
    await ready();
  };
  await ready();
  await open({name:"old.starmap",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({
    format:"time-place-star-map",version:"1.5.0",schema_version:"1.4",config:{
      event:{place:"Shanghai",display_place:"上海",date:"2024-01-18",time:"20:00",
        latitude:31.23,longitude:121.47,timezone:"Asia/Shanghai"},
      studio:{edition:"archive"},print:{paper_size:"A2",bleed_mm:3}
    }
  }))});
  await tab("reading");
  assert(!await page.isChecked("#readingPage"), "Old project gained a page");
  const notes = () => page.innerText("#skyNotes");
  assert((await notes()).includes("上弦月") && (await notes()).includes("黄道"), "Archive notes");
  await page.check("#readingPage");
  await page.screenshot({path:out+"reading.png"});
  await download("project","Quarter.starmap");
  await open(out+"Quarter.starmap");
  assert(await page.isChecked("#readingPage"),"Lost PDF option");
  for (const fmt of ["PDF","PNG","SVG"]) {
    await page.selectOption("#format",fmt);
    await download("save","Quarter."+fmt.toLowerCase());
    await ready();
  }
  await page.click("#compare");
  await page.locator("#gallery canvas").nth(3).waitFor();
  await page.waitForFunction(()=>document.querySelectorAll("#gallery canvas").length===4);
  await page.screenshot({path:out+"quarter-compare.png"});
  await page.getByRole("dialog").getByRole("button",{name:"Celestial"}).click();
  await ready();
  await tab("reading");
  assert(!(await notes()).includes("黄道") && !(await notes()).includes("折线"),"Stale legend");
  await tab("words");
  await page.uncheck("#moon");
  await page.click("#generate");
  await ready();
  await tab("reading");
  assert(!(await notes()).includes("月盘") && (await notes()).includes("上弦月"),"Hidden Moon");
  await page.setViewportSize({width:390,height:844});
  await page.screenshot({path:out+"reading-mobile.png"});
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"Overflow");
  return "Reading passed";
};
