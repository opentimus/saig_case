#!/usr/bin/env node
'use strict';

/**
 * 活动报名 · 登记页后端（零依赖，Node >= 18）
 *
 * 职责：
 *   1. 托管报名页 HTML（与 API 同源，免跨域）
 *   2. POST /api/register：服务端校验（与 validate_registration.py 规则一致）
 *      -> 启动本机 timus-runtime 连接器（stdio MCP）
 *      -> tools/call apaas_add_record -> 写入云端「活动报名」表
 *      -> 返回云端记录 ID（新增接口返回 {"data":"<recordId>"}）
 *
 * 凭据说明：令牌不写在本文件 / 页面 / 日志中，由连接器自行从本机
 *   ~/.workbuddy/mcp-servers/timus-runtime-connector/.env.local 读取（--local-env）。
 *
 * 启动：
 *   ACTIVITY='AI 创想挑战赛' node server/server.js
 * 环境变量：
 *   PORT（默认 8787）、ACTIVITY、APP_NAME（默认 DEV）、TABLE_NAME（默认 活动报名）、
 *   PAGE_FILE（默认取 output/ 下第一个 报名表*.html）、CONNECTOR_DIR、TIMEOUT_MS
 */

const http = require('http');
const fs = require('fs');
const path = require('path');
const os = require('os');
const { spawn } = require('child_process');

const PORT = Number(process.env.PORT) || 8787;
const HOST = '127.0.0.1';
const ACTIVITY = (process.env.ACTIVITY || '').trim(); // 启动时必填，避免串写到别的活动
const APP_NAME = (process.env.APP_NAME || 'DEV').trim();
const TABLE_NAME = (process.env.TABLE_NAME || '活动报名').trim();
const NAME_MAX = 32;
const CONTACT_MAX = 64;
const MAX_BODY = 16 * 1024;
const CONNECTOR_TIMEOUT_MS = Number(process.env.TIMEOUT_MS) || 45000;

const OUTPUT_DIR = path.join(__dirname, '..', 'output');
const CONNECTOR_DIR = process.env.TIMUS_CONNECTOR_DIR ||
  path.join(os.homedir(), '.workbuddy', 'mcp-servers', 'timus-runtime-connector');
const CONNECTOR_ENTRY = path.join(CONNECTOR_DIR, 'server.js');

function resolvePageFile() {
  if (process.env.PAGE_FILE) return path.resolve(process.env.PAGE_FILE);
  try {
    const hit = fs.readdirSync(OUTPUT_DIR).filter((f) => /^报名表.*\.html$/i.test(f)).sort()[0];
    if (hit) return path.join(OUTPUT_DIR, hit);
  } catch (_) {}
  return path.join(OUTPUT_DIR, '报名表.html');
}
const PAGE_FILE = resolvePageFile();

const CONTROL_RE = /[\u0000-\u001F\u007F]/;
const PHONE_RE = /^1[3-9]\d{9}$/;
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

function log(...args) {
  // 只记录非敏感信息（时间、状态码、错误码、记录 ID），绝不记录联系方式与令牌
  const ts = new Date().toISOString();
  process.stderr.write(`[reg-server ${ts}] ${args.join(' ')}\n`);
}

/* ------------------------- 校验（与 validate_registration.py 规则一致） ------------------------- */

function validateRegistration(body) {
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return { error: { code: 'invalid_request', message: '请求格式不正确' } };
  }
  const name = typeof body.name === 'string' ? body.name.trim() : '';
  const contact = typeof body.contact === 'string' ? body.contact.trim() : '';

  if (!name) return { error: { code: 'invalid_name', message: '请填写姓名' } };
  if (name.length > NAME_MAX) return { error: { code: 'invalid_name', message: `姓名不能超过 ${NAME_MAX} 字` } };
  if (CONTROL_RE.test(name)) return { error: { code: 'invalid_name', message: '姓名中含有不可见字符或换行，请重新输入' } };

  if (!contact) return { error: { code: 'invalid_contact', message: '请填写联系方式' } };
  if (contact.length > CONTACT_MAX) return { error: { code: 'invalid_contact', message: `联系方式不能超过 ${CONTACT_MAX} 字` } };
  if (CONTROL_RE.test(contact)) return { error: { code: 'invalid_contact', message: '联系方式中含有不可见字符或换行，请重新输入' } };

  const warning = (!PHONE_RE.test(contact) && !EMAIL_RE.test(contact))
    ? '该联系方式既非 11 位手机号也非邮箱，请确认是否填写正确' : '';
  return { record: { name, contact, activity: ACTIVITY }, warning };
}

/* ------------------------- 连接器调用（stdio MCP 客户端） ------------------------- */

