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
    <div class="acts">
      <button type="button" class="primary" id="btnCreate">+ 新建课程</button>
    </div>
  </header>
  <nav class="nav">
    <a href="class.html" data-nav="class">班级</a>
    <a href="teacher.html" data-nav="teacher">教师</a>
    <a href="student.html" data-nav="student">学生</a>
    <a href="course.html" data-nav="course">课程</a>
  </nav>
  <div class="msg hidden" id="credBar"></div>
  <div class="msg hidden" id="msgBar"></div>
  <div class="list" id="courseGrid"></div>
</div>

<div class="mask hidden" id="modalMask">
  <div class="modal" role="dialog" aria-modal="true" aria-labelledby="modalTitle">
    <h2 id="modalTitle">创建课程</h2>
    <ol class="course-steps" aria-label="填写进度">
      <li id="basicStep" aria-current="step">1 · 基本信息</li>
      <li id="planStep">2 · 教学安排</li>
    </ol>
    <div class="form-grid" id="basicFields">
      <div class="field full"><label for="f_course_name">课程名称 *</label><input type="text" id="f_course_name" placeholder="如：线性代数"></div>
      <div class="field full"><label for="f_course_intro">课程简介</label><textarea id="f_course_intro" placeholder="课程简介"></textarea></div>
      <div class="field"><label for="f_class_id">班级 *</label><select id="f_class_id"></select></div>
      <div class="field"><label for="f_teacher_id">教师 *</label><select id="f_teacher_id"></select></div>
    </div>
    <div class="form-grid hidden" id="planFields">
      <div class="field"><label for="f_assessment">考核方式</label><select id="f_assessment"></select></div>
      <div class="field"><label for="f_elective_type">选修类型</label><select id="f_elective_type"></select></div>
      <div class="field"><label for="f_hours">课时（整数）</label><input type="number" id="f_hours" min="0" step="1" placeholder="如：30"></div>
      <div class="field"><label for="f_capacity">计划人数</label><input type="number" id="f_capacity" min="0" step="1" placeholder="如：50"><span class="hint" id="capacityHint"></span></div>
      <div class="field"><label for="f_start_at">开始时间（日期） *</label><input type="date" id="f_start_at" min="2000-01-01" max="2099-12-31"></div>
      <div class="field"><label for="f_end_at">结束时间（日期） *</label><input type="date" id="f_end_at" min="2000-01-01" max="2099-12-31"></div>
    </div>
    <div class="modal-foot">
      <button class="cancel" id="btnClose" type="button">取消</button>
      <button class="primary" id="btnNext" type="button">下一步</button>
      <button class="cancel hidden" id="btnPrev" type="button">上一步</button>
      <button class="primary hidden" id="btnSave">保存</button>
    </div>
  </div>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
__API_JS__
const $ = id => document.getElementById(id);
const SUB = DATA.submit || {};
const F = SUB.fields || {};
const TEACHER_ID = SUB.teacher_id || "";
const STUDENT = SUB.student || {};
const ENROLL = SUB.enrollment || {};
const CLASS_INFO = SUB.class_info || {};   // 班级下拉的数据源：平台「班级信息」表
const TEACHER_INFO = SUB.teacher_info || {}; // 教师下拉的数据源：平台「教师信息」表
const SF = STUDENT.fields || {};
const EF = ENROLL.fields || {};
const CF = CLASS_INFO.fields || {};
const TF = TEACHER_INFO.fields || {};
const REQUIRED_ELECTIVE = SUB.required_elective || "必修";
const SNAP = DATA.snapshot || null;   // 构建时内嵌的本地快照：首屏不连网关
let rows = [];           // 课程记录：{id, fields:{内部key: 原始值}}
let editing = null;      // 正在编辑的记录 id

