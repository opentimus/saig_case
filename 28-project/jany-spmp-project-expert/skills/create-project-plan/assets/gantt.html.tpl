<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>项目计划甘特图</title>
<style>
*{box-sizing:border-box}
:root{--day:28px;--row-h:34px;--ins-h:8px;--head-h:27px;--max-rows:10;--col-idx:34px;--col-ms:110px;--col-task:250px;--col-role:80px;--col-point:54px;--col-day:44px;--col-grab:18px;--col-del:26px}
html,body{height:100%}
body{margin:0;background:#1e1e1e;color:#d4d4d4;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif;font-size:13px;display:flex;flex-direction:column;overflow:hidden}
header{display:flex;align-items:center;gap:12px;padding:10px 16px;background:#252526;border-bottom:1px solid #333;flex:0 0 auto}
h1{font-size:15px;font-weight:500;margin:0;white-space:nowrap}
.hint{flex:1;color:#858585;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
button{background:#0e639c;color:#fff;border:0;border-radius:6px;padding:6px 14px;cursor:pointer;font-size:13px;font-family:inherit}
button:disabled{background:#37373d;color:#7a7a7a;cursor:not-allowed;border:1px solid #454549}
button.ghost{background:#3a3d41}
button.sm{padding:4px 10px;font-size:12px}
.warn{padding:8px 16px;border-bottom:1px solid #b98a3a;background:rgba(240,179,90,.12);color:#f0d9a8;font-size:12px;flex:0 0 auto}
.hidden{display:none}
/* 可视行数上限：--max-rows 行 + 表头 + 行间插入区，超出在区域内滚动 */
#grid{flex:0 1 auto;max-height:calc(var(--head-h) + var(--max-rows) * (var(--row-h) + 1px + var(--ins-h)));overflow:auto;padding:0 16px}
#grid::-webkit-scrollbar{width:10px;height:10px}
#grid::-webkit-scrollbar-track{background:#1e1e1e}
#grid::-webkit-scrollbar-thumb{background:#3c3c3c;border-radius:5px}
#grid::-webkit-scrollbar-thumb:hover{background:#4f4f4f}
.head{display:flex;align-items:center;position:sticky;top:0;z-index:4;background:#252526;height:calc(var(--head-h) - 1px);color:#9cdcfe;font-size:12px;border-bottom:1px solid #3c3c3c}
.c{flex:0 0 auto;padding:0 6px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}
.c.idx{width:var(--col-idx);color:#858585;text-align:right;padding-right:8px}
.c.ms{width:var(--col-ms)}
.c.task{width:var(--col-task)}
.c.role{width:var(--col-role)}
.c.point{width:var(--col-point);text-align:right}
.c.day{width:var(--col-day);text-align:right}
.c.grab{width:var(--col-grab)}
.c.del{width:var(--col-del)}
.c.trackhead{flex:1 0 calc(var(--days,10) * var(--day));display:flex;padding:0;height:100%}
.daycell{width:var(--day);flex:0 0 var(--day);text-align:center;font-size:11px;color:#858585;border-left:1px solid #333;line-height:26px}
.row{display:flex;align-items:stretch;height:var(--row-h);border-bottom:1px solid #2a2a2a}
.row:hover{background:#232326}
.row.dragging{opacity:.45}
.row input{background:transparent;border:1px solid transparent;border-radius:4px;color:#d4d4d4;font:inherit;font-size:12px;height:24px;margin:auto 0;padding:0 5px;min-width:0}
.row input:hover{border-color:#3c3c3c}
.row input:focus{outline:none;border-color:#0e639c;background:#1a1a1a}
.row input[type=number]{text-align:right;-moz-appearance:textfield}
.row input[type=number]::-webkit-outer-spin-button,.row input[type=number]::-webkit-inner-spin-button{-webkit-appearance:none;margin:0}
.row .grab{cursor:grab;color:#6a6a6a;text-align:center;padding:0;line-height:var(--row-h);user-select:none}
.row .grab:active{cursor:grabbing}
.row .track{flex:1 0 calc(var(--days,10) * var(--day));position:relative;height:var(--row-h);background:repeating-linear-gradient(to right,#252526 0,#252526 27px,#333 27px,#333 28px)}
.bar{position:absolute;top:6px;height:22px;background:#0e639c;border-radius:4px;cursor:grab;display:flex;align-items:center;justify-content:center;color:#fff;font-size:11px;min-width:28px;user-select:none}
.bar:active{cursor:grabbing}
.barlabel{pointer-events:none}
.handle{position:absolute;top:0;bottom:0;width:6px;cursor:ew-resize;background:#3794ff}
.handle.l{left:0;border-radius:4px 0 0 4px}
.handle.r{right:0;border-radius:0 4px 4px 0}
.row .del{display:flex;align-items:center;justify-content:center;padding:0;border-right:1px solid #333}
.row .del button{background:transparent;color:#6a6a6a;padding:0 4px;font-size:12px;border-radius:4px}
.row .del button:hover{color:#f48771;background:rgba(244,135,113,.12)}
.ins{height:var(--ins-h);position:relative;cursor:pointer}
.ins span{position:absolute;left:50%;top:50%;transform:translate(-50%,-50%);width:18px;height:8px;line-height:7px;text-align:center;color:#3794ff;background:#1e1e1e;border-radius:4px;font-size:11px;opacity:0;transition:opacity .12s}
.ins:hover span{opacity:1}
.ins:hover{background:rgba(55,148,255,.14)}
.empty{padding:26px 4px;color:#858585;font-size:12px}
.addbar{display:flex;align-items:center;gap:12px;padding:8px 16px 10px;flex:0 0 auto}
.addrow{margin:0;background:transparent;border:1px dashed #3c3c3c;color:#9cdcfe}
.addrow:hover{border-color:#0e639c;color:#fff}
.rowmeta{color:#858585;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.rowmeta b{color:#dcdcaa;font-weight:500}
footer{display:flex;align-items:center;gap:12px;padding:10px 16px;background:#252526;border-top:1px solid #333;flex:0 0 auto}
.status{flex:1;color:#4ec9b0;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.status.err{color:#f48771}
.summary{color:#858585;font-size:12px;white-space:nowrap}
.mask{position:fixed;inset:0;background:rgba(0,0,0,.55);display:flex;align-items:center;justify-content:center;z-index:20}
.mask.hidden{display:none}
.dialog{width:min(920px,94vw);max-height:82vh;display:flex;flex-direction:column;background:#252526;border:1px solid #3c3c3c;border-radius:10px;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,.5)}
.dlg-head{display:flex;align-items:center;gap:10px;padding:11px 16px;background:#2d2d30;border-bottom:1px solid #333}
.dlg-head h2{font-size:13px;font-weight:500;margin:0;flex:1;color:#e7e7e7}
.dlg-head .meta{color:#858585;font-size:12px}
.dlg-body{overflow:auto;flex:1}
.dlg-foot{display:flex;gap:8px;justify-content:flex-end;padding:10px 16px;border-top:1px solid #333;background:#2d2d30}
.fea{width:100%;border-collapse:collapse;margin:0}
.fea th,.fea td{padding:5px 10px;border-bottom:1px solid #2f2f2f;font-size:12px;text-align:left;white-space:nowrap}
.fea th{color:#9cdcfe;font-weight:500;position:sticky;top:0;background:#252526;z-index:1}
.fea tbody tr{cursor:pointer}
.fea tbody tr:hover{background:#2d2d30}
.fea tbody tr.done{opacity:.42;cursor:default}
.fea td.clip{max-width:260px;overflow:hidden;text-overflow:ellipsis}
.fea .empty{padding:22px 16px;color:#858585}
.fea input[type=checkbox]{accent-color:#0e639c;pointer-events:none}
</style>
</head>
<body>
<header>
  <h1>项目计划：__PROJECT_NAME__</h1>
  <span class="hint">行内直接改文字与数字｜拖条形平移、拖边缘改起止｜拖 ⠿ 调顺序｜行间「+」插入</span>
  <button id="import" type="button" class="ghost">导入计划</button>
</header>
<div id="warn" class="warn hidden"></div>
<div id="grid">
  <div class="head">
    <div class="c idx">#</div>
    <div class="c grab"></div>
    <div class="c del"></div>
    <div class="c ms">里程碑</div>
    <div class="c task">任务</div>
    <div class="c role">角色</div>
    <div class="c point">估点</div>
    <div class="c day">起</div>
    <div class="c day">止</div>
    <div class="c trackhead" id="timeline"></div>
  </div>
  <div id="rows"></div>
  <div id="empty" class="empty hidden">还没有计划行 —— 点下面「新增行」，或右上角「导入计划」从产品特性带入。</div>
</div>
<div class="addbar">
  <button id="addrow" class="addrow" type="button">+ 新增行</button>
  <span id="rowmeta" class="rowmeta"></span>
</div>
<footer>
  <span id="status" class="status"></span>
  <span id="summary" class="summary"></span>
  <button id="save" type="button">保存并写入</button>
</footer>
<div id="mask" class="mask hidden">
  <div class="dialog">
    <div class="dlg-head">
      <h2>导入计划 · 产品特性（状态=未下发）</h2>
      <span id="fea-meta" class="meta"></span>
      <button id="fea-close" class="ghost sm" type="button">关闭</button>
    </div>
    <div class="dlg-body" id="fea-body"></div>
    <div class="dlg-foot">
      <button id="fea-all" class="ghost sm" type="button">全选</button>
      <button id="fea-none" class="ghost sm" type="button">清空</button>
      <button id="fea-add" type="button">添加所选</button>
    </div>
  </div>
</div>
<!-- 凭证与页面分离：网关地址与个人令牌只存在同目录 timus-cred.js（600），本 HTML 不含令牌 -->
<script src="timus-cred.js"></script>
<script>
const CONF=(function(){const raw=__CONF__;const c=(typeof window!=="undefined"&&window.__TIMUS_CRED__)||{};raw.base=c.apiBase||"";raw.token=c.token||"";return raw})();
const CRED_MISSING=!CONF.token||!CONF.base;
const DATA = __PLAN_DATA__;
const dayWidth = 28;
let rows = (DATA.rows || []).map(function (r, i) { return Object.assign({}, r, {优先级: i + 1}); });
let dragIndex = null;
let busy = false;

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, function (c) {
    return {"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c];
  });
}
function fmt(value) { return Number(value || 0).toFixed(2); }
function maxEnd() {
  return rows.reduce(function (m, r) { return Math.max(m, Number(r.第几天结束) || 2); }, 10);
}
function byIndex(index) { return document.querySelector('.row[data-i="' + index + '"]'); }
function renumber() { rows.forEach(function (r, i) { r.优先级 = i + 1; }); }

function renderTimeline() {
  const days = maxEnd();
  const box = document.getElementById("timeline");
  if (box.childElementCount === days) return;
  document.getElementById("grid").style.setProperty("--days", String(days));
  while (box.childElementCount > days) box.lastElementChild.remove();
  for (let day = box.childElementCount + 1; day <= days; day++) {
    const cell = document.createElement("div");
    cell.className = "daycell";
    cell.textContent = day;
    box.appendChild(cell);
  }
}

function updateBar(index) {
  const line = byIndex(index);
  if (!line) return;
  const bar = line.querySelector(".bar");
  const row = rows[index];
  if (!bar || !row) return;
  bar.style.left = ((row.第几天开始 - 1) * dayWidth) + "px";
  bar.style.width = ((row.第几天结束 - row.第几天开始 + 1) * dayWidth) + "px";
  const label = bar.querySelector(".barlabel");
  if (label) label.textContent = row.第几天开始 + "–" + row.第几天结束;
}
function syncDayInputs(index) {
  const line = byIndex(index);
  if (!line) return;
  const s = line.querySelector('[data-k="第几天开始"]');
  const e = line.querySelector('[data-k="第几天结束"]');
  if (s) s.value = String(rows[index].第几天开始);
  if (e) e.value = String(rows[index].第几天结束);
}

function onEdit(index, key, input) {
  const row = rows[index];
  if (!row) return;
  if (key === "估点") {
    row.估点 = Math.max(0, Number(input.value) || 0);
  } else if (key === "第几天开始" || key === "第几天结束") {
    row[key] = Math.max(1, parseInt(input.value, 10) || 1);
    updateBar(index);
    renderTimeline();
  } else {
    row[key] = input.value;
  }
  refreshSummary();
}
function onBlurCell(index, key, input) {
  const row = rows[index];
  if (!row) return;
  if (key === "估点") input.value = fmt(row.估点);
  if (key === "第几天开始" || key === "第几天结束") {
    if (Number(row.第几天结束) < Number(row.第几天开始)) row.第几天结束 = row.第几天开始;
    syncDayInputs(index);
    updateBar(index);
    renderTimeline();
  }
}

function startDrag(event, index, mode) {
  event.preventDefault();
  event.stopPropagation();
  const row = rows[index];
  const line = byIndex(index);
  if (!row || !line) return;
  let lastDelta = 0;
  const originX = event.clientX;
  const start0 = Number(row.第几天开始);
  const end0 = Number(row.第几天结束);
  function move(evt) {
    const delta = Math.round((evt.clientX - originX) / dayWidth);
    if (delta === lastDelta) return;
    lastDelta = delta;
    if (mode === "move") {
      const start = Math.max(1, start0 + delta);
      row.第几天开始 = start;
      row.第几天结束 = Math.max(start, end0 + delta);
    } else if (mode === "left") {
      row.第几天开始 = Math.min(end0, Math.max(1, start0 + delta));
    } else {
      row.第几天结束 = Math.max(start0, end0 + delta);
    }
    updateBar(index);
    syncDayInputs(index);
    renderTimeline();
  }
  function up() {
    window.removeEventListener("mousemove", move);
    window.removeEventListener("mouseup", up);
  }
  window.addEventListener("mousemove", move);
  window.addEventListener("mouseup", up);
}

function makeIns(index) {
  const el = document.createElement("div");
  el.className = "ins";
  el.title = "在此处插入一行";
  el.innerHTML = "<span>+</span>";
  el.addEventListener("click", function () { insertRow(index); });
  return el;
}

function makeRow(row, index) {
  const line = document.createElement("div");
  line.className = "row";
  line.setAttribute("data-i", index);

  const idx = document.createElement("div");
  idx.className = "c idx";
  idx.textContent = index + 1;
  line.appendChild(idx);

  const grab = document.createElement("div");
  grab.className = "c grab";
  grab.textContent = "⠿";
  grab.draggable = true;
  grab.title = "拖动调整顺序";
  line.appendChild(grab);

  const del = document.createElement("div");
  del.className = "c del";
  const delBtn = document.createElement("button");
  delBtn.type = "button";
  delBtn.textContent = "✕";
  delBtn.title = "删除此行";
  delBtn.addEventListener("click", function () { deleteRow(index); });
  del.appendChild(delBtn);
  line.appendChild(del);

  const specs = [
    ["里程碑", "ms", "text"],
    ["任务", "task", "text"],
    ["角色", "role", "text"],
    ["估点", "point", "number"],
    ["第几天开始", "day", "number"],
    ["第几天结束", "day", "number"]
  ];
  specs.forEach(function (spec) {
    const key = spec[0], cls = spec[1], kind = spec[2];
    const input = document.createElement("input");
    input.className = "c " + cls;
    input.setAttribute("data-k", key);
    if (kind === "number") {
      input.type = "number";
      input.step = key === "估点" ? "0.5" : "1";
      if (key !== "估点") input.min = "1";
      input.value = key === "估点" ? fmt(row[key]) : String(Number(row[key]) || 1);
    } else {
      input.value = row[key] == null ? "" : String(row[key]);
      if (key === "任务") input.placeholder = "任务名称";
    }
    input.addEventListener("input", function () { onEdit(index, key, input); });
    input.addEventListener("blur", function () { onBlurCell(index, key, input); });
    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter") input.blur();
    });
    line.appendChild(input);
  });

  const track = document.createElement("div");
  track.className = "c track";
  const bar = document.createElement("div");
  bar.className = "bar";
  bar.style.left = ((row.第几天开始 - 1) * dayWidth) + "px";
  bar.style.width = ((row.第几天结束 - row.第几天开始 + 1) * dayWidth) + "px";
  bar.innerHTML = '<span class="barlabel">' + row.第几天开始 + "–" + row.第几天结束
    + '</span><span class="handle l"></span><span class="handle r"></span>';
  const left = bar.querySelector(".handle.l");
  const right = bar.querySelector(".handle.r");
  left.addEventListener("mousedown", function (event) { startDrag(event, index, "left"); });
  right.addEventListener("mousedown", function (event) { startDrag(event, index, "right"); });
  bar.addEventListener("mousedown", function (event) {
    if (event.target === left || event.target === right) return;
    startDrag(event, index, "move");
  });
  track.appendChild(bar);
  line.appendChild(track);

  grab.addEventListener("dragstart", function (event) {
    dragIndex = index;
    line.classList.add("dragging");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", String(index));
  });
  grab.addEventListener("dragend", function () {
    line.classList.remove("dragging");
    dragIndex = null;
  });
  line.addEventListener("dragover", function (event) { event.preventDefault(); });
  line.addEventListener("drop", function (event) {
    event.preventDefault();
    if (dragIndex === null || dragIndex === index) return;
    const moved = rows.splice(dragIndex, 1)[0];
    rows.splice(index, 0, moved);
    renumber();
    renderAll();
  });
  return line;
}

function insertRow(index) {
  rows.splice(index, 0, {
    里程碑: "", 任务: "", 角色: "", 估点: 0, 优先级: index + 1,
    第几天开始: 1, 第几天结束: 2, _feaKey: null, _feaDone: false
  });
  renumber();
  renderAll();
  const line = byIndex(index);
  const input = line && line.querySelector('[data-k="任务"]');
  if (input) { input.focus(); input.scrollIntoView({block: "nearest"}); }
}
function deleteRow(index) {
  rows.splice(index, 1);
  renumber();
  renderAll();
}

function renderRows() {
  const box = document.getElementById("rows");
  box.innerHTML = "";
  rows.forEach(function (row, index) {
    box.appendChild(makeIns(index));
    box.appendChild(makeRow(row, index));
  });
  box.appendChild(makeIns(rows.length));
  document.getElementById("empty").classList.toggle("hidden", rows.length > 0);
}
const MAX_ROWS = 10;  // 与 CSS --max-rows 保持一致：可视区域最多显示 10 行
function refreshSummary() {
  document.getElementById("summary").textContent = rows.length ? rows.length + " 行待写入" : "暂无计划行";
  const meta = document.getElementById("rowmeta");
  if (meta) {
    if (!rows.length) meta.textContent = "";
    else if (rows.length > MAX_ROWS) meta.innerHTML = "共 <b>" + rows.length + "</b> 行，区域内滚动查看（一屏最多 " + MAX_ROWS + " 行）";
    else meta.textContent = "共 " + rows.length + " 行";
  }
  refreshSave();
}
function refreshSave() {
  const btn = document.getElementById("save");
  btn.disabled = CRED_MISSING || busy || rows.length === 0;
  btn.title = CRED_MISSING ? "未加载凭证，无法写入" : (rows.length === 0 ? "没有可写入的行" : "");
}
function renderAll() {
  renderTimeline();
  renderRows();
  refreshSummary();
}

async function apiRequest(path, payload) {
  const urls = [];
  if (CONF.base) urls.push(CONF.base + path);
  if (CONF.relay) urls.push(CONF.relay + path);
  let lastErr = null;
  for (const url of urls) {
    let res;
    try {
      res = await fetch(url, {method: "POST", headers: {"Authorization": "Bearer " + CONF.token, "Content-Type": "application/json", "Accept": "application/json"}, body: JSON.stringify(payload)});
    } catch (err) { lastErr = err; continue; }
    let data;
    try { data = await res.json(); } catch (e) { throw new Error("网关返回的不是 JSON（HTTP " + res.status + "）"); }
    if (!res.ok || data.errorCode) throw new Error(data.errorMessage || data.errorCode || ("HTTP " + res.status));
    return data.data || data;
  }
  if (lastErr) console.warn("直连失败，已尝试本地转发：", lastErr.message);
  throw new Error("网络请求被阻止（预览 CSP）。请启动 csp_relay.py 或用系统浏览器打开。");
}

function fieldList(row) {
  const text = function (name, value) { return {name: name, value: [{text: String(value == null ? "" : value), type: "text"}]}; };
  const num = function (name, value) { return {name: name, value: Number(value)}; };
  return [
    text("S.项目ID", DATA.project_id),
    text("S.里程碑", row.里程碑 || ""),
    text("S.任务", row.任务 || ""),
    text("S.角色", row.角色 || ""),
    num("S.估点", Number(Number(row.估点 || 0).toFixed(2))),
    num("S.优先级", Number(row.优先级)),
    num("S.第几天开始", Number(row.第几天开始)),
    num("S.第几天结束", Number(row.第几天结束))
  ];
}

function extractId(res) {
  if (typeof res === "string") return res;
  if (!res || typeof res !== "object") return "";
  if (res.recordId) return res.recordId;
  if (res.id) return res.id;
  if (res.data) return typeof res.data === "string" ? res.data : (res.data.recordId || res.data.id || "");
  return "";
}

function setStatus(text, isError) {
  const el = document.getElementById("status");
  el.textContent = text;
  el.className = "status" + (isError ? " err" : "");
}

function validateRows() {
  const errs = [];
  rows.forEach(function (row, index) {
    const at = "第 " + (index + 1) + " 行";
    if (!String(row.任务 == null ? "" : row.任务).trim()) errs.push(at + "任务为空");
    if (!(Number(row.第几天开始) >= 1)) errs.push(at + "开始天无效");
    if (Number(row.第几天结束) < Number(row.第几天开始)) errs.push(at + "结束天小于开始天");
    if (!isFinite(Number(row.估点))) errs.push(at + "估点无效");
  });
  return errs;
}

/* ---------- 导入计划：DEV / 产品特性（状态=未下发） ---------- */
const FEATURE = {app: CONF.featureApp || "DEV", table: CONF.featureTable || "产品特性"};
const PAGE_PATH = CONF.pagePath || "/api/lowcode/normal/dify/app/table/record/page";
const FEATURE_FIELDS = ["S.产品特性ID", "S.需求", "S.业务领域", "S.技术分层", "S.结构设计",
  "S.功能区块", "S.产品特性", "S.角色", "S.估点"];
const importedKeys = new Set();
let featureRows = null;
let featureError = "";

function pick(value) {
  if (value === null || value === undefined) return "";
  if (typeof value === "string") return value;
  if (typeof value === "number") return String(value);
  if (Array.isArray(value)) {
    if (!value.length) return "";
    const first = value[0];
    return (typeof first === "object" && first !== null) ? String(first.text || "") : String(first);
  }
  if (typeof value === "object") {
    if (value.text !== undefined) return String(value.text);
    if (value.value !== undefined) return pick(value.value);
  }
  return "";
}

function pickNum(value) {
  const n = Number(pick(value));
  return isFinite(n) && n > 0 ? n : 0;
}

async function fetchFeatures() {
  const path = PAGE_PATH + "?pageNum=1&pageSize=200";
  const data = await apiRequest(path, {
    appName: FEATURE.app,
    tableName: FEATURE.table,
    record: {
      queryFieldList: [{name: "S.状态", operator: "eq", value: "未下发"}],
      payloadFieldList: FEATURE_FIELDS.map(function (name) { return {name: name}; })
    }
  });
  const list = (data && data.rows) || [];
  return list.map(function (row, index) {
    const get = function (name) {
      const items = row.payloadFieldList || [];
      for (let i = 0; i < items.length; i++) if (items[i].name === name) return items[i].value;
      return null;
    };
    const item = {
      key: row.id || "",
      feaId: pick(get("S.产品特性ID")),
      需求: pick(get("S.需求")),
      业务领域: pick(get("S.业务领域")),
      技术分层: pick(get("S.技术分层")),
      结构设计: pick(get("S.结构设计")),
      功能区块: pick(get("S.功能区块")),
      产品特性: pick(get("S.产品特性")),
      角色: pick(get("S.角色")),
      估点: pickNum(get("S.估点")),
      checked: false
    };
    if (!item.key) item.key = item.feaId || ("row-" + index);
    item.任务 = [item.需求, item.业务领域, item.技术分层, item.结构设计, item.产品特性]
      .filter(function (part) { return part && String(part).trim(); })
      .join("-");
    return item;
  });
}

function renderFeatures() {
  const body = document.getElementById("fea-body");
  const meta = document.getElementById("fea-meta");
  if (featureError) {
    body.innerHTML = '<div class="empty">加载失败：' + escapeHtml(featureError) + "</div>";
    meta.textContent = "";
    return;
  }
  if (featureRows === null) {
    body.innerHTML = '<div class="empty">正在读取产品特性…</div>';
    meta.textContent = "";
    return;
  }
  if (!featureRows.length) {
    body.innerHTML = '<div class="empty">没有状态为「未下发」的产品特性。</div>';
    meta.textContent = "0 条";
    return;
  }
  const picked = featureRows.filter(function (f) { return f.checked && !importedKeys.has(f.key); }).length;
  meta.textContent = "共 " + featureRows.length + " 条，已选 " + picked + " 条";
  const head = '<table class="fea"><thead><tr><th></th><th>里程碑（功能区块）</th><th>需求</th>'
    + "<th>业务领域</th><th>技术分层</th><th>结构设计</th><th>产品特性</th><th>角色</th><th>估点</th>"
    + "</tr></thead><tbody>";
  const lines = featureRows.map(function (f, i) {
    const done = importedKeys.has(f.key);
    return '<tr data-i="' + i + '" class="' + (done ? "done" : "") + '">'
      + '<td><input type="checkbox"' + (f.checked && !done ? " checked" : "") + (done ? " disabled" : "") + "></td>"
      + "<td>" + escapeHtml(f.功能区块 || "—") + "</td>"
      + "<td>" + escapeHtml(f.需求 || "—") + "</td>"
      + "<td>" + escapeHtml(f.业务领域 || "—") + "</td>"
      + "<td>" + escapeHtml(f.技术分层 || "—") + "</td>"
      + "<td>" + escapeHtml(f.结构设计 || "—") + "</td>"
      + '<td class="clip">' + escapeHtml(f.产品特性 || "—") + "</td>"
      + "<td>" + escapeHtml(f.角色 || "—") + "</td>"
      + "<td>" + fmt(f.估点) + "</td></tr>";
  }).join("");
  body.innerHTML = head + lines + "</tbody></table>";
  Array.prototype.forEach.call(body.querySelectorAll("tbody tr"), function (tr) {
    tr.addEventListener("click", function () {
      const target = featureRows[Number(tr.getAttribute("data-i"))];
      if (!target || importedKeys.has(target.key)) return;
      target.checked = !target.checked;
      renderFeatures();
    });
  });
}

async function openImport() {
  if (CRED_MISSING) {
    setStatus("未加载凭证，无法查询产品特性", true);
    return;
  }
  document.getElementById("mask").classList.remove("hidden");
  if (featureRows !== null || featureError) { renderFeatures(); return; }
  renderFeatures();
  try {
    featureRows = await fetchFeatures();
  } catch (err) {
    featureError = err.message || String(err);
  }
  renderFeatures();
}

function closeImport() {
  document.getElementById("mask").classList.add("hidden");
}

function addSelected() {
  if (!featureRows) return;
  const picks = featureRows.filter(function (f) { return f.checked && !importedKeys.has(f.key); });
  if (!picks.length) { setStatus("未选择可添加的产品特性", true); return; }
  let inserted = 0;
  picks.forEach(function (f) {
    rows.push({
      里程碑: f.功能区块 || "",
      任务: f.任务 || f.产品特性 || "",
      角色: f.角色 || "",
      估点: f.估点,
      优先级: rows.length + 1,
      第几天开始: 1,
      第几天结束: 2,
      _feaKey: f.key,
      _feaName: f.产品特性 || f.feaId || f.key,
      _feaDone: false
    });
    importedKeys.add(f.key);
    f.checked = false;
    inserted++;
  });
  renumber();
  renderAll();
  closeImport();
  const lastLine = byIndex(rows.length - 1);
  if (lastLine) lastLine.scrollIntoView({block: "nearest"});
  setStatus("已导入 " + inserted + " 条，共 " + rows.length + " 行待写入");
}

document.getElementById("import").addEventListener("click", openImport);
document.getElementById("addrow").addEventListener("click", function () { insertRow(rows.length); });
document.getElementById("fea-close").addEventListener("click", closeImport);
document.getElementById("fea-add").addEventListener("click", addSelected);
document.getElementById("fea-all").addEventListener("click", function () {
  if (!featureRows) return;
  featureRows.forEach(function (f) { if (!importedKeys.has(f.key)) f.checked = true; });
  renderFeatures();
});
document.getElementById("fea-none").addEventListener("click", function () {
  if (!featureRows) return;
  featureRows.forEach(function (f) { f.checked = false; });
  renderFeatures();
});
document.getElementById("mask").addEventListener("click", function (event) {
  if (event.target === this) closeImport();
});

document.getElementById("save").addEventListener("click", async function () {
  if (CRED_MISSING) {
    setStatus("未加载凭证，无法写入", true);
    document.getElementById("warn").classList.remove("hidden");
    return;
  }
  if (!rows.length) {
    setStatus("没有可写入的行", true);
    return;
  }
  const errors = validateRows();
  if (errors.length) {
    setStatus("请先修正：" + errors.join("；"), true);
    return;
  }
  busy = true;
  refreshSave();
  setStatus("写入中 0/" + rows.length + "…");
  const ids = [], failed = [], failedIdx = new Set();
  for (let i = 0; i < rows.length; i++) {
    try {
      const result = await apiRequest(CONF.addPath, {
        appName: CONF.app,
        tableName: CONF.table,
        record: {payloadFieldList: fieldList(rows[i])}
      });
      ids.push(extractId(result) || "（平台未返回ID）");
      setStatus("写入中 " + ids.length + "/" + rows.length + "…");
    } catch (err) {
      failed.push((i + 1) + "：" + err.message);
      failedIdx.add(i);
    }
  }
  const updates = rows.filter(function (row, index) {
    return row._feaKey && !row._feaDone && !failedIdx.has(index);
  });
  let done = 0;
  const featFailed = [];
  for (let i = 0; i < updates.length; i++) {
    const item = updates[i];
    try {
      await apiRequest(CONF.editPath, {
        appName: FEATURE.app,
        tableName: FEATURE.table,
        record: {id: item._feaKey, payloadFieldList: [{name: "S.状态", value: "已下发"}]}
      });
      item._feaDone = true;
      done++;
      setStatus("下发特性状态 " + done + "/" + updates.length + "…");
    } catch (err) {
      featFailed.push((item._feaName || item._feaKey) + "：" + err.message);
    }
  }
  busy = false;
  refreshSave();
  const parts = ["计划写入 " + ids.length + " 条"];
  if (failed.length) parts.push("计划失败 " + failed.length + " 条：" + failed.join("；"));
  if (updates.length) parts.push("特性状态转已下发 " + done + "/" + updates.length + " 条");
  if (featFailed.length) parts.push("特性更新失败：" + featFailed.join("；"));
  if (ids.length && !failed.length) parts.push("记录ID：" + ids.join("、"));
  setStatus(parts.join("｜"), failed.length > 0 || featFailed.length > 0);
});

if (CRED_MISSING) {
  const warn = document.getElementById("warn");
  warn.textContent = "未加载同目录 timus-cred.js，当前为只读预览（可编辑、可拖动，但不会写入平台）。";
  warn.classList.remove("hidden");
}

renderAll();
</script>
</body>
</html>
