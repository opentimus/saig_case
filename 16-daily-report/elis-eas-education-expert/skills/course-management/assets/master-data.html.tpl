<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>__JANY_THEME__</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1 id="pageTitle"></h1>
      <p class="summary"><span id="listSummary"></span></p>
    </div>
    <div class="acts"><button type="button" class="primary" id="btnCreate">+ 新建</button></div>
  </header>
  <nav class="nav">
    <a href="class.html" data-nav="class">班级</a>
    <a href="teacher.html" data-nav="teacher">教师</a>
    <a href="student.html" data-nav="student">学生</a>
    <a href="course.html" data-nav="course">课程</a>
  </nav>
  <div class="msg hidden" id="credBar"></div>
  <div class="msg hidden" id="msgBar"></div>
  <div class="list" id="grid" data-acts="top"></div>
</div>

<div class="mask hidden" id="modalMask">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
    <h2 id="modalTitle"></h2>
    <div class="form-grid" id="formFields"></div>
    <div class="modal-foot">
      <button class="cancel" id="btnClose" type="button">取消</button>
      <button class="primary" id="btnSave">保存</button>
    </div>
  </div>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
__API_JS__
const CFG = DATA.submit || {};
const F = CFG.fields || {};
const REL = CFG.related || {};
const KIND = DATA.kind || "";
const OPTION_DEFS = CFG.option_defs || {};
const $ = id => document.getElementById(id);
let rows = [];
let stats = {};
let statsFailed = false;
let options = {};
let optionsLoaded = false;   // 下拉选项是参考数据，一次加载即可，写入后不重复拉取
let editing = null;

function dayText(value){
  // CreatedTime 返回毫秒时间戳，DateTime 返回 "YYYY-MM-DD HH:mm:ss"：两种都要挽成日期
  if(value == null || value === "") return "—";
  const ms = typeof value === "number" ? value : (/^\d{10,13}$/.test(cellText(value)) ? Number(cellText(value)) : NaN);
  if(Number.isFinite(ms) && ms > 0){
    const d = new Date(ms < 1e12 ? ms * 1000 : ms);
    if(!Number.isNaN(d.getTime())){
      const p = n => String(n).padStart(2, "0");
      return d.getFullYear() + "-" + p(d.getMonth() + 1) + "-" + p(d.getDate());
    }
  }
  const text = cellText(value);
  return text ? text.slice(0, 10) : "—";
}
const readFields = fieldReader(F);
function showMsg(text, ok){
  const bar = $("msgBar");
  bar.textContent = text;
  bar.className = "msg" + (ok === undefined ? "" : (ok ? " ok" : " err"));
  bar.classList.remove("hidden");
}
function baseBody(){ return {appName: CFG.app_name, tableName: CFG.table_name}; }
function sleep(ms){ return new Promise(done => setTimeout(done, ms)); }
function textField(name, value){ return {name, value: [{text: String(value ?? ""), type: "text"}]}; }
function selectField(name, value){ return {name, value: String(value ?? "")}; }
function numberField(name, value){ return {name, value: Number(value)}; }

async function queryTable(tableKey, keys){
  const cfg = REL[tableKey];
  if(!cfg || !cfg.table_name) return [];
  const map = cfg.fields || {};
  const payloadFieldList = keys.filter(k => map[k]).map(k => ({name: map[k]}));
  if(!payloadFieldList.length) return [];
  const record = {conjunction: "AND", queryFieldList: [], payloadFieldList};
  const out = await apiPost(PAGE_PATH, {
    appName: CFG.app_name, tableName: cfg.table_name, record
  });
  const list = pageRows(out);
  return list.map(fieldReader(map));
}

