const $ = (id) => document.getElementById(id),
  cv = document.querySelector("canvas");

const UI_STRINGS = {
  zh: {
    docTitle: (v) => "时地星图 · " + v,
    brand: "时地星图",
    toggleLabel: "EN",
    navNew: "新建",
    navOpen: "打开",
    navSave: "保存项目",
    compareBtn: (n) => (n === 8 ? "八版对比" : "四版对比"),
    closeCompare: "关闭 ×",
    compareTip: "点选一款继续编辑，保留各版配色和当前印刷设置。",
    canvasAria: "印刷成品预览",
    loading: "载入中…",
    frameBtn: "装框",
    printBtn: "印刷稿",
    zoomBtn: "放大",
    resetZoomBtn: "还原",
    tabDesign: "设计",
    tabMoment: "时间与地点",
    tabWords: "文字与星空",
    tabReading: "解读",
    notesDefaultTitle: "那一天的天空",
    readingPageLabel: "PDF 附第二页解读与图例",
    notesEmpty: "生成星图后查看解读。",
    localTime: "当地时间",
    localTimeSub: "按观测地时区计算",
    dateLabel: "日期",
    timeLabel: "时间",
    yearAria: "年份", yearPh: "年",
    monthAria: "月份", monthPh: "月",
    dayAria: "日", dayPh: "日",
    hourAria: "小时", hourPh: "时",
    minuteAria: "分钟", minutePh: "分",
    secondAria: "秒", secondPh: "秒",
    prevYears: "‹ 20 年", prevYearsAria: "前20年",
    nextYears: "20 年 ›", nextYearsAria: "后20年",
    collapseBtn: "收起",
    precisionLabel: "时间精度",
    precisionExact: "准确时间",
    precisionApprox: "大约时间",
    ambiguousLabel: "重复时刻",
    locationHeading: "观测地点",
    placePh: "城市或地址",
    searchBtn: "搜索",
    placeHint: "优先离线检索内置常用城市（不联网）；未命中时可按需联网查询 OpenStreetMap，或直接填写坐标。",
    latLabel: "纬度 °", latPh: "北正南负",
    lonLabel: "经度 °", lonPh: "东正西负",
    zoneLabel: "时区", zonePh: "留空按坐标识别，例如 Asia/Shanghai",
    printTextHeading: "印刷文字",
    printLangAria: "印刷语言",
    langClassic: "经典 · 原版标注与中文解读",
    langZh: "中文",
    langEn: "English",
    langBoth: "中英双语",
    printLangTip: "仅切换系统文字与解读。地名、标题和寄语保留原文。",
    fontStyleLabel: "字体气质",
    fontDefault: "版式默认",
    fontSerif: "古籍书刊 · 粗宋配书刊宋",
    fontCalligraphy: "诗意手书 · 毛笔楷配阅读楷",
    fontSans: "现代极简 · 思源黑配等宽",
    fontPackDefault: "已内置开源西文字体",
    prepareFontsBtn: "下载开源中文字体包",
    retryFontsBtn: "重试中文字体包",
    printPlaceLabel: "印刷地名", printPlacePh: "默认跟随观测地点",
    headingLabel: "标题", headingPh: "留空使用版式默认标题",
    messageLabel: "寄语", messagePh: "可选，最多 160 字",
    letteringTip: "文字自动预览。寄语默认自动换行，按回车可手动分行，最多 3 行。印刷文字小于 8 pt 时，请缩短文字或放大尺寸。",
    skyDetailsHeading: "星空细节",
    optExpanded: "扩充版画 · 13 星座",
    optLines: "星座连线",
    optEngravings: "古典星座版画",
    optMoon: "月亮",
    optSun: "太阳",
    labelEngraving: "版画名称",
    labelStars: "亮星与星体名称",
    editionHeading: "版式",
    sizeHeading: "成品尺寸",
    portraitLabel: "竖版",
    customSize: "自定义尺寸",
    widthAria: "宽度毫米", heightAria: "高度毫米",
    bleedLabel: "四周预留裁切边 3 mm",
    framingHeading: "装框预览",
    wallModeLabel: "挂墙",
    frameAria: "画框",
    frameWalnut: "胡桃木", frameOak: "原木", frameBlack: "黑框", frameWhite: "白框",
    wallAria: "墙面",
    wallLight: "浅墙", wallDark: "深墙",
    matLabel: "卡纸",
    framingTip: "框条宽 18 mm。框、卡纸和墙面仅供预览，所有导出均为印刷稿。",
    paletteHeading: "配色",
    resetPalette: "恢复原色",
    customPalette: "自定义",
    hexSuffix: "色值",
    generateBtn: "生成星图",
    formatAria: "文件格式",
    daylightDefault: "此时为白天。图中标出地平线以上的恒星位置，日光下通常肉眼不可见。",
    hintDefault: "RGB 印刷稿 · 预览显示裁切后的画面",
    retryDataBtn: "重试下载",
    downloadDataBtn: "下载天文数据",
    invalidSizeStatus: "尺寸待调整",
    minPtMsg: (f) => f + "在此尺寸下小于 8 pt，请缩短文字或选择更大尺寸。",
    warnDims: "宽度 180–800 mm，高度不超过 1200 mm，宽高比 0.60–0.80。",
    warnEngravingContrast: "版画与星盘对比偏低。",
    warnStarContrast: "星点和星盘颜色太近。",
    warnTextContrast: "文字与纸色对比偏低。",
    warnEclipticContrast: "黄道线与星盘对比偏低。",
    warnSmallTicks: "小幅刻度较细，建议先打样。",
    warnLargeEngraving: "大幅版画适合远观，建议局部打样。",
    frameOuterInfo: (d) => "仅预览　外框 " + d + " mm",
    samplePrefix: "示例 · ",
    noPlace: "未设置地点",
    hintRecalc: "按观测地点和当地时间重新计算",
    settingsChanged: "设置已更改，点击「生成星图」更新预览。",
    serviceUnavailable: "服务暂时不可用，请检查本地程序。",
    checkInput: "请检查输入。",
    enterPlaceFirst: "请先输入地名",
    searchingOnline: "正在联网查询 OpenStreetMap…",
    searchingOffline: "正在检索内置离线城市…",
    resultsOnlineHint: "在线结果 © OpenStreetMap contributors · 选择一个确认地点",
    resultsOfflineHint: "离线城市匹配（未联网），选择一个确认地点：",
    resultsOfflineEmpty: "内置城市未匹配。为保护隐私，不会自动发送地址；可手动输入经纬度，或点下方联网查询。",
    resultsOnlineEmpty: "没有匹配项，可以直接手动输入经纬度和时区。",
    badgeOffline: "离线",
    badgeOnline: "在线",
    onlineSearchBtn: "在线搜索 · OpenStreetMap（将发送当前输入的地名）",
    searchFailed: "地名查询失败。可手动输入经纬度和时区。",
    foldPrompt: "选择第一次或第二次",
    foldOption: (second, v) => (second ? "第二次" : "第一次") + " · UTC" + v,
    confirmTimeFirst: "请先确认观测时间。",
    typesetting: "正在排版…",
    computingSky: "正在计算星位和排版…",
    fillMoment: "填写日期、时间和地点，搜索确认或手动输入坐标。",
    ambiguousTimeNotice: "这个时间出现两次，请选择对应的 UTC 偏移。",
    factsLine: (stars, utc) => stars + " 颗恒星 · 星等 ≤ 6.5 · 北上东左 · " + utc,
    hintPng: "长边 4000 px · 无出血",
    hintPrint: "RGB · 预览为裁切后的画面",
    hintWithStars: (stars, png) => stars + " 颗恒星 · " + (png ? "长边 4000 px · 无出血" : "RGB · 预览为裁切后的画面"),
    confirmDiscard: "有尚未下载保存的修改。要放弃这些修改吗？",
    fileTooLarge: "项目文件过大。",
    fixSizeFirst: "请先修正尺寸。",
    projectSaved: "项目已保存。",
    projectDownloaded: "已请求下载项目文件，可用「打开」恢复。",
    daylightNote: (state, day) => state + (day ? " · 日光下通常看不见图中的恒星。" : " · 星位表示几何位置，不保证肉眼可见。"),
    exportBtn: (fmt, twoPages) => "导出 " + fmt + (twoPages ? " · 2 页" : "") + "　↓",
    exporting: "正在生成…",
    exportedToast: "已导出文件。",
    exportFailed: (m) => "导出失败：" + m,
    errFourDigitYear: "请输入四位年份。",
    errRange: (label, a, b) => label + "的范围是 " + a + "–" + b + "。",
    errCompleteDate: "请补全年、月、日。",
    errCompleteClock: "请填入小时和分钟，秒可留空。",
    calTitle: (y, m) => y + " 年 " + m + " 月",
    weekdays: ["一", "二", "三", "四", "五", "六", "日"],
    monthBtn: (n) => n + " 月",
    stageLabels: {
      checking: "正在检查本地天文数据…",
      probing: "正在测速选源…",
      downloading: "正在下载天文数据…",
      verifying: "正在校验数据 (SHA-256)…",
      ready: "离线就绪 · 3/3 天文数据已校验",
    },
    inProgressSuffix: "（阶段进行中）",
    dataReady: (r, total) => `离线就绪 · ${r}/${total} 天文数据已校验`,
    fontsBusy: (r, total, detail) => `已完成 ${r}/${total} · ${detail}`,
    fontsFailed: (e) => "字体包下载失败：" + e,
    fontsCorrupted: (list) => "字体校验失败：" + list.join("、"),
    fontsReady: (r, total) => `开源中文字体包已就绪（${r}/${total}）`,
    fontsOptional: (r, total) => `已内置开源西文字体 · 可选开源中文包（${r}/${total}）`,
    fontsPreparing: "正在准备开源中文字体包…",
    retryingData: "正在重试获取天文数据…",
    statusQueryFailed: "无法查询资源状态，请重试。",
    editionSubtitles: ["博物", "刊物", "星穹", "档案", "活版典籍", "东方素笺", "天际", "子午"],
    paletteNames: paletteNames,
    inkLabels: labels,
    fieldNames: { "标题": "标题", "印刷地名": "印刷地名", "寄语": "寄语" },
  },
  en: {
    docTitle: (v) => "StarMap Studio · " + v,
    brand: "StarMap Studio",
    toggleLabel: "中文",
    navNew: "New",
    navOpen: "Open",
    navSave: "Save",
    compareBtn: (n) => "Compare " + n,
    closeCompare: "Close ×",
    compareTip: "Click an edition to continue editing while keeping palettes and print settings.",
    canvasAria: "Print artwork preview",
    loading: "Loading…",
    frameBtn: "Frame",
    printBtn: "Print",
    zoomBtn: "Zoom",
    resetZoomBtn: "Reset",
    tabDesign: "Design",
    tabMoment: "Time & Place",
    tabWords: "Text & Sky",
    tabReading: "Notes",
    notesDefaultTitle: "The sky that day",
    readingPageLabel: "Include page 2 sky notes & legend in PDF",
    notesEmpty: "Generate a star map to view sky notes.",
    localTime: "Local Time",
    localTimeSub: "Observer's local time zone",
    dateLabel: "Date",
    timeLabel: "Time",
    yearAria: "Year", yearPh: "YYYY",
    monthAria: "Month", monthPh: "MM",
    dayAria: "Day", dayPh: "DD",
    hourAria: "Hour", hourPh: "HH",
    minuteAria: "Minute", minutePh: "MM",
    secondAria: "Second", secondPh: "SS",
    prevYears: "‹ 20 yr", prevYearsAria: "Previous 20 years",
    nextYears: "20 yr ›", nextYearsAria: "Next 20 years",
    collapseBtn: "Done",
    precisionLabel: "Time precision",
    precisionExact: "Exact time",
    precisionApprox: "Approximate",
    ambiguousLabel: "DST fold",
    locationHeading: "Location",
    placePh: "City or address",
    searchBtn: "Search",
    placeHint: "Searches built-in cities offline first. Use online OpenStreetMap lookup on demand, or enter coordinates directly.",
    latLabel: "Latitude °", latPh: "+N / −S",
    lonLabel: "Longitude °", lonPh: "+E / −W",
    zoneLabel: "Time zone", zonePh: "Leave blank to infer, e.g. Europe/London",
    printTextHeading: "Print Text",
    printLangAria: "Print language",
    langClassic: "Classic · Original labels & Chinese notes",
    langZh: "Chinese (中文)",
    langEn: "English",
    langBoth: "Bilingual (ZH / EN)",
    printLangTip: "Switches system labels and sky notes only. Place, title, and dedication keep your text.",
    fontStyleLabel: "Typography",
    fontDefault: "Edition default",
    fontSerif: "Classic Serif · Song & Book Serif",
    fontCalligraphy: "Calligraphy · Kai Script",
    fontSans: "Modern Sans · Sans & Mono",
    fontPackDefault: "Open-source Latin fonts bundled",
    prepareFontsBtn: "Download CJK Font Pack",
    retryFontsBtn: "Retry CJK Font Pack",
    printPlaceLabel: "Print place", printPlacePh: "Defaults to location name",
    headingLabel: "Title", headingPh: "Leave blank for edition default",
    messageLabel: "Dedication", messagePh: "Optional, up to 160 characters",
    letteringTip: "Live preview. Auto-wraps by default; press Enter for manual breaks (max 3 lines). Keep print text ≥ 8 pt.",
    skyDetailsHeading: "Sky Details",
    optExpanded: "Expanded engravings · 13 constellations",
    optLines: "Constellation lines",
    optEngravings: "Classical engravings",
    optMoon: "Moon",
    optSun: "Sun",
    labelEngraving: "Engraving labels",
    labelStars: "Bright star & body labels",
    editionHeading: "Edition",
    sizeHeading: "Print Size",
    portraitLabel: "Portrait",
    customSize: "Custom size",
    widthAria: "Width in mm", heightAria: "Height in mm",
    bleedLabel: "3 mm bleed on all sides",
    framingHeading: "Frame Preview",
    wallModeLabel: "Wall",
    frameAria: "Frame finish",
    frameWalnut: "Walnut", frameOak: "Oak", frameBlack: "Black", frameWhite: "White",
    wallAria: "Wall tone",
    wallLight: "Light wall", wallDark: "Dark wall",
    matLabel: "Mat",
    framingTip: "18 mm frame rail. Frame, mat, and wall are preview only; exports are print-ready.",
    paletteHeading: "Palette",
    resetPalette: "Reset",
    customPalette: "Custom",
    hexSuffix: " hex",
    generateBtn: "Generate Star Map",
    formatAria: "Export format",
    daylightDefault: "Daytime sky. Stars above the horizon are plotted geometrically and are not visible in daylight.",
    hintDefault: "RGB print · preview shows trimmed artwork",
    retryDataBtn: "Retry download",
    downloadDataBtn: "Download astronomy data",
    invalidSizeStatus: "Invalid size",
    minPtMsg: (f) => f + " is under 8 pt at this size. Shorten the text or choose a larger print size.",
    warnDims: "Width 180–800 mm, height ≤ 1200 mm, aspect ratio 0.60–0.80.",
    warnEngravingContrast: "Low contrast between engravings and sky disk.",
    warnStarContrast: "Stars and sky disk colors are too close.",
    warnTextContrast: "Low contrast between text and paper.",
    warnEclipticContrast: "Low contrast between ecliptic and sky disk.",
    warnSmallTicks: "Fine ticks at this size; test print recommended.",
    warnLargeEngraving: "Large engravings look best at viewing distance; proof a crop first.",
    frameOuterInfo: (d) => "Preview only · Outer " + d + " mm",
    samplePrefix: "Sample · ",
    noPlace: "No location set",
    hintRecalc: "Recalculate for observer location and local time",
    settingsChanged: "Settings changed. Click “Generate Star Map” to update.",
    serviceUnavailable: "Local engine unavailable. Check the running app.",
    checkInput: "Please check your input.",
    enterPlaceFirst: "Enter a place name first.",
    searchingOnline: "Searching OpenStreetMap online…",
    searchingOffline: "Searching built-in offline cities…",
    resultsOnlineHint: "Online results © OpenStreetMap contributors · Select one to confirm",
    resultsOfflineHint: "Offline city matches (no network) · Select one to confirm:",
    resultsOfflineEmpty: "No built-in city match. To protect privacy, nothing was sent online; enter coordinates or search OpenStreetMap below.",
    resultsOnlineEmpty: "No matches found. Enter latitude, longitude, and time zone manually.",
    badgeOffline: "Offline",
    badgeOnline: "Online",
    onlineSearchBtn: "Search OpenStreetMap online (sends query)",
    searchFailed: "Location lookup failed. Enter coordinates and time zone manually.",
    foldPrompt: "Choose first or second occurrence",
    foldOption: (second, v) => (second ? "Second" : "First") + " · UTC" + v,
    confirmTimeFirst: "Please confirm the local time first.",
    typesetting: "Typesetting…",
    computingSky: "Computing sky and layout…",
    fillMoment: "Enter date, time, and location (search or manual coordinates).",
    ambiguousTimeNotice: "This local time occurred twice due to DST. Choose a UTC offset.",
    factsLine: (stars, utc) => stars + " stars · mag ≤ 6.5 · N up, E left · " + utc,
    hintPng: "4000 px tall · no bleed",
    hintPrint: "RGB · preview shows trimmed artwork",
    hintWithStars: (stars, png) => stars + " stars · " + (png ? "4000 px tall · no bleed" : "RGB · preview shows trimmed artwork"),
    confirmDiscard: "You have unsaved changes. Discard them?",
    fileTooLarge: "Project file is too large.",
    fixSizeFirst: "Please fix the print size first.",
    projectSaved: "Project saved.",
    projectDownloaded: "Project download started. Use Open to restore it.",
    daylightNote: (state, day) => state + (day ? " · Stars are not visible to the naked eye in daylight." : " · Geometric positions shown; visibility depends on sky conditions."),
    exportBtn: (fmt, twoPages) => "Export " + fmt + (twoPages ? " · 2 pages" : "") + " ↓",
    exporting: "Exporting…",
    exportedToast: "Exported.",
    exportFailed: (m) => "Export failed: " + m,
    errFourDigitYear: "Enter a 4-digit year.",
    errRange: (label, a, b) => label + " must be between " + a + " and " + b + ".",
    errCompleteDate: "Enter year, month, and day.",
    errCompleteClock: "Enter hours and minutes (seconds optional).",
    calTitle: (y, m) => ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1] + " " + y,
    weekdays: ["M", "T", "W", "T", "F", "S", "S"],
    monthBtn: (n) => ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][n - 1],
    stageLabels: {
      checking: "Checking local astronomy datasets…",
      probing: "Probing mirror speed…",
      downloading: "Downloading astronomy data…",
      verifying: "Verifying datasets (SHA-256)…",
      ready: "Offline ready · 3/3 astronomy datasets verified",
    },
    inProgressSuffix: " (in progress)",
    dataReady: (r, total) => `Offline ready · ${r}/${total} astronomy datasets verified`,
    fontsBusy: (r, total, detail) => `Completed ${r}/${total} · ${detail}`,
    fontsFailed: (e) => "Font pack download failed: " + e,
    fontsCorrupted: (list) => "Font verification failed: " + list.join(", "),
    fontsReady: (r, total) => `Open-source CJK font pack ready (${r}/${total})`,
    fontsOptional: (r, total) => `Latin fonts bundled · Optional CJK pack (${r}/${total})`,
    fontsPreparing: "Preparing open-source CJK font pack…",
    retryingData: "Retrying astronomy data download…",
    statusQueryFailed: "Could not check local resources. Please retry.",
    editionSubtitles: ["Classic", "Poster", "Galaxy", "Atlas", "Letterpress", "Scroll", "Split", "Swiss"],
    paletteNames: ["Original", "Pine", "Cobalt", "Terracotta", "Wine", "Mono", "Amber", "Plum", "Frost", "Moss", "Sunset", "Gold"],
    inkLabels: [
      ["Paper", "Sky Disk", "Stars", "Title & Note", "Coords & Rim", "Engravings & Grid"],
      ["Paper", "Sky Disk", "Stars", "Masthead", "Body Text", "Constellations"],
      ["Background", "Sky Base", "Stars", "Title & Place", "Note & Planets", "Halo & Milky Way"],
      ["Paper", "Sky Disk", "Stars", "Title & Text", "Ecliptic & Planets", "Grid & Ticks"],
      ["Cotton Paper", "Deep Ink", "Paper White", "Title", "Cinnabar", "Secondary Text"],
      ["Xuan Paper", "Sumi Ink", "Paper White", "Title", "Seal Red", "Inscription"],
      ["Midnight Sky", "Sky Disk", "Stars", "Paper Band", "Horizon Line", "Constellations"],
      ["Background", "Sky Disk", "Stars", "Title", "Meridian", "Grid"],
    ],
    fieldNames: { "标题": "Title", "印刷地名": "Print place", "寄语": "Dedication" },
  },
};

