<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
  :root{
    color-scheme:light dark;
    --bg:#fff;--surface:#fff;--surface2:#f6f6f6;--line:#e6e6e6;--line-strong:#bdbdbd;
    --text:#202020;--muted:#555;--hint:#707070;--ink:#171717;--on-ink:#fff;
    --ok:#10805d;--warn:#976006;--err:#bf3535;--pool:#3268ab;--radius:9px;
  }
  @media(prefers-color-scheme:dark){:root{
    --bg:#1e1e1e;--surface:#252525;--surface2:#303030;--line:#3c3c3c;--line-strong:#646464;
    --text:#f2f2f2;--muted:#ccc;--hint:#aaa;--ink:#fafafa;--on-ink:#171717;
    --ok:#62d6ad;--warn:#efbf74;--err:#ff8888;--pool:#90bfff;
  }}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);
    font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Hiragino Sans GB","Microsoft YaHei",sans-serif;
    font-size:14px;line-height:1.65;-webkit-font-smoothing:antialiased}
  .wrap{max-width:1180px;margin:0 auto;padding:32px 36px 72px}

  .masthead{position:relative;text-align:left;margin-bottom:22px}
  .masthead-top{display:flex;align-items:flex-start;gap:18px}
  .masthead-lead{flex:1;min-width:0}
  h1{font-size:24px;line-height:1.25;font-weight:680;letter-spacing:-.018em;margin:0 0 14px}
  h2{font-size:14px;font-weight:650;margin:0}
  .sub{margin:-4px 0 14px;color:var(--muted);font-size:13px;max-width:64ch}
  .badges{display:grid;grid-template-columns:repeat(4,1fr);margin:12px 0 24px;background:var(--surface2);border-radius:15px;padding:18px 0}
  .badge{display:grid;grid-template-columns:auto 1fr;align-items:center;gap:5px 7px;padding:0 12%;font-size:13px;color:var(--muted)}
  .badge+.badge{border-left:1px solid var(--line-strong)}
  .badge b{grid-column:1/-1;color:var(--text);font:600 24px/1.25 system-ui;font-variant-numeric:tabular-nums}
  .glyph{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}
  #btnBack{margin:0 0 12px -8px}
  /* 右上角主操作：胶囊按钮，随 Tab 切换文案与动作 */
  .cta{flex:none;display:inline-flex;align-items:center;gap:6px;border:0;border-radius:999px;
    background:var(--ink);color:var(--on-ink);font-size:13px;font-weight:600;line-height:1;
    padding:11px 19px;white-space:nowrap;transition:opacity .16s,transform .16s,background .16s}
  .cta:hover:not(:disabled){opacity:.86}
  .cta:active:not(:disabled){transform:translateY(1px)}

  .tabs{display:flex;align-items:center;gap:4px;flex-wrap:wrap}
  .segments{display:inline-flex;padding:4px;border-radius:13px;background:light-dark(#eee,#383838)}
  .tab{width:72px;line-height:36px;padding:0;border:0;border-radius:9px;
    background:transparent;color:var(--muted);font-size:14px}
  .tab:hover{color:var(--text)}
  .tab.active{background:light-dark(#fff,#181818);color:var(--text);font-weight:600;
    box-shadow:0 1px 3px rgb(0 0 0 / 12%)}
  .search{margin-left:auto;display:flex;align-items:center;gap:8px;padding:0 12px;height:34px;border:1px solid var(--line);border-radius:10px;color:var(--hint)}
  .search:focus-within{border-color:var(--hint)}
  .search input{background:transparent;color:var(--text);border:0;outline:none;width:155px;font:inherit;font-size:13px}
  .conn{display:inline-flex;align-items:center;gap:7px;font-size:12px;color:var(--hint);margin-bottom:18px}
  .conn::before{content:"";width:5px;height:5px;border-radius:50%;background:var(--line-strong)}
  .conn.ok::before{background:var(--ok)} .conn.warn::before{background:var(--warn)} .conn.err::before{background:var(--err)}

  .hint{margin:0;font-size:12px;color:var(--hint);line-height:1.6}

  button{cursor:pointer;font-family:inherit;font-size:13px;border-radius:var(--radius);
    padding:7px 12px;border:1px solid var(--line);background:var(--surface);color:var(--text);
    transition:background .16s,border-color .16s,color .16s,opacity .16s}
  button:hover:not(:disabled){border-color:var(--line-strong)}
  button:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
  button.ghost{background:transparent;border-color:transparent;color:var(--muted);padding:5px 8px}
  button.ghost:hover:not(:disabled){color:var(--text);background:var(--surface2)}
  button.small{padding:4px 9px;font-size:12px}
  button.danger{color:var(--err)}
  button.danger.confirming{color:var(--on-ink);background:var(--err);border-color:var(--err)}
  button:disabled{opacity:.35;cursor:not-allowed}

  .cust-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,285px),1fr));gap:14px}
  .cust-card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:18px 19px;cursor:pointer;
    transition:border-color .16s,background .16s;position:relative}
  .cust-card:hover{border-color:var(--line-strong)}
  .cust-card:focus-visible{outline:2px solid var(--ink);outline-offset:2px}
  .cust-card.orphan{border-style:dashed}
  .cust-head{display:flex;align-items:center;gap:10px}
  .cust-head h3{font-size:15px;font-weight:600;margin:0;line-height:1.4;word-break:break-word;flex:1;min-width:0;padding-right:2px}
  .cust-ops{display:flex;gap:6px;justify-content:flex-end}
  .icon-btn{display:inline-flex;align-items:center;gap:5px;font-size:12px;padding:4px 9px;border-radius:999px;
    border:1px solid var(--line);background:var(--surface);color:var(--muted);
    transition:color .16s,border-color .16s,background .16s}
  .icon-btn:hover{color:var(--text);border-color:var(--ink);background:var(--surface2)}
  .icon-btn:active{background:var(--line)}
  .icon-btn svg{width:12px;height:12px;flex:none;stroke:currentColor;fill:none;stroke-width:1.6;
    stroke-linecap:round;stroke-linejoin:round}
  .cust-meta{margin:8px 0 0;font-size:12px;color:var(--hint);font-variant-numeric:tabular-nums}
  .cust-names{margin:2px 0 0;font-size:12px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cust-foot{margin-top:auto;padding-top:14px}
  .cust-foot:empty{display:none}
  .cust-card{display:flex;flex-direction:column}
  .cust-head+.cust-meta{margin:7px 0 4px;padding-bottom:12px;border-bottom:1px solid var(--line);overflow-wrap:anywhere}
  .cust-meta+.cust-meta{color:var(--text);font-size:13px;font-weight:500}
  .chan-card{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:18px 19px;
    transition:border-color .16s,background .16s;position:relative}
  .chan-card:hover{border-color:var(--line-strong)}
  .chan-mark{width:26px;height:26px;border-radius:7px;background:var(--surface2);border:1px solid var(--line);
    display:flex;align-items:center;justify-content:center;font-size:12px;color:var(--muted);flex:none}
  .chan-card .cust-head h3{font-size:15px}
  .chan-names{margin:2px 0 0;font-size:12px;color:var(--muted);line-height:1.6;
    display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}

  .chip{font-size:11px;padding:1px 8px;border-radius:999px;border:1px solid var(--line);color:var(--muted);flex:none}
  .chip[data-v="正常"]{color:var(--ok);border-color:currentColor}
  .chip[data-v="进行中"]{color:var(--ok);border-color:currentColor}
  .chip[data-v="对接中"]{color:var(--warn);border-color:currentColor}
  .chip[data-v="公海"]{color:var(--pool);border-color:currentColor;background:color-mix(in srgb,var(--pool) 10%,transparent)}
  .chip[data-v="已结束"]{color:var(--hint);border-color:var(--line)}
  .chip[data-v=""]{color:var(--hint);border-style:dashed}

  .chip[data-v]{display:inline-flex;align-items:center;gap:5px;border:0;background:color-mix(in srgb,currentColor 8%,transparent);padding:2px 9px}
  .chip::before{content:"";width:5px;height:5px;background:currentColor;border-radius:50%}
  .proj-row:hover{background:var(--surface2)}
  .proj-list{display:flex;flex-direction:column}
  .proj-head,.proj-row{display:grid;grid-template-columns:74px minmax(0,1fr) 104px 66px 120px 92px;
    align-items:center;gap:14px;padding:12px 12px 12px 14px}
  .proj-head{padding-top:2px;padding-bottom:9px;border-bottom:1px solid var(--line)}
  .proj-head span{font-size:12px;font-weight:400;color:var(--hint);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .proj-head .h-ops{justify-self:end}
  .proj-row{border-bottom:1px solid var(--line);
    position:relative;transition:background .16s}
  .proj-row::before{content:"";position:absolute;left:0;top:12px;bottom:12px;width:2px;border-radius:2px;background:transparent;transition:background .16s}
  .proj-row:hover::before{background:var(--line-strong)}
  .proj-row:focus-within::before{background:var(--ink)}
  .p-id{font-size:12px;color:var(--hint);font-variant-numeric:tabular-nums}
  .p-name{font-size:14.5px;font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .p-unit,.p-note{font-size:12.5px;color:var(--muted);min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .row-ops{display:flex;gap:2px;justify-self:end}

  input[type=text],select{font-family:inherit;font-size:13px;color:var(--text);background:transparent;
    border:0;border-bottom:1px solid var(--line-strong);border-radius:0;padding:4px 0;outline:none}
  input[type=text]:focus,select:focus{border-bottom-color:var(--ink)}
  input::placeholder{color:var(--hint)}
  select option{background:var(--surface);color:var(--text)}

  /* ── 弹框表单 ── */
  .mask{position:fixed;inset:0;z-index:60;display:flex;align-items:flex-start;justify-content:center;
    padding:6vh 20px 40px;background:rgba(8,8,8,.55);-webkit-backdrop-filter:blur(2px);backdrop-filter:blur(2px);
    overflow:auto;animation:maskIn .16s ease-out}
  @keyframes maskIn{from{opacity:0}to{opacity:1}}
  .modal{width:100%;max-width:680px;background:var(--surface);border:1px solid var(--line);border-radius:16px;
    box-shadow:0 24px 64px rgba(0,0,0,.3);animation:modalIn .18s cubic-bezier(.2,.8,.3,1)}
  @keyframes modalIn{from{opacity:0;transform:translateY(10px) scale(.99)}to{opacity:1;transform:none}}
  .m-head{display:flex;align-items:flex-start;gap:16px;padding:26px 30px 4px}
  .m-title{font-size:21px;font-weight:680;letter-spacing:-.015em;margin:0;flex:1;min-width:0}
  .m-x{flex:none;width:30px;height:30px;display:inline-grid;place-items:center;border:0;border-radius:8px;
    background:transparent;color:var(--hint);padding:0;transition:color .16s,background .16s}
  .m-x:hover{color:var(--text);background:var(--surface2);border:0}
  .m-body{padding:16px 30px 0}
  .m-foot{display:flex;align-items:center;justify-content:flex-end;gap:8px;padding:20px 30px 26px}
  .m-cancel{border:0;background:transparent;color:var(--hint);font-size:14px;padding:11px 14px;border-radius:999px}
  .m-cancel:hover{color:var(--text);background:var(--surface2);border:0}
  .m-ok{border:0;border-radius:999px;background:var(--ink);color:var(--on-ink);
    font-size:14px;font-weight:600;padding:12px 26px;transition:opacity .16s,transform .16s}
  .m-ok:hover:not(:disabled){opacity:.86;border:0}
  .m-ok:active:not(:disabled){transform:translateY(1px)}
  .m-ok:disabled{opacity:.5}

  .modal{background:light-dark(#fff,#191919);border-color:light-dark(#ddd,#505050)}
  .f{margin:0 0 18px;min-width:0}
  .f-label{display:block;font-size:13px;color:var(--muted);margin-bottom:8px}
  .f-label i{font-style:normal;color:var(--err);margin-left:2px}
  .modal .f-in,.modal .f-ta{display:block;width:100%;min-width:0;border:1px solid var(--line);
    border-radius:8px;background:light-dark(#f6f6f6,#2b2b2b);color:var(--text);
    font-family:inherit;font-size:14px;line-height:20px;
    padding:10px 12px;outline:none;transition:border-color .16s,box-shadow .16s}
  .modal .f-in{height:42px}
  .f-in::placeholder,.f-ta::placeholder{color:var(--hint)}
  .modal :is(.f-in,.f-ta):hover{border-color:var(--line-strong)}
  .modal :is(.f-in,.f-ta):focus{border-color:var(--hint);box-shadow:0 0 0 2px color-mix(in srgb,var(--text) 8%,transparent)}
  .f-ta{resize:vertical;min-height:76px}
  .f-grid{display:grid;grid-template-columns:1fr 1fr;gap:0 16px}
  .f-sel{position:relative;display:block}
  .modal .f-sel select{appearance:none;-webkit-appearance:none;padding-right:32px;cursor:pointer}
  .f-sel::after{content:"";position:absolute;right:15px;top:calc(50% - 5px);width:6px;height:6px;
    border-right:1.5px solid var(--hint);border-bottom:1.5px solid var(--hint);
    transform:rotate(45deg);pointer-events:none;transition:transform .16s}
  .f-sel.on::after{transform:rotate(-135deg)}

  /* 弹框内的就地新建渠道 */
  .add-channel{display:none;gap:20px;grid-template-columns:1fr 1fr;margin:-10px 0 24px;
    padding:16px;border-radius:10px;background:var(--surface2)}
  .add-channel.on{display:grid}
  .add-channel .ac-foot{grid-column:1/-1;display:flex;justify-content:flex-end;gap:8px}

  .empty{padding:34px 12px;text-align:center;color:var(--hint);font-size:13px;border-bottom:1px solid var(--line)}
  .hidden{display:none!important}
  .saving{opacity:.5;pointer-events:none}

  #toast{position:fixed;right:24px;bottom:22px;background:var(--ink);color:var(--on-ink);
    font-size:12.5px;padding:9px 14px;border-radius:var(--radius);opacity:0;transform:translateY(6px);
    transition:opacity .2s,transform .2s;pointer-events:none;max-width:70vw}
  #toast.show{opacity:1;transform:translateY(0)}
  #toast.bad{background:var(--err);color:#fff}

  @media (max-width:760px){
    .wrap{padding:30px 18px 56px}
    h1{font-size:22px}
    .cta{padding:9px 15px;font-size:12.5px}
    .tabs{gap:4px}
    .badge{padding:0 9%;font-size:12px;gap:4px}
    .badge b{font-size:20px}
    .badge .glyph{display:none}
    .badge{display:flex;flex-direction:column;white-space:nowrap}
    .search input{width:105px}
    .proj-head,.proj-row{gap:4px;padding-inline:2px}
    .row-ops{display:flex}
    .proj-head,.proj-row{grid-template-columns:minmax(0,1fr) 66px 92px}
    .p-id,.p-unit,.p-note,.h-id,.h-unit,.h-note{display:none}

  }
</style>
</head>
<body>
<div class="wrap">
  <header class="masthead">
    <button class="ghost small hidden" id="btnBack" data-act="back">← 返回客户</button>
    <div class="masthead-top">
      <div class="masthead-lead">
        <h1 id="pageTitle"></h1>
        <p class="sub hidden" id="pageSub"></p>
      </div>
      <button class="cta" id="btnPrimary" data-act="new-customer">+ 新建客户</button>
    </div>
        <div class="badges" id="badges">
          <span class="badge"><svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M9 3h6v5H9zM3 16h6v5H3zM15 16h6v5h-6zM12 8v4M6 16v-4h12v4"/></svg>渠道 <b id="statChannels">—</b></span>
          <span class="badge"><svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M15 21v-2a6 5 0 0 0-12 0v2M9 4a4 4 0 1 0 .01 0M16 5a4 4 0 0 1 0 7M17 15q5 1 4 6"/></svg>客户 <b id="statCustomers">—</b></span>
          <span class="badge"><svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 7q0-2 2-2h5l2 2h7q2 0 2 2v9q0 2-2 2H5q-2 0-2-2zM3 11h18"/></svg>签约项目 <b id="statProjects">—</b></span>
          <span class="badge"><svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3a9 9 0 1 0 9 9M12 3v9h9M16 4l1 1M20 8l-1-1"/></svg>进行中 <b id="statActive">—</b></span>
        </div>
    <nav class="tabs hidden" id="tabs">
      <div class="segments" role="group" aria-label="切换视图">
        <button class="tab" data-act="tab" data-tab="channel">渠道</button>
        <button class="tab" data-act="tab" data-tab="customer">客户</button>
      </div>
      <label class="search"><svg class="glyph" viewBox="0 0 24 24" aria-hidden="true"><path d="M10 3a7 7 0 1 0 .01 0M15 15l6 6"/></svg><input type="search" id="filterCards" aria-label="搜索" placeholder="搜索客户"></label>
    </nav>
    <p id="noMatch" class="hint hidden" role="status">没有匹配的结果</p>
  </header>

  <div class="conn hidden" id="connBar"></div>

  <section id="viewChannels" class="hidden">
    <div class="cust-grid" id="chanGrid"></div>
  </section>

  <section id="viewCustomers" class="hidden">
    <div class="cust-grid" id="custGrid"></div>
  </section>

  <section id="viewProjects" class="hidden">
    <div class="proj-head" id="projHead">
      <span class="h-id">项目ID</span>
      <span class="h-name">项目名称</span>
      <span class="h-unit">交付单元</span>
      <span class="h-status">状态</span>
      <span class="h-note">备注</span>
      <span class="h-ops">操作</span>
    </div>
    <div class="proj-list" id="projList"></div>
  </section>
</div>
<div id="modalRoot"></div>
<div id="toast"></div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
const CRED = (typeof window !== "undefined" && window.__TIMUS_CRED__) || null;
const READY = !!(CRED && CRED.apiBase && CRED.token);
const C = DATA.cards || {};
const APP = C.app_name || "";
const CU = C.customer || {}, PJ = C.project || {}, CH = C.channel || {}, UN = C.unit || {};
const CF = CU.fields || {}, PF = PJ.fields || {}, CHF = CH.fields || {}, UNF = UN.fields || {};
const ST = C.statuses || {};
const CU_STATUS = Array.isArray(ST.customer) ? ST.customer : [];
const PJ_STATUS = Array.isArray(ST.project) ? ST.project : [];
const DEFAULT_PJ_STATUS = (C.defaults && C.defaults.project_status) || PJ_STATUS[0] || "";
const PAGE_SIZE = Number(C.page_size) || 100;
const MAX_PAGES = Math.max(1, Math.ceil((Number(C.max_records) || 1000) / PAGE_SIZE));
const ORPHAN = "__none__";

const PAGE_PATH = "/api/lowcode/normal/dify/app/table/record/page";
const ADD_PATH = "/api/lowcode/normal/dify/app/table/record/add";
const EDIT_PATH = "/api/lowcode/normal/dify/app/table/record/edit";
const DEL_PATH = "/api/lowcode/normal/dify/app/table/record/delete";

const $ = id => document.getElementById(id);
const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

let customers = [], projects = [], channels = [], units = [];
let customerById = new Map(), channelById = new Map();
let projectsByCustomer = new Map(), customersByChannel = new Map();
const state = {tab:"customer", confirmDel:""};
let toastTimer = 0;

function textOf(v){
  if(v == null) return "";
  if(Array.isArray(v)) return v.map(x => (x && typeof x === "object") ? (x.text != null ? x.text : (x.name || "")) : String(x)).join("");
  if(typeof v === "object") return textOf(v.value);
  return String(v);
}
function fieldMap(row){
  const map = {};
  (row.payloadFieldList || []).forEach(f => { if(f && f.name) map[f.name] = f.value; });
  return map;
}
function toast(msg, bad){
  const el = $("toast");
  el.textContent = msg;
  el.className = "show" + (bad ? " bad" : "");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { el.className = ""; }, 2600);
}
function conn(msg, cls){
  const el = $("connBar");
  if(cls === "ok"){ el.textContent = ""; el.className = "conn hidden"; return; }
  el.textContent = msg;
  el.className = "conn " + cls;
}

let PATH_MODE = "";
function netError(message){ const e = new Error(message); e.network = true; return e; }
async function requestOnce(mode, path, payload){
  const url = mode === "relay" ? CRED.relay + path : CRED.apiBase + path;
  let res;
  try{
    res = await fetch(url, {
      method: "POST",
      headers: {"Authorization": "Bearer " + CRED.token, "Content-Type": "application/json", "Accept": "application/json"},
      body: JSON.stringify(payload)
    });
  }catch(err){ throw netError(err.message || "网络不可达"); }
  let data;
  try{ data = await res.json(); }catch(e){ throw new Error("网关返回非 JSON（HTTP " + res.status + "）"); }
  if(!res.ok || data.errorCode) throw new Error(data.errorMessage || data.errorCode || ("HTTP " + res.status));
  return data.data || data;
}
async function apiPost(path, payload){
  const head = PATH_MODE || "direct";
  // 写入断线时服务端可能已提交，只有查询可以换线路重试。
  const query = path.startsWith(PAGE_PATH + "?");
  const modes = [head];
  if(query && CRED.relay) modes.push(head === "relay" ? "direct" : "relay");
  let lastNet = null;
  for(const mode of modes){
    try{ const out = await requestOnce(mode, path, payload); PATH_MODE = mode; return out; }
    catch(err){ if(!err.network) throw err; lastNet = err; }
  }
  if(!query) throw new Error("网络中断，写入结果未知，请刷新核对");
  throw new Error("请求被拦截，请确认 csp_relay.py 已在 127.0.0.1:47831 运行" + (lastNet ? "（" + lastNet.message + "）" : ""));
}

async function pageAll(tableName, names){
  const out = [];
  let token = "", page = 0;
  while(page < MAX_PAGES){
    const query = "?pageNum=" + (page + 1) + "&pageSize=" + PAGE_SIZE + (token ? "&pageToken=" + encodeURIComponent(token) : "");
    const data = await apiPost(PAGE_PATH + query, {
      appName: APP, tableName: tableName,
      record: {payloadFieldList: names.map(name => ({name: name}))}
    });
    const rows = Array.isArray(data.rows) ? data.rows : [];
    rows.forEach(r => out.push(r));
    const total = Number(data.total || 0);
    token = data.pageToken ? String(data.pageToken) : "";
    page++;
    if(!token || !rows.length || (total && out.length >= total)) break;
  }
  return out;
}

function textVal(v){ return [{text: String(v), type: "text"}]; }

async function loadRows(table, fields){
  const names = Object.values(fields).filter(Boolean);
  if(!names.length) return [];
  const rows = await pageAll(table, names);
  const entries = Object.entries(fields);
  return rows.map(row => {
    const values = fieldMap(row);
    const item = {rid: row.id};
    for(const [key, field] of entries) item[key] = textOf(values[field]).trim();
    return item;
  }).filter(item => item.name);
}

const loadCustomers = () => loadRows(CU.table, {
  cid: CF.customer_id, name: CF.customer, contact: CF.contact, channelId: CF.channel_id,
  channel: CF.channel, status: CF.status, note: CF.note
});
const loadProjects = () => loadRows(PJ.table, {
  pid: PF.project_id, name: PF.project, customerId: PF.customer_id, unitId: PF.unit_id,
  unit: PF.unit, status: PF.status, note: PF.note
});
const loadChannels = () => loadRows(CH.table, {
  cid: CHF.channel_id, name: CHF.channel, contact: CHF.contact, note: CHF.note
});
const loadUnits = () => loadRows(UN.table, {uid: UNF.unit_id, name: UNF.unit});

function groupBy(rows, key){
  const groups = new Map();
  for(const row of rows){
    const id = key(row);
    if(!groups.has(id)) groups.set(id, []);
    groups.get(id).push(row);
  }
  return groups;
}

function customerOf(cid){ return customerById.get(cid); }
function projectsOf(cid){ return projectsByCustomer.get(cid) || []; }
function channelName(c){ return c.channel || channelById.get(c.channelId)?.name || ""; }
function channelValue(selId){
  const sel = $(selId);
  const v = sel ? (sel.value || "") : "";
  return v === "__add__" ? "" : v;
}

function updateIndexesAndStats(){
  customerById = new Map(customers.map(c => [c.cid, c]));
  channelById = new Map(channels.map(c => [c.cid, c]));
  customersByChannel = groupBy(customers, c => c.channelId);
  projectsByCustomer = groupBy(projects, p => customerById.has(p.customerId) ? p.customerId : ORPHAN);
  $("statChannels").textContent = channels.length;
  $("statCustomers").textContent = customers.length;
  $("statProjects").textContent = projects.length;
  $("statActive").textContent = projects.filter(p => p.status === "进行中").length;
}

/* 右上角主操作按钮：文案与动作跟随当前视图 */
function setPrimary(label, act, show){
  const btn = $("btnPrimary");
  if(!btn) return;
  if(label) btn.textContent = label;
  if(act) btn.dataset.act = act;
  btn.classList.toggle("hidden", show === false);
}

/* ── 弹框表单 ───────────────────────────────── */
let MODAL_OK = null;

function val(id){ const el = $(id); return el ? (el.value || "") : ""; }

function fField(label, control, req){
  return '<div class="f"><span class="f-label">' + esc(label) + (req ? ' <i>*</i>' : '') + '</span>' +
    control + '</div>';
}
function fInput(id, value, placeholder, disabled){
  return '<input type="text" class="f-in" id="' + id + '" value="' + esc(value || "") +
    '" placeholder="' + esc(placeholder || "") + '" autocomplete="off"' + (disabled ? " disabled" : "") + '>';
}
function fArea(id, value, placeholder){
  return '<textarea class="f-ta" id="' + id + '" rows="2" placeholder="' + esc(placeholder || "") + '">' +
    esc(value || "") + '</textarea>';
}
function fSel(id, list, current, placeholder){
  const opts = ['<option value="">' + esc(placeholder || "请选择") + '</option>'].concat(
    list.map(o => '<option value="' + esc(o.v) + '"' + (o.v === current ? " selected" : "") + '>' +
      esc(o.t) + '</option>'));
  return '<span class="f-sel"><select class="f-in" id="' + id + '">' + opts.join("") + '</select></span>';
}
function fChannelSel(id, currentId){
  return '<span class="f-sel"><select class="f-in" id="' + id + '" data-role="channel" data-prev="' + esc(currentId) + '">' +
      channelOptionsHtml(currentId) + '</select></span>' +
    '<div class="add-channel" id="' + id + 'Box">' +
      '<div class="f" style="margin:0">' + fInput(id + 'Name', "", "渠道名称") + '</div>' +
      '<div class="f" style="margin:0">' + fInput(id + 'Contact', "", "联系人（选填）") + '</div>' +
      '<div class="ac-foot">' +
        '<button class="ghost small" data-act="cancel-channel" data-sel="' + id + '">取消</button>' +
        '<button class="small" data-act="save-channel" data-sel="' + id + '">保存渠道</button>' +
      '</div>' +
    '</div>';
}
const statusOpts = list => list.map(v => ({v: v, t: v}));
const unitOpts = () => units.map(u => ({v: u.uid, t: u.name}));

function openModal(cfg){
  MODAL_OK = cfg.onOk || null;
  $("modalRoot").innerHTML =
    '<div class="mask" id="modalMask">' +
      '<div class="modal" role="dialog" aria-modal="true" aria-label="' + esc(cfg.title) + '">' +
        '<div class="m-head">' +
          '<h2 class="m-title">' + esc(cfg.title) + '</h2>' +
          '<button class="m-x" data-act="modal-close" aria-label="关闭">' +
            '<svg viewBox="0 0 16 16" aria-hidden="true" style="width:14px;height:14px;stroke:currentColor;' +
            'fill:none;stroke-width:1.6;stroke-linecap:round"><path d="M4.2 4.2l7.6 7.6M11.8 4.2l-7.6 7.6"/></svg>' +
          '</button>' +
        '</div>' +
        '<div class="m-body">' + (cfg.body || "") + '</div>' +
        '<div class="m-foot">' +
          '<button class="m-cancel" data-act="modal-close">取消</button>' +
          '<button class="m-ok" data-act="modal-ok">' + esc(cfg.okLabel || "保存") + '</button>' +
        '</div>' +
      '</div>' +
    '</div>';
  document.body.style.overflow = "hidden";
  const first = $("modalRoot").querySelector("input.f-in, textarea.f-ta");
  if(first) setTimeout(() => { first.focus(); if(first.select) first.select(); }, 40);
}
function closeModal(){
  MODAL_OK = null;
  $("modalRoot").innerHTML = "";
  document.body.style.overflow = "";
}
async function runModalOk(){
  const ok = $("modalRoot").querySelector(".m-ok");
  if(!MODAL_OK || !ok || ok.disabled) return;
  ok.disabled = true;
  let keep = false;
  try{ keep = (await MODAL_OK()) === false; }
  catch(err){ toast("提交失败：" + err.message, true); keep = true; }
  finally{ ok.disabled = false; }
  if(!keep && ok.isConnected) closeModal();
}

function openNewCustomer(){
  openModal({
    title: "新建客户",
    okLabel: "创建客户",
    body: fField("客户名称", fInput("newCustName", "", "如：图天贸易"), true) +
      '<div class="f-grid">' +
        fField("联系人", fInput("newCustContact", "", "选填")) +
        fField("状态", fSel("newCustStatus", statusOpts(CU_STATUS), CU_STATUS[0] || "", "请选择状态")) +
      '</div>' +
      fField("渠道", fChannelSel("newCustChannel", "")) +
      (CF.note ? fField("备注", fArea("newCustNote", "", "选填")) : ""),
    onOk: () => addCustomer(val("newCustName"), val("newCustContact"),
      channelValue("newCustChannel"), val("newCustStatus"), val("newCustNote"))
  });
}
function openNewChannel(){
  openModal({
    title: "新建渠道",
    okLabel: "创建渠道",
    body: fField("渠道名称", fInput("newChanName", "", "如：Emoo"), true) +
      (CHF.contact ? fField("联系人", fInput("newChanContact", "", "选填")) : "") +
      (CHF.note ? fField("备注", fArea("newChanNote", "", "选填")) : ""),
    onOk: () => addChannelRecord(val("newChanName"), val("newChanContact"), val("newChanNote"))
  });
}
function openAddProject(cid){
  openModal({
    title: "新增项目",
    okLabel: "添加项目",
    body: fField("项目名称", fInput("addProjName", "", "如：ERP 实施"), true) +
      '<div class="f-grid">' +
        (PF.unit_id ? fField("交付单元", fSel("addProjUnit", unitOpts(), "", "请选择交付单元")) : "") +
        fField("状态", fSel("addProjStatus", statusOpts(PJ_STATUS), DEFAULT_PJ_STATUS, "请选择状态")) +
      '</div>',
    onOk: () => addProject(cid)
  });
}
function openEditCustomer(cid){
  const c = customerOf(cid);
  if(!c) return;
  openModal({
    title: "编辑客户",
    okLabel: "保存",
    body: fField("客户名称", fInput("editCustName", c.name, "客户名称"), true) +
      '<div class="f-grid">' +
        (CF.contact ? fField("联系人", fInput("editCustContact", c.contact, "选填")) : "") +
        (CF.status ? fField("状态", fSel("editCustStatus", statusOpts(CU_STATUS), c.status, "未设置")) : "") +
      '</div>' +
      (CF.channel_id ? fField("渠道", fChannelSel("editCustChannel", c.channelId)) : "") +
      (CF.note ? fField("备注", fArea("editCustNote", c.note, "选填")) : ""),
    onOk: () => saveCustomer(cid)
  });
}
function openEditProject(rid){
  const p = projects.find(x => x.rid === rid);
  if(!p) return;
  openModal({
    title: "编辑项目",
    okLabel: "保存",
    body: fField("项目名称", fInput("editProjName", p.name, "项目名称"), true) +
      '<div class="f-grid">' +
        (PF.unit_id ? fField("交付单元", fSel("editProjUnit", unitOpts(), p.unitId, "请选择交付单元")) : "") +
        (PF.status ? fField("状态", fSel("editProjStatus", statusOpts(PJ_STATUS), p.status, "未设置")) : "") +
      '</div>' +
      (PF.note ? fField("备注", fArea("editProjNote", p.note, "选填")) : ""),
    onOk: () => saveProject(rid)
  });
}

function chanCardHtml(ch){
  const list = customersByChannel.get(ch.cid) || [];
  const preview = list.map(c => c.name).join(" · ");
  const projects = list.reduce((sum, c) => sum + projectsOf(c.cid).length, 0);
  return '<article class="chan-card" data-cid="' + esc(ch.cid) + '">' +
    '<div class="cust-head">' +
      '<span class="chan-mark">' + esc((ch.name || "?").slice(0, 1)) + '</span>' +
      '<h3>' + esc(ch.name) + '</h3>' +
    '</div>' +
    '<p class="cust-meta">' + esc(ch.cid) +
      (ch.contact ? ' · ' + esc(ch.contact) : '') + '</p>' +
    '<p class="cust-meta">' + list.length + ' 个客户 · ' + projects + ' 个项目</p>' +
    (ch.note ? '<p class="chan-names" title="' + esc(ch.note) + '">' + esc(ch.note) + '</p>' : '') +
    '<p class="chan-names">' + (preview ? esc(preview) : "暂无客户") + '</p>' +
  '</article>';
}

function filterCards(){
  const channel = state.tab === "channel";
  const field = $("filterCards");
  const grid = $(channel ? "chanGrid" : "custGrid");
  field.placeholder = channel ? "搜索渠道" : "搜索客户";
  const query = field.value.trim().toLowerCase();
  const cards = grid.querySelectorAll("article");
  let found = false;
  for(const card of cards){
    if(query && !card.searchTerms){
      card.searchTerms = Array.from(card.querySelectorAll("h3,p,.chip"), el => el.textContent.toLowerCase());
    }
    const match = !query || card.searchTerms.some(term => term.includes(query));
    card.classList.toggle("hidden", !match);
    if(match) found = true;
  }
  $("noMatch").classList.toggle("hidden", !cards.length || found);
}
$("filterCards").addEventListener("input", filterCards);

function renderChannels(){
  $("chanGrid").innerHTML = channels.length
    ? channels.map(chanCardHtml).join("")
    : '<p class="hint">还没有合作渠道 · 点右上角「+ 新建渠道」开始</p>';
  setPrimary("+ 新建渠道", "new-channel");
}

function channelOptionsHtml(currentId){
  const opts = ['<option value="">选择渠道</option>'].concat(
    channels.map(c => '<option value="' + esc(c.cid) + '"' + (c.cid === currentId ? " selected" : "") + '>' +
      esc(c.name) + '</option>')
  );
  opts.push('<option value="__add__">+ 添加渠道…</option>');
  return opts.join("");
}

function cardHtml(c, orphan){
  const cid = orphan ? ORPHAN : c.cid;
  const list = projectsOf(cid);
  const count = list.length;
  const active = orphan ? 0 : list.filter(p => p.status === "进行中").length;
  const preview = list.map(p => p.name).join(" · ");
  const channel = orphan ? "" : channelName(c);
  return '<article class="cust-card' + (orphan ? " orphan" : "") + '" data-cid="' + esc(cid) + '" tabindex="0">' +
    '<div class="cust-head">' +
      '<h3>' + esc(c.name) + '</h3>' +
      '<span class="chip" data-v="' + esc(c.status) + '">' + (c.status ? esc(c.status) : "未设置") + '</span>' +
    '</div>' +
    '<p class="cust-meta">' + esc(orphan ? "归属缺失" : c.cid) +
      (c.contact ? ' · ' + esc(c.contact) : '') +
      (channel ? ' · ' + esc(channel) : '') + '</p>' +
    '<p class="cust-meta">' + count + ' 个项目' + (active ? ' · 进行中 ' + active : '') + '</p>' +
    (c.note && !orphan ? '<p class="cust-names" title="' + esc(c.note) + '">' + esc(c.note) + '</p>' : '') +
    '<p class="cust-names">' + (preview ? esc(preview) : "暂无项目") + '</p>' +
    '<div class="cust-foot">' +
      (orphan ? '' :
        '<span class="cust-ops">' +
          '<button class="icon-btn" data-act="edit-cust" data-cid="' + esc(cid) + '">' +
            '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M11.5 2.5l2 2-8 8H3.5v-2l8-8z"/></svg>编辑' +
          '</button>' +
          '<button class="icon-btn" data-act="sign-cust" data-cid="' + esc(cid) + '">' +
            '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M8 3v10M3 8h10"/></svg>签约' +
          '</button>' +
        '</span>') +
    '</div>' +
  '</article>';
}

function renderCustomers(){
  setPrimary("+ 新建客户", "new-customer");
  const parts = customers.map(c => cardHtml(c, false));
  if(projectsOf(ORPHAN).length) parts.push(cardHtml({name:"未归属客户"}, true));
  $("custGrid").innerHTML = parts.length ? parts.join("") : '<p class="hint">还没有客户 · 点右上角「+ 新建客户」开始</p>';
}

function projRowHtml(p){
  const delConfirm = state.confirmDel === p.rid;
  return '<div class="proj-row" data-rid="' + esc(p.rid) + '">' +
    '<span class="p-id">' + esc(p.pid || "—") + '</span>' +
    '<span class="p-name">' + esc(p.name) + '</span>' +
    '<span class="p-unit">' + (p.unit ? esc(p.unit) : '<span style="color:var(--hint)">未分配</span>') + '</span>' +
    '<span class="chip" data-v="' + esc(p.status) + '">' + (p.status ? esc(p.status) : "未设置") + '</span>' +
    '<span class="p-note" title="' + esc(p.note) + '">' + esc(p.note) + '</span>' +
    '<span class="row-ops">' +
      '<button class="ghost small" data-act="edit" data-rid="' + esc(p.rid) + '">编辑</button>' +
      '<button class="ghost small danger' + (delConfirm ? " confirming" : "") + '" data-act="del-proj" data-rid="' + esc(p.rid) + '">' +
        (delConfirm ? "确认" : "删除") + '</button>' +
    '</span>' +
  '</div>';
}

function currentCid(){
  return new URLSearchParams(location.hash.slice(1)).get("customer") || "";
}

function renderProjects(){
  const cid = currentCid();
  const isOrphan = cid === ORPHAN;
  const pool = projectsOf(cid);
  $("projList").innerHTML = pool.length ? pool.map(projRowHtml).join("") : '<div class="empty">该客户还没有项目</div>';
  $("projHead").classList.toggle("hidden", !pool.length);
  setPrimary("+ 新增项目", "add-project", !isOrphan);
}

function route(){
  const cid = currentCid();
  const isOrphan = cid === ORPHAN;
  const showProjects = !!cid && (isOrphan || !!customerOf(cid));
  const tab = state.tab === "channel" ? "channel" : "customer";
  const showChannels = !showProjects && tab === "channel";
  const showCustomers = !showProjects && tab === "customer";

  $("viewChannels").classList.toggle("hidden", !showChannels);
  $("viewCustomers").classList.toggle("hidden", !showCustomers);
  $("viewProjects").classList.toggle("hidden", !showProjects);
  $("btnBack").classList.toggle("hidden", !showProjects);
  $("badges").classList.toggle("hidden", showProjects);
  $("tabs").classList.toggle("hidden", showProjects);
  $("noMatch").classList.add("hidden");
  const search = $("filterCards");
  if(search.dataset.tab !== tab) search.value = "";
  search.dataset.tab = tab;

  const titleEl = $("pageTitle"), subEl = $("pageSub");
  if(showProjects){
    const c = isOrphan ? null : customerOf(cid);
    titleEl.textContent = isOrphan ? "未归属客户" : (c ? c.name : "—");
    const parts = [];
    if(c){
      if(c.cid) parts.push(c.cid);
      if(c.status) parts.push(c.status);
      if(c.contact) parts.push("联系人 " + c.contact);
      const ch = channelName(c);
      if(ch) parts.push("渠道 " + ch);
    }
    subEl.textContent = parts.join(" · ");
    subEl.classList.toggle("hidden", !subEl.textContent.trim());
    renderProjects();
    return;
  }

  titleEl.textContent = DATA.title || "渠道与客户";
  subEl.textContent = DATA.subtitle || "";
  subEl.classList.toggle("hidden", !subEl.textContent.trim());
  document.querySelectorAll(".tab").forEach(el => {
    el.classList.toggle("active", el.dataset.tab === tab);
    el.setAttribute("aria-pressed", String(el.dataset.tab === tab));
  });
  if(showChannels){ renderChannels(); } else { renderCustomers(); }
  filterCards();
}

async function reload(table){
  if(!READY){
    conn("只读 · 未找到 timus-cred.js", "warn");
    $("custGrid").innerHTML = '<p class="hint">缺少凭证文件，页面只读。<br>请让助手在页面同目录生成 timus-cred.js。</p>';
    return;
  }
  conn("加载中…", "");
  try{
    if(table === CU) customers = await loadCustomers();
    else if(table === PJ) projects = await loadProjects();
    else if(table === CH) channels = await loadChannels();
    else [customers, projects, channels, units] = await Promise.all([
      loadCustomers(), loadProjects(), loadChannels(), loadUnits()
    ]);
    conn("", "ok");
  }catch(err){
    const message = (table ? "已写入，刷新失败：" : "加载失败：") + err.message;
    conn(message, "err");
    toast(message, true);
    return;
  }
  updateIndexesAndStats();
  route();
}

async function submit(path, table, record, message){
  await apiPost(path, {appName: APP, tableName: table.table, record});
  toast(message);
  await reload(table);
  return true;
}

async function addCustomer(name, contact, channelId, status, note){
  const value = (name || "").trim();
  if(!value){ toast("客户名称不能为空", true); return false; }
  const sel = $("newCustChannel");
  if(sel && sel.value === "__add__"){ toast("请先保存新渠道，或在下拉里选择已有渠道", true); return false; }
  if(customers.some(c => c.name === value)){ toast("已存在同名客户", true); return false; }
  if(channelId && !CF.channel_id){ toast("语义包未声明渠道 ID 字段", true); return false; }
  const list = [{name: CF.customer, value: textVal(value)}];
  if(contact.trim() && CF.contact) list.push({name: CF.contact, value: textVal(contact.trim())});
  if(channelId && CF.channel_id) list.push({name: CF.channel_id, value: textVal(channelId)});
  if(status && CF.status) list.push({name: CF.status, value: status});
  if(note && note.trim() && CF.note) list.push({name: CF.note, value: textVal(note.trim())});
  return submit(ADD_PATH, CU, {payloadFieldList: list}, "已创建客户 · " + value);
}

async function saveCustomer(cid){
  const c = customerOf(cid);
  if(!c) return false;
  if(val("editCustChannel") === "__add__"){ toast("请先保存或取消新渠道"); return false; }
  const name = val("editCustName").trim();
  if(!name){ toast("客户名称不能为空", true); return false; }
  if(customers.some(x => x.name === name && x.cid !== cid)){ toast("已存在同名客户", true); return false; }
  const contact = val("editCustContact").trim();
  const channelId = channelValue("editCustChannel");
  const status = val("editCustStatus");
  const note = CF.note ? val("editCustNote").trim() : "";
  const patch = [];
  if(name !== c.name) patch.push({name: CF.customer, value: textVal(name)});
  if(CF.contact && contact !== c.contact) patch.push({name: CF.contact, value: textVal(contact)});
  if(CF.channel_id && channelId !== c.channelId) patch.push({name: CF.channel_id, value: textVal(channelId)});
  if(CF.status && status !== c.status) patch.push({name: CF.status, value: status});
  if(CF.note && note !== c.note) patch.push({name: CF.note, value: textVal(note)});
  if(!patch.length){ toast("没有改动"); return true; }
  return submit(EDIT_PATH, CU, {id: c.rid, payloadFieldList: patch}, "已保存");
}

async function addChannelRecord(name, contact, note){
  const value = (name || "").trim();
  if(!value){ toast("渠道名称不能为空", true); return false; }
  if(channels.some(c => c.name === value)){ toast("已存在同名渠道", true); return false; }
  const list = [{name: CHF.channel, value: textVal(value)}];
  if(contact && contact.trim() && CHF.contact){
    list.push({name: CHF.contact, value: textVal(contact.trim())});
  }
  if(note && note.trim() && CHF.note){
    list.push({name: CHF.note, value: textVal(note.trim())});
  }
  return submit(ADD_PATH, CH, {payloadFieldList: list}, "已创建渠道 · " + value);
}

function toggleChannelBox(selId, on){
  const box = $(selId + "Box");
  if(!box) return;
  box.classList.toggle("on", !!on);
  const sel = $(selId);
  const wrap = sel && sel.closest ? sel.closest(".f-sel") : null;
  if(wrap) wrap.classList.toggle("on", !!on);
  if(on){
    const input = $(selId + "Name");
    if(input){ input.value = ""; input.focus(); }
  }
}

async function addChannel(selId){
  const sel = $(selId);
  if(!sel) return;
  if(sel.disabled) return;
  const name = val(selId + "Name").trim();
  sel.disabled = true;
  try{
    if(!await addChannelRecord(name, val(selId + "Contact"), val(selId + "Note"))) return;
    const created = channels.find(c => c.name === name);
    if(!created || sel !== $(selId)) return;
    sel.innerHTML = channelOptionsHtml(created.cid);
    sel.dataset.prev = created.cid;
    toggleChannelBox(selId, false);
  }catch(err){ toast("添加渠道失败：" + err.message, true); }
  finally{ sel.disabled = false; }
}

async function addProject(cid){
  const isOrphan = cid === ORPHAN;
  if(isOrphan){ toast("请先补齐客户归属", true); return false; }
  const name = val("addProjName").trim();
  if(!name){ toast("项目名称不能为空", true); return false; }
  if(projectsOf(cid).some(p => p.name === name)){ toast("该客户下已存在同名项目", true); return false; }
  const unitId = val("addProjUnit");
  const status = val("addProjStatus");
  const list = [{name: PF.customer_id, value: textVal(cid)}, {name: PF.project, value: textVal(name)}];
  if(unitId && PF.unit_id) list.push({name: PF.unit_id, value: textVal(unitId)});
  const statusValue = status || DEFAULT_PJ_STATUS;
  if(statusValue && PF.status) list.push({name: PF.status, value: statusValue});
  return submit(ADD_PATH, PJ, {payloadFieldList: list}, "已添加项目 · " + name);
}

async function saveProject(rid){
  const p = projects.find(x => x.rid === rid);
  if(!p) return false;
  const name = val("editProjName").trim();
  if(!name){ toast("项目名称不能为空", true); return false; }
  const unitId = PF.unit_id ? val("editProjUnit") : "";
  const status = PF.status ? val("editProjStatus") : "";
  const note = PF.note ? val("editProjNote").trim() : "";
  const patch = [];
  if(name !== p.name) patch.push({name: PF.project, value: textVal(name)});
  if(PF.unit_id && unitId !== p.unitId) patch.push({name: PF.unit_id, value: textVal(unitId)});
  if(PF.status && status !== p.status) patch.push({name: PF.status, value: status});
  if(PF.note && note !== p.note) patch.push({name: PF.note, value: textVal(note)});
  if(!patch.length){ toast("没有改动"); return true; }
  return submit(EDIT_PATH, PJ, {id: rid, payloadFieldList: patch}, "已保存");
}

async function delProject(rid){
  const p = projects.find(x => x.rid === rid);
  if(!p) return;
  const node = document.querySelector('.proj-row[data-rid="' + CSS.escape(rid) + '"]');
  if(node?.classList.contains("saving")) return;
  if(node) node.classList.add("saving");
  try{
    state.confirmDel = "";
    await submit(DEL_PATH, PJ, {id: rid}, "已删除项目 · " + p.name);
  }catch(err){
    renderProjects();
    toast("删除失败：" + err.message, true);
  }
}

document.addEventListener("click", ev => {
  if(ev.target.id === "modalMask"){ return closeModal(); }
  const card = ev.target.closest(".cust-card");
  const btn = ev.target.closest("[data-act]");
  if(btn){
    const act = btn.dataset.act;
    const cid = btn.dataset.cid || "";
    const rid = btn.dataset.rid || "";
    ev.stopPropagation();
    if(act === "modal-close"){ return closeModal(); }
    if(act === "modal-ok"){ return runModalOk(); }
    if(act === "tab"){
      state.tab = btn.dataset.tab === "channel" ? "channel" : "customer";
      return route();
    }
    if(act === "new-channel"){ return openNewChannel(); }
    if(act === "new-customer"){ return openNewCustomer(); }
    if(act === "save-channel"){ return addChannel(btn.dataset.sel || ""); }
    if(act === "cancel-channel"){
      const selId = btn.dataset.sel || "";
      toggleChannelBox(selId, false);
      const sel = $(selId);
      if(sel){ sel.value = sel.dataset.prev || ""; }
      return;
    }
    if(act === "edit-cust"){ return openEditCustomer(cid); }
    if(act === "sign-cust"){
      location.hash = "#customer=" + encodeURIComponent(cid);
      return openAddProject(cid);
    }
    if(act === "back"){
      state.tab = "customer";
      location.hash = "";
      return;
    }
    if(act === "add-project"){ return openAddProject(currentCid()); }
    if(act === "edit"){ return openEditProject(rid); }
    if(act === "del-proj"){
      if(state.confirmDel === rid){ return delProject(rid); }
      state.confirmDel = rid; renderProjects();
      setTimeout(() => { if(state.confirmDel === rid){ state.confirmDel = ""; renderProjects(); } }, 4000);
      return;
    }
    return;
  }
  if(card && !ev.target.closest("button,input,select")){
    location.hash = "#customer=" + encodeURIComponent(card.dataset.cid);
  }
});

document.addEventListener("keydown", ev => {
  if(ev.key === "Escape"){
    if(MODAL_OK !== null || $("modalRoot").innerHTML){ return closeModal(); }
    return;
  }
  if(ev.key === "Enter"){
    const t = ev.target;
    if(!t) return;
    if(t.tagName === "TEXTAREA") return;
    if(/Name$|Contact$|Note$/.test(t.id || "") && t.closest(".add-channel")){
      ev.preventDefault();
      const sel = t.closest(".add-channel").id.replace(/Box$/, "");
      return addChannel(sel);
    }
    if(t.closest && t.closest(".modal")){
      ev.preventDefault();
      return runModalOk();
    }
  }
  if(ev.key === " " && ev.target.classList && ev.target.classList.contains("cust-card")){
    ev.preventDefault();
    location.hash = "#customer=" + encodeURIComponent(ev.target.dataset.cid);
  }
});

window.addEventListener("hashchange", route);

document.addEventListener("change", ev => {
  const sel = ev.target;
  if(!sel || sel.tagName !== "SELECT" || !sel.dataset || sel.dataset.role !== "channel") return;
  const selId = sel.id;
  if(sel.value === "__add__"){
    toggleChannelBox(selId, true);
  }else{
    sel.dataset.prev = sel.value;
    toggleChannelBox(selId, false);
  }
});

reload();
</script>
</body>
</html>