/* 删除前实时核对关联条数：不用页面缓存的统计，避免数据过期误删 */
async function countRelated(tableKey, fieldKey, value){
  const cfg = REL[tableKey];
  if(!cfg || !cfg.table_name || !(cfg.fields || {})[fieldKey]) return null;
  const out = await apiPost(PAGE_PATH, {
    appName: CFG.app_name, tableName: cfg.table_name,
    record: {
      conjunction: "AND",
      queryFieldList: [{name: cfg.fields[fieldKey], operator: "eq", value: value}],
      payloadFieldList: [{name: cfg.fields[fieldKey]}]
    }
  });
  const list = pageRows(out);
  const total = Number((out.data ?? out).total);
  return Number.isFinite(total) ? total : list.length;
}

async function loadOptions(){
  const out = {};
  await Promise.all(Object.keys(OPTION_DEFS).map(async def => {
    const spec = OPTION_DEFS[def] || {};
    if(spec.static){
      // 静态枚举统一成 {value,label}，否则下拉会渲染出空选项
      out[def] = spec.static.map(v => ({value: v, label: v}));
      return;
    }
    try{
      const list = await queryTable(spec.table, [spec.value, spec.label]);
      out[def] = list.map(x => ({
        value: cellText(x[spec.value]),
        label: cellText(x[spec.label]) || cellText(x[spec.value])
      })).filter(x => x.value).sort((a, b) => a.label.localeCompare(b.label, "zh"));
    }catch(err){
      out[def] = [];
      $("credBar").innerHTML = '<span class="err">' + esc(spec.label || def) + '选项加载失败：' + esc(err.message) + '</span>';
      $("credBar").classList.remove("hidden");
    }
  }));
  options = out;
}

async function loadStats(){
  stats = {};
  statsFailed = false;
  if(KIND === "class"){
    const [students, courses] = await Promise.all([
      queryTable("student", ["class_id"]),
      queryTable("course", ["class_id"])
    ]);
    students.forEach(s => {
      const id = cellText(s.class_id);
      if(!id) return;
      const hit = stats[id] || (stats[id] = {students: 0, courses: 0});
      hit.students += 1;
    });
    courses.forEach(c => {
      const id = cellText(c.class_id);
      if(!id) return;
      const hit = stats[id] || (stats[id] = {students: 0, courses: 0});
      hit.courses += 1;
    });
  }else if(KIND === "teacher"){
    const courses = await queryTable("course", ["teacher_id"]);
    courses.forEach(c => {
      const id = cellText(c.teacher_id);
      if(!id) return;
      const hit = stats[id] || (stats[id] = {courses: 0});
      hit.courses += 1;
    });
  }else if(KIND === "student"){
    const list = await queryTable("enrollment", ["student_id", "score"]);
    list.forEach(e => {
      const id = cellText(e.student_id);
      if(!id) return;
      const hit = stats[id] || (stats[id] = {count: 0, sum: 0, scored: 0});
      hit.count += 1;
      const raw = cellText(e.score);
      if(raw){
        const num = Number(raw);
        if(Number.isFinite(num)){ hit.sum += num; hit.scored += 1; }
      }
    });
  }
}

async function loadAll(silent){
  if(!READY){
    $("credBar").innerHTML = '<span class="err">无法连接平台，增删改已禁用。</span>';
    $("credBar").classList.remove("hidden");
    $("btnCreate").disabled = true;
    return;
  }
  $("listSummary").textContent = "加载中…";
  if(!silent) renderSkeleton();
  // 关联统计与主列表互不依赖：并行发出；选项是静态参考数据，只在首次进页面加载一次
  const optionsJob = optionsLoaded ? null : loadOptions();
  const statsJob = loadStats().catch(err => {
    // 统计失败不影响主列表：仍渲染记录，摘要里标注统计不可用
    stats = {};
    statsFailed = true;
    console.warn("关联统计失败", err);
  });
  try{
    const out = await apiPost(PAGE_PATH, Object.assign(baseBody(), {
      record: {conjunction: "AND", queryFieldList: [], payloadFieldList: Object.keys(F).map(k => ({name: F[k]}))}
    }));
    const list = pageRows(out);
    rows = list.map(raw => ({id: raw.id || "", fields: readFields(raw)}));
    await Promise.all([optionsJob, statsJob]);
    optionsLoaded = true;
    renderRows();
    if(!silent) $("msgBar").classList.add("hidden");
  }catch(err){
    if(!silent) $("grid").innerHTML = '<div class="empty">查询失败，请稍后重试。</div>';
    showMsg("查询失败：" + err.message, false);
    $("listSummary").textContent = "查询失败";
  }
}

