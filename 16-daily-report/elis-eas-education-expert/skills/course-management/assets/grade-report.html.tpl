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
      <a id="backIcon" class="back" href="course.html">← 课程管理</a>
      <h1 id="pageTitle"></h1>
      <p class="summary" id="badges"></p>
    </div>
    <div class="acts">
      <select id="coursePick"></select>
    </div>
  </header>
  <div class="msg hidden" id="msgBar"></div>
  <div class="empty-state hidden" id="emptyState"></div>

  <div id="reportBody" class="hidden">
    <div class="kpis" id="kpiGrid"></div>

    <section>
      <h2>分数分布<span class="hint" id="histHint"></span></h2>
      <div id="histChart" class="chart-box"></div>
    </section>

    <section>
      <h2>等级构成<span class="hint" id="levelHint"></span></h2>
      <div id="donutChart"></div>
      <div id="donutLegend" class="legend"></div>
    </section>

    <section>
      <h2>学员成绩<span class="hint" id="tableHint"></span></h2>
      <div class="table-wrap">
        <table id="detailTable">
          <thead><tr>
            <th class="rn">#</th><th>学生ID</th><th>学生</th><th>班级</th>
            <th class="sortable num" id="thScore">成绩 ↕</th><th>等级</th>
          </tr></thead>
          <tbody></tbody>
        </table>
      </div>
    </section>
  </div>
</div>

<script src="timus-cred.js"></script>
<script>
const DATA = __DATA_JSON__;
const R = DATA.report || {};
const F = R.fields || {};
const COURSE = DATA.course || {};
const CF = COURSE.fields || {};
const PASS = Number(R.pass_score || 60);
const EXCELLENT = Number(R.excellent_score || 85);
__API_JS__

const params = new URLSearchParams(location.search);
const SNAP = DATA.snapshot || null;   // 构建时内嵌的本地快照：首屏不连网关
let COURSE_ID = (params.get("course") || "").trim();
let COURSE_NAME = (params.get("name") || "").trim();
let allRows = [];          // {student_id, name, class, score|null}
let lastStats = null;
let sortDesc = true;       // 明细表默认按成绩降序

const $ = id => document.getElementById(id);
function fmt2(v){ return Number.isFinite(v) ? v.toFixed(2) : "—"; }
function fmtPct(v){ return Number.isFinite(v) ? (v * 100).toFixed(2) + "%" : "—"; }
function showMsg(text, ok){
  const bar = $("msgBar");
  bar.textContent = text;
  bar.className = "msg" + (ok === undefined ? "" : (ok ? " ok" : " err"));
  bar.classList.remove("hidden");
}

/* ---------- 课程下拉：全量课程，供无参数进入时选择 ---------- */
const pickFields = fieldReader(CF);
async function loadCourseOptions(){
  if(!READY) return;
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: R.app_name, tableName: COURSE.table_name,
      record: {
        conjunction: "AND",
        queryFieldList: [],
        payloadFieldList: [{name: CF.course_id}, {name: CF.course_name}]
      }
    });
    const list = pageRows(out);
    const options = list.map(pickFields).filter(f => cellText(f.course_id)).map(f => ({
      id: cellText(f.course_id),
      name: cellText(f.course_name) || cellText(f.course_id)
    }));
    const pick = $("coursePick");
    pick.innerHTML = '<option value="">请选择课程</option>' + options.map(o =>
      '<option value="' + esc(o.id) + '"' + (o.id === COURSE_ID ? ' selected' : '') + '>' + esc(o.name) + '</option>').join("");
    if(!COURSE_ID && options.length) COURSE_ID = options[0].id;
    const picked = options.find(o => o.id === COURSE_ID);
    if(picked && picked.name) COURSE_NAME = picked.name;   // 徽标同时显示课程名与课程ID
    pick.value = COURSE_ID;
  }catch(err){
    showMsg("课程列表查询失败：" + err.message, false);
  }
}

