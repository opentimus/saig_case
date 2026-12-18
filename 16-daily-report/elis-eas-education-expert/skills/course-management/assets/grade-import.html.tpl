<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>

<style>__JANY_THEME__</style>
</head>
<body>
<div class="wrap narrow">
  <header>
    <div>
      <a id="backLink" class="back">← 课程管理</a>
      <h1 id="pageTitle">导入成绩</h1>
      <p class="summary"><span id="badges"></span><span class="hint" id="coursePickHint"></span></p>
    </div>
    <select id="courseSel"></select>
  </header>
  <div class="msg hidden" id="credBar"></div>

  <section>
    <h2>成绩表</h2>
    <div class="drop" id="drop">
      <span>拖入成绩表，或 <label class="link" for="file">选择文件</label></span>
      <input type="file" id="file" accept=".xlsx,.xls,.csv,.txt">
      <p>xlsx / csv，需含「学生ID」「成绩」两列</p>
    </div>
    <div class="msg hidden" id="importMsg"></div>
    <div class="scroll hidden" id="previewWrap">
      <table><thead><tr><th>学生ID</th><th class="num">成绩</th><th class="st">匹配</th></tr></thead><tbody id="previewBody"></tbody></table>
    </div>
  </section>

  <section>
    <h2>学生名单<span id="listHint"></span></h2>
    <div class="scroll" id="listWrap">
      <table>
        <thead><tr><th>学生ID</th><th>学生</th><th class="num">成绩</th><th class="st">状态</th></tr></thead>
        <tbody id="listBody"><tr><td colspan="4" class="empty">加载中…</td></tr></tbody>
      </table>
    </div>
  </section>

  <div class="foot">
    <span class="hint" id="changeCount"></span>
    <button class="primary" id="btnSubmit" disabled>提交成绩</button>
  </div>
  <div class="msg hidden" id="submitMsg"></div>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
const SUB = DATA.submit || {};
const F = SUB.fields || {};
const COURSE = DATA.course || {};
const COURSE_F = COURSE.fields || {};
__API_JS__

const params = new URLSearchParams(location.search);
const SNAP = DATA.snapshot || null;   // 构建时内嵌的本地快照：首屏不连网关
let COURSE_ID = (params.get("course") || "").trim();
let COURSE_NAME = (params.get("name") || "").trim();
let rows = [];          // {id, student_id, student, score, orig}
let imported = new Map(); // student_id -> score
let busy = false;

function $(id){ return document.getElementById(id); }
function round1(v){ return Math.round(Number(v) * 10) / 10; }
function fmt1(v){ return (v === "" || v == null || Number.isNaN(Number(v))) ? "" : round1(v).toFixed(1); }
function showMsg(el, text, ok){ el.textContent = text; el.className = "msg" + (ok ? " ok" : " err"); el.classList.remove("hidden"); }

/* ---------- 课程下拉：加载全部课程，自动选中并加载名单 ---------- */
const readFields = fieldReader(F);
function parseCourseRows(out){
  const list = pageRows(out);
  return list.map(fieldReader(COURSE_F)).map(f => ({
    id: cellText(f.course_id), name: cellText(f.course_name)
  })).filter(item => item.id).sort((a, b) => a.id.localeCompare(b.id));
}

async function loadCourses(){
  if(!READY || !COURSE.table_name){
    $("courseSel").innerHTML = '<option value="">无法读取课程</option>';
    return [];
  }
  $("courseSel").innerHTML = '<option value="">加载课程…</option>';
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: COURSE.app_name, tableName: COURSE.table_name,
      record: {
        conjunction: "AND",
        queryFieldList: [],
        payloadFieldList: [{name: COURSE_F.course_id}, {name: COURSE_F.course_name}]
      }
    });
    const options = parseCourseRows(out);
    if(!options.length){
      $("courseSel").innerHTML = '<option value="">暂无课程</option>';
      return [];
    }
    $("courseSel").innerHTML = options.map(o =>
      '<option value="' + esc(o.id) + '">' + esc(o.name || o.id) + '</option>').join("");
    const hit = options.find(o => o.id === COURSE_ID) || options[0];
    COURSE_ID = hit.id;
    COURSE_NAME = hit.name || COURSE_NAME;
    $("courseSel").value = COURSE_ID;
    return options;
  }catch(err){
    $("courseSel").innerHTML = '<option value="">课程加载失败</option>';
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">课程加载失败：' + esc(err.message) + '</td></tr>';
    $("coursePickHint").textContent = "无法连接平台";
    return [];
  }
}