/* ---------- 值形态转换：内部值 <-> 平台字段值 ---------- */
// 平台返回的记录 -> 页面内部展示值
const readFields = fieldReader(F);
function textField(name, value){ return {name: F[name], value: [{text: String(value ?? ""), type: "text"}]}; }
function numberField(name, value){ return {name: F[name], value: Number(value)}; }
function selectField(name, value){ return {name: F[name], value: String(value ?? "")}; }
function dateField(name, value, asTimestamp){
  // DateTime 字段两条接口格式不一致：新增收 "YYYY-MM-DD 00:00:00"，更新只认毫秒时间戳
  const day = String(value || "").trim();
  if(!day) return {name: F[name], value: ""};
  if(!asTimestamp) return {name: F[name], value: day + " 00:00:00"};
  const [y, m, d] = day.split("-").map(Number);
  return {name: F[name], value: new Date(y, m - 1, d).getTime()};
}

/* 按课程 ID 统计选课记录条数：删除课程前的实时核对 */
async function countEnrollments(courseCode){
  if(!(ENROLL.table_name && EF.course_id) || !courseCode) return null;
  const out = await apiPost(PAGE_PATH, {
    appName: SUB.app_name, tableName: ENROLL.table_name,
    record: {
      conjunction: "AND",
      queryFieldList: [{name: EF.course_id, operator: "eq", value: courseCode}],
      payloadFieldList: [{name: EF.course_id}]
    }
  });
  const list = pageRows(out);
  const total = Number((out.data ?? out).total);
  return Number.isFinite(total) ? total : list.length;
}

/* ---------- 日期：平台存 DateTime，页面按日选取、按日展示 ---------- */
function dayText(value){
  // 兼容 CreatedTime 的毫秒时间戳与 DateTime 的字符串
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
  return text ? text.slice(0,10) : "—";
}
function fillSelect(el, values, selected, placeholder){
  el.innerHTML = '<option value="">' + esc(placeholder) + '</option>' + values.map(v =>
    '<option value="' + esc(v) + '"' + (v === selected ? ' selected' : '') + '>' + esc(v) + '</option>').join("");
}

/* ---------- 班级下拉：优先用构建时内嵌的本地快照；无快照才实时查询「班级信息」表 ---------- */
function fillClassSelect(options){
  $("f_class_id").innerHTML = '<option value="">请选择班级</option>' + options.map(c =>
    '<option value="' + esc(c.value) + '">' + esc(c.label) + '</option>').join("");
}
async function loadClasses(){
  const select = $("f_class_id");
  if(SNAP && Array.isArray(SNAP.classes) && SNAP.classes.length){ fillClassSelect(SNAP.classes); return; }
  select.innerHTML = '<option value="">加载班级中…</option>';
  if(!READY || !(CLASS_INFO.table_name && CF.class_id && CF.class_name)){
    select.innerHTML = '<option value="">请选择班级</option>';
    return;
  }
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: SUB.app_name, tableName: CLASS_INFO.table_name,
      record: {
        conjunction: "AND",
        queryFieldList: [],
        payloadFieldList: [{name: CF.class_id}, {name: CF.class_name}]
      }
    });
    const list = pageRows(out);
    const options = list.map(raw => {
      const fields = raw.payloadFieldList || [];
      const idHit = fields.find(item => item && item.name === CF.class_id);
      const nameHit = fields.find(item => item && item.name === CF.class_name);
      return {value: cellText(idHit && idHit.value), label: cellText(nameHit && nameHit.value)};
    }).filter(x => x.value && x.label).sort((a, b) => a.label.localeCompare(b.label, "zh"));
    if(!options.length) throw new Error("班级信息表没有可用班级");
    select.innerHTML = '<option value="">请选择班级</option>' + options.map(c =>
      '<option value="' + esc(c.value) + '">' + esc(c.label) + '</option>').join("");
  }catch(err){
    select.innerHTML = '<option value="">请选择班级</option>';
    $("credBar").innerHTML = '<span class="err">班级信息加载失败：' + esc(err.message) + '</span>';
    $("credBar").classList.remove("hidden");
  }
}

