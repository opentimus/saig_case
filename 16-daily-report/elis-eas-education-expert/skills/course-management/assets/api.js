const CRED = window.__TIMUS_CRED__;
const RECORD_PATH = "/api/lowcode/normal/dify/app/table/record/";
const PAGE_PATH = RECORD_PATH + "page";
const ADD_PATH = RECORD_PATH + "add";
const EDIT_PATH = RECORD_PATH + "edit";
const DELETE_PATH = RECORD_PATH + "delete";
const API_BASE = String(CRED?.relay || CRED?.apiBase || "").replace(/\/+$/, "");
const READY = !!(API_BASE && CRED?.token);

async function apiPost(path, payload){
  const options = {
    method: "POST",
    headers: {"Authorization": "Bearer " + CRED.token, "Content-Type": "application/json", "Accept": "application/json"},
    body: JSON.stringify(payload)
  };
  let res;
  try{
    res = await fetch(API_BASE + path, options);
  }catch(err){
    // 写请求断网时，服务端可能已经提交。
    if(path !== PAGE_PATH) throw new Error("网络中断，写入结果未知，请刷新核对。" + err.message);
    await new Promise(resolve => setTimeout(resolve, 400));
    res = await fetch(API_BASE + path, options);
  }
  let data;
  try{ data = await res.json(); }
  catch{ throw new Error("网关返回非 JSON（HTTP " + res.status + "）"); }
  if(!res.ok || data.errorCode){
    const details = [data.errorCode, data.errorMessage, data.traceId].filter(Boolean);
    throw new Error(details.join(" · ") || "HTTP " + res.status);
  }
  return data.data || data;
}

function cellText(value){
  if(value == null) return "";
  if(Array.isArray(value)){
    for(const item of value){ const t = cellText(item); if(t) return t; }
    return "";
  }
  if(typeof value === "object"){
    if("text" in value) return String(value.text ?? "");
    if("value" in value) return cellText(value.value);
    return "";
  }
  return String(value).trim();
}

function pageRows(out){
  const data = out?.data ?? out;
  return Array.isArray(data?.rows) ? data.rows : Array.isArray(data) ? data : [];
}

function fieldReader(fields){
  const keys = new Map(Object.entries(fields).map(([key, name]) => [name, key]));
  return row => {
    const values = {};
    for(const item of row?.payloadFieldList || []){
      const key = keys.get(item?.name);
      if(key) values[key] = item.value;
    }
    return values;
  };
}

const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