/* ---------- 学生列表：按课程 ID 查选课记录 ---------- */
async function loadRows(){
  if(!READY){
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">无法读取学生名单：未连接平台。</td></tr>';
    return;
  }
  if(!COURSE_ID){
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">没有可用的课程，请先在课程管理中创建课程。</td></tr>';
    return;
  }
  $("listBody").innerHTML = '<tr><td colspan="4" class="empty"><span class="spin"></span>加载中…</td></tr>';
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: SUB.app_name, tableName: SUB.table_name,
      record: {
        conjunction: "AND",
        queryFieldList: [{name: F.course_id, operator: "eq", value: COURSE_ID}],
        payloadFieldList: Object.values(F).map(name => ({name}))
      }
    });
    const list = pageRows(out);
    rows = list.map(raw => {
      const f = readFields(raw);
      const rawScore = cellText(f.score);
      const score = rawScore === "" ? "" : fmt1(rawScore);   // 统一保留一位小数
      return {
        id: raw.id || "",
        student_id: cellText(f.student_id),
        student: cellText(f.student),
        score,
        orig: score === "" ? "" : round1(score)
      };
    }).filter(r => r.student_id);
    rows.sort((a, b) => a.student_id.localeCompare(b.student_id));
    renderRows();
    $("listHint").textContent = rows.length ? (rows.length + " 名学生") : "";
    if(imported.size) applyImported();
  }catch(err){
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">查询失败：' + esc(err.message) + '</td></tr>';
    $("listHint").textContent = "查询失败";
  }
}

function renderRows(){
  if(!rows.length){
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty">该课程下还没有选课记录</td></tr>';
    return;
  }
  $("listBody").innerHTML = rows.map((r, i) =>
    '<tr>' +
      '<td class="mono">' + esc(r.student_id) + '</td>' +
      '<td>' + esc(r.student || "—") + '</td>' +
      '<td><input class="score" data-i="' + i + '" type="number" step="0.1" min="0" max="100" value="' + esc(r.score) + '" placeholder="未录入"></td>' +
      '<td class="st">' + stateChip(r) + '</td>' +
    '</tr>').join("");
  updateChangeCount();
}

function stateChip(r){
  if(r.score === "" || r.score == null) return "";
  if(r.orig === "" || round1(r.score) !== r.orig) return '<span class="chip warn">待提交</span>';
  return "";
}

function currentValue(r){
  const raw = String(r.score ?? "").trim();
  return raw === "" ? "" : round1(raw);
}
function changes(){
  return rows.filter(r => {
    const now = currentValue(r);
    if(now === "") return false;
    if(r.orig === "") return true;
    return Math.abs(now - r.orig) > 1e-9;
  });
}
function updateChangeCount(){
  const n = changes().length;
  $("changeCount").textContent = n ? ("有 " + n + " 条成绩待提交") : "尚未修改";
  $("btnSubmit").disabled = !n || busy;
}

$("listBody").addEventListener("input", event => {
  const input = event.target.closest("input.score");
  if(!input) return;
  const r = rows[+input.dataset.i];
  r.score = input.value.trim();
  input.classList.toggle("changed", currentValue(r) !== "" && (r.orig === "" || Math.abs(currentValue(r) - r.orig) > 1e-9));
  updateChangeCount();
});
$("listBody").addEventListener("blur", event => {
  const input = event.target.closest("input.score");
  if(!input) return;
  const r = rows[+input.dataset.i];
  const raw = String(input.value || "").trim();
  if(raw === ""){ r.score = ""; input.value = ""; updateChangeCount(); return; }
  const num = Number(raw);
  if(Number.isNaN(num) || num < 0 || num > 100){ alert("成绩需为 0–100 的数字"); input.focus(); return; }
  const fixed = round1(num);
  r.score = String(fixed);
  input.value = fixed.toFixed(1);
  updateChangeCount();
}, true);

/* ---------- 表格解析：xlsx（zip+deflate）与 csv ---------- */
async function inflateRaw(bytes){
  const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}