/* ---------- 教师下拉：实时查询「教师信息」表 ---------- */
async function loadTeachers(){
  const select = $("f_teacher_id");
  select.innerHTML = '<option value="">加载教师中…</option>';
  if(!READY || !(TEACHER_INFO.table_name && TF.teacher_id && TF.teacher_name)){
    select.innerHTML = '<option value="">请选择教师</option>';
    return;
  }
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: SUB.app_name, tableName: TEACHER_INFO.table_name,
      record: {conjunction: "AND", queryFieldList: [], payloadFieldList: [{name: TF.teacher_id}, {name: TF.teacher_name}]}
    });
    const list = pageRows(out);
    const options = list.map(raw => {
      const fields = raw.payloadFieldList || [];
      const idHit = fields.find(item => item && item.name === TF.teacher_id);
      const nameHit = fields.find(item => item && item.name === TF.teacher_name);
      return {value: cellText(idHit && idHit.value), label: cellText(nameHit && nameHit.value) || cellText(idHit && idHit.value)};
    }).filter(x => x.value).sort((a, b) => a.label.localeCompare(b.label, "zh"));
    select.innerHTML = '<option value="">请选择教师</option>' + options.map(t =>
      '<option value="' + esc(t.value) + '">' + esc(t.label) + '</option>').join("");
    if(!editing && TEACHER_ID && Array.from(select.options).some(o => o.value === TEACHER_ID)){
      select.value = TEACHER_ID;
    }
  }catch(err){
    select.innerHTML = '<option value="">请选择教师</option>';
    $("credBar").innerHTML = '<span class="err">教师信息加载失败：' + esc(err.message) + '</span>';
    $("credBar").classList.remove("hidden");
  }
}

function baseBody(){ return {appName: SUB.app_name, tableName: SUB.table_name}; }

function sleep(ms){ return new Promise(done => setTimeout(done, ms)); }
function showMsg(text, ok){
  const bar = $("msgBar");
  bar.textContent = text;
  bar.className = "msg" + (ok === undefined ? "" : (ok ? " ok" : " err"));
  bar.classList.remove("hidden");
}

/* ---------- 查询：加载全量课程 ---------- */
async function loadCourses(silent){
  if(!READY){
    $("credBar").innerHTML = '<span class="err">无法连接平台，增删改已禁用。</span>';
    $("credBar").classList.remove("hidden");
    $("btnCreate").disabled = true;
    return;
  }
  $("listSummary").textContent = "加载中…";
  if(!silent) renderSkeleton();
  try{
    const out = await apiPost(PAGE_PATH, Object.assign(baseBody(), {
      record: {
        conjunction: "AND",
        queryFieldList: [],
        payloadFieldList: Object.values(F).map(name => ({name}))
      }
    }));
    rows = pageRows(out).map(row => ({id: row.id || "", fields: readFields(row)}));
    renderCourses();
    if(!silent) $("msgBar").classList.add("hidden");
  }catch(err){
    if(!silent) $("courseGrid").innerHTML = '<div class="empty">查询失败，请稍后重试。</div>';
    showMsg("查询失败：" + err.message, false);
    $("listSummary").textContent = "查询失败";
  }
}

/* 加载态：与课程卡片同尺寸的骨架 */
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
  $("courseGrid").innerHTML = html;
}

/* ---------- 班级学生：必修计划人数 / 创建课程后自动写选课记录 ---------- */
const studentCache = {};   // classId -> {ids: [学生ID], total: 平台 total}
if(SNAP && Array.isArray(SNAP.students)){
  for(const s of SNAP.students){
    const cid = s.class_id;
    if(!cid || !s.student_id) continue;
    const bucket = studentCache[cid] || (studentCache[cid] = {ids: [], total: 0});
    bucket.ids.push(s.student_id);
    bucket.total = bucket.ids.length;
  }
}
async function classStudents(classId, force){
  if(!classId) return {ids: [], total: 0};
  if(!force && studentCache[classId]) return studentCache[classId];
  if(!(STUDENT.table_name && SF.class_id && SF.student_id)) throw new Error("页面未配置学生表字段");
  const out = await apiPost(PAGE_PATH, {
    appName: SUB.app_name, tableName: STUDENT.table_name,
    record: {
      conjunction: "AND",
      queryFieldList: [{name: SF.class_id, operator: "eq", value: classId}],
      payloadFieldList: [{name: SF.student_id}]
    }
  });
  const list = pageRows(out);
  const ids = list.map(raw => {
    const hit = (raw.payloadFieldList || []).find(item => item && item.name === SF.student_id);
    return hit ? cellText(hit.value) : "";
  }).filter(Boolean);
  const total = Number((out.data ?? out).total ?? ids.length);
  studentCache[classId] = {ids, total: Number.isFinite(total) ? total : ids.length};
  return studentCache[classId];
}