/* 加载态：与卡片同尺寸的骨架，避免空白与跳版 */
function renderSkeleton(count){
  const n = count || 4;
  let html = "";
  for(let i = 0; i < n; i++){
    html += '<div class="skeleton" aria-hidden="true">' +
      '<div class="sk sk-title"></div>' +
      '<div class="sk sk-line"></div>' +
      '<div class="sk sk-line sk-short"></div>' +
      '<div class="sk sk-line sk-mid"></div>' +
    '</div>';
  }
  $("grid").innerHTML = html;
}

function totalOf(pick){
  return rows.reduce((acc, r) => {
    const s = stats[cellText(r.fields[CFG.code_field])] || {};
    return acc + (Number(pick(s)) || 0);
  }, 0);
}
/* 卡片按钮图标：与课程页同款 */
const ICON = {
  edit: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="m14 6 4 4"/></svg>',
  trash: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/></svg>'
};

function renderRows(){
  const items = [[CFG.label || "记录", rows.length]];
  if(KIND === "class"){
    const students = totalOf(s => s.students), courses = totalOf(s => s.courses);
    if(students) items.push(["学生", students]);
    if(courses) items.push(["课程", courses]);
  }else if(KIND === "teacher"){
    const courses = totalOf(s => s.courses);
    if(courses) items.push(["任课", courses]);
  }else if(KIND === "student"){
    const count = totalOf(s => s.count);
    if(count) items.push(["选课", count]);
    const scored = totalOf(s => s.scored), sum = totalOf(s => s.sum);
    if(scored) items.push(["平均", (sum / scored).toFixed(1)]);
  }
  if(statsFailed) items.push(["统计", "暂不可用"]);
  $("listSummary").innerHTML = rows.length
    ? items.map(([k, v]) => '<span class="badge">' + esc(k) + ' <b>' + esc(v) + '</b></span>').join("")
    : "";
  navActive();
  if(!rows.length){
    $("grid").innerHTML = '<div class="empty">暂无记录。</div>';
    return;
  }
  $("grid").innerHTML = rows.map((r, i) => {
    const f = r.fields;
    const code = cellText(f[CFG.code_field]);
    const name = cellText(f[CFG.name_field]) || "（未命名）";
    const meta = [];
    if(KIND === "class"){
      const s = stats[code] || {};
      meta.push("学生 " + (s.students || 0) + " 人", "课程 " + (s.courses || 0) + " 门");
    }else if(KIND === "teacher"){
      const s = stats[code] || {};
      meta.push("任课 " + (s.courses || 0) + " 门");
    }else if(KIND === "student"){
      const s = stats[code] || {};
      meta.push("选课 " + (s.count || 0) + " 门");
      const className = cellText(f.class);
      if(className) meta.push(className);
    }
    if(CFG.created_field){
      const created = dayText(f[CFG.created_field]);
      if(created !== "—") meta.push("创建 " + created);
    }
    // 学生卡片把性别做成右上角胶囊（复用 .st 定位与配色）
    let tag = "";
    if(KIND === "student"){
      const gender = cellText(f.gender);
      if(gender) tag = '<span class="st st-gender-' + (gender === "女" ? "f" : "m") + '">' + esc(gender) + '</span>';
    }
    return '<div class="row">' + tag + '<div class="row-main">' +
      '<div class="name">' + esc(name) + (code ? '<span class="code">' + esc(code) + '</span>' : '') + '</div>' +
      (meta.length ? '<div class="meta">' + meta.map(t =>
        '<span' + (/ 0 (人|门)$/.test(t) ? ' class="zero"' : '') + '>' + esc(t) + '</span>').join("") + '</div>' : '') +
      '<div class="row-acts"><button class="main" data-edit="' + i + '">' + ICON.edit + '编辑</button>' +
      '<button class="del" data-del="' + i + '">' + ICON.trash + '删除</button></div></div>' + '</div>';
  }).join("");
}