function u16(b, o){ return b[o] | (b[o + 1] << 8); }
function u32(b, o){ return (b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)) >>> 0; }
async function unzip(buffer){
  const b = new Uint8Array(buffer);
  let eocd = -1;
  for(let i = b.length - 22; i >= Math.max(0, b.length - 66000); i--){
    if(u32(b, i) === 0x06054b50){ eocd = i; break; }
  }
  if(eocd < 0) throw new Error("不是有效的 xlsx 文件");
  const count = u16(b, eocd + 10);
  let off = u32(b, eocd + 16);
  const files = {};
  for(let i = 0; i < count; i++){
    if(u32(b, off) !== 0x02014b50) break;
    const method = u16(b, off + 10), csize = u32(b, off + 20);
    const nameLen = u16(b, off + 28), extraLen = u16(b, off + 30), cmtLen = u16(b, off + 32);
    const lho = u32(b, off + 42);
    const name = new TextDecoder().decode(b.slice(off + 46, off + 46 + nameLen));
    const start = lho + 30 + u16(b, lho + 26) + u16(b, lho + 28);
    files[name] = {method, data: b.slice(start, start + csize)};
    off += 46 + nameLen + extraLen + cmtLen;
  }
  return files;
}
async function readEntry(files, name){
  const f = files[name];
  if(!f) return "";
  const bytes = f.method === 0 ? f.data : await inflateRaw(f.data);
  return new TextDecoder("utf-8").decode(bytes);
}
function colIndex(ref){
  const m = /^([A-Z]+)/.exec(String(ref || "").toUpperCase());
  if(!m) return 0;
  let n = 0;
  for(const ch of m[1]) n = n * 26 + (ch.charCodeAt(0) - 64);
  return n - 1;
}
async function xlsxGrid(buffer){
  const files = await unzip(buffer);
  const sheetName = Object.keys(files).filter(n => /^xl\/worksheets\/.*\.xml$/.test(n)).sort()[0];
  if(!sheetName) throw new Error("xlsx 里没有工作表");
  const sharedXml = await readEntry(files, "xl/sharedStrings.xml");
  const shared = [];
  if(sharedXml){
    const doc = new DOMParser().parseFromString(sharedXml, "application/xml");
    for(const si of doc.getElementsByTagName("si")){
      let text = "";
      for(const t of si.getElementsByTagName("t")) text += t.textContent;
      shared.push(text);
    }
  }
  const sheetXml = await readEntry(files, sheetName);
  const doc = new DOMParser().parseFromString(sheetXml, "application/xml");
  const grid = [];
  for(const row of doc.getElementsByTagName("row")){
    const line = [];
    for(const c of row.getElementsByTagName("c")){
      const idx = colIndex(c.getAttribute("r"));
      const type = c.getAttribute("t");
      let value = "";
      if(type === "inlineStr"){
        for(const t of c.getElementsByTagName("t")) value += t.textContent;
      }else{
        const v = c.getElementsByTagName("v")[0];
        value = v ? v.textContent : "";
        if(type === "s") value = shared[Number(value)] ?? "";
      }
      line[idx] = String(value).trim();
    }
    grid.push(line);
  }
  return grid;
}
function csvGrid(text){
  const clean = text.replace(/^\uFEFF/, "");
  const firstLine = clean.split(/\r?\n/)[0] || "";
  const delim = firstLine.includes("\t") ? "\t" : (firstLine.split(";").length > firstLine.split(",").length ? ";" : ",");
  return clean.split(/\r?\n/).filter(line => line.trim() !== "").map(line => line.split(delim).map(v => v.trim().replace(/^"|"$/g, "")));
}
function toRecords(grid){
  for(let i = 0; i < Math.min(grid.length, 10); i++){
    const cells = (grid[i] || []).map(v => String(v ?? "").trim());
    let idCol = -1, scoreCol = -1;
    cells.forEach((t, j) => {
      if(idCol < 0 && (/学生\s*ID/i.test(t) || t.includes("学号"))) idCol = j;
      else if(scoreCol < 0 && (/成绩|分数|score/i.test(t))) scoreCol = j;
    });
    if(idCol < 0 || scoreCol < 0) continue;
    const picked = [], bad = [];
    for(let r = i + 1; r < grid.length; r++){
      const line = grid[r] || [];
      const sid = String(line[idCol] ?? "").trim();
      const raw = String(line[scoreCol] ?? "").trim();
      if(!sid && !raw) continue;
      if(!sid){ bad.push({line: r + 1, reason: "缺少学生ID"}); continue; }
      const num = Number(raw);
      if(raw === "" || Number.isNaN(num)){ bad.push({line: r + 1, student_id: sid, reason: "成绩不是数字"}); continue; }
      if(num < 0 || num > 100){ bad.push({line: r + 1, student_id: sid, reason: "成绩超出 0–100"}); continue; }
      picked.push({student_id: sid, score: round1(num)});
    }
    return {records: picked, bad};
  }
  throw new Error("表头里找不到「学生ID」和「成绩」两列");
}