/* 选修类型=必修：计划人数由班级学生数决定，不可输入 */
function isRequiredElective(){ return $("f_elective_type").value === REQUIRED_ELECTIVE; }
async function syncCapacity(){
  const input = $("f_capacity"), hint = $("capacityHint");
  if(!isRequiredElective()){
    input.disabled = false;
    input.placeholder = "如：50";
    hint.className = "hint";
    hint.textContent = $("f_elective_type").value ? "选修课程可手动填写" : "";
    return;
  }
  const classId = $("f_class_id").value;
  input.disabled = true;
  hint.className = "hint lock";
  if(!classId){
    input.value = "";
    hint.textContent = "必修：选班级后按该班学生数自动填充";
    return;
  }
  hint.textContent = "必修：按班级学生数填充（不可输入）";
  try{
    const data = await classStudents(classId);
    if($("f_class_id").value !== classId || !isRequiredElective()) return;  // 期间又改了表单
    input.value = String(data.total);
    hint.textContent = "必修：该班 " + data.total + " 人，已自动填充（不可输入）";
  }catch(err){
    input.value = "";
    hint.textContent = "必修：学生数查询失败（" + err.message + "），可重选班级重试";
  }
}

/* 创建课程后按班级学生逐条写选课记录（S.学生ID + S.课程ID） */
async function addEnrollments(courseCode, studentIds){
  const result = {ok: 0, fail: 0, error: ""};
  if(!studentIds.length) return result;
  if(!(ENROLL.table_name && EF.student_id && EF.course_id)){
    result.fail = studentIds.length;
    result.error = "页面未配置选课记录表字段";
    return result;
  }
  const chunk = 4;   // 少量并发，避免压垮网关
  for(let i=0;i<studentIds.length;i+=chunk){
    const part = studentIds.slice(i, i + chunk);
    const done = await Promise.all(part.map(sid =>
      apiPost(ADD_PATH, {
        appName: SUB.app_name, tableName: ENROLL.table_name,
        record: {payloadFieldList: [
          {name: EF.student_id, value: [{text: sid, type: "text"}]},
          {name: EF.course_id, value: [{text: courseCode, type: "text"}]}
        ]}
      }).then(() => true).catch(err => { result.error = err.message; return false; })
    ));
    for(const ok of done){ if(ok) result.ok += 1; else result.fail += 1; }
  }
  return result;
}

/* 写入后平台快照有延迟，轮询到预期结果为止；失败不报错，交给用户手动刷新 */
async function refreshUntil(predicate, tries){
  const limit = tries || 5;
  for(let i=0;i<limit;i++){
    await loadCourses(true);
    if(predicate()) return true;
    if(i < limit - 1) await sleep(900);
  }
  return false;
}

/* ---------- 状态：只用文字 + 颜色，一种表达 ---------- */
function statusKind(text){
  const s = String(text || "");
  if(/进行中|开课中|已开课/.test(s)) return "run";
  if(/已结束|结课|已结课|已完成/.test(s)) return "done";
  if(/未开始|待开始|未开课/.test(s)) return "soon";
  return "other";
}
function dayRange(a, b){
  const short = d => d ? d.slice(5).replace("-", ".") : "";
  const s = cellText(a).slice(0, 10), e = cellText(b).slice(0, 10);
  if(!s && !e) return "";
  if(s && e) return short(s) + " – " + short(e);
  return s ? short(s) + " 起" : "至 " + short(e);
}
/* 卡片按钮图标：统一 15px、描边跟随文字颜色 */
const ICON = {
  upload: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 16V4"/><path d="m7 9 5-5 5 5"/><path d="M4 20h16"/></svg>',
  chart: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h16"/><path d="M7 20v-6"/><path d="M12 20V7"/><path d="M17 20v-9"/></svg>',
  edit: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="m14 6 4 4"/></svg>',
  trash: '<svg viewBox="0 0 24 24" width="15" height="15" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4 7h16"/><path d="M10 11v6"/><path d="M14 11v6"/><path d="M6 7l1 13h10l1-13"/><path d="M9 7V4h6v3"/></svg>'
};