function callConnectorAdd(record) {
  return new Promise((resolve) => {
    if (!fs.existsSync(CONNECTOR_ENTRY)) {
      return resolve({ ok: false, error: { code: 'connector_missing', message: '报名服务未配置（缺少连接器）' } });
    }
    const child = spawn(process.execPath, [CONNECTOR_ENTRY, '--local-env'], {
      cwd: CONNECTOR_DIR,
      stdio: ['pipe', 'pipe', 'pipe'],
      env: process.env,
    });

    let settled = false;
    let buffer = '';
    const timer = setTimeout(() => {
      finish({ ok: false, error: { code: 'timeout', message: '报名服务连接超时，请稍后重试' } });
    }, CONNECTOR_TIMEOUT_MS);

    function finish(result) {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      try { child.kill('SIGKILL'); } catch (_) {}
      resolve(result);
    }

    function writeChild(msg) {
      if (settled || !child.stdin || child.stdin.destroyed) return;
      try { child.stdin.write(JSON.stringify(msg) + '\n'); } catch (_) { /* 由 error/exit 事件统一收口 */ }
    }

    child.on('error', () => {
      finish({ ok: false, error: { code: 'connector_error', message: '报名服务启动失败，请稍后重试' } });
    });
    child.stdin.on('error', () => { /* 子进程提前退出时的 EPIPE，交给 exit 事件处理，避免未捕获异常 */ });
    child.stderr.on('data', (chunk) => {
      // 连接器日志已自行脱敏，这里仅取首行用于排障
      const text = String(chunk).trim().split('\n')[0] || '';
      if (text) log('connector:', text.slice(0, 160));
    });
    child.on('exit', () => {
      if (!settled) finish({ ok: false, error: { code: 'connector_exit', message: '报名服务异常退出，请稍后重试' } });
    });

    child.stdout.on('data', (chunk) => {
      buffer += chunk.toString('utf8');
      let idx;
      while ((idx = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, idx).trim();
        buffer = buffer.slice(idx + 1);
        if (!line) continue;
        let msg;
        try { msg = JSON.parse(line); } catch (_) { continue; }
        if (msg.id === 1) {
          writeChild({
            jsonrpc: '2.0', id: 2, method: 'tools/call',
            params: {
              name: 'apaas_add_record',
              arguments: {
                app_name: APP_NAME,
                table_name: TABLE_NAME,
                fields: [
                  { name: 'S.姓名', value: record.name },
                  { name: 'S.联系方式', value: record.contact },
                  { name: 'S.活动', value: record.activity },
                ],
              },
            },
          });
        } else if (msg.id === 2) {
          finish(parseToolResult(msg));
        }
      }
    });

    writeChild({
      jsonrpc: '2.0', id: 1, method: 'initialize',
      params: { protocolVersion: '2024-11-05', capabilities: {}, clientInfo: { name: 'activity-registration-backend', version: '1.0.0' } },
    });
    writeChild({ jsonrpc: '2.0', method: 'notifications/initialized' });
  });
}

function parseToolResult(msg) {
  if (!msg || msg.error) {
    return { ok: false, error: { code: 'rpc_error', message: '报名服务调用失败，请稍后重试' } };
  }
  const result = msg.result || {};
  const text = (result.content && result.content[0] && result.content[0].text) || '';
  if (result.isError) {
    const codeMatch = /错误码[：:]\s*([^\s]+)/.exec(text);
    const upstream = codeMatch ? codeMatch[1] : '';
    log('connector tool error, code=' + (upstream || 'unknown'));
    let message = '报名服务暂时不可用，请稍后重试';
    if (upstream === 'timeout' || upstream === 'network_error') message = '报名服务连接超时，请稍后重试';
    else if (upstream === 'unauthorized' || upstream === 'forbidden') message = '报名服务鉴权失败，请联系活动负责人';
    else if (upstream === 'kits_lowcode_error_table_config_not_found') message = '报名表配置异常，请联系活动负责人';
    return { ok: false, error: { code: 'upstream_error', message } };
  }
  let data = null;
  try { data = JSON.parse(text); } catch (_) {}
  return { ok: true, recordId: extractRecordId(data) };
}

function extractRecordId(data) {
  if (!data || typeof data !== 'object') return '';
  // 实际返回形如 {"data":"reczz28nMHffFZ3X","traceId":"-"}：data 字符串即记录 ID
  if (typeof data.data === 'string' && data.data.trim()) return data.data.trim();
  const paths = [
    ['data', 'id'],
    ['data', 'recordId'],
    ['data', 'record_id'],
    ['data', 'record', 'id'],
    ['data', 'rows', 0, 'id'],
    ['data', 'data', 'id'],
    ['data', 'data', 'recordId'],
    ['id'],
    ['recordId'],
    ['record_id'],
  ];
  for (const p of paths) {
    let cur = data;
    for (const key of p) {
      if (cur == null) { cur = undefined; break; }
      cur = cur[key];
    }
    if (typeof cur === 'string' && cur.trim()) return cur.trim();
  }
  return '';
}

/* ------------------------- HTTP 服务 ------------------------- */