async function handleFile(file){
  if(!file) return;
  $("previewWrap").classList.add("hidden");
  try{
    let grid;
    if(/\.(csv|txt)$/i.test(file.name)) grid = csvGrid(await file.text());
    else if(/\.xlsx$/i.test(file.name)) grid = await xlsxGrid(await file.arrayBuffer());
    else if(/\.xls$/i.test(file.name)) throw new Error("旧版 .xls 请另存为 .xlsx 或 .csv 后再导入");
    else throw new Error("仅支持 .xlsx / .csv");
    const {records, bad} = toRecords(grid);
    if(!records.length) throw new Error("没有解析到有效行");
    imported = new Map(records.map(r => [r.student_id.toLowerCase(), r.score]));
    const applied = applyImported();
    renderPreview(records, applied.roster);
    const parts = ["已解析 " + records.length + " 条成绩"];
    if(applied.matched) parts.push("回填名单 " + applied.matched + " 人");
    if(applied.missing.length){
      const shown = applied.missing.slice(0, 6).join("、") + (applied.missing.length > 6 ? " …" : "");
      parts.push("忽略 " + applied.missing.length + " 个不在本课程名单的学生ID（不新增）：" + shown);
    }
    if(bad.length) parts.push("跳过 " + bad.length + " 行（" + bad[0].reason + (bad.length > 1 ? " 等" : "") + "）");
    showMsg($("importMsg"), parts.join("；"), true);
  }catch(err){
    showMsg($("importMsg"), "导入失败：" + err.message, false);
  }finally{
    $("file").value = "";
  }
}

/* 导入表格只回填成绩：就地更新已加载名单里的分数，不重建列表、不新增学生 */
function applyImported(){
  const roster = new Set(rows.map(r => r.student_id.toLowerCase()));
  const missing = [];
  let matched = 0;
  document.querySelectorAll("#listBody input.score").forEach(input => {
    const r = rows[+input.dataset.i];
    if(!r || !r.student_id) return;
    const hit = imported.get(r.student_id.toLowerCase());
    if(hit === undefined) return;
    r.score = String(hit);
    input.value = fmt1(hit);
    input.classList.toggle("changed", r.orig === "" || Math.abs(round1(hit) - r.orig) > 1e-9);
    const chip = input.closest("tr")?.querySelector("td.st");
    if(chip) chip.innerHTML = stateChip(r);
    matched++;
  });
  for(const sid of imported.keys()){
    if(!roster.has(sid)) missing.push(sid.toUpperCase());
  }
  updateChangeCount();
  return {matched, missing, roster};
}

function renderPreview(records, roster){
  $("previewBody").innerHTML = records.slice(0, 30).map(r => {
    const hit = roster.has(r.student_id.toLowerCase());
    return '<tr><td class="mono">' + esc(r.student_id) + '</td><td class="num">' + esc(fmt1(r.score)) + '</td><td class="st">' +
      (hit ? '<span class="chip ok">已匹配</span>' : '<span class="chip warn">不在名单</span>') + '</td></tr>';
  }).join("") + (records.length > 30 ? '<tr><td colspan="3" class="empty">仅显示前 30 条，共 ' + records.length + ' 条</td></tr>' : "");
  $("previewWrap").classList.remove("hidden");
}

/* ---------- 提交 ---------- */
$("btnSubmit").onclick = async () => {
  const todo = changes();
  if(!todo.length) return;
  const bad = todo.filter(r => String(r.score).trim() === "" || Number.isNaN(Number(r.score)));
  if(bad.length){ alert("有成绩为空或不是数字，请先修正"); return; }
  if(!confirm("确认提交 " + todo.length + " 条成绩？将按课程ID + 学生ID 逐条写入选课记录。")) return;
  busy = true; updateChangeCount();
  $("btnSubmit").textContent = "提交中…";
  let done = 0; const failed = [];
  for(const r of todo){
    try{
      if(!r.id) throw new Error("缺少记录 ID");
      await apiPost(EDIT_PATH, {
        appName: SUB.app_name, tableName: SUB.table_name,
        record: {id: r.id, payloadFieldList: [{name: F.score, value: round1(r.score)}]}
      });
      r.orig = round1(r.score);
      done++;
    }catch(err){
      failed.push(r.student_id + "（" + err.message + "）");
    }
    $("btnSubmit").textContent = "提交中 " + (done + failed.length) + "/" + todo.length;
  }
  busy = false;
  $("btnSubmit").textContent = "提交成绩";
  showMsg($("submitMsg"), "已提交 " + done + " 条" + (failed.length ? "；失败 " + failed.length + " 条：" + failed.slice(0, 3).join("；") : ""), failed.length === 0);
  if(READY && !SNAP){ await loadRows(); } else { renderRows(); }
};