function renderCourses(){
  const counts = {run: 0, soon: 0, done: 0};
  rows.forEach(r => {
    const k = statusKind(cellText(r.fields.status));
    if(counts[k] !== undefined) counts[k] += 1;
  });
  const items = [["课程", rows.length]];
  if(counts.run) items.push(["进行中", counts.run]);
  if(counts.soon) items.push(["未开始", counts.soon]);
  if(counts.done) items.push(["已结束", counts.done]);
  $("listSummary").innerHTML = rows.length
    ? items.map(([k, v]) => '<span class="badge">' + esc(k) + ' <b>' + esc(v) + '</b></span>').join("")
    : "";

  if(!rows.length){
    $("courseGrid").innerHTML = '<div class="empty">还没有课程。</div>';
    return;
  }
  $("courseGrid").innerHTML = rows.map((r, i) => {
    const f = r.fields;
    const status = cellText(f.status) || "—";
    const kind = statusKind(status);
    const enrolled = cellText(f.enrolled), capacity = cellText(f.capacity);
    // 元信息分两行：第一行 教师 · 课时；第二行 班级 · 日期
    const line1 = [
      cellText(f.teacher) || cellText(f.teacher_id),
      cellText(f.hours) ? cellText(f.hours) + " 课时" : ""
    ].filter(Boolean);
    const line2 = [
      cellText(f.class) || cellText(f.class_id),
      dayRange(f.start_at, f.end_at)
    ].filter(Boolean);
    const used = parseInt(enrolled || "0", 10) || 0;
    const cap = parseInt(capacity || "0", 10) || 0;
    let enroll = "";
    if(enrolled || capacity){
      const pct = cap ? Math.min(100, Math.round(used / cap * 100)) : 0;
      enroll = '<span class="enroll" title="已报 ' + used + ' 人，计划 ' + (cap || "未定") + ' 人">' +
        '<span>报名</span><span class="bar"><i class="' + (pct > 0 ? "on" : "") + '" style="width:' + pct + '%"></i></span>' +
        '<span><b>' + used + '</b>/' + (cap || "—") + '</span></span>';
    }
    const code = cellText(f.course_id);
    return '<div class="row"><div class="row-main">' +
      '<div class="name">' + esc(cellText(f.course_name) || "（未命名）") +
        (code ? '<span class="code">' + esc(code) + '</span>' : '') + '</div>' +
      ((line1.length || line2.length || enroll) ? '<div class="meta">' +
        (line1.length ? '<span>' + esc(line1.join(" · ")) + '</span>' : '') +
        (line2.length ? '<span>' + esc(line2.join(" · ")) + '</span>' : '') +
        enroll + '</div>' : '') +
      '<div class="row-acts">' +
        '<button class="main" data-grade="' + i + '">' + ICON.upload + '导入</button>' +
        '<button data-report="' + i + '">' + ICON.chart + '报告</button>' +
        '<button data-edit="' + i + '">' + ICON.edit + '编辑</button>' +
        '<button class="del" data-del="' + i + '">' + ICON.trash + '删除</button>' +
      '</div></div>' +
      '<div class="st st-' + kind + '">' + esc(status) + '</div></div>';
  }).join("");
}

