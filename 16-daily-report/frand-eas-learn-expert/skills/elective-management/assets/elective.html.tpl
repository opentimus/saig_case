<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root{
    color-scheme:dark;
    --bg:#181818; --panel:light-dark(#f6f6f6,#292929);
    --card:light-dark(#fff,#262626); --hover:light-dark(#f8f8f8,#303030);
    --line:light-dark(#e6e6e6,#393939); --line2:light-dark(#d6d6d6,#494949);
    --text:light-dark(#171717,#f5f5f5); --muted:light-dark(#606060,#b4b4b4);
    --muted2:light-dark(#737373,#a1a1a1); --accent:light-dark(#0969da,#80bfff);
    --selected:light-dark(#f1f7ff,#233244);
    --ok:light-dark(#137451,#73d6ac); --warn:light-dark(#945608,#efbf76); --err:light-dark(#be3434,#ff9189);
  }
  :focus-visible,.card:has(.pick:focus-visible){outline:2px solid var(--accent);outline-offset:3px}
  *{box-sizing:border-box}
  html,body{background:var(--bg)}
  body{margin:0;color:var(--text);font:14px/1.75 -apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;-webkit-font-smoothing:antialiased;min-height:100vh}
  .wrap{max-width:1040px;margin:0 auto;padding:38px 32px 130px}
  /* 顶部 */
  header{display:flex;align-items:flex-end;justify-content:space-between;gap:16px;padding:0 0 30px;flex-wrap:wrap}
  header>div:first-child{min-width:0}
  h1{font-size:27px;font-weight:650;letter-spacing:-.02em;line-height:1.25;margin:0;color:var(--text)}
  .summary{font-size:12.5px;color:var(--muted);margin:8px 0 0;display:flex;align-items:center;gap:9px;flex-wrap:wrap}
  .summary b{color:var(--text);font-weight:500;font-variant-numeric:tabular-nums}
  .summary .sep{color:var(--line2)}
  .mono{font:12px/1 ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--muted2);letter-spacing:.02em}
  button{font-family:inherit;font-size:12.5px;cursor:pointer;border:0;background:none;padding:0;color:inherit;transition:color .12s,background .15s,border-color .15s}
  button:disabled{opacity:.4;cursor:not-allowed}
  .pill{display:inline-flex;align-items:center;gap:7px;border:1px solid var(--line2);background:var(--bg);border-radius:18px;padding:8px 15px;line-height:1.4}
  .pill:hover:enabled{background:var(--panel)}
  .pill.primary{background:var(--text);border-color:transparent;color:var(--bg);font-weight:550}
  .pill.primary:hover:enabled{background:var(--text);opacity:.85}
  .nav{display:flex;gap:4px;margin-bottom:20px;padding:4px;background:var(--panel);width:fit-content;border-radius:12px}
  .nav a{display:flex;align-items:center;gap:8px;text-decoration:none;font-size:13px;color:var(--muted);padding:6px 12px;border-radius:9px}
  .nav a b{font-size:12px;font-weight:500;font-variant-numeric:tabular-nums}
  .nav a:hover{color:var(--text)}
  .nav a.on{background:var(--bg);color:var(--text);font-weight:600;box-shadow:0 1px 4px #0002}
  .nav a.on b{background:var(--panel);border-radius:7px;padding:0 6px}
  /* 提示条 */
  .msg{margin:0 0 22px;padding:11px 14px;border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--muted);font-size:12px}
  .msg.ok{color:var(--ok)}
  .msg.err{color:var(--err)}
  .hidden{display:none!important}
  .sheet{display:none}
  .sheet.on{display:block}
  /* 可选课程卡片 */
  .list{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
  .card{position:relative;display:flex;flex-direction:column;padding:20px;border:1px solid var(--line);border-radius:16px;background:var(--card);cursor:pointer;transition:border-color .15s,background .15s}
  .card:hover:not(.full){background:var(--hover);border-color:var(--line2)}
  .card:not(.full):has(.pick:checked){border-color:var(--accent);background:var(--selected)}
  .card.full{cursor:not-allowed;background:var(--panel)}
  .pick{position:absolute;right:20px;top:22px;margin:0;width:17px;height:17px;accent-color:var(--accent);cursor:inherit}
  .st{position:absolute;top:20px;right:45px;font-size:12px;color:var(--accent)}
  .full .st{color:var(--warn)}
  .st:empty{display:none}
  .name{font-size:16px;font-weight:650;letter-spacing:-.01em;color:var(--text);line-height:1.4;word-break:break-word}
  .name{padding-right:62px}
  .code{display:block;margin-top:5px;font:11px/1.5 ui-monospace,Menlo,monospace;color:var(--muted2)}
  .meta{display:flex;flex-direction:column;gap:5px;flex:1;margin-top:14px;font-size:13px;color:var(--muted);overflow-wrap:anywhere}
  .meta>.enroll{order:1;margin-top:auto;padding-top:14px;display:flex;align-items:center;gap:12px;white-space:nowrap;font-size:12px;font-variant-numeric:tabular-nums}
  .enroll:before{content:"已报名"}
  .enroll b{color:var(--text);font-weight:500}
  .enroll .bar{display:block;flex:1;height:5px;border-radius:2px;background:var(--line);overflow:hidden}
  .enroll .bar i{display:block;height:100%;background:var(--accent)}
  .enroll .bar i.on{min-width:4px}
  /* 骨架 */
  @keyframes sk-shimmer{0%{background-position:100% 50%}100%{background-position:0 50%}}
  .skeleton{padding:20px 22px;border:1px solid var(--line);border-radius:12px;background:var(--card);min-height:150px}
  .sk{height:12px;border-radius:6px;background:linear-gradient(90deg,var(--panel) 25%,var(--line) 37%,var(--panel) 63%);background-size:400% 100%;animation:sk-shimmer 1.4s ease infinite}
  .sk.sk-title{height:16px;width:46%;margin-bottom:20px}
  .sk.sk-line{width:100%;margin-bottom:10px}
  .sk.sk-line.sk-short{width:32%}
  .sk.sk-line.sk-mid{width:64%}
  /* 指标带 */
  .kpis{display:grid;grid-template-columns:repeat(4,1fr);margin:2px 0 30px;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
  .kpi{padding:18px 0 17px 20px;border-left:1px solid var(--line)}
  .kpi:first-child{border-left:0;padding-left:0}
  .kpi .v{font-size:23px;font-weight:600;letter-spacing:-.025em;line-height:1.2;font-variant-numeric:tabular-nums;white-space:nowrap}
  .kpi .v small{font-size:15px;font-weight:500;color:var(--muted);margin-left:5px;letter-spacing:0}
  .kpi .k{font-size:12px;color:var(--muted);margin-top:5px}
  /* 已选表格 */
  table{width:100%;border-collapse:collapse;font-size:13px}
  th{font-size:12px;color:var(--muted);font-weight:500;text-align:left;padding:0 0 10px;border-bottom:1px solid var(--line);white-space:nowrap}
  td{padding:14px 0;border-bottom:1px solid var(--line);vertical-align:baseline}
  .rn{width:34px;color:var(--muted2);font-variant-numeric:tabular-nums}
  .num{text-align:right;font-variant-numeric:tabular-nums;padding-right:30px;font-weight:600}
  .chip{font-size:12px;color:var(--muted);border:1px solid var(--line2);border-radius:999px;padding:1px 10px;white-space:nowrap;line-height:1.7;display:inline-block}
  .chip.lv1{color:var(--ok);border-color:var(--line2)}
  .chip.lv2{color:var(--warn);border-color:var(--line2)}
  .chip.lv3{color:var(--err);border-color:var(--line2)}
  .chip.lv0{color:var(--muted2)}
  .badge-new{display:inline-block;margin-left:8px;font-size:11px;color:var(--ok);border:1px solid var(--line2);border-radius:999px;padding:0 8px;line-height:1.7;vertical-align:1px}
  tr.new td{background:rgba(105,199,155,.05)}
  tr.new td:first-child{border-radius:6px 0 0 6px}
  tr.new td:last-child{border-radius:0 6px 6px 0}
  /* 空态 */
  .empty{padding:56px 16px;text-align:center;color:var(--muted);border:1px dashed var(--line);border-radius:12px;background:var(--panel);grid-column:1/-1}
  .empty .t{font-size:14px;color:var(--text);font-weight:600}
  .empty .d{font-size:12.5px;color:var(--muted2);margin-top:8px}
  .empty button{margin-top:18px}
  /* 底部提交胶囊 */
  .ship-bar{position:fixed;right:30px;bottom:26px;display:none;align-items:center;gap:12px;padding:6px 6px 6px 20px;border:1px solid var(--line);border-radius:999px;
       background:var(--card);backdrop-filter:blur(12px);box-shadow:0 4px 22px #0002;z-index:30}
  .ship-bar.show{display:flex}
  .ship-bar .summary{margin:0;display:flex;align-items:center;gap:9px;min-width:0;max-width:40vw;font-size:12.5px;color:var(--muted);white-space:nowrap;line-height:1.5}
  .ship-bar .summary b{color:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
  .ship-bar .names{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted2);padding-left:9px;border-left:1px solid var(--line)}
  .ship-bar .pill.primary{display:inline-flex;align-items:center;justify-content:center;height:36px;padding:0 18px;font-size:13px;line-height:1;flex:none}
  @media (prefers-reduced-motion:reduce){.sk{animation:none}.card,button{transition:none}}
  @media (max-width:760px){
    .wrap{padding:32px 18px 120px}
    h1{font-size:23px}
    .list{grid-template-columns:1fr}
    .nav a{padding:6px 9px}
    .kpis{grid-template-columns:repeat(2,1fr);border-bottom:0}
    .kpi{padding:16px 0;border-bottom:1px solid var(--line)}
    .kpi:nth-child(2n+1){border-left:0;padding-left:0}
    .kpi:nth-child(2n){padding-left:16px}
    .ship-bar{left:18px;right:18px;bottom:16px;justify-content:space-between}
    .ship-bar .summary{max-width:none}
    th:nth-child(3),td:nth-child(3),th:nth-child(4),td:nth-child(4),th:nth-child(7),td:nth-child(7){display:none}
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1 id="pageTitle"></h1>
      <p class="summary" id="pageSub"></p>
    </div>
  </header>

  <nav class="nav">
    <a class="on" href="#pick" data-sheet="pick">可选课程<b id="tabPick">0</b></a>
    <a href="#mine" data-sheet="mine">已选课程<b id="tabMine">0</b></a>
  </nav>

  <div class="msg hidden" id="credBar"></div>

  <section class="sheet on" id="sheetPick">
    <div class="list" id="courseGrid"></div>
    <div class="msg hidden" id="msgBar"></div>
  </section>

  <section class="sheet" id="sheetMine">
    <div class="kpis" id="kpiGrid"></div>
    <div class="msg hidden" id="msgMine"></div>
    <div id="mineWrap" class="hidden">
      <table>
        <thead><tr>
          <th class="rn">#</th><th>课程</th><th>教师</th><th>类型</th><th class="num">成绩</th><th>等级</th><th>选课ID</th>
        </tr></thead>
        <tbody id="mineBody"></tbody>
      </table>
    </div>
    <div class="empty hidden" id="mineEmpty">
      <div class="t">还没有选课记录</div>
      <div class="d">去「可选课程」勾选后提交，记录会立即写入选课表。</div>
      <button class="pill primary" data-go="pick">去可选课程</button>
    </div>
  </section>
</div>

<div class="ship-bar" id="bar">
  <span class="summary" id="barSummary"></span>
  <button class="pill primary" id="btnSubmit2" disabled>提交选课</button>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
const CRED = (typeof window !== "undefined" && window.__TIMUS_CRED__) || null;
const ADD_PATH = "/api/lowcode/normal/dify/app/table/record/add";
const PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page";
const READY = !!(CRED && CRED.token && CRED.relay);
const APP_NAME = DATA.app_name || "";
const TABLES = DATA.tables || {};
const F = DATA.fields || {student: {}, course: {}, enroll: {}};
const SID = DATA.student_id || "";
const GLOBAL_CLASS = DATA.global_class_id || "TBJ-001";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

let student = null;
let available = [];
const nameById = new Map();   // 课程ID → 课程名，选课记录的 S.课程 是只读查找字段，写入后约 1 秒才回填
let mine = [];
const picked = new Set();
const fresh = new Set();
let busy = false;

/* ---------- 值形态 ---------- */
function cellText(value){
  if(value == null) return "";
  if(Array.isArray(value)){
    for(const item of value){ const t = cellText(item); if(t) return t; }
    return "";
  }
  if(typeof value === "object"){
    if("text" in value) return String(value.text ?? "");
    if("value" in value) return cellText(value.value);
    return "";
  }
  return String(value).trim();
}
function cellNumber(value){
  const text = cellText(value);
  if(!text) return 0;
  const n = Number(text);
  return Number.isFinite(n) ? n : 0;
}
function normalizeRows(payload, fieldMap){
  const keys = new Map(Object.entries(fieldMap || {}).map(([key, name]) => [name, key]));
  const list = (payload && payload.rows) || (Array.isArray(payload) ? payload : []);
  return list.map(row => {
    const fields = {};
    for(const item of (row.payloadFieldList || [])){
      const key = keys.get(item.name);
      if(key) fields[key] = item.value;
    }
    return {id: row.id || "", fields};
  });
}
function textValue(value){ return [{text: String(value ?? ""), type: "text"}]; }
function dayText(value){ const text = cellText(value); return text ? text.slice(0, 10) : ""; }
function span(a, b){
  const left = dayText(a).slice(5).replace("-", "."), right = dayText(b).slice(5).replace("-", ".");
  if(!left && !right) return "";
  if(left && right) return left + " – " + right;
  return left ? left + " 起" : "至 " + right;
}

/* ---------- 网络：固定走本机 relay（file:// 页面直连必被 CSP 拦） ---------- */
async function apiPost(path, payload){
  let res;
  try{
    res = await fetch(((CRED && CRED.relay) || "") + path, {
      method: "POST",
      headers: {"Authorization": "Bearer " + CRED.token, "Content-Type": "application/json", "Accept": "application/json"},
      body: JSON.stringify(payload)
    });
  }catch(err){
    throw new Error("本机转发器 csp_relay.py 未在 127.0.0.1 响应（" + (err.message || "网络不可达") + "）");
  }
  let data;
  try{ data = await res.json(); }catch(e){ throw new Error("网关返回非 JSON（HTTP " + res.status + "）"); }
  if(!res.ok || data.errorCode){
    throw new Error([data.errorCode, data.errorMessage, data.traceId].filter(Boolean).join(" · ") || "HTTP " + res.status);
  }
  return data.data || data;
}
function pageBody(table, fieldMap, queryFields){
  return {
    appName: APP_NAME,
    tableName: table,
    record: {
      conjunction: "AND",
      queryFieldList: queryFields || [],
      payloadFieldList: Object.values(fieldMap).map(name => ({name}))
    }
  };
}
function showMsg(id, text, state){
  const box = $(id);
  box.textContent = text;
  box.className = "msg" + (state === undefined ? "" : (state ? " ok" : " err"));
}
function sleep(ms){ return new Promise(done => setTimeout(done, ms)); }

/* ---------- 查询 ---------- */
async function loadStudent(){
  const out = await apiPost(PAGE_PATH, pageBody(TABLES.student, F.student, []));
  const hit = normalizeRows(out, F.student).find(row => cellText(row.fields.student_id) === SID);
  if(!hit) return null;
  const f = hit.fields;
  return {name: cellText(f.student_name), class_id: cellText(f.class_id), klass: cellText(f.class)};
}
function loadClass(classId){
  const base = [
    {name: F.course.status, operator: "eq", value: "进行中"},
    {name: F.course.elective_type, operator: "eq", value: "选修"}
  ];
  return apiPost(PAGE_PATH, pageBody(TABLES.course, F.course,
    [{name: F.course.class_id, operator: "eq", value: classId}].concat(base)));
}
function mergeCourses(batches){
  const done = new Set(mine.map(row => cellText(row.fields.course_id)));
  nameById.clear();
  available = [];
  for(const batch of batches){
    for(const {fields} of normalizeRows(batch, F.course)){
      const id = cellText(fields.course_id);
      if(!id || nameById.has(id)) continue;
      nameById.set(id, cellText(fields.course_name) || id);
      if(done.has(id) || fresh.has(id)) continue;
      const full = isFull(fields);
      if(full) picked.delete(id);
      available.push({id, fields, full, start: cellText(fields.start_at)});
    }
  }
  available.sort((a,b) => a.full - b.full || a.start.localeCompare(b.start));
  for(const id of picked){
    if(!nameById.has(id) || done.has(id) || fresh.has(id)) picked.delete(id);
  }
}
async function loadMine(){
  const out = await apiPost(PAGE_PATH, pageBody(TABLES.enroll, F.enroll,
    [{name: F.enroll.student_id, operator: "eq", value: SID}]));
  return normalizeRows(out, F.enroll);
}

/* ---------- 状态推导 ---------- */
function isFull(fields){
  const capacity = cellNumber(fields.capacity), enrolled = cellNumber(fields.enrolled);
  return capacity > 0 && enrolled >= capacity;
}
function renderTabs(){
  $("tabPick").textContent = available.length;
  $("tabMine").textContent = mine.length;
  const bits = [];
  if(student) bits.push('<b>' + esc(student.name || "—") + "</b>");
  if(student && student.klass) bits.push(esc(student.klass));
  bits.push('<span class="mono">' + esc(SID) + "</span>");
  bits.push("可选 <b>" + available.length + "</b> 门");
  bits.push("已选 <b>" + mine.length + "</b> 门");
  $("pageSub").innerHTML = bits.join('<span class="sep">·</span>');
}
function renderPick(){
  const list = available;
  if(!list.length){
    $("courseGrid").innerHTML = '<div class="empty">'
      + '<div class="t">没有可报名的选修课</div>'
      + '<div class="d">目前没有新的全校或本班选修课。'
      + (mine.length ? "已选 " + mine.length + " 门，去「已选课程」查看成绩。" : "") + "</div>"
      + '<button class="pill" data-go="mine">去已选课程</button></div>';
    return;
  }
  $("courseGrid").innerHTML = list.map(({fields: f, id: courseId, full}, index) => {
    const on = picked.has(courseId);
    const stText = full ? "已满" : (on ? "已选" : "");
    const enrolled = cellNumber(f.enrolled), capacity = cellNumber(f.capacity);
    const pct = capacity > 0 ? Math.min(100, Math.round(enrolled / capacity * 100)) : 0;
    const extras = [cellText(f.assessment), cellText(f.hours) ? cellText(f.hours) + " 课时" : ""].filter(Boolean).join(" · ");
    const when = span(f.start_at, f.end_at);
    return '<label class="card' + (full ? " full" : "") + (stText ? " has-st" : "") + '">'
      + '<input class="pick" type="checkbox" data-i="' + index + '"' + (full ? " disabled" : "") + (on ? " checked" : "") + ">"
      + '<span class="st">' + stText + "</span>"
      + '<div class="name">' + esc(cellText(f.course_name) || "（未命名课程）")
      + (courseId ? '<span class="code">' + esc(courseId) + "</span>" : "") + "</div>"
      + '<div class="meta">'
      + '<span>' + esc(cellText(f.teacher) || "—") + (when ? " · " + esc(when) : "") + "</span>"
      + '<span class="enroll"><span class="bar"><i class="' + (pct > 0 ? "on" : "") + '" style="width:' + pct + '%"></i></span>'
      + "<span><b>" + enrolled + "</b>/" + (capacity || "—") + "</span></span>"
      + (extras ? "<span>" + esc(extras) + "</span>" : "")
      + "</div></label>";
  }).join("");
}
function scoreView(value){
  const text = cellText(value);
  if(text === "") return {num: "—", tag: "待录入", cls: "lv0"};
  const n = Number(text);
  if(!Number.isFinite(n)) return {num: text, tag: "待录入", cls: "lv0"};
  if(n >= 85) return {num: String(n), tag: "优秀", cls: "lv1", n};
  if(n >= 60) return {num: String(n), tag: "及格", cls: "lv2", n};
  return {num: String(n), tag: "不及格", cls: "lv3", n};
}
function renderKpis(){
  const scored = mine.map(row => scoreView(row.fields.score).n).filter(Number.isFinite);
  const avg = scored.length ? (scored.reduce((a, b) => a + b, 0) / scored.length).toFixed(1) : "—";
  const items = [
    {v: mine.length, k: "已选课程"},
    {v: scored.length, k: "已出成绩"},
    {v: mine.length - scored.length, k: "待录入"},
    {v: avg, u: scored.length ? "分" : "", k: "平均成绩"}
  ];
  $("kpiGrid").innerHTML = items.map(x =>
    '<div class="kpi"><div class="v">' + esc(x.v) + (x.u ? "<small>" + esc(x.u) + "</small>" : "") + "</div>"
    + '<div class="k">' + esc(x.k) + "</div></div>").join("");
}
function renderMine(){
  $("mineWrap").classList.toggle("hidden", mine.length === 0);
  $("mineEmpty").classList.toggle("hidden", mine.length !== 0);
  $("mineBody").innerHTML = mine.map((row, i) => {
    const f = row.fields;
    const sc = scoreView(f.score);
    const isNew = fresh.has(cellText(f.course_id));
    const name = cellText(f.course) || nameById.get(cellText(f.course_id)) || cellText(f.course_id) || "—";
    return "<tr" + (isNew ? ' class="new"' : "") + ">"
      + '<td class="rn">' + (i + 1) + "</td>"
      + "<td>" + esc(name) + (isNew ? '<span class="badge-new">新</span>' : "") + "</td>"
      + "<td>" + esc(cellText(f.teacher) || "—") + "</td>"
      + "<td>" + esc(cellText(f.elective_type) || "—") + "</td>"
      + '<td class="num">' + esc(sc.num) + "</td>"
      + '<td><span class="chip ' + sc.cls + '">' + esc(sc.tag) + "</span></td>"
      + '<td class="mono">' + esc(cellText(f.enrollment_id) || row.id || "—") + "</td></tr>";
  }).join("");
  renderKpis();
}
function renderBar(){
  const names = Array.from(picked, id => nameById.get(id) || id);
  $("barSummary").innerHTML = "已勾选 <b>" + picked.size + "</b> 门"
    + (names.length ? '<span class="names">' + esc(names.join("、")) + "</span>" : "");
  const off = !READY || busy || picked.size === 0;
  $("btnSubmit2").disabled = off;
  $("bar").classList.toggle("show", picked.size > 0 && $("sheetPick").classList.contains("on"));
}
function renderAll(){
  renderTabs();
  renderPick();
  renderMine();
  renderBar();
}
function skeleton(count){
  let html = "";
  for(let i = 0; i < (count || 4); i++){
    html += '<div class="skeleton" aria-hidden="true"><div class="sk sk-title"></div>'
      + '<div class="sk sk-line"></div><div class="sk sk-line sk-short"></div><div class="sk sk-line sk-mid"></div></div>';
  }
  return html;
}

/* ---------- 页签 ---------- */
function switchSheet(name){
  document.querySelectorAll(".nav a").forEach(a => a.classList.toggle("on", a.dataset.sheet === name));
  document.querySelectorAll(".sheet").forEach(sheet => sheet.classList.toggle("on", sheet.id === "sheet" + name[0].toUpperCase() + name.slice(1)));
  try{ history.replaceState(null, "", "#" + name); }catch(e){}
  renderBar();
}
document.querySelectorAll(".nav a").forEach(a => { a.onclick = e => { e.preventDefault(); switchSheet(a.dataset.sheet); }; });
document.addEventListener("click", event => {
  const jump = event.target.closest("[data-go]");
  if(jump) switchSheet(jump.dataset.go);
});

/* ---------- 勾选 ---------- */
$("courseGrid").addEventListener("change", event => {
  const input = event.target.closest("input[data-i]");
  if(!input) return;
  const course = available[+input.dataset.i];
  if(!course || course.full || busy){
    input.checked = !!course && picked.has(course.id);
    return;
  }
  if(input.checked) picked.add(course.id); else picked.delete(course.id);
  const card = input.closest(".card");
  card.querySelector(".st").textContent = input.checked ? "已选" : "";
  card.classList.toggle("has-st", input.checked);
  renderBar();
});

/* ---------- 提交 ---------- */
async function submitPicked(){
  if(busy || !picked.size) return;
  if(!READY){ showMsg("msgBar", "未找到 timus-cred.js，本页只读，无法写入", false); return; }
  busy = true;
  renderBar();
  const list = [...picked];
  const successes = [], fails = [];
  try{
    for(let i = 0; i < list.length; i++){
      const courseId = list[i];
      const name = nameById.get(courseId) || courseId;
      showMsg("msgBar", "提交中… " + (i + 1) + " / " + list.length + "（" + name + "）");
      try{
        const out = await apiPost(ADD_PATH, {
          appName: APP_NAME,
          tableName: TABLES.enroll,
          record: {payloadFieldList: [
            {name: F.enroll.student_id, value: textValue(SID)},
            {name: F.enroll.course_id, value: textValue(courseId)}
          ]}
        });
        const rid = (typeof out === "string" ? out : "") || out?.id || out?.recordId || (out?.idList && out.idList[0]) || "";
        successes.push(name + "（记录 ID " + (rid || "未返回") + "）");
        fresh.add(courseId);
        picked.delete(courseId);
      }catch(err){
        fails.push(name + "：" + err.message);
      }
    }
    if(successes.length){
      available = available.filter(course => !fresh.has(course.id));
      await sleep(700);
      await reload();
      $("msgBar").classList.add("hidden");
      switchSheet("mine");
    }
    showMsg(successes.length ? "msgMine" : "msgBar",
            "提交结果：" + (successes.join("、") || "无成功记录") + (fails.length ? "｜失败：" + fails.join("；") : ""), !fails.length);
  }finally{
    busy = false;
    renderBar();
  }
}
$("btnSubmit2").onclick = submitPicked;

let loadVersion = 0;
async function reload(){
  if(!READY) return;
  const version = ++loadVersion;
  try{
    const profile = loadStudent();
    const local = profile.then(person => {
      const id = person?.class_id;
      return id && id !== GLOBAL_CLASS ? loadClass(id) : null;
    });
    const [person, records, globalRows, classRows] = await Promise.all([
      profile, loadMine(), loadClass(GLOBAL_CLASS), local
    ]);
    if(version !== loadVersion) return;
    student = person;
    mine = records;
    mergeCourses(classRows ? [globalRows, classRows] : [globalRows]);
    $("credBar").classList.add("hidden");
    renderAll();
  }catch(err){
    if(version !== loadVersion) return;
    showMsg("credBar", "加载失败：" + err.message + "，请刷新浏览器页面重试。", false);
    if(busy) renderAll();
    else if($("courseGrid").querySelector(".skeleton")) $("courseGrid").replaceChildren();

  }
}

async function boot(){
  $("pageTitle").textContent = DATA.title || "选修管理";
  $("courseGrid").innerHTML = skeleton(4);
  switchSheet(location.hash === "#mine" ? "mine" : "pick");
  if(!READY){
    renderTabs();
    showMsg("credBar", "未找到 timus-cred.js：本页为只读预览，查询与提交已禁用。请让助手在同目录生成凭证并启动 csp_relay.py。", false);
    $("courseGrid").innerHTML = '<div class="empty"><div class="t">凭证缺失</div><div class="d">无法连接平台加载课程。</div></div>';
    renderMine();
    return;
  }
  await reload();
}
boot();
</script>
</body>
</html>