/* ---------- 报告数据：选课记录按 S.课程ID 过滤 ---------- */
const rowFields = fieldReader(F);
async function loadReport(){
  if(!READY){
    showMsg("无法连接平台，暂时不能查询成绩。", false);
    return;
  }
  if(!COURSE_ID){
    $("emptyState").textContent = "请先选择课程";
    $("emptyState").classList.remove("hidden");
    return;
  }
  $("reportBody").classList.add("hidden");
  $("emptyState").innerHTML = '<span class="spin"></span>查询成绩中…';
  $("emptyState").classList.remove("hidden");
  showMsg("", true);
  $("msgBar").classList.add("hidden");
  try{
    const out = await apiPost(PAGE_PATH, {
      appName: R.app_name, tableName: R.table_name,
      record: {
        conjunction: "AND",
        queryFieldList: [{name: F.course_id, operator: "eq", value: COURSE_ID}],
        payloadFieldList: [{name: F.student_id}, {name: F.student}, {name: F.class}, {name: F.score}]
      }
    });
    const list = pageRows(out);
    allRows = list.map(raw => {
      const f = rowFields(raw);
      const scoreText = cellText(f.score);
      const score = scoreText === "" ? null : Number(scoreText);
      return {
        id: raw.id || "",
        student_id: cellText(f.student_id),
        name: cellText(f.student) || cellText(f.student_id) || "—",
        class: cellText(f.class),
        score: Number.isFinite(score) && score >= 0 && score <= 100 ? score : null
      };
    });
    if(!allRows.length){
      $("emptyState").textContent = "该课程暂无选课记录";
      return;
    }
    renderReport();
  }catch(err){
    $("emptyState").textContent = "查询失败";
    showMsg("成绩查询失败：" + err.message, false);
  }
}

/* ---------- 统计 ---------- */
function computeStats(){
  const bins = ["0–59", "60–69", "70–79", "80–89", "90–100"].map(label => ({label, count: 0}));
  let n = 0, sum = 0, min = Infinity, max = -Infinity;
  let pass = 0, excellent = 0, good = 0;
  for(const {score} of allRows){
    if(score == null) continue;
    n++;
    sum += score;
    min = Math.min(min, score);
    max = Math.max(max, score);
    if(score >= PASS) pass++;
    if(score >= EXCELLENT) excellent++;
    else if(score >= 70) good++;
    const index = score < 60 ? 0 : score < 70 ? 1 : score < 80 ? 2 : score < 90 ? 3 : 4;
    bins[index].count++;
  }
  const avg = n ? sum / n : NaN;
  let variance = 0;
  for(const {score} of allRows){
    if(score != null) variance += (score - avg) ** 2;
  }
  const levels = [
    {label: "优秀", count: excellent, key: "lv1"},
    {label: "良好", count: good, key: "lv2"},
    {label: "及格", count: pass - excellent - good, key: "lv3"},
    {label: "不及格", count: n - pass, key: "lv4"}
  ];
  return {
    n, avg, max: n ? max : NaN, min: n ? min : NaN,
    sd: n ? Math.sqrt(variance / n) : NaN,
    pass, excellent, bins, levels
  };
}

/* ---------- 图表：原生 SVG，无外部依赖 ---------- */
function histogramSVG(bins){
  const max = Math.max(1, ...bins.map(b => b.count));
  return '<div class="bars">' + bins.slice().reverse().map(b =>
    '<div class="bar"><span class="bl">' + b.label + '</span>' +
      '<span class="bt"><i style="width:' + (b.count / max * 100).toFixed(1) + '%"></i></span>' +
      '<b>' + b.count + '</b></div>').join("") + '</div>';
}

function donutSVG(levels){
  return '<div class="stack">' + levels.filter(lv => lv.count).map(lv =>
    '<i style="flex:' + lv.count + ';background:var(--' + lv.key + ')" title="' + esc(lv.label) + ' ' + lv.count + ' 人"></i>'
  ).join("") + '</div>';
}

function legendHTML(levels, total){
  return levels.map(lv =>
    '<span class="lg-' + lv.key + '"><em>' + esc(lv.label) + '</em><b>' + lv.count + '</b>' +
    '<i>' + (total ? Math.round(lv.count / total * 100) : 0) + '%</i></span>').join("");
}

function levelChip(score){
  if(score == null) return "";
  if(score >= EXCELLENT) return '<span class="chip lv1">优秀</span>';
  if(score >= 70) return '<span class="chip lv2">良好</span>';
  if(score >= PASS) return '<span class="chip lv3">及格</span>';
  return '<span class="chip lv4">不及格</span>';
}

/* ---------- 渲染 ---------- */
function renderTable(){
  const list = allRows.slice().sort((a, b) => {
    if(a.score == null && b.score == null) return 0;
    if(a.score == null) return 1;
    if(b.score == null) return -1;
    return sortDesc ? b.score - a.score : a.score - b.score;
  });
  $("thScore").textContent = "成绩 " + (sortDesc ? "↓" : "↑");
  $("detailTable").querySelector("tbody").innerHTML = list.map((r, i) =>
    '<tr class="' + (r.score == null ? "muted-row" : "") + '">' +
      '<td class="rn">' + (i + 1) + '</td>' +
      '<td class="mono">' + esc(r.student_id || "—") + '</td>' +
      '<td>' + esc(r.name) + '</td>' +
      '<td>' + esc(r.class || "—") + '</td>' +
      '<td class="num">' + (r.score == null ? "未录" : r.score.toFixed(1)) + '</td>' +
      '<td>' + levelChip(r.score) + '</td>' +
    '</tr>').join("");
  $("tableHint").textContent = "共 " + allRows.length + " 人，已录 " + lastStats.n + " 人";
}