const JSON_HEADERS = {
  'Content-Type': 'application/json; charset=utf-8',
  'Cache-Control': 'no-store',
  'X-Content-Type-Options': 'nosniff',
};

function sendJson(res, status, payload) {
  if (res.writableEnded || res.destroyed) return;
  res.writeHead(status, JSON_HEADERS);
  res.end(JSON.stringify(payload));
}

function servePage(res) {
  fs.readFile(PAGE_FILE, (err, buf) => {
    if (res.writableEnded || res.destroyed) return;
    if (err) {
      res.writeHead(500, { 'Content-Type': 'text/plain; charset=utf-8', 'Cache-Control': 'no-store' });
      res.end('报名页文件缺失：' + path.basename(PAGE_FILE));
      return;
    }
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'X-Content-Type-Options': 'nosniff',
      'Referrer-Policy': 'no-referrer',
    });
    res.end(buf);
  });
}

function handleRegister(req, res) {
  let responded = false;
  const reply = (status, payload) => {
    if (responded) return;
    responded = true;
    sendJson(res, status, payload);
  };

  const ctype = String(req.headers['content-type'] || '').toLowerCase();
  if (!/^application\/json\b/.test(ctype)) {
    req.resume();
    log('POST /api/register 415 unsupported_media_type');
    return reply(415, { ok: false, error: { code: 'unsupported_media_type', message: '请求格式不正确' } });
  }

  let size = 0;
  const chunks = [];
  req.on('data', (c) => {
    if (responded) return;
    size += c.length;
    if (size > MAX_BODY) {
      log('POST /api/register 413 payload_too_large');
      reply(413, { ok: false, error: { code: 'payload_too_large', message: '提交内容过长' } });
      req.resume(); // 丢弃剩余请求体，避免破坏连接
      return;
    }
    chunks.push(c);
  });

  req.on('end', async () => {
    if (responded) return;
    let body;
    try { body = JSON.parse(Buffer.concat(chunks).toString('utf8') || '{}'); }
    catch (_) { return reply(400, { ok: false, error: { code: 'invalid_request', message: '请求格式不正确' } }); }

    const checked = validateRegistration(body);
    if (checked.error) {
      log('POST /api/register 400', checked.error.code);
      return reply(400, { ok: false, error: checked.error });
    }

    const result = await callConnectorAdd(checked.record);
    if (!result.ok) {
      log('POST /api/register 502', result.error.code);
      return reply(502, { ok: false, error: result.error });
    }
    log('POST /api/register 200 record=' + (result.recordId || '(无返回ID)'));
    reply(200, {
      ok: true,
      record_id: result.recordId || '',
      activity: checked.record.activity,
      warning: checked.warning || '',
    });
  });

  req.on('error', () => {
    reply(400, { ok: false, error: { code: 'invalid_request', message: '请求读取失败' } });
  });
}

function createServer() {
  return http.createServer((req, res) => {
    let pathname = '';
    try {
      pathname = decodeURIComponent(new URL(req.url || '/', 'http://localhost').pathname);
    } catch (_) {
      return sendJson(res, 400, { ok: false, error: { code: 'bad_request', message: '请求地址不合法' } });
    }

    if (req.method === 'GET' && (pathname === '/' || pathname === '/index.html' || pathname === '/' + path.basename(PAGE_FILE))) {
      return servePage(res);
    }
    if (req.method === 'GET' && pathname === '/api/health') {
      return sendJson(res, 200, { ok: true, service: 'activity-registration', activity: ACTIVITY });
    }
    if (req.method === 'POST' && pathname === '/api/register') {
      return handleRegister(req, res);
    }
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Not Found');
  });
}

function startServer() {
  if (!ACTIVITY) {
    log('缺少 ACTIVITY 环境变量，拒绝启动。例：ACTIVITY="活动名称" node server/server.js');
    process.exit(1);
  }
  const server = createServer();
  server.on('error', (err) => {
    if (err.code === 'EADDRINUSE') {
      log(`端口 ${PORT} 已被占用，可用 PORT=其他端口 node server/server.js 重试`);
      process.exit(1);
    }
    log('server error:', err.message);
    process.exit(1);
  });
  server.listen(PORT, HOST, () => {
    log(`listening http://${HOST}:${PORT}  page=${path.basename(PAGE_FILE)}  connector=${CONNECTOR_ENTRY}`);
  });
  const shutdown = (sig) => {
    log('收到 ' + sig + '，正在关闭');
    server.close(() => process.exit(0));
    setTimeout(() => process.exit(0), 1500).unref();
  };
  process.on('SIGINT', () => shutdown('SIGINT'));
  process.on('SIGTERM', () => shutdown('SIGTERM'));
  return server;
}

module.exports = {
  ACTIVITY, APP_NAME, TABLE_NAME, PAGE_FILE,
  validateRegistration, extractRecordId, parseToolResult, callConnectorAdd, createServer, startServer,
};

if (require.main === module) startServer();