/* ---------- 表单 ---------- */
function openForm(index){
  if(index !== undefined && index !== null && !rows[index]) return;   // 索引失效（列表已刷新）
  editing = (index === undefined || index === null) ? null : index;
  const r = editing !== null ? rows[editing] : null;
  const f = r ? r.fields : {};
  $("modalTitle").textContent = r ? "编辑课程" : "创建课程";
  $("f_course_name").value = cellText(f.course_name);
  $("f_course_intro").value = cellText(f.course_intro);
  const classValue = cellText(f.class_id);
  if(classValue && !Array.from($("f_class_id").options).some(o => o.value === classValue)){
    const opt = document.createElement("option");
    opt.value = classValue;
    opt.textContent = cellText(f.class) || classValue;
    $("f_class_id").appendChild(opt);
  }
  $("f_class_id").value = classValue;
  const teacherValue = cellText(f.teacher_id);
  if(teacherValue && !Array.from($("f_teacher_id").options).some(o => o.value === teacherValue)){
    const opt = document.createElement("option");
    opt.value = teacherValue;
    opt.textContent = cellText(f.teacher) || teacherValue;
    $("f_teacher_id").appendChild(opt);
  }
  $("f_teacher_id").value = teacherValue || (Array.from($("f_teacher_id").options).some(o => o.value === TEACHER_ID) ? TEACHER_ID : "");
  $("f_assessment").value = cellText(f.assessment);
  $("f_elective_type").value = cellText(f.elective_type);
  $("f_hours").value = cellText(f.hours);
  $("f_capacity").value = cellText(f.capacity);
  $("f_start_at").value = cellText(f.start_at).slice(0,10);
  $("f_end_at").value = cellText(f.end_at).slice(0,10);
  $("btnSave").textContent = r ? "保存修改" : "创建";
  syncCapacity();
  $("modalMask").classList.remove("hidden");
  showCourseStep(1);
  document.body.style.overflow = "hidden";
}
function formOpen(){ return !$("modalMask").classList.contains("hidden"); }
function closeForm(){
  if(!formOpen()) return;
  $("modalMask").classList.add("hidden");
  document.body.style.overflow = "";
  editing = null;
}

function showCourseStep(step){
  const first = step === 1;
  for(const id of ["basicFields", "btnNext"]) $(id).classList.toggle("hidden", !first);
  for(const id of ["planFields", "btnPrev", "btnSave"]) $(id).classList.toggle("hidden", first);
  $(first ? "planStep" : "basicStep").removeAttribute("aria-current");
  $(first ? "basicStep" : "planStep").setAttribute("aria-current", "step");
  $("modalMask").scrollTop = 0;
  $(first ? "f_course_name" : "f_assessment").focus({preventScroll:true});
}
$("btnPrev").onclick = () => showCourseStep(1);
$("btnNext").onclick = () => {
  const errors = validateBasics();
  if(errors.length){ alert(errors.join("\n")); return; }
  showCourseStep(2);
};

