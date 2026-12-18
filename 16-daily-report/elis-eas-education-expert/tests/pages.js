const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");

function page(name){
  const html = fs.readFileSync(process.argv[2] + "/" + name + ".html", "utf8");
  const script = html.split("<script>")[1].split("</script>")[0];
  const element = {addEventListener(){}, classList: {remove(){}, add(){}, toggle(){}}};
  const ctx = vm.createContext({
    URLSearchParams, location: {search: ""}, window: {__TIMUS_CRED__: {token: "test"}},
    document: {getElementById: () => element, querySelectorAll: () => [], addEventListener(){}},
    setTimeout: fn => fn(), assert
  });
  vm.runInContext(script, ctx, {filename: name});
  return code => vm.runInContext(code, ctx);
}

async function test(){
  for(const kind of ["class", "teacher", "student"]){
    const run = page(kind);
    assert.equal(run("Object.keys(OPTION_DEFS).length"), kind === "student" ? 2 : 0);
  }
  const report = page("grade-report");
  report(`
    assert.equal(computeStats().n, 0);
    allRows = [null, 0, 59.9, 60, 70, 80, 85, 90, 100].map(score => ({score}));
    const stats = computeStats();
    assert.equal(stats.n, 8);
    assert.equal(stats.bins.map(b => b.count).join(), "2,1,1,2,2");
    assert.equal(stats.levels.map(l => l.count).join(), "3,2,1,2");
  `);
  page("grade-import")(`
    rows = [{student_id:"Ab", orig:"", score:""}];
    imported = new Map([["ab", 0], ["cd", 90]]);
    const input = {dataset:{i:0}, classList:{toggle(){}}, closest:()=>null};
    document.querySelectorAll = () => [input];
    const result = applyImported();
    assert.equal(result.missing.join(), "CD");
    assert.equal(rows[0].score, "0");
  `);
  const course = page("course");
  course(`
    let calls = 0;
    fetch = async () => { calls++; throw Error("offline"); };
    assert.equal(readFields({payloadFieldList:[{name:F.course_name, value:"X"}]}).course_name, "X");
  `);
  // 模拟已配置的网关，拦截全部请求。
  await assert.rejects(course("apiPost(ADD_PATH, {})"), /写入结果未知/);
  assert.equal(course("calls"), 1);
  await assert.rejects(course("apiPost(PAGE_PATH, {})"), /offline/);
  assert.equal(course("calls"), 3);
}
test();