let uiLang = "zh";
let lastDataInfo = null;
let lastAnswer = null;
const t = (key, ...args) => {
  const entry = UI_STRINGS[uiLang][key];
  return typeof entry === "function" ? entry(...args) : entry;
};

function populateSizes() {
  const current = $("size").value || "A2";
  $("size").replaceChildren();
  for (const [k, v] of Object.entries(sizes)) {
    const label =
      k === "自定义尺寸"
        ? t("customSize")
        : k + (v && k.startsWith("A") ? (uiLang === "en" ? " · " : "　") + v.join(" × ") + " mm" : "");
    $("size").add(new Option(label, k));
  }
  $("size").value = current;
}
populateSizes();
let id = 0,
  inks = originals.map((a) => a.slice()),
  serial = 0,
  selected = editions.map(() => 0),
  art = null,
  minScale = {},
  job = false;
$("size").value = "A2";

// At most one prepared scene per edition, all for the current observation/options.
const scenes = new Map();
let wordTimer, updating = false, comparison = 0;
let fontsBusy = false, fontRevision = null, statusRequest = 0;

function getPalette(n) {
  return editionPalette(id, n);
}
function ink(n) {
  return "#" + inks[id][n];
}
function recolor(immediate = false) {
  if (desktop && art) queueWords(immediate);
  else if (desktop && $("generate").disabled) load(id);
  else render();
}
function palette(n) {
  dirty = true;
  inks[id] = getPalette(n).slice();
  selected[id] = n;
  controls();
  recolor(true);
}
function change(i, h) {
  dirty = true;
  inks[id][i] = h.toLowerCase();
  selected[id] = -1;
  refresh();
  recolor();
}
function refresh() {
  $("paletteName").textContent = t("paletteNames")[selected[id]] || t("customPalette");
  document
    .querySelectorAll(".sw")
    .forEach((b, n) => b.classList.toggle("active", n === selected[id]));
}
function controls() {
  $("name").textContent = "0" + (id + 1) + (uiLang === "en" ? " · " : "　") + editions[id];
  $("inks").replaceChildren();
  $("presets").replaceChildren();
  document
    .querySelectorAll(".tile")
    .forEach((b, n) => b.setAttribute("aria-pressed", id === n));
  t("paletteNames").forEach((n, j) => {
    let b = document.createElement("button");
    b.className = "sw";
    b.title = n;
    b.setAttribute("aria-label", n);
    b.onclick = () => palette(j);
    let v = getPalette(j);
    b.innerHTML =
      '<i style="background:linear-gradient(110deg,#' +
      v[0] +
      " 34%,#" +
      v[1] +
      " 34% 68%,#" +
      v[3] +
      ' 68%)"></i>';
    $("presets").append(b);
  });
  (t("inkLabels")[id] || labels[id]).forEach((l, i) => {
    let row = document.createElement("div");
    row.className = "ink";
    row.innerHTML =
      '<input type=color aria-label="' +
      l +
      '" value="' +
      ink(i) +
      '"><div><b>' +
      l +
      '</b><input aria-label="' +
      l +
      t("hexSuffix") +
      '" class=hex maxlength=7 pattern="#[0-9a-fA-F]{6}" value="' +
      ink(i) +
      '"></div>';
    let [picker, hex] = row.querySelectorAll("input");
    picker.oninput = () => {
      hex.value = picker.value;
      change(i, picker.value.slice(1));
    };
    hex.oninput = () => {
      let h = hex.value.replace(/^#/, "");
      if (/^[a-f0-9]{6}$/i.test(h)) {
        picker.value = "#" + h;
        hex.value = picker.value;
        change(i, h);
      }
    };
    hex.onblur = () => (hex.value = ink(i));
    $("inks").append(row);
  });
  refresh();
}
function dims() {
  return sizes[$("size").value] || [+$("w").value, +$("h").value];
}
function geometry() {
  return printGeometry(...dims(), $("bleed").checked ? 3 : 0);
}
function renderer() {
  return artworkRenderer(id, inks, art, geometry());
}
function contrast(a, b) {
  function L(h) {
    let [r, g, b] = rgb(h)
      .map((v) => v / 255)
      .map((x) => (x < 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  }
  let x = L(a) + 0.05,
    y = L(b) + 0.05;
  return Math.max(x / y, y / x);
}
function check(allowDraft = false) {
  let { w, h, b } = geometry(),
    ok =
      w >= 180 &&
      w <= 800 &&
      h <= 1200 &&
      w / h >= 0.6 &&
      w / h <= 0.8 &&
      $("w").validity.valid &&
      $("h").validity.valid;
  if (sizes[$("size").value]) ok = true;
  $("custom").hidden = !!sizes[$("size").value];
  const small = art && ok && Object.keys(minScale).find(
    (field) => geometry().s < minScale[field],
  );
  if (art && !updating)
    $("notice").textContent = small
      ? t("minPtMsg", t("fieldNames")[small] || small)
      : "";
  $("compare").disabled = !ok || !art || updating || job || fontsBusy;
  $("save").disabled = $("compare").disabled || !!small;
  $("physical").textContent = ok
    ? "PDF " +
      [w + b * 2, h + b * 2].map((x) => +x.toFixed(1)).join(" × ") +
      " mm"
    : "";
  $("status").textContent = ok ? w + " × " + h + " mm" : t("invalidSizeStatus");
  const warnings = [];
  let c = inks[id];
  if (!ok)
    warnings.push(t("warnDims"));
  else {
    if (id === 0 && contrast(c[1], c[5]) < 2)
      warnings.push(t("warnEngravingContrast"));
    if (contrast(c[1], c[2]) < 3) warnings.push(t("warnStarContrast"));
    if (
      contrast(c[0], c[3]) < 3 ||
      contrast(c[0], c[4]) < 3 ||
      (id === 0 && contrast(c[0], c[1]) < 3)
    )
      warnings.push(t("warnTextContrast"));
    if (id === 3 && contrast(c[1], c[4]) < 2)
      warnings.push(t("warnEclipticContrast"));
    if (w < 275 && (id === 0 || id === 3))
      warnings.push(t("warnSmallTicks"));
    if (id === 0 && w >= 500) warnings.push(t("warnLargeEngraving"));
  }
  $("warnings").textContent = warnings.join(" ");
  return ok && (allowDraft || !small);
}
if (desktop) $("editions").classList.add("eight");
editions.forEach((name, n) => {
  let b = document.createElement("button");
  b.className = "tile";
  b.innerHTML = '<i style="background:#' + originals[n][1] + '"></i>' + name;
  if (desktop) {
    const label = document.createElement("span");
    label.textContent = t("editionSubtitles")[n];
    b.append(label);
  }
  b.onclick = () => {
    if (n !== id) {
      dirty = true;
      load(n);
    }
  };
  $("editions").append(b);
});
let pending = 0;
function render() {
  if (!check(true) || !art) {
    $("frameInfo").hidden = true;
    $("mount").style.visibility = "hidden";
    return;
  }
  $("mount").style.visibility = "visible";
  cancelAnimationFrame(pending);
  pending = requestAnimationFrame(draw);
}
function frameSettings() {
  return {
    enabled: $("wallMode").checked, finish: $("frame").value,
    wall: $("wall").value, mat_mm: +$("mat").value,
  };
}
function updateFrame() {
  const {enabled, mat_mm} = frameSettings();
  $("framing").hidden = !enabled;
  $("framed").setAttribute("aria-pressed", enabled);
  $("framed").textContent = enabled ? t("printBtn") : t("frameBtn");
  $("matValue").textContent = mat_mm + " mm";
  $("stage").classList.toggle("mounted", enabled);
  $("stage").dataset.wall = $("wall").value;
  $("mount").dataset.finish = $("frame").value;
}
for (const key of ["frame", "wall", "mat", "wallMode"]) {
  $(key).oninput = () => {
    dirty = true;
    if ($("stage").classList.contains("zoom")) zoom();
    updateFrame();
    layoutPreview();
  };
}
$("framed").onclick = () => {
  $("wallMode").click();
  if ($("wallMode").checked) {
    tab("design");
    $("framing").scrollIntoView({block: "nearest"});
  }
};
function layoutPreview() {
  if (!art || !check(true)) return;
  let { w, h } = geometry(),
    box = $("stage"),
    {enabled, mat_mm} = frameSettings(),
    margin = 2 * (18 + mat_mm),
    outer = [w + margin, h + margin],
    scale = enabled
      ? Math.min((box.clientWidth - 40) / Math.max(740, outer[0]),
                 (box.clientHeight - 76) / Math.max(1040, outer[1]))
      : Math.min((box.clientWidth - 32) / w, (box.clientHeight - 36) / h);
  box.style.setProperty("--rail", 18 * scale + "px");
  box.style.setProperty("--mat", mat_mm * scale + "px");
  $("frameInfo").textContent = t("frameOuterInfo", outer.map(x => +x.toFixed(1)).join(" × "));
  $("frameInfo").hidden = !enabled;
  cv.style.width = w * scale + "px";
  cv.style.height = h * scale + "px";
}
function draw() {
  if (!art || !check(true)) return;
  layoutPreview();
  renderer().paint(cv, 2400);
}
function zoom() {
  let on = $("stage").classList.toggle("zoom");
  $("zoom").textContent = on ? t("resetZoomBtn") : t("zoomBtn");
  $("mount").style.transformOrigin = "50% 50%";
}
cv.onclick = $("zoom").onclick = zoom;
$("stage").onpointermove = (e) => {
  if (!$("stage").classList.contains("zoom")) return;
  let r = $("stage").getBoundingClientRect();
  $("mount").style.transformOrigin = [
    (e.clientX - r.x - r.width / 2) / cv.clientWidth,
    (e.clientY - r.y - r.height / 2) / cv.clientHeight,
  ]
    .map((n) => Math.max(0, Math.min(100, (0.5 + n) * 100)) + "%")
    .join(" ");
};
$("reset").onclick = () => palette(0);
let dirty = false,
  searchSeq = 0,
  timer,
  isDemo = false,
  offset = null;
const options = ["lines", "labels", "engravings", "expanded", "moon", "sun"];
const fields = {
  date: "date",
  time: "clock",
  place: "place",
  display_place: "label",
  latitude: "lat",
  longitude: "lon",
  timezone: "zone",
  time_precision: "precision",
};
const sample = {
  event: {
    place: "Shanghai",
    display_place: "上海",
    latitude: 31.23,
    longitude: 121.47,
    timezone: "Asia/Shanghai",
    date: "2024-01-01",
    time: "20:00",
  },
  display_metadata: {
    title: "Shanghai",
    custom_message: "那天，我们一起抬头看星星。",
  },
};
function toast(msg) {
  clearTimeout(timer);
  $("toast").hidden = false;
  $("toast").textContent = msg;
  timer = setTimeout(() => ($("toast").hidden = true), 4500);
}
function tab(name) {
  for (let b of document.querySelectorAll("[data-tab]")) {
    const on = b.dataset.tab === name;
    b.setAttribute("aria-pressed", on);
    $(b.dataset.tab).hidden = !on;
  }
  document.querySelector(".panels").scrollTop = 0;
}
document
  .querySelectorAll("[data-tab]")
  .forEach((b) => (b.onclick = () => tab(b.dataset.tab)));
function updateMeta() {
  $("caption").textContent =
    (isDemo ? t("samplePrefix") : "") +
    ($("label").value || $("place").value || t("noPlace"));
  $("meta").textContent = [
    $("date").value.replaceAll("-", "."),
    $("clock").value,
    offset ? "UTC" + offset : "",
  ]
    .filter(Boolean)
    .join("　");
}
function clearArtwork(msg, retainScenes = false) {
  clearTimeout(wordTimer);
  if (!retainScenes) scenes.clear();
  updating = false;
  serial++;
  art = null;
  lastAnswer = null;
  $("mount").style.visibility = "hidden";
  $("frameInfo").hidden = true;
  $("notice").textContent = msg;
  $("facts").textContent = "";
  $("notesTitle").textContent = t("notesDefaultTitle");
  $("skyNotes").textContent = t("notesEmpty");
  $("daylight").hidden = true;
  $("generate").hidden = false;
  $("generate").disabled = false;
  $("exports").hidden = true;
  $("hint").textContent = t("hintRecalc");
  updateMeta();
  check();
}
function edited(e) {
  dirty = true;
  const key = e.target.id;
  if (key === "heading" || key === "message") e.target.dataset.example = "";
  if (["date", "clock", "lat", "lon", "zone", "place", "label"].includes(key)) {
    for (const k of ["heading", "message"]) {
      if ($(k).dataset.example) $(k).value = "";
      $(k).dataset.example = "";
    }
  }
  if (key === "engravings") syncLabels();
  if (["lat", "lon", "zone"].includes(key) && !$("label").dataset.manual)
    $("label").value = "";
  if (key === "fold") offset = null;
  isDemo = false;
  if (["date", "clock", "place", "lat", "lon", "zone"].includes(key)) {
    $("fold").replaceChildren();
    $("ambiguous").hidden = true;
    offset = null;
  }
  if (["lat", "lon", "zone"].includes(key)) {
    searchSeq++;
    $("results").replaceChildren();
    $("placeHint").hidden = false;
  }
  if (key === "place") {
    searchSeq++;
    $("results").replaceChildren();
    $("placeHint").hidden = false;
    for (let k of ["lat", "lon", "zone"]) $(k).value = "";
    if (!$("label").dataset.manual) $("label").value = "";
  }
  if (key === "label") $("label").dataset.manual = $("label").value ? "1" : "";
  if (["lat", "lon"].includes(key)) $("zone").value = "";
  if (["label", "heading", "message"].includes(key)) {
    updateMeta();
    if (art) queueWords();
    return;
  }
  clearArtwork(t("settingsChanged"));
}
for (let el of document.querySelectorAll(
  "#moment input:not(#picker input),#moment select,#words input,#words textarea",
))
  el.addEventListener("input", edited);
for (let key of ["w", "h", "size", "bleed"])
  $(key).oninput = () => {
    dirty = true;
    if (desktop && check(true)) recolor();
    else render();
  };
function payload(n = id) {
  let event = {};
  for (let [key, field] of Object.entries(fields))
    event[key] = $(field).value.trim();
  for (let k of ["latitude", "longitude"])
    if (event[k] !== "") event[k] = +event[k];
  if ($("fold").value !== "") event.fold = +$("fold").value;
  if (offset) event.utc_offset = offset;
  return {
    event,
    heading:
      $("heading").dataset.example ? (n === 2 ? "" : sample.display_metadata.title) : $("heading").value.trim(),
    message: $("message").value.replace(/\r\n?/g, "\n"),
    language: $("language").value,
    font_style: $("fontStyle").value,
    edition: editions[n].toLowerCase(),
    ...(desktop ? {
      inks: inks[n],
      subtitle: sourceConfig.display_metadata?.subtitle,
      print: printSettings(),
    } : {}),
    options: Object.fromEntries(options.map((k) => [k, $(k).checked])),
  };
}
async function desktopScene(payload) {
  const buffer = await desktop.invoke("preview", { payload });
  const size = new DataView(buffer).getUint32(0, true);
  const scene = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 4, size)));
  for (const item of scene.items || []) {
    if (item[0] !== "img") continue;
    const [type, start, length] = item[5];
    item[5] = new Blob([new Uint8Array(buffer, 4 + size + start, length)], { type });
  }
  return scene;
}
async function api(operation, payload) {
  if (desktop) {
    try {
      if (operation === "render") return await desktopScene(payload);
      if (operation === "prepare-data" || operation === "prepare-fonts") {
        const progress = new desktop.Channel();
        progress.onmessage = renderDataStatus;
        try {
          return await desktop.invoke("prepare", { fonts: operation === "prepare-fonts", progress });
        } finally {
          progress.onmessage = () => {};
        }
      }
      return await desktop.invoke("studio_api", { operation, payload });
    } catch (error) {
      throw Error(String(error));
    }
  }
  const res = await studioFetch("/studio/api/" + operation, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (operation === "export" && res.ok) return res.blob();
  if (!res.headers.get("content-type")?.includes("json"))
    throw new Error(t("serviceUnavailable"));
  const obj = await res.json();
  if (!res.ok) throw new Error(obj.error || t("checkInput"));
  return obj;
}
async function runSearch(mode) {
  let query = $("place").value.trim(),
    seq = ++searchSeq;
  if (!query) {
    toast(t("enterPlaceFirst"));
    return;
  }
  $("results").textContent =
    mode === "online" ? t("searchingOnline") : t("searchingOffline");
  $("placeHint").hidden = true;
  try {
    const list = await api("search", { query, mode });
    if (seq !== searchSeq) return;
    $("results").replaceChildren();
    const hint = document.createElement("div");
    hint.className = "results-hint";
    if (list.length) {
      hint.textContent =
        mode === "online" ? t("resultsOnlineHint") : t("resultsOfflineHint");
    } else if (mode === "offline") {
      hint.textContent = t("resultsOfflineEmpty");
    } else {
      hint.textContent = t("resultsOnlineEmpty");
    }
    $("results").append(hint);
    for (const v of list) {
      const b = document.createElement("button");
      b.type = "button";
      const title = document.createElement("span");
      title.className = "place-title";
      title.textContent = v.display_name;
      const meta = document.createElement("span");
      meta.className = "place-meta";
      meta.textContent =
        v.latitude.toFixed(3) +
        ", " +
        v.longitude.toFixed(3) +
        (v.timezone ? " · " + v.timezone : "");
      const badge = document.createElement("i");
      badge.className = "badge";
      badge.textContent = v.source === "OfflineCities" ? t("badgeOffline") : t("badgeOnline");
      meta.append(badge);
      b.append(title, meta);
      b.onclick = () => {
        edited({ target: $("place") });
        $("place").value = query;
        $("lat").value = v.latitude;
        $("lon").value = v.longitude;
        $("zone").value = v.timezone || "";
        updateMeta();
      };
      $("results").append(b);
    }
    if (mode === "offline") {
      const online = document.createElement("button");
      online.type = "button";
      online.id = "onlineSearch";
      online.textContent = t("onlineSearchBtn");
      online.onclick = () => runSearch("online");
      $("results").append(online);
    }
  } catch (e) {
    if (seq === searchSeq)
      $("results").textContent = t("searchFailed");
  }
}
$("search").onclick = () => runSearch("offline");
$("place").onkeydown = (e) => {
  if (e.key === "Enter" && !e.isComposing) $("search").click();
};
function foldOptions(map, value) {
  $("ambiguous").hidden = !Object.keys(map).length;
  $("fold").replaceChildren(new Option(t("foldPrompt"), ""));
  for (let [k, v] of Object.entries(map))
    $("fold").add(new Option(t("foldOption", !!+k, v), k));
  $("fold").value = value ?? "";
}
$("language").onchange = () => {
  dirty = true;
  scenes.clear();
  load(id);
};
$("fontStyle").onchange = () => {
  dirty = true;
  if (art) queueWords();
};
function syncLabels() {
  $("expanded").parentElement.hidden = id !== 0 || !$("engravings").checked;
  $("labelKind").textContent = id === 3 ? t("labelStars") : t("labelEngraving");
  $("labels").parentElement.hidden =
    id !== 3 && (id !== 0 || !$("engravings").checked);
}
function signature(req) {
  return JSON.stringify([req.event.display_place, req.heading, req.message, req.font_style, req.inks, req.print?.width_mm, req.print?.height_mm, req.print?.bleed_mm]);
}

async function sceneFor(n, seq, quality = "preview") {
  const req = payload(n);
  let scene = scenes.get(n);
  if (desktop && scene?.signature !== signature(req)) scene = null;
  if (scene) {
    try {
      await prepare(scene.items, quality);
    } catch (error) {
      if (seq !== serial) return;
      // A different tab can evict any of the three texture URLs.
      if (!scene.items.some(t => t[0] === "img" && t[7])) throw error;
      scenes.delete(n);
      scene = null;
    }
    if (seq !== serial) return;
  }
  if (!scene) {
    const result = await api("render", {
      ...req,
      quality,
      external_textures: true,
    });
    if (seq !== serial || !result.items) return result;
    await prepare(result.items, quality);
    if (seq !== serial) return;
    scene = { ...result, signature: signature(req) };
    scenes.set(n, scene);
  }
  // Words may have changed during the initial render or image decode.
  while (seq === serial && scene.signature !== signature(payload(n))) {
    const latest = payload(n);
    if (desktop) return sceneFor(n, seq, quality);
    const words = await api("words", latest);
    if (seq !== serial) return;
    if (!words.items) throw Error(t("confirmTimeFirst"));
    await prepare(words.items, quality);
    if (seq !== serial) return;
    scene = {
      ...scene,
      items: scene.items.slice(0, scene.items.length - scene.word_count).concat(words.items),
      word_count: words.items.length,
      min_scale: words.min_scale,
      signature: signature(latest),
    };
    scenes.set(n, scene);
  }
  return scene;
}

function queueWords(immediate = false) {
  clearTimeout(wordTimer);
  const seq = ++serial;
  updating = true;
  $("notice").textContent = "";
  check();
  const refreshScene = async () => {
    try {
      const scene = await sceneFor(id, seq);
      if (seq !== serial) return;
      art = scene.items;
      minScale = scene.min_scale;
      updating = false;
      render();
    } catch (error) {
      if (seq === serial) $("notice").textContent = error.message;
    }
  };
  if (immediate) refreshScene();
  else wordTimer = setTimeout(refreshScene, desktop ? 65 : 120);
}

$("compare").onclick = async () => {
  const dialog = $("comparison"), seq = serial, token = ++comparison;
  const cards = editions.map((name, n) => {
    const card = document.createElement("button");
    card.disabled = true;
    card.innerHTML = "<span>" + t("typesetting") + "</span><b>" + name + "</b>";
    card.setAttribute("aria-pressed", n === id);
    card.onclick = () => {
      dialog.close();
      if (id !== n) {
        dirty = true;
        load(n);
      }
    };
    return card;
  });
  $("gallery").replaceChildren(...cards);
  $("compareMeta").textContent = $("caption").textContent + " · " + $("meta").textContent;
  dialog.showModal();
  for (const n of [id, ...editions.map((_, i) => i).filter(i => i !== id)]) {
    try {
      const scene = await sceneFor(n, seq, "thumb");
      if (!dialog.open || token !== comparison || seq !== serial) return;
      const thumbnail = document.createElement("canvas");
      artworkRenderer(n, inks, scene.items, geometry()).paint(thumbnail, 840);
      cards[n].firstChild.replaceWith(thumbnail);
      cards[n].disabled = false;
    } catch (error) {
      cards[n].firstChild.textContent = error.message;
    }
  }
};
$("closeCompare").onclick = () => $("comparison").close();

async function load(n) {
  if ($("stage").classList.contains("zoom")) zoom();
  id = n;
  if ($("heading").dataset.example)
    $("heading").value = id === 2 ? "" : sample.display_metadata.title;
  controls();
  clearArtwork(t("computingSky"), true);
  for (let k of options)
    $(k).parentElement.hidden =
      (k === "lines" && id === 2) ||
      (k === "engravings" && id !== 0);
  syncLabels();
  if (!picker.validate()) {
    tab("moment");
    $("notice").textContent = $("momentError").textContent;
    return;
  }
  const seq = serial,
    req = payload(),
    ev = req.event;
  if (
    !ev.date ||
    !ev.time ||
    !ev.place ||
    ev.latitude === "" ||
    ev.longitude === ""
  ) {
    $("notice").textContent = t("fillMoment");
    tab("moment");
    return;
  }
  $("generate").disabled = true;
  const loadPoll = setInterval(refreshDataStatus, 500);
  try {
    const answer = await sceneFor(n, seq);
    if (seq !== serial) return;
    foldOptions(answer.offsets, answer.fold);
    if (!answer.items) {
      tab("moment");
      $("notice").textContent = t("ambiguousTimeNotice");
      return;
    }

    minScale = answer.min_scale;
    art = answer.items;
    lastAnswer = answer;
    offset = answer.offset;
    $("zone").value = answer.timezone;
    updateMeta();
    $("facts").textContent = t("factsLine", answer.stars.toLocaleString(), answer.utc);
    showReading(answer);
    $("hint").textContent = t(
      "hintWithStars",
      answer.stars.toLocaleString(),
      $("format").value === "PNG",
    );
    $("notice").textContent = "";
    $("generate").hidden = true;
    $("exports").hidden = false;
    render();
  } catch (e) {
    if (seq === serial) $("notice").textContent = e.message;
  } finally {
    clearInterval(loadPoll);
    if (seq === serial) $("generate").disabled = false;
    refreshDataStatus();
  }
}
$("generate").onclick = () => load(id);
let sourceConfig = {};
const paletteKeys = ["original", "pine", "blue", "clay", "wine", "mono", "amber", "plum", "frost", "moss", "sunset", "gold"];
function restore(c, demo = false) {
  const st = c.studio || {},
    ev = c.event || {},
    pr = c.print || {},
    dm = c.display_metadata || {};
  const index = editions.findIndex((s) => s.toLowerCase() === st.edition);
  const colors = originals.map((a) => a.slice());
  if (Array.isArray(st.inks) && st.inks.length === 6 && index >= 0) {
    colors[index] = st.inks;
  } else if (st.inks != null) {
    if (!Array.isArray(st.inks) || ![4, editions.length].includes(st.inks.length))
      throw Error("项目中的颜色格式无效。");
    st.inks.forEach((row, i) => (colors[i] = row));
  } else if (index >= 0 && paletteKeys.indexOf(st.palette) > 0) {
    colors[index] = editionPalette(index, paletteKeys.indexOf(st.palette));
  }
  if (
    !Array.isArray(colors) ||
    colors.length !== editions.length ||
    !colors.every(
      (a) =>
        Array.isArray(a) &&
        a.length === 6 &&
        a.every((h) => typeof h === "string" && /^#?[a-f0-9]{6}$/i.test(h)),
    )
  )
    throw Error("项目中的颜色格式无效。");
  if (typeof pr.paper_size !== "string" && pr.paper_size != null)
    throw Error("项目尺寸无效。");
  if (st.edition && index === -1) throw Error("此版式需要更新的应用版本。");
  sourceConfig = c;
  searchSeq++;
  $("results").replaceChildren();
  $("placeHint").hidden = false;
  $("toast").hidden = true;
  // Older files have no per-field provenance. Only infer defaults at the sample event.
  const legacy =
    ev.place === sample.event.place &&
    +ev.latitude === sample.event.latitude &&
    +ev.longitude === sample.event.longitude &&
    ev.timezone === sample.event.timezone &&
    ev.date === sample.event.date &&
    ["20:00", "20:00:00"].includes(ev.time);
  const defaults = {
    heading: sample.display_metadata.title,
    message: sample.display_metadata.custom_message,
    label: sample.event.display_place,
  };
  const example = (key) => demo || (
    ($(key).value === defaults[key] || (key === "heading" && index === 2 && !$(key).value)) &&
    (Array.isArray(st.example_fields) ? st.example_fields.includes(key) : legacy)
  );
  dirty = false;
  for (const [k, f] of Object.entries(fields)) $(f).value = ev[k] ?? "";
  picker.restore();
  $("precision").value = ev.time_precision || "exact";
  $("heading").value = dm.title || "";
  $("message").value = dm.custom_message || "";
  for (const k of ["heading", "message"])
    $(k).dataset.example = example(k) ? "1" : "";
  isDemo = example("heading") && example("message") && example("label");
  $("format").value = "PDF";
  $("label").dataset.manual =
    !example("label") && ev.display_place &&
    (Array.isArray(st.example_fields) || ev.display_place !== ev.place)
      ? "1" : "";
  offset = ev.utc_offset || null;
  foldOptions({}, null);
  if (ev.fold === 0 || ev.fold === 1) {
    $("fold").add(new Option(String(ev.fold), String(ev.fold)));
    $("fold").value = ev.fold;
  }
  for (let k of options) $(k).checked = st.options?.[k] ?? k !== "sun";
  $("expanded").checked = st.options?.expanded ?? (!st.edition || (st.language ?? "classic") !== "classic");
  $("language").value = st.language ?? "classic";
  $("fontStyle").value = ["default", "classic_serif", "calligraphy", "modern_sans"].includes(st.font_style)
    ? st.font_style
    : "default";
  const frame = st.frame || {};
  $("wallMode").checked = frame.enabled === true;
  $("frame").value = ["oak","black","white"].includes(frame.finish) ? frame.finish : "walnut";
  $("wall").value = frame.wall === "dark" ? "dark" : "light";
  $("mat").value = Number.isFinite(frame.mat_mm) ? frame.mat_mm : 40;
  updateFrame();
  $("w").value = pr.width_mm || 420;
  $("h").value = pr.height_mm || 594;
  $("size").value =
    Object.keys(sizes).find(
      (k) =>
        k.toLowerCase() === pr.paper_size?.toLowerCase() ||
        sizes[k]?.join(",") === [pr.width_mm, pr.height_mm].join(","),
    ) || (pr.width_mm ? "自定义尺寸" : "A2");
  $("readingPage").checked = pr.reading_page === true;
  $("save").textContent = buttonText();
  $("bleed").checked = +pr.bleed_mm === 3;
  inks = colors.map((c) => c.map(h => h.replace(/^#/, "").toLowerCase()));
  selected = inks.map((v, i) =>
    [originals[i], ...(paletteMode[i] === "dark" ? dark : palettes)].findIndex(
      (a) => a.join() === v.join(),
    ),
  );
  tab("design");
  scenes.clear();
  return load(Math.max(index, 0));
}
function confirmReset() {
  return !dirty || confirm(t("confirmDiscard"));
}
// The host owns paths. Only commit a selected file after validation and consent.
const hostBridge = window.__TAURI_INTERNALS__ && {
  async call(action, args = {}) {
    try {
      return await window.__TAURI_INTERNALS__.invoke("document_io", { action, args });
    } catch (error) {
      throw Error(String(error));
    }
  },
  async open(action) {
    const data = await this.call(action);
    if (data == null) return;
    const config = await api("open", { data });
    if (!confirmReset()) return;
    const loaded = restore(config);
    await this.call("accept");
    await loaded;
  },
  async dispatch(action) {
    if (this.busy) return;
    this.busy = true;
    try {
      if (action === "fresh") {
        if (confirmReset()) {
          await this.call("clear");
          await restore({});
        }
      } else if (action === "save" || action === "saveAs") {
        await saveProject(action);
      } else {
        await this.open(action);
      }
    } catch (error) {
      toast(error.message);
    } finally {
      this.busy = false;
      if (this.pending) {
        this.pending = false;
        this.dispatch("pending");
      }
    }
  },
};
$("fresh").onclick = () => {
  if (hostBridge) return hostBridge.dispatch("fresh");
  if (confirmReset()) restore({});
};
$("open").onclick = () => hostBridge ? hostBridge.dispatch("open") : $("file").click();
$("file").onchange = async () => {
  const file = $("file").files[0];
  $("file").value = "";
  if (!file) return;
  try {
    if (file.size > 1000000) throw Error(t("fileTooLarge"));
    const c = await api("open", { data: await file.text() });
    if (confirmReset()) restore(c);
  } catch (e) {
    toast(e.message);
  }
};
function fileName() {
  return (
    ($("place")
      .value.trim()
      .replace(/[^\p{L}\d_-]/gu, "-")
      .slice(0, 40) || "StarMap") +
    "-" +
    $("date").value +
    "-" +
    editions[id]
  );
}
function download(blob, suffix, name = fileName()) {
  let link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name + suffix;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 60000);
}
function printSettings() {
  const { w, h, b } = geometry();
  return {
    ...sourceConfig.print,
    paper_size: $("size").value.startsWith("A") ? $("size").value : "custom",
    width_mm: w,
    height_mm: h,
    bleed_mm: b,
    reading_page: $("readingPage").checked,
  };
}
function projectDocument() {
  const { event, heading, message, edition, options } = payload();
  return {
    format: "time-place-star-map",
    version: desktop ? "2.0.0" : "1.9.0",
    schema_version: "1.4",
    config: {
      ...sourceConfig,
      event,
      display_metadata: { ...sourceConfig.display_metadata, title: heading, custom_message: message },
      print: printSettings(),
      studio: {
        ...sourceConfig.studio,
        ...(desktop ? { palette: paletteKeys[selected[id]] || "original" } : {}),
        edition,
        language: $("language").value,
        font_style: $("fontStyle").value,
        frame: frameSettings(),
        inks,
        options,
        example_fields: [
          ...["heading", "message"].filter((k) => $(k).dataset.example),
          ...(!$("label").dataset.manual &&
          event.display_place === sample.event.display_place
            ? ["label"]
            : []),
        ],
      },
    },
  };
}
$("project").onclick = () => hostBridge ? hostBridge.dispatch("save") : saveProject();
async function saveProject(action) {
  if (!picker.validate()) {
    tab("moment");
    toast($("momentError").textContent);
    return;
  }
  if (!check(true)) {
    toast(t("fixSizeFirst"));
    return;
  }
  const doc = projectDocument();
  if (hostBridge) {
    const data = JSON.stringify(doc, null, 2);
    if (await hostBridge.call(action, { data, name: fileName() + ".starmap" })) {
      if (data === JSON.stringify(projectDocument(), null, 2)) dirty = false;
      toast(t("projectSaved"));
    }
    return;
  }
  download(
    new Blob([JSON.stringify(doc, null, 2)], {
      type: "application/octet-stream",
    }),
    ".starmap",
  );
  dirty = false;
  toast(t("projectDownloaded"));
};
window.onbeforeunload = (e) => {
  if (dirty) {
    e.preventDefault();
    e.returnValue = "";
  }
};
$("readingPage").onchange = () => {
  dirty = true;
  $("save").textContent = buttonText();
};
function showReading({reading, sky, daylight}) {
  const panel = $("skyNotes");
  panel.replaceChildren();
  const add = (tag, label, parent = panel) => {
    const el = document.createElement(tag);
    el.textContent = label;
    parent.append(el);
    return el;
  };
  $("notesTitle").textContent = reading.title;
  add("p", reading.stamp);
  add("small", reading.axes);
  for (const [title, rows] of reading.groups) {
    add("h3", title);
    for (const [name, value] of rows) {
      const row = add("div", name);
      if (value) add("span", value, row);
    }
  }
  add("h3", reading.key + " · " + editions[id]);
  for (const {label, stroke, fill} of reading.legend) {
    const row = add("p", label);
    const icon = document.createElement("canvas");
    icon.width = icon.height = 44;
    icon.setAttribute("aria-hidden", "true");
    const ctx = icon.getContext("2d");
    ctx.scale(4, 4);
    ctx.translate(0.5, 0.5);
    ctx.fillStyle = ctx.strokeStyle = "#fff5d9";
    ctx.lineWidth = 0.55;
    if (fill) ctx.fill(new Path2D(fill));
    if (stroke) ctx.stroke(new Path2D(stroke));
    row.prepend(icon);
  }
  add("h3", reading.method);
  add("p", reading.guidance.join(" "));
  $("daylight").hidden = sky.light === "夜间" && !sky.polar;
  $("daylight").textContent = t("daylightNote", reading.state, daylight);
}
function buttonText() {
  const fmt = $("format").value;
  return t("exportBtn", fmt, fmt === "PDF" && $("readingPage").checked);
}
$("format").onchange = () => {
  $("save").textContent = buttonText();
  $("hint").textContent = lastAnswer
    ? t("hintWithStars", lastAnswer.stars.toLocaleString(), $("format").value === "PNG")
    : $("format").value === "PNG"
      ? t("hintPng")
      : t("hintPrint");
};
$("save").onclick = async () => {
  if (!check() || job || !art || updating || fontsBusy) return;
  job = true;
  check();
  $("save").textContent = t("exporting");
  try {
    const revision = serial;
    // Another Studio tab may have installed or repaired fonts since preview.
    await refreshDataStatus(true);
    if (revision !== serial || fontsBusy || !art) return;
    const fmt = $("format").value,
      suffix =
        "-" +
        dims().join("x") +
        "mm" +
        ($("bleed").checked && fmt !== "PNG" ? "-bleed3" : "") +
        "." +
        fmt.toLowerCase();
    const name = fileName();
    if (hostBridge) {
      if (await hostBridge.call("export", {
        format: fmt.toLowerCase(), project: projectDocument(), name: name + suffix,
      })) toast(t("exportedToast"));
      return;
    }
    const file = await api("export", {
      format: fmt.toLowerCase(),
      project: projectDocument(),
    });
    download(file, suffix, name);
  } catch (e) {
    toast(t("exportFailed", e.message));
  } finally {
    job = false;
    $("save").textContent = buttonText();
    check();
  }
};
new ResizeObserver(render).observe($("stage"));
// Keep the project format independent of the visible segmented editor.
function createMomentPicker() {
  const fields = [...document.querySelectorAll("#picker input")];
  const grid = $("numbers"),
    panel = $("choices");
  const pad = (n) => String(n).padStart(2, "0");
  const min = [1, 1, 1, 0, 0, 0];
  const clamp = (n, a, b) => Math.max(a, Math.min(n, b));
  let active = -1,
    startYear;
  const value = (i) => Number(fields[i].value);
  const today = new Date();
  function max(i) {
    if (i !== 2) return [9999, 12, null, 23, 59, 59][i];
    const y = value(0),
      m = value(1);
    if (m === 2)
      return y % 4 === 0 && (y % 100 !== 0 || y % 400 === 0) ? 29 : 28;
    return [4, 6, 9, 11].includes(m) ? 30 : 31;
  }
  function valid(i) {
    const text = fields[i].value;
    return (
      text !== "" &&
      (i !== 0 || text.length === 4) &&
      value(i) >= min[i] &&
      value(i) <= max(i)
    );
  }
  function sync(i) {
    const date = i < 3;
    const target = date ? $("date") : $("clock");
    const parts = date
      ? [0, 1, 2]
      : fields[5].value === ""
        ? [3, 4]
        : [3, 4, 5];
    target.value = parts.every(valid)
      ? parts
          .map((k) => (k === 0 ? fields[k].value : pad(value(k))))
          .join(date ? "-" : ":")
      : "";
    target.dispatchEvent(new Event("input"));
    validate(false);
  }
  function validate(requireComplete = true) {
    let error = "";
    fields.forEach((el, i) => {
      const bad = el.value !== "" && !valid(i);
      el.setAttribute("aria-invalid", String(bad));
      if (bad && !error)
        error =
          i === 0
            ? t("errFourDigitYear")
            : t("errRange", el.getAttribute("aria-label"), min[i], max[i]);
    });
    if (!error && requireComplete) {
      if (!$("date").value && fields.slice(0, 3).some((el) => el.value))
        error = t("errCompleteDate");
      else if (!$("clock").value && fields.slice(3).some((el) => el.value))
        error = t("errCompleteClock");
    }
    $("momentError").textContent = error;
    return !error;
  }
  function close() {
    panel.hidden = true;
    fields.forEach((el) => el.classList.remove("current"));
    active = -1;
  }
  function drawChoices() {
    const i = active;
    if (i < 0) return;
    grid.replaceChildren();
    $("prevYears").hidden = $("nextYears").hidden = i !== 0;
    $("collapse").hidden = i === 0;
    $("prevYears").disabled = startYear <= 1;
    $("nextYears").disabled = startYear + 19 >= 9999;
    const calendar = i === 2 && valid(0) && valid(1);
    $("pickerTitle").textContent =
      i === 0
        ? startYear + " – " + (startYear + 19)
        : calendar
          ? t("calTitle", value(0), value(1))
          : fields[i].getAttribute("aria-label");
    grid.style.setProperty("--columns", [4, 4, 7, 6, 10, 10][i]);
    grid.toggleAttribute("data-dense", i >= 4);
    if (calendar) {
      const first = new Date(0);
      first.setUTCFullYear(value(0), value(1) - 1, 1);
      for (const name of t("weekdays")) {
        const label = document.createElement("span");
        label.textContent = name;
        grid.append(label);
      }
      for (let j = 0; j < (first.getUTCDay() + 6) % 7; j++)
        grid.append(document.createElement("span"));
    }
    const first = i === 0 ? startYear : min[i],
      last = i === 0 ? startYear + 19 : max(i);
    for (let n = first; n <= last; n++) {
      const button = document.createElement("button");
      button.textContent = i === 1 ? t("monthBtn", n) : i >= 3 ? pad(n) : String(n);
      button.setAttribute("aria-pressed", String(valid(i) && value(i) === n));
      button.onclick = () => {
        write(i, n);
        if (i === 0 || i === 1 || i === 3)
          fields[i + 1].focus({ preventScroll: true });
        else close();
      };
      grid.append(button);
    }
  }
  function open(i) {
    if (active !== i) resetScroll();
    active = i;
    startYear = clamp(
      Math.floor((valid(0) ? value(0) : today.getFullYear()) / 20) * 20,
      1,
      9980,
    );
    fields.forEach((el, k) => el.classList.toggle("current", i === k));
    panel.hidden = false;
    drawChoices();
    if (matchMedia("(max-width: 760px)").matches) {
      requestAnimationFrame(() => {
        if (panel.hidden) return;
        const overlap =
          panel.getBoundingClientRect().bottom +
          6 -
          document.querySelector(".actions").getBoundingClientRect().top;
        if (overlap > 0) window.scrollBy(0, overlap);
      });
    }
  }
  function page(count) {
    startYear = clamp(startYear + 20 * count, 1, 9980);
    drawChoices();
  }
  $("prevYears").onclick = () => page(-1);
  $("nextYears").onclick = () => page(1);
  $("collapse").onclick = close;
  function write(i, n) {
    const formatted = String(n).padStart(fields[i].maxLength, "0");
    if (fields[i].value !== formatted) {
      fields[i].value = formatted;
      sync(i);
    }
  }
  function step(i, delta) {
    const base = valid(i)
      ? value(i)
      : [today.getFullYear(), today.getMonth() + 1, 1, 0, 0, 0][i];
    const count = max(i) - min[i] + 1;
    write(
      i,
      i === 0
        ? clamp(base + delta, 1, 9999)
        : min[i] + ((base - min[i] + delta + count) % count),
    );
    open(i);
    fields[i].select();
  }
  fields.forEach((el, i) => {
    el.onfocus = () => {
      open(i);
      el.select();
    };
    el.onclick = () => {
      if (active !== i) open(i);
      el.select();
    };
    el.onblur = () => {
      if (i && valid(i)) el.value = pad(value(i));
    };
    el.oninput = () => {
      el.value = el.value.replace(/\D/g, "");
      sync(i);
      open(i);
      if (el.value.length === el.maxLength && valid(i) && [0, 1, 3].includes(i))
        fields[i + 1].focus({ preventScroll: true });
    };
    el.onkeydown = (e) => {
      if (e.key === "Escape" || e.key === "Enter") {
        e.preventDefault();
        close();
        el.blur();
      } else if (e.key === "ArrowUp" || e.key === "ArrowDown") {
        e.preventDefault();
        step(i, e.key === "ArrowUp" ? 1 : -1);
      } else if (i === 0 && ["PageUp", "PageDown"].includes(e.key)) {
        e.preventDefault();
        page(e.key === "PageUp" ? -1 : 1);
      }
    };
  });
  let distance = 0,
    lastTime = 0,
    previousDirection = 0;
  function resetScroll() {
    distance = lastTime = previousDirection = 0;
  }
  // Accumulate fine trackpad motion. Rapid consecutive notches step faster.
  $("picker").addEventListener(
    "wheel",
    (e) => {
      if (
        active < 0 ||
        e.ctrlKey ||
        !e.deltaY ||
        Math.abs(e.deltaX) > Math.abs(e.deltaY)
      )
        return;
      const paging = active === 0 && panel.contains(e.target);
      if (!paging) {
        if (e.target !== fields[active] || document.activeElement !== e.target)
          return;
      }
      e.preventDefault();
      const now = performance.now(),
        delta =
          e.deltaY * (e.deltaMode === 1 ? 32 : e.deltaMode === 2 ? 120 : 1);
      const fast =
        now - lastTime < 85 &&
        Math.sign(delta) === previousDirection &&
        Math.abs(delta) > 15;
      if (now - lastTime > 170 || distance * delta < 0) distance = 0;
      lastTime = now;
      previousDirection = Math.sign(delta);
      distance += delta;
      const threshold = paging ? 100 : 90;
      if (Math.abs(distance) < threshold) return;
      const dir = Math.sign(distance);
      distance %= threshold;
      if (paging) page(-dir);
      else step(active, -dir * (fast ? [3, 2, 2, 2, 3, 3][active] : 1));
    },
    { passive: false },
  );
  document.addEventListener("click", (e) => {
    if (!e.composedPath().includes($("picker"))) close();
  });
  $("picker").addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
  });
  return {
    validate,
    redraw: drawChoices,
    restore() {
      close();
      $("momentError").textContent = "";
      const values = [
        ...($("date").value || "--").split("-"),
        ...$("clock").value.split(":"),
      ];
      fields.forEach((el, i) => {
        el.value = values[i] || "";
        el.removeAttribute("aria-invalid");
      });
    },
  };
}
const picker = createMomentPicker();

let dataPollTimer = null;
function renderDataStatus(info) {
  const box = $("dataStatus");
  if (!box || !info) return;
  lastDataInfo = info;
  const stageLabels = t("stageLabels");
  let text = (uiLang === "zh" ? info.message : "") || stageLabels[info.stage] || info.message || "";
  if (info.stage === "downloading" && info.downloaded != null) {
    const base = uiLang === "zh" ? info.message : stageLabels.downloading;
    if (info.total) {
      const pct = Math.min(100, Math.round((info.downloaded * 100) / info.total));
      text = `${base} (${pct}%)`;
    } else {
      text = `${base}${t("inProgressSuffix")}`;
    }
  } else if (info.offline_ready && !info.busy) {
    text = t("dataReady", info.ready_count, info.total_count);
  }
  box.dataset.state = info.busy ? "busy" : info.offline_ready ? "ready" : info.stage || "needs_data";
  $("dataText").textContent = text;
  if (!art && info.busy && text) $("notice").textContent = text;
  if (desktop) $("retryData").textContent = info.error ? t("retryDataBtn") : t("downloadDataBtn");
  $("retryData").hidden = info.busy || info.offline_ready;
  if (info.fonts && $("fontPackStatus")) {
    const f = info.fonts;
    const revision = f.fonts.filter(x => x.state === "ready").map(x => x.id).join(",");
    const changed = fontRevision !== null && fontRevision !== revision;
    const finished = fontsBusy && !f.busy;
    fontsBusy = !!f.busy;
    const transfers = (f.transfers || []).map((item) => {
      if (item.stage !== "downloading") return uiLang === "zh" ? item.message : (stageLabels[item.stage] || item.stage);
      const amount = item.total
        ? Math.floor(100 * item.downloaded / item.total) + "%"
        : (item.downloaded / 1048576).toFixed(1) + " MiB";
      return item.label + " " + amount;
    });
    $("fontPackStatus").textContent = f.busy
      ? t("fontsBusy", f.ready_count, f.total_count, transfers.join(" · ") || f.message)
      : f.error ? t("fontsFailed", f.error)
      : f.corrupted.length ? t("fontsCorrupted", f.corrupted)
      : f.ready ? t("fontsReady", f.ready_count, f.total_count)
      : t("fontsOptional", f.ready_count, f.total_count);
    $("prepareFonts").hidden = f.busy || (f.ready && !f.error);
    $("prepareFonts").textContent = f.error || f.corrupted.length ? t("retryFontsBtn") : t("prepareFontsBtn");
    if (!fontsBusy) {
      fontRevision = revision;
      if (changed || finished) {
        scenes.clear();
        if ($("comparison").open) $("comparison").close();
        if (art || $("generate").disabled) load(id);
      }
    }
    if (finished || fontsBusy) check();
  }
  clearTimeout(dataPollTimer);
  if (!desktop && (info.busy || fontsBusy)) {
    dataPollTimer = setTimeout(refreshDataStatus, 500);
  }
}
$("prepareFonts").onclick = async () => {
  if (fontsBusy || job) return;
  ++statusRequest;
  fontsBusy = true;
  check();
  $("prepareFonts").hidden = true;
  $("fontPackStatus").textContent = t("fontsPreparing");
  try {
    const info = await api("prepare-fonts", {});
    ++statusRequest;
    renderDataStatus(info);
  } catch (e) {
    fontsBusy = false;
    $("prepareFonts").hidden = false;
    check();
    toast(t("fontsFailed", e.message));
    refreshDataStatus();
  }
};
async function refreshDataStatus(required = false) {
  const request = ++statusRequest;
  try {
    if (desktop) {
      const info = await api("data-status", {});
      if (request === statusRequest || required) renderDataStatus(info);
      return;
    }
    const res = await studioFetch("/studio/api/data-status", { cache: "no-store" });
    if (!res.ok) throw Error(t("statusQueryFailed"));
    const info = await res.json();
    if (request === statusRequest || required) renderDataStatus(info);
  } catch (error) {
    if (fontsBusy && request === statusRequest) {
      dataPollTimer = setTimeout(refreshDataStatus, 1000);
    }
    if (required) throw error;
  }
}
$("retryData").onclick = async () => {
  $("retryData").hidden = true;
  $("dataText").textContent = t("retryingData");
  try {
    const info = await api("prepare-data", {});
    renderDataStatus(info);
    if (desktop && info.offline_ready) {
      scenes.clear();
      load(id);
    }
  } catch (e) {
    $("dataText").textContent = e.message;
    $("retryData").hidden = false;
  }
};

function applyUiLang(lang, persist = false) {
  uiLang = lang === "en" ? "en" : "zh";
  document.documentElement.lang = uiLang === "en" ? "en" : "zh-CN";
  const ver = document.querySelector("header small")?.textContent || "2.0.0";
  document.title = t("docTitle", ver);
  $("uiLang").textContent = t("toggleLabel");
  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.placeholder = t(el.dataset.i18nPlaceholder);
  });
  document.querySelectorAll("[data-i18n-aria]").forEach((el) => {
    el.setAttribute("aria-label", t(el.dataset.i18nAria));
  });
  $("compare").textContent = t("compareBtn", editions.length);
  $("compareTitle").textContent = t("compareBtn", editions.length);
  document.querySelectorAll("#editions .tile span").forEach((span, n) => {
    span.textContent = t("editionSubtitles")[n];
  });
  populateSizes();
  controls();
  updateFrame();
  if ($("stage").classList.contains("zoom")) $("zoom").textContent = t("resetZoomBtn");
  else $("zoom").textContent = t("zoomBtn");
  syncLabels();
  updateMeta();
  if (!job) $("save").textContent = buttonText();
  if (lastAnswer) {
    $("facts").textContent = t("factsLine", lastAnswer.stars.toLocaleString(), lastAnswer.utc);
    $("hint").textContent = t(
      "hintWithStars",
      lastAnswer.stars.toLocaleString(),
      $("format").value === "PNG",
    );
    showReading(lastAnswer);
  } else {
    $("notesTitle").textContent = t("notesDefaultTitle");
    $("skyNotes").textContent = t("notesEmpty");
    $("hint").textContent = $("format").value === "PNG" ? t("hintPng") : t("hintPrint");
  }
  picker.redraw();
  if (lastDataInfo) renderDataStatus(lastDataInfo);
  check(true);
  if (desktop) {
    api("set-ui-lang", { lang: uiLang, persist }).catch(() => {});
  } else if (persist) {
    try { localStorage.setItem("tpsm_ui_lang", uiLang); } catch {}
  }
}

$("uiLang").onclick = () => applyUiLang(uiLang === "zh" ? "en" : "zh", true);

(async () => {
  let initial = null;
  if (desktop) {
    try { initial = await api("get-ui-lang", {}); } catch {}
  } else {
    try { initial = localStorage.getItem("tpsm_ui_lang"); } catch {}
  }
  if (!initial) {
    initial = /^zh/i.test(navigator.language || "") ? "zh" : "en";
  }
  applyUiLang(initial, false);
})();

refreshDataStatus();

if (hostBridge) {
  window.studioAction = (action) => {
    if (action === "pending" && hostBridge.busy) hostBridge.pending = true;
    else return hostBridge.dispatch(action);
  };
  window.studioAction("pending").then(() => {
    if (!serial) restore(sample, true);
  });
} else {
  restore(sample, true);
}