function navActive(){
  document.querySelectorAll(".nav a").forEach(a => {
    a.classList.toggle("active", a.dataset.nav === KIND);
  });
}

function openForm(index){
  if(index !== undefined && index !== null && !rows[index]) return;   // 索引失效（列表已刷新）
  editing = (index === undefined || index === null) ? null : index;
  const f = editing !== null ? (rows[editing] && rows[editing].fields) || {} : {};
  $("modalTitle").textContent = editing !== null ? "编辑记录" : "新建记录";
  $("formFields").innerHTML = (CFG.form || []).map(item => {
    const value = cellText(f[item.key]);
    const id = "f_" + item.key;
    if(item.type === "select"){
      const source = item.source || item.key;
      const list = options[source] || [];
      const chosen = value && !list.some(o => o.value === value)
        ? [{value, label: value}] : [];
      const all = chosen.concat(list);
      return '<div class="field"><label>' + esc(item.label) + '</label><select id="' + id + '">' +
        '<option value="">请选择' + esc(item.label) + '</option>' +
        all.map(o => '<option value="' + esc(o.value) + '"' + (o.value === value ? ' selected' : '') + '>' + esc(o.label) + '</option>').join("") +
        '</select></div>';
    }
    return '<div class="field"><label>' + esc(item.label) + '</label><input type="text" id="' + id +
      '" value="' + esc(value) + '" placeholder="' + esc(item.placeholder || "") + '"></div>';
  }).join("");
  $("btnSave").textContent = editing !== null ? "保存修改" : "创建";
  $("modalMask").classList.remove("hidden");
  document.body.style.overflow = "hidden";
}
function formOpen(){ return !$("modalMask").classList.contains("hidden"); }
function closeForm(){
  if(!formOpen()) return;
  $("modalMask").classList.add("hidden");
  document.body.style.overflow = "";
  editing = null;
}
function validateForm(){
  const errors = [];
  for(const item of (CFG.form || [])){
    const value = $("f_" + item.key).value.trim();
    if(item.required && !value) errors.push(item.label + "不能为空");
    if(/[#"']/.test(value)) errors.push(item.label + "含禁用字符 # 或引号");
  }
  return errors;
}
function buildFields(){
  const out = [];
  for(const item of (CFG.form || [])){
    const raw = $("f_" + item.key).value.trim();
    if(item.type === "number"){
      if(raw === "") continue;              // 空值不提交，避免被写成 0
      out.push(numberField(F[item.key], raw));
      continue;
    }
    if(item.type === "select"){
      // 关联 ID 字段平台侧是 Text，须按文本格式提交；只有 SingleSelect 才传纯字符串
      out.push(item.as === "text" ? textField(F[item.key], raw) : selectField(F[item.key], raw));
      continue;
    }
    out.push(textField(F[item.key], raw));
  }
  return out;
}

$("btnSave").onclick = async () => {
  const errors = validateForm();
  if(errors.length){ alert(errors.join("\n")); return; }
  if(!READY){ alert("未找到 timus-cred.js，无法写入。"); return; }
  const fields = buildFields();
  const isCreate = editing === null;
  const targetId = editing !== null ? rows[editing].id : null;
  const targetName = $("f_" + CFG.name_field).value.trim();
  $("btnSave").disabled = true;
  try{
    let message;
    if(editing !== null){
      if(!targetId) throw new Error("该记录缺少记录 ID，无法编辑");
      await apiPost(EDIT_PATH, Object.assign(baseBody(), {record: {id: targetId, payloadFieldList: fields}}));
      message = "记录已更新（记录 ID " + targetId + "）";
    }else{
      const out = await apiPost(ADD_PATH, Object.assign(baseBody(), {record: {payloadFieldList: fields}}));
      const rid = (typeof out === "string" ? out : "") || out?.id || out?.recordId || (out?.idList && out.idList[0]) || "-";
      message = "记录已创建（记录 ID " + rid + "）";
    }
    closeForm();
    let fresh = false;
    for(let i = 0; i < 5; i++){
      await loadAll(true);
      if(rows.some(r => cellText(r.fields[CFG.name_field]) === targetName)){ fresh = true; break; }
      await sleep(800);
    }
    showMsg(message + (fresh ? "" : "（平台列表同步稍慢，稍后自动显示）"), true);
  }catch(err){
    showMsg("写入失败：" + err.message, false);
  }finally{
    $("btnSave").disabled = false;
  }
};

$("grid").addEventListener("click", async event => {
  const edit = event.target.closest("button[data-edit]");
  if(edit){ openForm(+edit.dataset.edit); return; }
  const del = event.target.closest("button[data-del]");
  if(!del) return;
  const i = +del.dataset.del;
  const r = rows[i];
  if(!r) return;                              // 列表已刷新时索引可能失效
  const code = cellText(r.fields[CFG.code_field]);
  const name = cellText(r.fields[CFG.name_field]) || code;
  const s = stats[code] || {};
  let warning = "";
  const blocks = [];
  for(const check of (CFG.delete_checks || [])){
    let count = null;
    if(code && check.table && check.field){
      try{ count = await countRelated(check.table, check.field, code); }
      catch(err){ count = null; }             // 实时核对失败时退回缓存统计
    }
    if(count === null) count = check.key === "courses" ? (s.courses || 0) : (s.students || 0);
    if(count > 0){
      if(check.mode === "block"){ blocks.push("关联 " + count + " 条" + check.label); continue; }
      warning += "该" + CFG.label + "仍关联 " + count + " 条" + check.label + "，删除后关联将失效；";
    }
  }
  if(blocks.length){
    alert("无法删除：该" + CFG.label + "仍有" + blocks.join("、") + "，请先处理后再删除。");
    return;
  }
  if(KIND === "student"){
    warning += "选课记录会保留，但其中的学生信息可能显示为空；";
  }
  const tip = warning ? "\n注意：" + warning : "";
  if(!confirm("确认删除" + CFG.label + "「" + name + "」？此操作不可撤销。" + tip)) return;
  if(!r.id){ alert("该记录缺少记录 ID，无法删除"); return; }
  try{
    await apiPost(DELETE_PATH, Object.assign(baseBody(), {record: {id: r.id}}));
    let fresh = false;
    for(let k = 0; k < 5; k++){
      await loadAll(true);
      if(!rows.some(x => x.id === r.id)){ fresh = true; break; }
      await sleep(800);
    }
    showMsg("已删除（记录 ID " + r.id + "）" + (fresh ? "" : "（平台列表同步稍慢，稍后自动显示）"), true);
  }catch(err){ showMsg("删除失败：" + err.message, false); }
});

$("btnCreate").onclick = () => openForm();
$("btnClose").onclick = closeForm;
let maskDownOnSelf = false;
$("modalMask").addEventListener("pointerdown", e => { maskDownOnSelf = (e.target === $("modalMask")); });
$("modalMask").addEventListener("click", e => { if(e.target === $("modalMask") && maskDownOnSelf) closeForm(); });
document.addEventListener("keydown", e => { if(e.key === "Escape" && formOpen()){ e.preventDefault(); closeForm(); } });

async function init(){
  $("pageTitle").textContent = DATA.title || "管理";
  $("btnCreate").textContent = "+ 新建" + (CFG.label || "记录");
  navActive();
  await loadAll();
}
init();
</script>
</body>
</html>
