module.exports = async (page, out) => {
  const assert = (ok, msg) => { if (!ok) throw Error(msg); };
  const ready = async () => {
    await page.locator("#save:enabled").waitFor();
    await page.evaluate(() => new Promise(done => requestAnimationFrame(() => requestAnimationFrame(done))));
  };
  const download = async (id, name) => {
    const next = page.waitForEvent("download");
    await page.click("#" + id);
    await (await next).saveAs(out + name);
  };
  const open = async (file) => {
    const next = page.waitForResponse(r => r.url().endsWith("/render"));
    await page.setInputFiles("#file",file);
    await next;
    await ready();
  };
  const tab = key => page.click('[data-tab="' + key + '"]');
  const shot = name => page.screenshot({path:out + name + ".png"});
  await ready();
  await open({name:"Sydney.starmap",mimeType:"application/json",buffer:Buffer.from(JSON.stringify({
    format:"time-place-star-map",version:"1.6.0",config:{
      event:{place:"Sydney",display_place:"悉尼 · Sydney",date:"2024-07-18",time:"21:00",
        latitude:-33.86,longitude:151.21,timezone:"Australia/Sydney"},
      display_metadata:{title:"Southern Sky",custom_message:"那一夜 · Just us"},
      studio:{edition:"museum"},print:{paper_size:"A2",bleed_mm:3}
    }
  }))});
  assert(!await page.isChecked("#expanded") && !await page.isChecked("#wallMode"),"Legacy defaults");
  await tab("words");
  await page.check("#expanded");
  for (const lang of ["zh","en","both"]) {
    await page.selectOption("#language",lang);
    await ready();
    const notes=await page.textContent("#skyNotes");
    assert(notes.includes("盈凸月")===(lang!=="en") && notes.includes("Waxing gibbous")===(lang!=="zh"),"Stale notes");
    assert(await page.inputValue("#heading")==="Southern Sky","Translated personal title");
  }
  await tab("reading");
  await page.check("#readingPage");
  await shot("bilingual");
  await page.click("#compare");
  await page.waitForFunction(()=>document.querySelectorAll("#gallery canvas").length===4);
  await shot("editions");
  await page.click("#closeCompare");
  const snapshot=()=>page.evaluate(()=>document.querySelector("#stage canvas").toDataURL());
  const original=await snapshot();
  await page.click("#framed");
  let last=0;
  for(const [frame,size,wall,mat] of [
    ["black","A4","light",0],["white","A3","dark",25],["oak","A2","light",60],["walnut","A1","dark",100],
    ["walnut","自定义尺寸","light",40],["walnut","A2","light",48]
  ]){
    await page.selectOption("#frame",frame);
    await page.selectOption("#wall",wall);
    await page.locator("#mat").fill(String(mat));
    await page.selectOption("#size",size);
    if(size==="自定义尺寸"){
      await page.fill("#w","300");
      await page.fill("#h","500");
    }
    await ready();
    const [w,h,W,H]=await page.evaluate(()=>["#stage canvas","#mount"].flatMap(s=>{
      const r=document.querySelector(s).getBoundingClientRect();return [r.width,r.height];
    }));
    const [mm,high]=({A4:[210,297],A3:[297,420],A2:[420,594],A1:[594,841]})[size]||[300,500];
    assert(Math.abs(w/h-mm/high)<0.001 && Math.abs(W/w-1-2*(18+mat)/mm)<0.002 &&
      Math.abs(H/h-1-2*(18+mat)/high)<0.002,"Incorrect physical scale");
    if(size.startsWith("A") && size!=="A1") assert(w>last,"Sizes not to scale");
    last=w;
    await shot(frame+"-"+size);
  }
  assert(await snapshot()===original,"Frame changed artwork");
  await download("project","Sydney.starmap");
  await open(out+"Sydney.starmap");
  assert(await page.isChecked("#wallMode") && await page.inputValue("#language")==="both" &&
    await page.inputValue("#frame")==="walnut" && await page.inputValue("#mat")==="48" &&
    await page.isChecked("#expanded") && await snapshot()===original,"Reopen mismatch");
  for(const fmt of ["SVG","PDF","PNG"]){
    await page.selectOption("#format",fmt);
    await download("save","Sydney."+fmt.toLowerCase());
    await ready();
  }
  await page.setViewportSize({width:390,height:844});
  await ready();
  await shot("frame-mobile");
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth),"Overflow");
  return "Framing passed";
};
