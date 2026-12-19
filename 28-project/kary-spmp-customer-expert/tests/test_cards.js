// node --test tests/test_cards.js
const {test} = require("node:test");
const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {runInNewContext} = require("node:vm");
const template = readFileSync(__dirname + "/../skills/customer-project-cards/assets/customer-project.html.tpl", "utf8");
const script = template.split("<script>")[1].split("</script>")[0];

function page(fetch){
  const elements = {};
  const document = {
    addEventListener(){}, querySelectorAll(){ return []; },
    getElementById(id){
      return elements[id] ??= {
        classList:{toggle(){}, add(){}}, dataset:{}, value:"",
        addEventListener(){}, querySelectorAll(){ return []; }
      };
    }
  };
  const window = {addEventListener(){}, __TIMUS_CRED__:{apiBase:"direct", relay:"relay", token:"mock"}};
  const cards = {
    customer:{table:"customers", fields:{customer:"name", customer_id:"id"}},
    project:{table:"projects", fields:{project:"name", customer_id:"owner", status:"status"}},
    channel:{table:"channels", fields:{channel:"name"}},
    unit:{table:"units", fields:{unit:"name"}}
  };
  const context = {window, document, fetch, URLSearchParams, location:{hash:""}, __DATA_JSON__:{cards}, setTimeout(){}, clearTimeout(){}};
  return runInNewContext(script.replace(/reload\(\);\s*$/, "({reload, addProject, elements:document, apiPost, ADD_PATH, PAGE_PATH})"), context);
}

test("归属、未归属和单表刷新", async () => {
  const calls = [];
  const db = {customers:[{name:"甲",id:"1"}], projects:[{name:"A",owner:"1",status:"进行中"},{name:"B",owner:"2"}]};
  const app = page(async (_, {body}) => {
    const {tableName} = JSON.parse(body);
    calls.push(tableName);
    const rows = (db[tableName] || []).map(row => ({
      payloadFieldList:Object.entries(row).map(([name,value]) => ({name,value}))
    }));
    return {ok:true,json:async () => ({rows})};
  });
  await app.reload();
  const el = app.elements.getElementById;
  assert.match(el("custGrid").innerHTML, /甲.*1 个项目 · 进行中 1.*未归属客户.*B/);
  assert.equal(calls.length, 4);
  el("addProjName").value = "C";
  await app.addProject("1");
  assert.deepEqual(calls.slice(4), ["projects","projects"]);
});

test("断线仅查询切换线路", async () => {
  const calls = [];
  const app = page(async url => { calls.push(url); throw Error("offline"); });
  await assert.rejects(app.apiPost(app.ADD_PATH, {}), /结果未知/);
  assert.equal(calls.length, 1);
  await assert.rejects(app.apiPost(app.PAGE_PATH + "?pageNum=1", {}));
  assert.equal(calls.length, 3);
});