/* ---------- 初始化 ---------- */
$("file").addEventListener("change", e => handleFile(e.target.files[0]));
["dragenter", "dragover"].forEach(name => $("drop").addEventListener(name, e => { e.preventDefault(); $("drop").classList.add("on"); }));
["dragleave", "drop"].forEach(name => $("drop").addEventListener(name, e => { e.preventDefault(); $("drop").classList.remove("on"); }));
$("drop").addEventListener("drop", e => { const f = e.dataTransfer.files && e.dataTransfer.files[0]; if(f) handleFile(f); });

function renderBadges(){
  const label = COURSE_NAME || COURSE_ID;
  $("badges").textContent = label
    ? (COURSE_NAME && COURSE_ID ? COURSE_NAME + " · " + COURSE_ID : label)
    : "请选择课程";
}

$("courseSel").addEventListener("change", () => {
  const pick = $("courseSel");
  const text = pick.selectedOptions[0] ? pick.selectedOptions[0].textContent : "";
  COURSE_ID = pick.value;
  COURSE_NAME = text.split(" · ")[0].trim();
  imported = new Map();
  $("previewWrap").classList.add("hidden");
  $("importMsg").classList.add("hidden");
  $("submitMsg").classList.add("hidden");
  renderBadges();
  if(SNAP){ showSnapRows(); } else { loadRows(); }
});

/* ---------- 本地快照：首屏用内嵌数据渲染，不连网关 ---------- */
function snapCourses(){
  return (Array.isArray(SNAP && SNAP.courses) ? SNAP.courses : [])
    .map(c => ({id: cellText(c.fields && c.fields.course_id), name: cellText(c.fields && c.fields.course_name)}))
    .filter(o => o.id).sort((a, b) => a.id.localeCompare(b.id));
}
function snapRows(courseId){
  return (Array.isArray(SNAP && SNAP.enrollments) ? SNAP.enrollments : [])
    .filter(e => cellText(e.course_id) === courseId)
    .map(e => {
      const score = (e.score === null || e.score === undefined || e.score === "") ? "" : fmt1(e.score);
      return {id: e.id || "", student_id: cellText(e.student_id), student: cellText(e.student),
              score, orig: score === "" ? "" : round1(score)};
    })
    .sort((a, b) => a.student_id.localeCompare(b.student_id));
}
function showSnapRows(){
  rows = snapRows(COURSE_ID);
  renderRows();
  $("listHint").textContent = rows.length ? (rows.length + " 名学生") : "";
  if(imported.size) applyImported();
}

(async function init(){
  $("backLink").href = SUB.course_page || "course.html";
  renderBadges();
  if(SNAP){
    const options = snapCourses();
    $("courseSel").innerHTML = options.length
      ? options.map(o => '<option value="' + esc(o.id) + '">' + esc(o.name || o.id) + '</option>').join("")
      : '<option value="">暂无课程</option>';
    if(options.length){
      const hit = options.find(o => o.id === COURSE_ID) || options[0];
      COURSE_ID = hit.id;
      COURSE_NAME = hit.name || COURSE_NAME;
      $("courseSel").value = COURSE_ID;
    }
    renderBadges();
    $("coursePickHint").textContent = "";
    if(!COURSE_ID){
      $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">没有可用的课程，请先在课程管理中创建课程。</td></tr>';
      return;
    }
    showSnapRows();
    return;
  }
  await loadCourses();
  renderBadges();
  $("coursePickHint").textContent = "";
  if(!READY){ loadRows(); return; }   // 由 loadRows 给出凭证提示
  if(!COURSE_ID){
    $("listBody").innerHTML = '<tr><td colspan="4" class="empty err">没有可用的课程，请先在课程管理中创建课程。</td></tr>';
    return;
  }
  loadRows();
})();
</script>
</body>
</html>