function validateBasics(){
  const errors = [];
  const name = $("f_course_name").value.trim();
  if(!name) errors.push("课程名称不能为空");
  if(/[#"']/.test(name)) errors.push("课程名称含禁用字符 # 或引号");
  if(!$("f_class_id").value) errors.push("请选择班级");
  if(!$("f_teacher_id").value) errors.push("请选择教师");
  return errors;
}
function validateForm(){
  const errors = validateBasics();
  if(errors.length){ showCourseStep(1); return errors; }
  if(!$("f_start_at").value) errors.push("请选择开始时间");
  if(!$("f_end_at").value) errors.push("请选择结束时间");
  if($("f_start_at").value && $("f_end_at").value && $("f_end_at").value < $("f_start_at").value){
    errors.push("结束时间不能早于开始时间");
  }
  for(const key of ["hours", "capacity"]){
    const raw = $( "f_" + key ).value.trim();
    if(raw && !/^\d+$/.test(raw)) errors.push((key === "hours" ? "课时" : "计划人数") + "须为非负整数");
  }
  if(isRequiredElective() && !$("f_capacity").value.trim()){
    errors.push("必修课程的计划人数按班级学生数自动填充，请先选择班级并等待统计完成");
  }
  return errors;
}
function buildFields(asTimestamp){
  const list = [
    textField("course_name", $("f_course_name").value.trim()),
    textField("course_intro", $("f_course_intro").value.trim()),
    textField("class_id", $("f_class_id").value),
    textField("teacher_id", $("f_teacher_id").value),
    dateField("start_at", $("f_start_at").value, asTimestamp),
    dateField("end_at", $("f_end_at").value, asTimestamp),
    selectField("assessment", $("f_assessment").value),
    selectField("elective_type", $("f_elective_type").value)
  ];
  const hours = $("f_hours").value.trim();
  const capacity = $("f_capacity").value.trim();
  if(hours) list.push(numberField("hours", hours));
  if(capacity) list.push(numberField("capacity", capacity));
  return list;
}

$("btnSave").onclick = async () => {
  const errors = validateForm();
  if(errors.length){ alert(errors.join("\n")); return; }
  if(!READY){ alert("未找到 timus-cred.js，无法写入。"); return; }
  const fields = buildFields(editing !== null);
  const isCreate = editing === null;
  const classId = $("f_class_id").value;
  const beforeCount = rows.length;
  const targetId = editing !== null ? rows[editing].id : null;
  const targetName = $("f_course_name").value.trim();
  const newStart = $("f_start_at").value;
  const electiveRequired = isRequiredElective();   // 只有必修按班级名单批量建选课记录
  $("btnPrev").disabled = $("btnSave").disabled = true;
  let newRid = "";
  try{
    let message, predicate;
    if(editing !== null){
      if(!targetId) throw new Error("该记录缺少记录 ID，无法编辑");
      await apiPost(EDIT_PATH, Object.assign(baseBody(), {
        record: {id: targetId, payloadFieldList: fields}
      }));
      message = "课程已更新（记录 ID " + targetId + "）";
      // 等到列表里这条记录真的变成新值
      predicate = () => rows.some(r => r.id === targetId && cellText(r.fields.start_at).slice(0,10) === newStart);
    }else{
      const out = await apiPost(ADD_PATH, Object.assign(baseBody(), {
        record: {payloadFieldList: fields}
      }));
      const rid = (typeof out === "string" ? out : "") || out?.id || out?.recordId || (out?.idList && out.idList[0]) || "-";
      newRid = rid;
      message = "课程已创建（记录 ID " + rid + "）";
      predicate = () => rows.length > beforeCount || rows.some(r => cellText(r.fields.course_name) === targetName);
    }
    closeForm();
    const okFresh = await refreshUntil(predicate, isCreate ? 8 : 5);
    let extra = "";
    if(isCreate){
      const created = (newRid && rows.find(r => r.id === newRid)) ||
                      rows.find(r => cellText(r.fields.course_name) === targetName);
      const code = created ? cellText(created.fields.course_id) : "";
      if(!code){
        extra = " · 未取到课程ID，选课记录未添加";
      }else if(!electiveRequired){
        extra = " · 选修课不按班级名单批量建选课记录，请按实际报名情况添加（课程ID " + code + "）";
      }else{
        try{
          const list = (await classStudents(classId, true)).ids;
          if(!list.length){
            extra = " · 课程ID " + code + "，该班暂无学生，未写选课记录";
          }else{
            const res = await addEnrollments(code, list);
            extra = " · 课程ID " + code + "，选课记录成功 " + res.ok + " 条" +
              (res.fail ? "、失败 " + res.fail + " 条（" + (res.error || "见平台返回") + "）" : "");
          }
        }catch(err){
          extra = " · 学生名单查询失败：" + err.message;
        }
      }
    }
    showMsg(message + extra + (okFresh ? "" : "（平台列表同步稍慢，稍后自动显示）"), true);
  }catch(err){
    showMsg("写入失败：" + err.message, false);
  }finally{
    $("btnPrev").disabled = $("btnSave").disabled = false;
  }
};

$("courseGrid").addEventListener("click", async event => {
  const grade = event.target.closest("button[data-grade]");
  if(grade){
    const r = rows[+grade.dataset.grade];
    const id = cellText(r.fields.course_id);
    if(!id){ alert("该课程缺少课程 ID，无法导入成绩"); return; }
    const name = cellText(r.fields.course_name);
    location.href = "grade-import.html?course=" + encodeURIComponent(id) + "&name=" + encodeURIComponent(name);
    return;
  }
  const report = event.target.closest("button[data-report]");
  if(report){
    const r = rows[+report.dataset.report];
    const id = cellText(r.fields.course_id);
    if(!id){ alert("该课程缺少课程 ID，无法生成成绩报告"); return; }
    const name = cellText(r.fields.course_name);
    location.href = "grade-report.html?course=" + encodeURIComponent(id) + "&name=" + encodeURIComponent(name);
    return;
  }
  const edit = event.target.closest("button[data-edit]");
  if(edit){ openForm(+edit.dataset.edit); return; }
  const del = event.target.closest("button[data-del]");
  if(!del) return;
  const i = +del.dataset.del;
  const r = rows[i];
  if(!r) return;                              // 列表已刷新时索引可能失效
  const name = cellText(r.fields.course_name) || cellText(r.fields.course_id);
  const code = cellText(r.fields.course_id);
  let warning = "";
  try{
    const n = await countEnrollments(code);
    if(n > 0) warning = "\n注意：该课程仍有 " + n + " 条选课记录，删除课程后这些记录会保留但课程信息显示为空。";
  }catch(err){
    warning = "\n注意：未能核对选课记录（" + err.message + "），删除后可能留下关联记录。";
  }
  if(!confirm("确认删除课程「" + name + "」？此操作不可撤销。" + warning)) return;
  if(!r.id){ alert("该记录缺少记录 ID，无法删除"); return; }
  try{
    await apiPost(DELETE_PATH, Object.assign(baseBody(), {record: {id: r.id}}));
    const okFresh = await refreshUntil(() => !rows.some(x => x.id === r.id));
    showMsg("课程已删除（记录 ID " + r.id + "）" + (okFresh ? "" : "（平台列表同步稍慢，稍后自动显示）"), true);
  }catch(err){ showMsg("删除失败：" + err.message, false); }
});

$("btnCreate").onclick = () => openForm();
$("f_elective_type").addEventListener("change", syncCapacity);
$("f_class_id").addEventListener("change", () => { syncCapacity(); });
$("btnClose").onclick = closeForm;
// 点遮罩空白处关闭：用 pointerdown 记录起点，避免在弹窗内拖选文字后松手到遮罩上误关
let maskDownOnSelf = false;
$("modalMask").addEventListener("pointerdown", e => { maskDownOnSelf = (e.target === $("modalMask")); });
$("modalMask").addEventListener("click", e => {
  if(e.target === $("modalMask") && maskDownOnSelf) closeForm();
});
document.addEventListener("keydown", e => {
  if(e.key === "Escape" && formOpen()){ e.preventDefault(); closeForm(); }
});

async function init(){
  $("pageTitle").textContent = DATA.title || "课程管理";
  fillSelect($("f_assessment"), SUB.assess_options || [], "", "请选择考核方式");
  fillSelect($("f_elective_type"), SUB.elective_options || [], "", "请选择选修类型");
  document.querySelectorAll(".nav a").forEach(a => a.classList.toggle("active", a.dataset.nav === "course"));
  // 下拉与课程列表互不依赖：三件事并行，首屏少两个往返
  const jobs = [];
  if(SNAP){
    // 首屏直接用内嵌快照渲染，不发起任何网关请求
    rows = (Array.isArray(SNAP.courses) ? SNAP.courses : [])
      .map(c => ({id: c.id || "", fields: c.fields || {}}));
    renderCourses();
    if(!READY){
      $("btnCreate").disabled = true;
      $("credBar").innerHTML = '<span class="err">本页数据来自本地快照；未找到 timus-cred.js，增删改已禁用。</span>';
      $("credBar").classList.remove("hidden");
    }
    showMsg("本地快照 " + (SNAP.generated_at || "") + "，首屏未连网关；执行增删改时才直连平台。", true);
  }else{
    jobs.push(loadCourses());
  }
  if(READY) jobs.push(loadClasses(), loadTeachers());
  await Promise.all(jobs);
}
init();
</script>
</body>
</html>
