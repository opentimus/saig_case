// 只模拟看板使用的 DOM 接口，不连接平台。
const elements = {};
const document = {getElementById(id){ return elements[id] ??= element(); }};
function setTimeout(){}
// BOARD_SCRIPT
function element(){
  return {classList: {toggle(){}, remove(){}}, querySelector(){ return null; }};
}
function checkBoard(){
  const assert = require("node:assert/strict");
  const row = (id, project, status) => ({
    id, payloadFieldList: [
      {name: F.project, value: project}, {name: F.status, value: status},
      {name: F.bug_id, value: id}, {name: F.bug, value: "<标题>"}
    ]
  });
  showDefects([row("2","甲","待启动"), row("1","甲","待启动"),
               row("3","乙","处理中"), row("4","甲","其他")]);
  currentProject = "甲";
  render();
  assert.match(board.innerHTML, /3 个缺陷/);
  assert.match(board.innerHTML, /#1.*#2/);
  assert.match(board.innerHTML, /&lt;标题&gt;/);
  assert.doesNotMatch(board.innerHTML, /#3/);
  assert.match($("unknownCells").innerHTML, /#4/);
  return assert;
}
(async () => {
  const assert = checkBoard();
  const rec = records.get("1");
  apiPost = async () => { throw Error("offline"); };
  await flushStatus(rec, "处理中");
  assert.equal(rec.status, "待启动");
  assert.equal(busy.size, 0);
  apiPost = async () => ({});
  await flushStatus(rec, "处理中");
  assert.equal(rec.status, "处理中");
  assert.equal(tx.get(rec.id).cls, "ok");
})();
