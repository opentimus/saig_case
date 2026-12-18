// Offline only. Exercise the actual page code with controlled query completion.
const fs = require("node:fs");
const vm = require("node:vm");
const assert = require("node:assert/strict");
const template = fs.readFileSync(__dirname + "/../skills/elective-management/assets/elective.html.tpl", "utf8");
const script = template.split("<script>")[1].split("</script>")[0]
  .replace("__DATA_JSON__", JSON.stringify({
    student_id:"S",global_class_id:"G",tables:{student:"student",enroll:"mine",course:"course"},
    fields:{student:{student_id:"sid",class_id:"class"},course:{course_id:"cid",capacity:"cap",enrolled:"used"},enroll:{course_id:"cid",score:"score"}}
  })).replace("boot();", "");
const elements = {};
const calls = [];
const context = vm.createContext({
  window:{__TIMUS_CRED__:{token:"mock",relay:"mock"}},
  document:{
    getElementById:id => elements[id] ||= {
      addEventListener(){}, querySelector(){return null},
      classList:{toggle(){},add(){},remove(){},contains(){return true}}
    },
    querySelectorAll:()=>[],addEventListener(){}
  },
  fetch:(url, opts) => new Promise(resolve=>{
    assert.ok(url.endsWith("/page"));
    const {tableName,record} = JSON.parse(opts.body);
    calls.push({name:tableName==="course"?record.queryFieldList[0].value:tableName,
      finish:(rows=[])=>resolve({ok:true,json:async()=>({rows})})});
  })
});
vm.runInContext(script,context);
const reload = ()=>vm.runInContext("reload()",context);
const row = (id, fields)=>({id,payloadFieldList:Object.entries(fields).map(([name,value])=>({name,value}))});
(async()=>{
  const old = reload();
  assert.deepEqual(calls.map(x=>x.name),["student","mine","G"]);
  calls[0].finish([row("S",{sid:"S",class:"B"})]);
  await new Promise(setImmediate);
  assert.equal(calls[3].name,"B");
  const recent = reload();
  calls[4].finish([row("S",{sid:"S",class:"G"})]);
  calls[5].finish();
  calls[6].finish([row("1",{cid:"C1"})]);
  await recent;
  assert.equal(calls.length,7);
  assert.equal(elements.tabPick.textContent,1);
  calls.slice(1,4).forEach(x=>x.finish());
  await old;
  assert.equal(elements.tabPick.textContent,1);
  const empty = reload();
  calls.slice(7).forEach(x=>x.finish());
  await empty;
  assert.match(elements.courseGrid.innerHTML,/没有可报名/);
  assert.doesNotMatch(template,/btnReload|"btnSubmit"/);
  assert.equal(typeof elements.btnSubmit2.onclick,"function");
  const run = code => vm.runInContext(code,context);
  run('picked.add("A").add("B").add("C").add("missing")');
  const refresh = reload();
  calls[10].finish([row("S",{sid:"S",class:"B"})]);
  calls[11].finish([row("r1",{cid:"A",score:""}),row("r2",{score:0}),row("r3",{score:90})]);
  calls[12].finish([row("1",{cid:"A"}),row("2",{cid:"B",cap:1,used:1}),row("3",{cid:"C"})]);
  await new Promise(setImmediate);
  calls[13].finish([row("4",{cid:"C"}),row("5",{cid:""})]);
  await refresh;
  assert.equal(run('available.map(c=>c.id).join()'),"C,B");
  assert.equal(run('[...picked].join()'),"C");
  assert.match(elements.kpiGrid.innerHTML,/>45.0<small>/);
  let writes = 0;
  context.fetch = async () => {
    writes++;
    return {ok:false,json:async()=>({errorCode:"FULL",errorMessage:"已满",traceId:"T1"})};
  };
  await elements.btnSubmit2.onclick();
  assert.equal(writes,1);
  assert.match(elements.msgBar.textContent,/FULL.*已满.*T1/);
  assert.equal(elements.btnSubmit2.disabled,false);
  console.log("Loading, selection, grades and failed submission passed");
})().catch(err=>{console.error(err);process.exitCode=1});
