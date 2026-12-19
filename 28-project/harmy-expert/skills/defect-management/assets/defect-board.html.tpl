<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root{
    color-scheme:light dark;
    --bg:light-dark(#fff,#181818); --panel:var(--bg);
    --head:light-dark(#f7f7f7,#222); --cell:light-dark(#fafafa,#1d1d1d);
    --card:light-dark(#fff,#2b2b2b); --card-hi:light-dark(#f5f5f5,#333);
    --line:light-dark(#e6e6e6,#353535); --line-soft:light-dark(#cecece,#505050);
    --text:light-dark(#202020,#ededed); --muted:light-dark(#606060,#bbb);
    --hint:light-dark(#707070,#aaa); --accent:var(--text);
    --accent-soft:light-dark(#0001,#fff2);
    --ok:light-dark(#16815c,#65cda0); --warn:light-dark(#966400,#edc06c);
    --err:light-dark(#be3535,#ff8c87); --blue:light-dark(#306abb,#8abaff);
    --orange:light-dark(#b45215,#ffa36f);
    --namecol:clamp(84px,16vw,182px);
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;font-size:13px;line-height:1.6;-webkit-font-smoothing:antialiased}
  body.dragging{user-select:none;cursor:grabbing}
  .wrap{max-width:1680px;margin:auto;padding:clamp(14px,3vw,36px)}
  .toolbar,.tb-right,h1,.info,.legend,.lg{display:flex;align-items:center;gap:8px}
  .toolbar,.info{justify-content:space-between;flex-wrap:wrap}
  h1{margin:0;font-size:19px;letter-spacing:-.4px;font-weight:600}
  svg{width:16px;height:16px;stroke:currentColor;fill:none;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}
  h1 svg{width:21px;height:21px}
  .info{margin:18px 0 10px;color:var(--hint);font-size:12px}
  .lg{gap:4px;font-variant-numeric:tabular-nums}
  .dia,.conn.ok::before{content:"";display:inline-block;width:6px;height:6px;border-radius:50%;background:var(--ok)}
  .conn.ok::before{margin-right:6px;vertical-align:2px}
  .conn{font-size:12px;color:var(--hint);white-space:nowrap}
  .conn.ok{color:var(--muted)} .conn.warn{color:var(--warn)} .conn.err{color:var(--err)}
  .sel{appearance:none;-webkit-appearance:none;font-family:inherit;font-size:12.5px;color:var(--text);background-color:var(--head);border:1px solid var(--line);border-radius:7px;padding:5px 26px 5px 10px;min-width:150px;cursor:pointer;background-image:linear-gradient(45deg,transparent 50%,var(--muted) 50%),linear-gradient(135deg,var(--muted) 50%,transparent 50%);background-position:calc(100% - 14px) 50%,calc(100% - 9px) 50%;background-size:5px 5px,5px 5px;background-repeat:no-repeat}
  .sel:hover{border-color:var(--line-soft)}
  .sel:focus{outline:none;border-color:var(--accent);box-shadow:0 0 0 2px var(--accent-soft)}
  button{cursor:pointer;font-family:inherit;font-size:12.5px;border-radius:7px;padding:5px 11px;border:1px solid var(--line);background:var(--head);color:var(--muted);transition:.12s}
  button:hover{border-color:var(--line-soft);color:var(--text)}
  button.ghost{background:transparent}
  button.small{padding:4px 10px;font-size:12px}
  .tb-right>*{height:34px}
  .tb-right .sel{min-width:0;width:clamp(112px,23vw,210px);text-overflow:ellipsis;background-color:var(--bg);border-radius:9px}
  button.small{display:inline-flex;align-items:center;justify-content:center;gap:5px;border-radius:9px;color:var(--text);font-size:13px}
  button:hover{background:var(--head)}
  button.primary{background:var(--accent);border-color:var(--accent);color:var(--bg);font-weight:500}
  button.primary:hover{opacity:.85}
  button:disabled{opacity:.5;cursor:not-allowed}

  .board-scroll{overflow-x:auto;border:1px solid var(--line);border-radius:12px;background:var(--line)}
  .board{display:grid;gap:1px;min-width:calc(var(--namecol) + var(--cols,4) * 104px);grid-template-columns:var(--namecol) repeat(var(--cols,4),minmax(104px,1fr));background:var(--line)}
  .hcell{background:var(--head);padding:10px 12px;display:flex;align-items:center;gap:8px;font-size:12.5px;color:var(--muted);min-height:40px}
  .hcell.corner{color:var(--muted);font-weight:500}
  .hcell.st .nm{color:var(--text);font-weight:600;font-size:13px}
  .hcell.st .n{color:var(--muted);font-variant-numeric:tabular-nums;font-size:12px}
  .hcell.st .n{margin-left:auto;font-size:11px}
  .hcell.st::before{content:"";width:11px;height:11px;border-radius:50%;box-sizing:border-box;border:1.5px dashed var(--hint)}
  .hcell.st[data-i="1"]::before{border:1px solid var(--blue);background:linear-gradient(90deg,var(--blue) 50%,transparent 50%)}
  .hcell.st[data-i="2"]::before{border:1px solid var(--ok);background:var(--ok);box-shadow:inset 0 0 0 2px var(--head)}
  .hcell.st[data-i="3"]::before{border:none;background:var(--ok);content:"✓";color:var(--bg);font:bold 9px/11px sans-serif;text-align:center}
  .corner{position:sticky;left:0;z-index:3}
  .rowhead{background:var(--panel);padding:11px 12px;display:flex;align-items:center;gap:10px;min-height:102px;position:sticky;left:0;z-index:2}
  .ava{width:30px;height:30px;border-radius:50%;display:grid;place-items:center;flex:none;background:var(--accent-soft);color:var(--text);font-weight:600}
  .ava.empty{color:var(--hint)}
  .rh-txt{display:flex;flex-direction:column;gap:1px;min-width:0;flex:1}
  .rh-txt b{font-size:13.5px;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .rh-txt span{font-size:11.5px;color:var(--hint);font-variant-numeric:tabular-nums;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}

  .cell{background:var(--cell);padding:8px;display:flex;flex-direction:column;gap:7px;min-height:102px;transition:background .12s}
  .cell.drop{background:var(--accent-soft);box-shadow:inset 0 0 0 1px var(--accent)}
  .cell:empty::after{content:"";margin:auto;width:4px;height:4px;border-radius:50%;background:var(--line-soft)}
  .card-item{position:relative;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:11px;cursor:grab;box-shadow:0 1px 3px #0000000c;transition:background .15s,border-color .15s}
  .card-item:hover{background:var(--card-hi);border-color:var(--line-soft)}
  .card-item:active{cursor:grabbing}
  .card-top{display:flex;align-items:center;gap:6px;margin-bottom:5px}
  .lvl{font-size:10.5px;font-weight:700;color:var(--lc,#8b8b95);background:color-mix(in srgb,var(--lc) 13%,transparent);border-radius:4px;padding:0 4px;line-height:16px}
  .card-item .code{margin-left:auto;font-size:10.5px;color:var(--hint);font-variant-numeric:tabular-nums}
  .card-item .ct{font-size:13.5px;font-weight:600;line-height:1.5;color:var(--text);word-break:break-word;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;overflow:hidden}
  .card-item .cmeta{display:flex;align-items:center;gap:6px;margin-top:4px;font-size:11px;color:var(--hint);min-height:16px}
  .tag{border:1px solid var(--line-soft);border-radius:3px;padding:0 4px;white-space:nowrap;max-width:110px;overflow:hidden;text-overflow:ellipsis;color:var(--muted)}
  .card-item .cd{margin-top:3px;font-size:11.5px;color:var(--hint);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .card-item .state{margin-left:auto;font-size:10.5px}
  .card-item .state.saving{color:var(--warn)}
  .card-item .state.ok{color:var(--ok)}
  .card-item .state.err{color:var(--err)}
  .card-item.saving{opacity:.55}
  .card-item.err{border-color:var(--err);border-left-color:var(--err)}
  .card-item.dragging{opacity:.25}

  #ghost{position:fixed;left:0;top:0;z-index:99;pointer-events:none;background:var(--card-hi);border:1px solid var(--accent);border-radius:7px;padding:8px 9px;font-size:13px;line-height:1.45;box-shadow:0 10px 26px rgba(0,0,0,.5);max-width:240px}

  .extra{margin-top:12px;background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
  .extra-head{display:flex;align-items:center;justify-content:space-between;gap:10px;font-size:12.5px;color:var(--muted)}
  .grid-unknown{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:8px;margin-top:9px}
  .grid-unknown .cell{min-height:76px;border-radius:8px;border:1px solid var(--line)}
  .u-status{font-size:11px;color:var(--warn);margin-bottom:1px}
  .hidden{display:none !important}

  #toast{margin:0 0 10px;border:1px solid var(--err);background:var(--panel);color:var(--err);border-radius:8px;padding:8px 12px;font-size:12.5px}
  #toast.ok{border-color:var(--ok);color:var(--ok)}

  .modal-mask{position:fixed;inset:0;background:rgba(6,6,8,.66);display:flex;align-items:center;justify-content:center;padding:20px;z-index:60}
  .modal{width:min(460px,100%);background:var(--panel);border:1px solid var(--line-soft);border-radius:12px;padding:16px 18px 14px;box-shadow:0 18px 48px rgba(0,0,0,.55);max-height:calc(100vh - 40px);overflow:auto}
  .modal-head{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:5px}
  .modal-head h2{font-size:14.5px;font-weight:600;margin:0}
  #createMask{background:rgba(0,0,0,.64);padding:12px}
  #createMask .modal{width:min(500px,100%);max-height:calc(100dvh - 24px);background:light-dark(#fff,#191919);border-radius:14px;padding:21px 20px 16px;box-shadow:0 12px 36px #0003}
  #createMask .modal-head{margin-bottom:21px}
  #createTitle{font-size:17px;line-height:25px;outline:none}
  .field{display:flex;flex-direction:column;gap:8px;margin-bottom:16px}
  .field span{font-size:12.5px;line-height:20px;color:light-dark(#555,#ccc)}
  .field :is(textarea,input,select){width:100%;background:light-dark(#f6f6f6,#2a2a2a);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:9px 12px;font-family:inherit;font-size:14px;line-height:20px;outline:none;resize:vertical}
  .field select{appearance:none;cursor:pointer;padding-right:34px;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='12' viewBox='0 0 12 12'%3E%3Cpath d='M3 4.5 6 7.5 9 4.5' fill='none' stroke='%23999999' stroke-linecap='round'/%3E%3C/svg%3E");background-repeat:no-repeat;background-position:right 11px center}
  .field :is(textarea,input,select):focus{border-color:var(--hint);box-shadow:0 0 0 2px var(--accent-soft)}
  .modal-foot{display:flex;align-items:center;justify-content:flex-end;gap:10px}
  .modal-foot button{height:35px;min-width:58px;border-radius:9px;color:var(--text);font-size:14px}
  .modal-foot button.primary{color:var(--bg)}
  #createHint{margin-right:auto;overflow-wrap:anywhere}
  .hint{font-size:12px;color:var(--hint)}
  .foot{margin-top:12px;font-size:11.5px;color:var(--hint)}
  .kv{display:flex;gap:8px;margin-bottom:7px;font-size:12.5px}
  .kv b{color:var(--muted);font-weight:500;min-width:64px;flex-shrink:0}
  .kv span{color:var(--text);word-break:break-word}
  summary{cursor:pointer;width:fit-content;color:var(--muted)}
  .foot p{max-width:660px;line-height:1.8}
  @media(max-width:850px){
    .rowhead{flex-direction:column;justify-content:center;gap:5px;padding:8px 4px;text-align:center}
    .rh-txt{flex:none;max-width:100%}
    .hcell{padding:10px 7px;gap:5px;justify-content:center}
    .hcell.st .nm{font-size:12px}
    .cell{padding:5px}
    .card-item{padding:8px 6px}
    .card-item .ct{font-size:13px}
    .card-item .code{font-size:10px}
    .card-top{gap:2px}
    .card-item .cmeta{flex-wrap:wrap}
  }
  @media(max-width:480px){
    .tb-right{width:100%}
    .tb-right .sel{flex:1}
    .legend{gap:5px}
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="toolbar">
    <h1><svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="4"/><path d="M8 9v6m4-6v3m4-3v5"/></svg>质量管理</h1>
    <div class="tb-right">
      <select class="sel" id="projectFilter" aria-label="筛选项目"></select>
      <button class="primary small" id="btnCreateDefect"><svg viewBox="0 0 24 24"><path d="M12 5v14M5 12h14"/></svg>创建缺陷</button>
    </div>
  </div>
  <div class="info">
    <span class="conn" id="connBar" role="status">初始化…</span>
    <div class="legend" id="legend"></div>
  </div>
  <div id="toast" class="hidden"></div>
  <div class="board-scroll"><div class="board" id="board"></div></div>
  <section class="extra hidden" id="unknownBox">
    <div class="extra-head">
      <span>未识别状态（<b id="unknownCount">0</b>）— 拖到状态列即可修正</span>
      <button class="small ghost" id="btnToggleUnknown">收起</button>
    </div>
    <div class="grid-unknown" id="unknownCells"></div>
  </section>
  <details class="foot"><summary>看板说明</summary><p>行=负责人，列=状态。左右拖动改状态并写入平台，失败自动回滚；上下拖动不修改负责人（由系统自动关联）。右上角可按项目筛选、创建缺陷。删除本页同目录的 timus-cred.js 后自动降为只读。</p></details>
</div>

<div class="modal-mask hidden" id="createMask">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="createTitle">
    <div class="modal-head">
      <h2 id="createTitle" tabindex="-1" aria-describedby="createHelp">创建缺陷</h2>
    </div>
    <p hidden id="createHelp">只填写任务、级别、缺陷与描述；项目、状态、负责人由系统关联。</p>
    <label class="field">
      <span>项目</span>
      <select id="createProject"></select>
    </label>
    <label class="field">
      <span>任务ID</span>
      <select id="createTaskId"></select>
    </label>
    <label class="field">
      <span>问题级别</span>
      <select id="createLevel"></select>
    </label>
    <label class="field">
      <span>缺陷</span>
      <input id="createBug" placeholder="一句话描述缺陷">
    </label>
    <label class="field">
      <span>描述</span>
      <textarea id="createDesc" rows="3" placeholder="复现步骤、预期与实际结果（可留空）"></textarea>
    </label>
    <div class="modal-foot">
      <span class="hint" id="createHint"></span>
      <button class="ghost" id="btnCloseCreate">取消</button>
      <button class="primary" id="btnSubmitCreate">创建</button>
    </div>
  </div>
</div>

<div class="modal-mask hidden" id="detailMask">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="detailTitle">
    <div class="modal-head">
      <h2 id="detailTitle">缺陷详情</h2>
      <button class="ghost small" id="btnCloseDetail">关闭</button>
    </div>
    <div id="detailBody"></div>
  </div>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
const D = DATA.defect || {};
const CRED = (typeof window !== "undefined" && window.__TIMUS_CRED__) || null;
const READY = !!(CRED && CRED.apiBase && CRED.token);
const PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page";
const EDIT_PATH = "/api/lowcode/normal/dify/app/table/record/edit";
const ADD_PATH = "/api/lowcode/normal/dify/app/table/record/add";
const F = D.fields || {};
const T = DATA.task || {};
const TF = T.fields || {};
const STATUSES = Array.isArray(D.statuses) ? D.statuses : ["待启动", "处理中", "已完成", "已验收"];
const LEVELS = Array.isArray(D.levels) ? D.levels : ["S", "A", "B+", "B", "C"];
const LEVEL_COLOR = {"S":"var(--err)", "A":"var(--orange)", "B+":"var(--warn)", "B":"var(--blue)", "C":"var(--hint)"};
const $ = id => document.getElementById(id);
const board = $("board");
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const GRADS = [["#6e56cf", "#a06bff"], ["#2f6df6", "#4fa8ff"], ["#2c9d78", "#54cf9a"], ["#c4633f", "#e0956b"], ["#8e5bd0", "#c07be0"], ["#2a7f9e", "#4cb4cf"]];

const records = new Map();
let tasks = [];
let projects = [];
let currentProject = "";
const tx = new Map();
const busy = new Set();
let drag = null;
let marked = null;
let PATH_MODE = "";
let toastTimer = 0;

function textOf(value){
  if(value == null) return "";
  if(Array.isArray(value)) return value.map(textOf).filter(Boolean).join("");
  if(typeof value === "object"){
    if(value.text != null) return String(value.text);
    if(value.name != null) return String(value.name);
    if(value.value != null) return textOf(value.value);
    if(value.id != null) return String(value.id);
    return "";
  }
  return String(value);
}

function personOf(value){
  const arr = Array.isArray(value) ? value : (value && Array.isArray(value.value) ? value.value : []);
  for(const item of arr){
    if(item && typeof item === "object" && item.id){
      return {id: String(item.id), name: String(item.name || item.en_name || "")};
    }
  }
  return {id: "", name: ""};
}

function shortId(value){
  if(typeof value === "string") return value;
  if(value && typeof value === "object"){
    const id = value.id || value.recordId || (Array.isArray(value.idList) ? value.idList[0] : "");
    if(id) return String(id);
  }
  return "记录";
}

function parseDefect(row){
  if(!row || !row.id) return null;
  const map = {};
  (row.payloadFieldList || []).forEach(f => { if(f && f.name) map[f.name] = f.value; });
  const person = personOf(map[F.assignee]);
  return {
    id: String(row.id),
    title: textOf(map[F.bug]) || "（无标题）",
    code: textOf(map[F.bug_id]),
    taskId: textOf(map[F.task_id]),
    level: textOf(map[F.level]),
    status: textOf(map[F.status]),
    desc: textOf(map[F.description]),
    project: textOf(map[F.project]),
    assignee: person.id,
    assigneeName: person.name
  };
}

function parseTask(row){
  if(!row || !row.id) return null;
  const map = {};
  (row.payloadFieldList || []).forEach(f => { if(f && f.name) map[f.name] = f.value; });
  const id = textOf(map[TF.task_id]);
  if(!id) return null;
  return {id: id, name: textOf(map[TF.task_name]), project: textOf(map[TF.project])};
}

async function fetchTasks(){
  if(!T.table_name || !TF.task_id) return [];
  try{
    const rows = await fetchAll(T, [TF.task_id, TF.task_name, TF.project]);
    const seen = new Set();
    const out = [];
    rows.forEach(row => {
      const t = parseTask(row);
      if(t && !seen.has(t.id)){ seen.add(t.id); out.push(t); }
    });
    const {compare} = new Intl.Collator("zh", {numeric: true});
    return out.sort((a, b) => compare(a.id, b.id));
  }catch(err){
    return [];
  }
}

function avatarHtml(label, unassigned){
  if(unassigned) return '<span class="ava empty">—</span>';
  const name = String(label || "?");
  const code = Array.from(name.trim())[0] || "?";
  let hash = 0;
  for(const ch of name) hash = (hash * 31 + ch.codePointAt(0)) % 9973;
  const g = GRADS[hash % GRADS.length];
  return '<span class="ava" style="--g1:' + g[0] + ';--g2:' + g[1] + '">' + esc(code.toUpperCase()) + '</span>';
}

function stateHtml(id){
  const t = tx.get(id);
  if(!t) return '<span class="state"></span>';
  return '<span class="state ' + t.cls + '">' + esc(t.text) + '</span>';
}

function cardHtml(r){
  const t = tx.get(r.id);
  const cls = "card-item" + (t ? " " + t.cls : "");
  const lc = LEVEL_COLOR[r.level] || "#8b8b95";
  const code = r.code ? '<span class="code">#' + esc(r.code) + '</span>' : "";
  const tag = r.taskId ? '<span class="tag" title="' + esc(r.taskId) + '">' + esc(r.taskId) + '</span>' : "";
  const desc = r.desc ? '<div class="cd" title="' + esc(r.desc) + '">' + esc(r.desc) + '</div>' : "";
  return '<article class="' + cls + '" data-id="' + esc(r.id) + '" data-status="' + esc(r.status) + '" data-assignee="' + esc(r.assignee) + '" style="--lc:' + lc + '">' +
    '<div class="card-top"><span class="lvl">' + esc(r.level || "-") + '</span>' + code + '</div>' +
    '<div class="ct">' + esc(r.title) + '</div>' +
    '<div class="cmeta">' + tag + stateHtml(r.id) + '</div>' +
    desc +
    '</article>';
}

function legendHtml(){
  return '<span>级别</span>' +
    LEVELS.map(l => '<span class="lg"><i class="dia" style="background:' + (LEVEL_COLOR[l] || "#8b8b95") + '"></i>' + esc(l) + '</span>').join("");
}

function render(){
  const people = new Map();
  const totals = new Map(STATUSES.map(status => [status, 0]));
  const unknown = [];
  function person(value, label){
    if(!people.has(value)) people.set(value, {value, label, unassigned: !value, count: 0, cells: new Map()});
    return people.get(value);
  }
  person("", "未分配");
  for(const r of records.values()){
    if(currentProject && r.project !== currentProject) continue;
    const p = person(r.assignee || "", r.assigneeName || "未分配");
    p.count++;
    if(!totals.has(r.status)){
      unknown.push(r);
      continue;
    }
    totals.set(r.status, totals.get(r.status) + 1);
    if(!p.cells.has(r.status)) p.cells.set(r.status, []);
    p.cells.get(r.status).push(r);
  }
  const parts = ['<div class="hcell corner">负责人</div>'];
  STATUSES.forEach((status, i) => {
    const total = totals.get(status);
    parts.push('<div class="hcell st" data-i="' + i + '"><span class="nm">' + esc(status) +
      '</span><span class="n">' + total + '</span></div>');
  });
  const sorted = [...people.values()].sort((a,b) => a.unassigned - b.unassigned || a.label.localeCompare(b.label, "zh"));
  sorted.forEach(p => {
    parts.push('<div class="rowhead' + (p.unassigned ? " unassigned" : "") + '">' +
      avatarHtml(p.label, p.unassigned) +
      '<span class="rh-txt"><b title="' + esc(p.label) + '">' + esc(p.label) + '</b><span>' + p.count + ' 个缺陷</span></span>' +
      '</div>');
    STATUSES.forEach(status => {
      const cards = (p.cells.get(status) || []).sort((a,b) => a.code.localeCompare(b.code, "zh")).map(cardHtml).join("");
      parts.push('<div class="cell" data-status="' + esc(status) + '" data-assignee="' + esc(p.value) + '">' + cards + '</div>');
    });
  });
  board.innerHTML = parts.join("");
  renderUnknown(unknown);
}

function renderUnknown(unknown){
  $("unknownBox").classList.toggle("hidden", unknown.length === 0);
  $("unknownCount").textContent = String(unknown.length);
  $("unknownCells").innerHTML = unknown.map(r =>
    '<div class="cell" data-status="' + esc(r.status) + '" data-assignee="' + esc(r.assignee) + '">' +
    '<div class="u-status">' + esc(r.status || "空状态") + '</div>' + cardHtml(r) + '</div>'
  ).join("");
}

function paintState(id){
  const card = board.querySelector('.card-item[data-id="' + id + '"]') ||
               $("unknownCells").querySelector('.card-item[data-id="' + id + '"]');
  if(!card) return;
  const t = tx.get(id);
  card.classList.toggle("saving", !!t && t.cls === "saving");
  card.classList.toggle("err", !!t && t.cls === "err");
  const el = card.querySelector(".state");
  if(el){
    el.className = "state " + (t ? t.cls : "");
    el.textContent = t ? t.text : "";
  }
}

function conn(text, kind){
  const el = $("connBar");
  el.textContent = text;
  el.className = "conn" + (kind ? " " + kind : "");
}

function toast(message, kind){
  const el = $("toast");
  el.textContent = message;
  el.classList.remove("hidden");
  el.classList.toggle("ok", kind === "ok");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), 4500);
}

function netError(message){
  const err = new Error(message);
  err.network = true;
  return err;
}

async function requestOnce(mode, path, payload, signal){
  const url = mode === "relay" ? CRED.relay + path : CRED.apiBase + path;
  let res;
  try{
    res = await fetch(url, {
      method: "POST",
      headers: {"Authorization": "Bearer " + CRED.token, "Content-Type": "application/json", "Accept": "application/json"},
      body: JSON.stringify(payload),
      signal: signal
    });
  }catch(err){
    if(err && err.name === "AbortError") throw err;
    throw netError(err && err.message ? err.message : "网络不可达");
  }
  let data;
  try{ data = await res.json(); }
  catch(e){ throw new Error("网关返回非 JSON（HTTP " + res.status + "）"); }
  if(!res.ok || data.errorCode) throw new Error(data.errorMessage || data.errorCode || ("HTTP " + res.status));
  return data.data || data;
}

async function apiPost(path, payload, signal){
  const head = PATH_MODE || "direct";
  const modes = head === "relay" ? ["relay", "direct"] : ["direct", "relay"];
  let lastNet = null;
  for(const mode of modes){
    if(mode === "relay" && !CRED.relay) continue;
    try{
      const out = await requestOnce(mode, path, payload, signal);
      PATH_MODE = mode;
      return out;
    }catch(err){
      if(!err.network || path === ADD_PATH) throw err;
      lastNet = err;
    }
  }
  throw new Error("请求被拦截，请确认 csp_relay.py 已在 127.0.0.1:47831 运行" +
    (lastNet ? "（" + lastNet.message + "）" : ""));
}

async function fetchAll(cfg, names){
  const out = [];
  const size = Number(cfg.page_size) || 50;
  const maxPages = Math.max(1, Math.ceil((Number(cfg.max_records) || 500) / size));
  let token = "", page = 0;
  while(page < maxPages){
    const query = "?pageNum=" + (page + 1) + "&pageSize=" + size +
      (token ? "&pageToken=" + encodeURIComponent(token) : "");
    const data = await apiPost(PAGE_PATH + query, {
      appName: cfg.app_name,
      tableName: cfg.table_name,
      record: {payloadFieldList: names.filter(Boolean).map(name => ({name: name}))}
    });
    const rows = Array.isArray(data.rows) ? data.rows : [];
    rows.forEach(row => out.push(row));
    const total = Number(data.total || 0);
    token = data.pageToken ? String(data.pageToken) : "";
    page++;
    if(!token || !rows.length || (total && out.length >= total)) break;
  }
  return out;
}

function fillProjectFilter(){
  const names = new Set(tasks.map(t => t.project));
  records.forEach(r => names.add(r.project));
  projects = [...names].filter(Boolean).sort((a,b) => a.localeCompare(b, "zh"));
  const el = $("projectFilter");
  const parts = ['<option value="">全部项目</option>'];
  projects.forEach(p => parts.push('<option value="' + esc(p) + '">' + esc(p) + '</option>'));
  el.innerHTML = parts.join("");
  if(projects.indexOf(currentProject) < 0) currentProject = "";
  el.value = currentProject;
}

function showDefects(rows){
  records.clear();
  tx.clear();
  for(const row of rows){
    const item = parseDefect(row);
    if(item) records.set(item.id, item);
  }
  fillProjectFilter();
  render();
}

async function loadDefects(){
  board.inert = true;
  conn("加载中…", "");
  try{
    showDefects(await fetchAll(D, [F.bug, F.bug_id, F.task_id, F.level, F.status, F.description, F.project, F.assignee]));
    conn("已连接 · 缺陷 " + records.size + " 条", "ok");
  }catch(err){
    conn("加载失败：" + err.message, "err");
    toast("加载失败：" + err.message);
  }finally{
    board.inert = false;
  }
}

function cellAt(x, y){
  const el = document.elementFromPoint(x, y);
  return el ? el.closest(".cell") : null;
}

function markCell(x, y){
  const cell = cellAt(x, y);
  if(cell === marked) return;
  if(marked) marked.classList.remove("drop");
  marked = cell;
  if(marked) marked.classList.add("drop");
}

function startDrag(){
  const card = drag.card;
  drag.active = true;
  drag.ghost = document.createElement("div");
  drag.ghost.id = "ghost";
  drag.ghost.textContent = card.querySelector(".ct").textContent;
  drag.ghost.style.width = Math.max(160, card.offsetWidth) + "px";
  document.body.appendChild(drag.ghost);
  card.classList.add("dragging");
  document.body.classList.add("dragging");
}

function moveGhost(x, y){
  if(!drag || !drag.ghost) return;
  drag.ghost.style.transform = "translate(" + (x + 10) + "px," + (y + 10) + "px)";
}

function endDrag(){
  if(!drag) return;
  if(drag.ghost && drag.ghost.parentNode) drag.ghost.parentNode.removeChild(drag.ghost);
  if(drag.card) drag.card.classList.remove("dragging");
  if(marked) marked.classList.remove("drop");
  document.body.classList.remove("dragging");
  marked = null;
  drag = null;
}

function scheduleClear(id){
  setTimeout(() => {
    const cur = tx.get(id);
    if(cur && cur.cls === "ok"){
      tx.delete(id);
      paintState(id);
    }
  }, 2200);
}

async function flushStatus(rec, status){
  busy.add(rec.id);
  const prev = rec.status;
  rec.status = status;
  try{
    tx.set(rec.id, {cls: "saving", text: "保存中…"});
    render();
    await apiPost(EDIT_PATH, {
      appName: D.app_name,
      tableName: D.table_name,
      record: {id: rec.id, payloadFieldList: [{name: F.status, value: rec.status}]}
    });
    tx.set(rec.id, {cls: "ok", text: "已保存"});
    paintState(rec.id);
    scheduleClear(rec.id);
  }catch(err){
    rec.status = prev;
    tx.set(rec.id, {cls: "err", text: "失败：已回滚"});
    render();
    toast("保存失败（" + rec.title + "）：" + err.message);
  }finally{
    busy.delete(rec.id);
  }
}

function onDown(event){
  if(!READY || $("btnSubmitCreate").disabled || board.inert) return;
  if(event.pointerType === "mouse" && event.button !== 0) return;
  const card = event.target.closest(".card-item");
  if(!card) return;
  drag = {card: card, id: card.dataset.id, x0: event.clientX, y0: event.clientY, active: false, ghost: null};
  event.preventDefault();
}

function onMove(event){
  if(!drag) return;
  if(!drag.active){
    const dx = event.clientX - drag.x0;
    const dy = event.clientY - drag.y0;
    if(Math.sqrt(dx * dx + dy * dy) < 6) return;
    startDrag();
  }
  event.preventDefault();
  moveGhost(event.clientX, event.clientY);
  markCell(event.clientX, event.clientY);
}

function onUp(event){
  if(!drag) return;
  const active = drag.active;
  const rec = records.get(drag.id);
  const cell = active ? cellAt(event.clientX, event.clientY) : null;
  const target = cell ? {status: cell.dataset.status, assignee: cell.dataset.assignee} : null;
  endDrag();
  if(!active || !target || !rec){
    if(!active && rec) openDetail(rec);
    return;
  }
  if(STATUSES.indexOf(target.status) < 0){
    toast("只能拖到状态列：" + STATUSES.join(" / "));
    return;
  }
  if((target.assignee || "") !== (rec.assignee || "")){
    toast("负责人由系统自动关联，不支持手动修改");
  }
  if(target.status !== rec.status && !busy.has(rec.id)) flushStatus(rec, target.status);
}

function toggleUnknown(){
  const grid = $("unknownCells");
  const hide = !grid.classList.contains("hidden");
  grid.classList.toggle("hidden", hide);
  $("btnToggleUnknown").textContent = hide ? "展开" : "收起";
}

function fillCreateProjects(){
  const el = $("createProject");
  const parts = projects.map(p => '<option value="' + esc(p) + '">' + esc(p) + '</option>');
  el.innerHTML = parts.join("") || '<option value="">（暂无项目）</option>';
  if(currentProject && projects.indexOf(currentProject) >= 0) el.value = currentProject;
  fillCreateTasks();
}

function fillCreateTasks(){
  const el = $("createTaskId");
  const proj = $("createProject").value;
  const list = tasks.filter(t => !proj || !t.project || t.project === proj);
  const parts = [];
  if(!list.length){
    parts.push('<option value="">（暂无可选任务）</option>');
  }else{
    parts.push('<option value="">请选择任务</option>');
    list.forEach(t => {
      const label = t.id + (t.name ? " · " + t.name : "");
      parts.push('<option value="' + esc(t.id) + '">' + esc(label) + '</option>');
    });
  }
  el.innerHTML = parts.join("");
}

function openCreate(){
  if(!READY){
    toast("只读模式：缺少 timus-cred.js，无法创建");
    return;
  }
  $("createBug").value = "";
  $("createDesc").value = "";
  $("createHint").textContent = tasks.length ? "" : "未加载到任务进度，请刷新后重试";
  $("createLevel").innerHTML = LEVELS.map(l => '<option value="' + esc(l) + '">' + esc(l) + '</option>').join("");
  fillCreateProjects();
  $("createTaskId").value = "";
  $("createMask").classList.remove("hidden");
  $("createTitle").focus();
}

function closeCreate(){
  $("createMask").classList.add("hidden");
}

async function createDefect(){
  if($("btnSubmitCreate").disabled) return;
  if(busy.size) return toast("请等待状态保存完成");
  const taskId = $("createTaskId").value.trim();
  const level = $("createLevel").value;
  const bug = $("createBug").value.trim();
  const desc = $("createDesc").value.trim();
  if(!taskId){
    $("createHint").textContent = "请选择任务";
    return;
  }
  if(!level){
    $("createHint").textContent = "请选择问题级别";
    return;
  }
  if(!bug){
    $("createHint").textContent = "缺陷不能为空";
    return;
  }
  const btn = $("btnSubmitCreate");
  $("btnCreateDefect").disabled = btn.disabled = true;
  $("createHint").textContent = "创建中…";
  const list = [
    {name: F.task_id, value: [{text: taskId, type: "text"}]},
    {name: F.level, value: level},
    {name: F.bug, value: [{text: bug, type: "text"}]}
  ];
  if(desc) list.push({name: F.description, value: [{text: desc, type: "text"}]});
  try{
    const created = await apiPost(ADD_PATH, {
      appName: D.app_name,
      tableName: D.table_name,
      record: {payloadFieldList: list}
    });
    closeCreate();
    toast("已创建 · " + shortId(created) + "，正在刷新…", "ok");
    await loadDefects();
  }catch(err){
    $("createHint").textContent = "创建失败：" + err.message;
  }finally{
    $("btnCreateDefect").disabled = btn.disabled = false;
  }
}

function openDetail(rec){
  const lc = LEVEL_COLOR[rec.level] || "#8b8b95";
  $("detailBody").innerHTML =
    '<div class="kv"><b>缺陷</b><span>' + esc(rec.title) + '</span></div>' +
    '<div class="kv"><b>缺陷ID</b><span>' + esc(rec.code || "-") + '</span></div>' +
    '<div class="kv"><b>任务</b><span>' + esc(rec.taskId || "-") + '</span></div>' +
    '<div class="kv"><b>项目</b><span>' + esc(rec.project || "-") + '</span></div>' +
    '<div class="kv"><b>级别</b><span style="color:' + lc + ';font-weight:600">' + esc(rec.level || "-") + '</span></div>' +
    '<div class="kv"><b>状态</b><span>' + esc(rec.status || "空状态") + '</span></div>' +
    '<div class="kv"><b>负责人</b><span>' + esc(rec.assigneeName || "未分配") + '</span></div>' +
    '<div class="kv"><b>描述</b><span>' + esc(rec.desc || "-") + '</span></div>';
  $("detailMask").classList.remove("hidden");
}

function closeDetail(){
  $("detailMask").classList.add("hidden");
}

function init(){
  board.style.setProperty("--cols", String(STATUSES.length));
  $("legend").innerHTML = legendHtml();
  $("projectFilter").onchange = () => {
    currentProject = $("projectFilter").value;
    render();
  };
  $("btnCreateDefect").onclick = openCreate;
  $("createProject").onchange = fillCreateTasks;
  $("btnToggleUnknown").onclick = toggleUnknown;
  $("btnCloseCreate").onclick = closeCreate;
  $("btnCloseDetail").onclick = closeDetail;
  $("btnSubmitCreate").onclick = createDefect;
  $("createMask").addEventListener("pointerdown", event => {
    if(event.target === $("createMask")) closeCreate();
  });
  $("detailMask").addEventListener("pointerdown", event => {
    if(event.target === $("detailMask")) closeDetail();
  });
  $("createBug").addEventListener("keydown", event => {
    if((event.metaKey || event.ctrlKey) && event.key === "Enter") createDefect();
  });
  document.addEventListener("keydown", event => {
    if(event.key !== "Escape") return;
    if(!$("createMask").classList.contains("hidden")) closeCreate();
    if(!$("detailMask").classList.contains("hidden")) closeDetail();
  });
  document.addEventListener("pointerdown", onDown);
  document.addEventListener("pointermove", onMove, {passive: false});
  document.addEventListener("pointerup", onUp);
  document.addEventListener("pointercancel", endDrag);
  $("btnCreateDefect").disabled = true;
  if(DATA.seed?.length || !READY) showDefects(DATA.seed || []);
  if(!READY){
    conn("只读 · 未找到 timus-cred.js", "warn");
    return;
  }
  Promise.all([loadDefects(), fetchTasks()]).then(([, rows]) => {
    tasks = rows;
    fillProjectFilter();
    $("btnCreateDefect").disabled = false;
  });
}

init();
</script>
</body>
</html>