function renderReport(){
  lastStats = computeStats();
  const st = lastStats;
  const total = allRows.length;
  $("reportBody").classList.remove("hidden");
  $("emptyState").classList.add("hidden");

  $("badges").textContent = COURSE_NAME && COURSE_ID
    ? COURSE_NAME + " · " + COURSE_ID
    : (COURSE_NAME || COURSE_ID || "");

  const one = v => Number.isFinite(v) ? v.toFixed(1) : "—";
  const kpis = [
    {k: "已录 / 选课", v: st.n + "/" + total},
    {k: "平均分", v: one(st.avg)},
    {k: "及格率", v: st.n ? Math.round(st.pass / st.n * 100) + "%" : "—"},
    {k: "最高 / 最低", v: one(st.max), u: "/ " + one(st.min)}
  ];
  $("kpiGrid").innerHTML = kpis.map(x =>
    '<div class="kpi"><div class="v">' + esc(x.v) + (x.u ? '<small>' + esc(x.u) + '</small>' : '') +
    '</div><div class="k">' + esc(x.k) + '</div></div>').join("");

  $("histHint").textContent = st.n ? ("已录 " + st.n + " 人" + (st.n > 1 ? " · 标准差 " + one(st.sd) : "")) : "暂无已录成绩";
  $("histChart").innerHTML = st.n ? histogramSVG(st.bins) : '<div class="hint" style="text-align:center;padding:28px 0">暂无已录成绩，导入后重新打开本页即可看到分布</div>';
  $("donutChart").innerHTML = st.n ? donutSVG(st.levels, st.n) : "";
  $("donutLegend").innerHTML = st.n ? legendHTML(st.levels, st.n) : '<div class="hint">暂无已录成绩</div>';
  $("levelHint").textContent = "及格 ≥ " + PASS + " · 优秀 ≥ " + EXCELLENT;

  renderTable();
}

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
      const score = (e.score === null || e.score === undefined || e.score === "") ? null : Number(e.score);
      return {
        id: e.id || "",
        student_id: cellText(e.student_id),
        name: cellText(e.student) || cellText(e.student_id) || "—",
        class: cellText(e.class),
        score: Number.isFinite(score) && score >= 0 && score <= 100 ? score : null
      };
    });
}
function loadSnapReport(){
  allRows = snapRows(COURSE_ID);
  if(!allRows.length){
    $("reportBody").classList.add("hidden");
    $("emptyState").textContent = "该课程暂无选课记录";
    $("emptyState").classList.remove("hidden");
    showMsg("该课程暂无选课记录", true);
    return;
  }
  renderReport();
  $("msgBar").classList.add("hidden");
}

/* ---------- 交互 ---------- */
$("coursePick").addEventListener("change", () => {
  COURSE_ID = $("coursePick").value;
  const opt = $("coursePick").selectedOptions[0];
  COURSE_NAME = opt ? opt.textContent : "";
  if(SNAP){ loadSnapReport(); } else { loadReport(); }
});
$("thScore").onclick = () => { sortDesc = !sortDesc; renderTable(); };

async function init(){
  $("pageTitle").textContent = DATA.title || "成绩报告";
  $("backIcon").href = R.course_page || "course.html";
  if(SNAP){
    const options = snapCourses();
    $("coursePick").innerHTML = '<option value="">请选择课程</option>' + options.map(o =>
      '<option value="' + esc(o.id) + '"' + (o.id === COURSE_ID ? ' selected' : '') + '>' + esc(o.name) + '</option>').join("");
    if(!COURSE_ID && options.length) COURSE_ID = options[0].id;
    if(!COURSE_ID){
      $("emptyState").textContent = "暂无课程";
      $("emptyState").classList.remove("hidden");
      return;
    }
    $("coursePick").value = COURSE_ID;
    const hit = options.find(o => o.id === COURSE_ID);
    if(hit && hit.name) COURSE_NAME = hit.name;
    loadSnapReport();
    return;
  }
  if(!READY){
    showMsg("无法连接平台，暂时不能查询成绩。", false);
    $("emptyState").textContent = "缺少本机凭证，无法查询成绩";
    $("emptyState").classList.remove("hidden");
    return;
  }
  await loadCourseOptions();
  if(!COURSE_ID){
    $("emptyState").textContent = "暂无课程";
    $("emptyState").classList.remove("hidden");
    return;
  }
  $("coursePick").value = COURSE_ID;
  await loadReport();
}
init();
</script>
</body>
</html>
