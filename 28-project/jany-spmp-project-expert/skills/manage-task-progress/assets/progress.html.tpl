<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>任务进度</title>
<style>
:root{
  color-scheme:light dark;
  --bg:light-dark(#fff,#1e1e1e);--panel:light-dark(#fff,#292929);--panel2:var(--bg);
  --soft:light-dark(#f7f7f8,#222);--hover:light-dark(#ededee,#313131);
  --line:light-dark(#ebebeb,#303030);--line2:light-dark(#ddd,#404040);
  --txt:light-dark(#181818,#f4f4f4);--txt2:light-dark(#505050,#c5c5c5);--txt3:light-dark(#707070,#a2a2a2);
  --accent:light-dark(#1769ce,#73afff);--todo:light-dark(#e4e4e4,#454545);
  --doing:light-dark(#cfe5ff,#254567);--done:light-dark(#cbecdb,#224f3c);
  --shadow:0 12px 42px #0002,0 2px 8px #0001;
  /* 左侧固定列宽度：里程碑 / 任务 / 负责人 / 估点，改动需与 labelWidth() 同步 */
  --w-mile:100px;--w-task:160px;--w-who:88px;--w-pt:46px;
  --x-task:var(--w-mile);
  --x-who:calc(var(--w-mile) + var(--w-task));
  --x-pt:calc(var(--w-mile) + var(--w-task) + var(--w-who));
  --w-label:calc(var(--w-mile) + var(--w-task) + var(--w-who) + var(--w-pt));
}
*{box-sizing:border-box}
html,body{height:100%}
body{margin:0;background:var(--bg);color:var(--txt);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC",sans-serif;font-size:13px;display:flex;flex-direction:column;overflow:hidden}

/* top bar */
header{display:flex;align-items:center;gap:14px;padding:12px 16px;background:var(--panel);border-bottom:1px solid var(--line);flex-wrap:wrap}
.field{display:flex;align-items:center;gap:8px}
.field-label{color:var(--txt2);font-size:12px;letter-spacing:.3px;white-space:nowrap}
select,input{background:var(--soft);color:var(--txt);border:1px solid var(--line2);border-radius:6px;padding:6px 9px;font:inherit;font-size:12px;outline:none}
select:focus,input:focus{border-color:var(--accent)}
select#project{min-width:300px;max-width:420px}
button{background:var(--txt);color:var(--bg);border:1px solid transparent;border-radius:6px;padding:7px 15px;cursor:pointer;font-size:13px}
button:hover{filter:brightness(1.1)}
button.ghost{background:var(--panel);color:var(--txt);border-color:var(--line2)}
button:disabled{opacity:.5;cursor:not-allowed}
.spacer{flex:1}
.count{color:var(--txt3);font-size:12px;margin-left:2px}

/* legend bar */
.subbar{display:flex;align-items:center;gap:16px;padding:8px 16px 10px;color:var(--txt2);font-size:12px;flex-wrap:wrap}
.legend{display:flex;align-items:center;gap:14px}
.legend>span{display:inline-flex;align-items:center}
.legend i{display:inline-block;margin-right:6px;vertical-align:-1px}
.lg-bar{width:18px;height:10px;border-radius:3px;background:var(--bar-fill)}
.lg-cap{width:17px;height:10px;border-radius:3px;background:var(--todo);border-left:4px solid var(--risk-color);box-sizing:border-box}
.lg-title{color:var(--txt3);font-size:11px;letter-spacing:.4px}
.hint{color:var(--txt3)}

/* warning */
.warn{margin:0 16px 10px;padding:9px 12px;border-radius:8px;border:1px solid #7a5a22;background:rgba(194,118,28,.14);color:light-dark(#855000,#e8c98f);font-size:12px}
.hidden{display:none}

/* gantt shell */
#scroll{flex:1;margin:0 16px 10px;border:1px solid var(--line);border-radius:12px;background:var(--panel2);overflow:auto}
#scroll::-webkit-scrollbar{height:10px;width:10px}
#scroll::-webkit-scrollbar-thumb{background:var(--line2);border-radius:6px}
#scroll::-webkit-scrollbar-track{background:transparent}
#inner{position:relative;min-height:100%}

/* header row */
.head{position:sticky;top:0;z-index:6;display:flex;background:var(--panel2);border-bottom:1px solid var(--line)}
.h-mile{position:sticky;left:0;z-index:9;flex:0 0 var(--w-mile);width:var(--w-mile);padding:0 10px 8px;display:flex;align-items:flex-end;height:58px;background:var(--panel2);border-right:1px solid var(--line);color:var(--txt2);font-size:12px}
.h-task{position:sticky;left:var(--w-mile);z-index:8;flex:0 0 var(--w-task);width:var(--w-task);padding:0 12px 8px;display:flex;align-items:flex-end;height:58px;background:var(--panel2);border-right:1px solid var(--line);color:var(--txt2);font-size:12px}
.h-who{position:sticky;left:var(--x-who);z-index:8;flex:0 0 var(--w-who);width:var(--w-who);padding:0 8px 8px;display:flex;align-items:flex-end;height:58px;background:var(--panel2);border-right:1px solid var(--line);color:var(--txt2);font-size:12px}
.h-pt{position:sticky;left:var(--x-pt);z-index:8;flex:0 0 var(--w-pt);width:var(--w-pt);padding:0 8px 8px;display:flex;align-items:flex-end;height:58px;background:var(--panel2);border-right:1px solid var(--line);color:var(--txt2);font-size:12px;justify-content:flex-end}
.h-time{flex:0 0 auto}
.months{display:flex;height:26px;border-bottom:1px solid var(--line)}
.month{display:flex;align-items:center;padding-left:8px;font-size:11px;color:var(--txt2);border-right:1px solid var(--line);overflow:hidden;white-space:nowrap}
.days{display:flex;height:32px}
.day{display:flex;flex-direction:column;align-items:center;justify-content:center;font-size:10px;color:var(--txt2);border-right:1px solid var(--line);line-height:1.15}
.day b{font-weight:500;font-size:11px;color:#bfbfc4}
.day.weekend{background:var(--soft)}
.day.weekend b{color:var(--txt2)}
.day.today b{color:var(--txt)}
.day.today{background:rgba(55,148,255,.16)}

/* one head cell 28px-ish */
.day{flex:0 0 auto}

/* grid background */
.grid-bg{position:absolute;top:58px;bottom:0;z-index:0;pointer-events:none}
.wk{position:absolute;top:0;bottom:0;background:var(--soft)}
.todayline{position:absolute;top:0;bottom:0;width:1px;background:rgba(55,148,255,.65)}
.todaychip{position:absolute;z-index:8;top:2px;transform:translateX(-50%);background:var(--accent);color:var(--txt);font-size:10px;padding:1px 6px;border-radius:8px;white-space:nowrap}

/* rows */
.rows{position:relative;z-index:1}
.row{display:flex;align-items:stretch;height:var(--row-height);border-bottom:1px solid var(--line)}
.row:last-child{border-bottom:0}
.row:hover{background:var(--soft)}
.row.dragging{opacity:.45}
.label{position:sticky;left:0;z-index:3;flex:0 0 280px;width:280px;display:flex;align-items:center;gap:9px;padding:0 12px;background:var(--panel2);border-right:1px solid var(--line);cursor:grab;user-select:none}
.label:active{cursor:grabbing}
/* 里程碑列：同里程碑的多行合并为一个单元格 */
.mile-cell{position:sticky;left:0;z-index:4;align-self:flex-start;flex:0 0 var(--w-mile);width:var(--w-mile);height:var(--row-height);display:flex;align-items:center;gap:7px;padding:8px 10px;background:var(--panel2);border-right:1px solid var(--line);border-bottom:1px solid var(--line2);color:var(--txt);font-size:12px;line-height:1.3;overflow:hidden}
.mile-name{min-width:0;overflow:hidden;word-break:break-word}
.mile-spacer{flex:0 0 var(--w-mile);width:var(--w-mile);border-right:1px solid var(--line)}
/* 任务列 */
.task-cell{position:sticky;left:var(--x-task);z-index:3;flex:0 0 var(--w-task);width:var(--w-task);display:flex;align-items:center;gap:8px;padding:0 12px;background:var(--panel2);border-right:1px solid var(--line);cursor:grab;user-select:none}
.task-cell:active{cursor:grabbing}
.task-name{min-width:0;font-size:12.5px;color:var(--txt);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* 负责人 / 估点列 */
.who-cell{position:sticky;left:var(--x-who);z-index:3;flex:0 0 var(--w-who);width:var(--w-who);display:flex;align-items:center;gap:5px;padding:0 8px;background:var(--panel2);border-right:1px solid var(--line);font-size:11.5px;color:var(--txt2);overflow:hidden}
.who-avatar{flex:0 0 16px;width:16px;height:16px;border-radius:50%;background:var(--line2);object-fit:cover}
.who-name{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pt-cell{position:sticky;left:var(--x-pt);z-index:3;flex:0 0 var(--w-pt);width:var(--w-pt);display:flex;align-items:center;justify-content:flex-end;padding:0 8px;background:var(--panel2);border-right:1px solid var(--line);font-size:11.5px;color:var(--txt);font-variant-numeric:tabular-nums;overflow:hidden}
.dot{flex:0 0 8px;width:8px;height:8px;border-radius:50%}
.lbl-text{min-width:0;display:flex;flex-direction:column;gap:2px}
.lbl-name{font-size:12.5px;color:var(--txt);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lbl-mile{font-size:11px;color:var(--txt3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.track{position:relative;height:var(--row-height);flex:0 0 auto}

/* ---------- 条形：主体色 = 任务状态，左端 4px 色条 = 风险 ---------- */
.st-todo{--bar-fill:var(--todo);--bar-text:var(--txt)}
.st-doing{--bar-fill:var(--doing);--bar-text:var(--txt)}
.st-done{--bar-fill:var(--done);--bar-text:var(--txt)}
.risk-high{--risk-color:#ff5a52}
.risk-mid{--risk-color:#ffb020}
.risk-normal{--risk-color:transparent}

.bar{position:absolute;top:15px;height:28px;box-sizing:border-box;border-radius:6px;
  display:flex;align-items:center;overflow:hidden;cursor:pointer;user-select:none;
  background:var(--bar-fill);
  transition:filter .13s ease}
.bar::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--risk-color)}
.bar:hover{filter:brightness(.94);outline:1px solid var(--txt3)}
.bar span{padding:0 8px 0 13px;font-size:11px;font-weight:500;line-height:1;color:var(--bar-text);
  letter-spacing:.2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;pointer-events:none;
  text-shadow:none}
/* 拖拽边缘：hover 出两条细竖线，不再遮挡条形 */
.handle{position:absolute;top:2px;bottom:2px;width:9px;cursor:ew-resize;opacity:0;transition:opacity .12s}
.handle::after{content:"";position:absolute;top:2px;bottom:2px;left:50%;width:2px;margin-left:-1px;border-radius:2px;background:rgba(255,255,255,.8)}
.handle.l{left:-1px}
.handle.r{right:-1px}
.bar:hover .handle{opacity:1}

/* ---------- 视图切换 ---------- */
.seg{display:flex;border:1px solid var(--line2);border-radius:7px;overflow:hidden;background:var(--soft)}
.seg-btn{background:transparent;color:var(--txt2);border:0;border-radius:0;padding:6px 14px;font-size:12.5px;cursor:pointer}
.seg-btn:hover{background:var(--line);filter:none}
.seg-btn.active{background:#3d3d41;color:var(--txt)}

/* ---------- 卡片视图 ---------- */
#board{flex:1;margin:0 16px 10px;border:1px solid var(--line);border-radius:12px;background:var(--panel2);overflow:auto;display:none}
#board.on{display:block}
#board::-webkit-scrollbar{height:10px;width:10px}
#board::-webkit-scrollbar-thumb{background:var(--line2);border-radius:6px}
.board-grid{display:grid;align-items:stretch;min-width:100%}
.bhead{position:sticky;top:0;z-index:6;display:flex;align-items:center;gap:7px;padding:9px 12px;background:var(--panel2);border-bottom:1px solid var(--line);border-right:1px solid var(--line);font-size:12px;color:var(--txt2);white-space:nowrap}
.bhead.lane{left:0;z-index:8;font-size:11.5px;color:var(--txt3)}
.bhead .bcount{color:var(--txt3);font-size:11px}
.hsw{width:14px;height:8px;border-radius:2px;background:var(--bar-fill);flex:0 0 14px}
.blane{position:sticky;left:0;z-index:5;display:flex;align-items:flex-start;gap:8px;padding:10px 12px;background:var(--panel2);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
.lane-avatar{flex:0 0 22px;width:22px;height:22px;border-radius:50%;background:var(--line2);object-fit:cover}
.lane-initial{flex:0 0 22px;width:22px;height:22px;border-radius:50%;background:var(--line2);color:var(--txt2);font-size:11px;display:flex;align-items:center;justify-content:center}
.blane-info{min-width:0;display:flex;flex-direction:column;gap:2px}
.lane-name{font-size:12.5px;color:var(--txt);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.lane-meta{font-size:11px;color:var(--txt3);white-space:nowrap}
.bcell{display:flex;flex-direction:column;gap:8px;padding:8px;min-height:68px;border-right:1px solid var(--line);border-bottom:1px solid var(--line);transition:background .1s,box-shadow .1s}
.bcell.drop-on{background:rgba(55,148,255,.10);box-shadow:inset 0 0 0 1px rgba(55,148,255,.5)}
.bempty{color:var(--txt3);font-size:11px;text-align:center;padding:14px 0;border:1px dashed rgba(255,255,255,.06);border-radius:8px}

.card{position:relative;border:1px solid var(--line2);border-radius:8px;background:var(--panel);padding:8px 9px 8px 13px;cursor:grab;user-select:none;
  transition:background .12s,border-color .12s,box-shadow .12s}
.card::before{content:"";position:absolute;left:0;top:7px;bottom:7px;width:3px;border-radius:3px;background:var(--risk-color)}
.card:hover{background:var(--soft);border-color:#4b4b51}
.card:active{cursor:grabbing}
.card.drag-src{opacity:.28;border-style:dashed}
.card.writing{border-color:rgba(55,148,255,.65);box-shadow:0 0 0 1px rgba(55,148,255,.18)}
.card.risk-normal{--risk-color:rgba(255,255,255,.16)}
.card.done{background:var(--soft)}
.card.done .card-name{color:var(--txt3);text-decoration:line-through}
.drag-ghost{transform:rotate(1.6deg);box-shadow:0 16px 36px rgba(0,0,0,.6);border-color:#5b5b62;cursor:grabbing}
body.card-dragging{cursor:grabbing}
.card-top{display:flex;align-items:flex-start;gap:6px}
.card-name{flex:1;min-width:0;font-size:12.5px;line-height:1.42;color:var(--txt);
  display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;word-break:break-word}
.risk-chip{flex:0 0 auto;font-size:10px;line-height:1.6;padding:0 5px;border-radius:4px;border:1px solid transparent;white-space:nowrap}
.risk-chip.high{color:light-dark(#b42c26,#ff9b95);border-color:rgba(255,90,82,.45);background:rgba(255,90,82,.14)}
.risk-chip.mid{color:light-dark(#8d5100,#efc274);border-color:rgba(255,176,32,.4);background:rgba(255,176,32,.12)}
.card-meta{display:flex;align-items:center;gap:7px;flex-wrap:wrap;margin-top:6px;font-size:11px;color:var(--txt3)}
.card-mile{max-width:100%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.card-mile i{display:inline-block;width:5px;height:5px;border-radius:50%;margin-right:4px;vertical-align:1px}
.card-pt{color:var(--txt2);font-variant-numeric:tabular-nums}
.card-date{margin-top:3px;font-size:11px;color:var(--txt3);font-variant-numeric:tabular-nums}

/* empty */
.empty{padding:40px 16px;color:var(--txt3);text-align:center;font-size:12.5px}

/* status bar */
footer{display:flex;align-items:center;gap:10px;padding:7px 16px;border-top:1px solid var(--line);background:var(--panel);color:var(--txt2);font-size:12px;min-height:34px}
.status{color:#4ec9b0}
.status.err{color:#f48771}

/* modal */
/* 弹窗层级必须高于全屏页（.page 是 30），否则在项目计划页里会被压在下面看不见 */
.overlay{position:fixed;inset:0;background:rgba(0,0,0,.6);display:flex;align-items:center;justify-content:center;padding:24px;z-index:45;backdrop-filter:blur(2px)}
.overlay.hidden{display:none}
.panel{background:var(--panel);border:1px solid var(--line2);border-radius:14px;padding:20px;width:min(560px,100%);max-height:82vh;overflow:auto;box-shadow:0 18px 50px rgba(0,0,0,.55)}
.panel.wide{width:min(760px,100%)}
.panel h2{font-size:15px;font-weight:600;margin:0 0 4px}
.panel .sub{color:var(--txt3);font-size:12px;margin:0 0 16px}
.form{display:grid;grid-template-columns:1fr 1fr;gap:12px}
.form label{display:flex;flex-direction:column;gap:6px;font-size:12px;color:var(--txt2)}
.form label.full{grid-column:1 / -1}
.form input,.form select{width:100%}
.ro{margin-top:14px;padding:10px 12px;border:1px dashed var(--line2);border-radius:8px;color:var(--txt2);font-size:12px;background:rgba(255,255,255,.02)}
.actions{display:flex;gap:10px;justify-content:flex-end;margin-top:18px}
/* 新增和编辑计划 */
#planEditOverlay{background:rgba(0,0,0,.57);backdrop-filter:none;padding:16px}
#planEditOverlay .plan-panel{width:min(500px,100%);max-height:calc(100dvh - 32px);
  background:light-dark(#fff,#191919);border:1px solid light-dark(#ddd,#505050);
  border-radius:14px;padding:22px 20px 16px;box-shadow:0 16px 40px #0003}
.pl-head h2{margin:0;font-size:17px;line-height:24px;font-weight:600}
.pl-form{display:grid;gap:16px;margin-top:22px}
.pl-form .fld{display:grid;gap:8px;min-width:0}
.pl-form label{font-size:13px;line-height:18px;color:var(--txt2)}
.pl-form input{width:100%;height:40px;padding:0 12px;font-size:14px;
  border:1px solid light-dark(#ddd,#383838);border-radius:8px;background:light-dark(#f6f6f6,#2b2b2b)}
.pl-form input::placeholder{color:light-dark(#747474,#999)}
.pl-form input:hover{border-color:light-dark(#bbb,#505050)}
.pl-form input:focus{border-color:#777;outline:none}
.pl-actions{display:flex;justify-content:flex-end;gap:10px;margin-top:15px}
.pl-actions button{height:36px;padding:0 15px;border-radius:9px;font-size:14px}
.pl-text{background:transparent;border:1px solid light-dark(#ddd,#393939);color:var(--txt)}
.pl-text:hover{background:var(--hover)}
.pl-primary{background:light-dark(#171717,#ededed);color:light-dark(#fff,#191919);font-weight:600}
.pl-primary:hover{opacity:.9}
.task-name{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.muted{color:var(--txt3)}

/* ---------- 项目计划独立页 ---------- */
.page{position:fixed;inset:0;z-index:30;background:var(--bg);display:flex;flex-direction:column}
.page.hidden{display:none}
.page-head{display:flex;align-items:center;gap:14px;padding:14px 18px;border-bottom:1px solid var(--line);
  background:var(--panel2);flex:0 0 auto;position:relative;z-index:40;
  /* 全局 header 带 flex-wrap:wrap，这里必须显式 nowrap，否则按钮会掉行 */
  flex-wrap:nowrap;white-space:nowrap}
.page-head>button,.page-head>.field,.page-head>.add-wrap{flex:0 0 auto}
.page-head .page-title{flex:0 1 auto}
.page-head .spacer{flex:1 1 auto;min-width:10px}
/* 窗口偏窄时先让副标题让位，保证右侧按钮不掉行 */
@media (max-width:980px){
  .page-head{gap:10px}
  .page-head .page-sub{display:none}
  .page-head>button{padding:7px 12px;font-size:12.5px}
}
.page-title{display:flex;flex-direction:column;gap:2px;min-width:0}
.page-title h1{font-size:15px;font-weight:600;margin:0;white-space:nowrap}
.page-sub{font-size:12px;color:var(--txt3);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.page-bar{display:flex;align-items:center;gap:12px;padding:12px 20px;border-bottom:1px solid var(--line);
  font-size:12px;flex:0 0 auto;background:rgba(255,255,255,.012)}
.page-foot{padding:11px 20px;border-top:1px solid var(--line);font-size:11.5px;color:var(--txt3);flex:0 0 auto;line-height:1.65}
.plan-table-wrap{flex:1 1 auto;overflow:auto;padding:0 20px 16px}
.plan-table{min-width:830px;padding-top:8px}
/* 六列：勾选 / 任务 / 估点 / 第几天开始 / 第几天结束 / 操作
   里程碑由分组头承载，行内不再重复空列，避免中段大片留白；
   任务列封顶 460px，让估点与天数三列整体左移，不被整行空白推远 */
.pt-head,.pt-row,.pg-head{display:grid;
  grid-template-columns:40px minmax(240px,460px) 76px 116px 116px 104px;
  gap:12px;align-items:center;justify-content:start}
.pt-head{position:sticky;top:0;z-index:3;background:var(--bg);
  padding:9px 12px 10px;border-bottom:1px solid var(--line2);
  font-size:11.5px;color:var(--txt2);letter-spacing:.2px}
.pt-head .pt-mile{display:none}
.pt-head .pt-task{padding-left:18px}
.pt-row{padding:0 12px;height:36px;border-bottom:1px solid var(--line);font-size:12.5px;line-height:1.3}
.pt-row .pt-mile{display:none}
.pt-cb{display:flex;align-items:center;justify-content:center}
.pt-cb input{margin:0}
.pt-mile,.pt-task{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pt-task{padding-left:18px}
.pt-pt{text-align:right;color:var(--txt2);font-variant-numeric:tabular-nums;padding-right:6px}
.pt-day{color:var(--txt2);font-variant-numeric:tabular-nums;white-space:nowrap}
.pt-day.empty{color:var(--txt3);padding:0;text-align:left;font-size:12.5px}
.pt-act{display:flex;gap:8px;justify-content:flex-end}
/* 行内输入框：平时像文字，悬停/聚焦才显出可编辑 */
.ci{width:100%;min-width:0;background:transparent;border:1px solid transparent;border-radius:6px;
  padding:5px 8px;color:var(--txt);font:inherit;font-size:12.5px;line-height:1.35;outline:none;
  transition:background .12s ease,border-color .12s ease,color .12s ease}
.ci:hover{background:var(--line);border-color:var(--line2)}
.ci:focus{background:var(--panel);border-color:var(--accent);color:var(--txt);box-shadow:0 0 0 2px rgba(55,148,255,.14)}
.ci::placeholder{color:var(--txt3)}
.ci-task{padding-left:18px}
.ci-pt{text-align:right;color:var(--txt2);font-variant-numeric:tabular-nums}
.ci-pt:focus{color:var(--txt)}
input.ci[type=number]{font-variant-numeric:tabular-nums}
input.ci[type=number]::-webkit-inner-spin-button,
input.ci[type=number]::-webkit-outer-spin-button{-webkit-appearance:none;margin:0}
.pt-act button{display:inline-flex;align-items:center;justify-content:center;height:24px;padding:0 10px;
  font-size:11.5px;line-height:1;border-radius:6px}
.pt-empty{padding:40px 10px;text-align:center;color:var(--txt3);font-size:12.5px}
/* 里程碑分组：组头与行同列宽，保证各列严格对齐 */
.pt-group{border-bottom:1px solid var(--line2)}
.pt-group:last-child{border-bottom:0}
.pg-head{padding:9px 12px;background:rgba(255,255,255,.035);font-size:12.5px;cursor:pointer;
  border-bottom:1px solid var(--line)}
.pg-head:hover{background:rgba(255,255,255,.06)}
.pg-toggle{grid-column:2 / 7;display:inline-flex;align-items:center;gap:8px;min-width:0;padding:0;
  border:0;background:none;color:var(--txt);font-size:12.5px;font-weight:600;text-align:left;cursor:pointer}
.pg-toggle:hover{filter:none;color:var(--txt)}
.pg-caret{flex:0 0 auto;display:inline-block;color:var(--txt3);font-size:9px;line-height:1;transition:transform .15s ease}
.pg-head.collapsed .pg-caret{transform:rotate(-90deg)}
.pg-name{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pg-count{flex:0 0 auto;color:var(--txt3);font-weight:400;font-size:11.5px;font-variant-numeric:tabular-nums}
.pt-group .pt-row:last-child{border-bottom:0}
.pt-group .pt-row:nth-child(2n){background:rgba(255,255,255,.014)}
.pt-group .pt-row:hover{background:var(--line)}
.page-bar button{padding:4px 11px;font-size:11.5px}
input[type=checkbox],input[type=radio]{accent-color:var(--accent);width:14px;height:14px}
input[type=radio]{margin:0;cursor:pointer}
.pg-head.selected{background:rgba(55,148,255,.12);box-shadow:inset 3px 0 0 var(--accent)}

/* ---------- 新增计划：主按钮 + 极简菜单（只留主标题） ---------- */
.add-wrap{position:relative;display:flex;align-items:center}
.add-btn{display:inline-flex;align-items:center;gap:7px;padding:7px 11px;border-radius:8px;
  background:var(--panel);color:var(--txt);border:1px solid var(--line2);font-size:12.5px;line-height:1;
  transition:background .15s ease,border-color .15s ease,color .15s ease}
.add-btn:hover{background:var(--line2);border-color:#4b4b50;filter:none}
.add-btn:active{background:var(--hover)}
.add-btn[aria-expanded="true"]{background:var(--soft);border-color:var(--accent);color:var(--txt)}
.add-btn .plus{transition:opacity .18s ease,color .18s ease}
.add-btn[aria-expanded="true"] .plus{color:var(--txt)}
.add-btn .chev{color:var(--txt2);transition:transform .18s ease,color .18s ease}
.add-btn[aria-expanded="true"] .chev{transform:rotate(180deg);color:var(--accent)}
.add-btn:focus-visible{outline:2px solid var(--accent);outline-offset:2px}

.menu{position:fixed;top:0;right:0;min-width:176px;padding:5px;z-index:1200;
  background:var(--panel);border:1px solid var(--line2);border-radius:11px;
  box-shadow:0 16px 40px rgba(0,0,0,.62),inset 0 1px 0 rgba(255,255,255,.03);
  transform-origin:top right;animation:menuIn .13s ease-out}
.menu.hidden{display:none}
@keyframes menuIn{from{opacity:0;transform:translateY(-6px) scale(.97)}to{opacity:1;transform:none}}
.menu button{display:flex;align-items:center;gap:10px;width:100%;padding:9px 10px;border:0;
  border-radius:8px;background:transparent;color:var(--txt);font-size:12.5px;line-height:1.2;text-align:left}
.menu button+button{margin-top:2px}
.menu button .ico{display:inline-flex;color:var(--txt2);transition:color .15s ease}
.menu button:hover,.menu button:focus-visible{background:rgba(55,148,255,.14);filter:none;outline:none}
.menu button:hover .ico,.menu button:focus-visible .ico{color:var(--accent)}

/* ---------- 批量导入计划 ---------- */
.batch-drop{display:flex;align-items:center;gap:10px;padding:12px;border:1px dashed var(--line2);
  border-radius:10px;background:rgba(255,255,255,.02)}
.batch-drop.drag{border-color:var(--accent);background:rgba(55,148,255,.1)}
.batch-drop .name{flex:1;min-width:0;font-size:12px;color:var(--txt2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.batch-preview{margin-top:12px;max-height:36vh;overflow:auto;border:1px solid var(--line);border-radius:10px}
.bp-head,.bp-row{display:grid;grid-template-columns:26px 140px minmax(170px,1fr) 60px 78px 78px;gap:8px;padding:6px 10px;font-size:11.5px}
.bp-head{position:sticky;top:0;z-index:1;background:var(--panel2);color:var(--txt2);border-bottom:1px solid var(--line2)}
.bp-row{border-bottom:1px solid var(--line)}
.bp-row.bad{background:rgba(244,135,113,.12)}
.bp-row>div{min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bp-row .num{text-align:right;color:var(--txt2);font-variant-numeric:tabular-nums}
.bp-row .idx{color:var(--txt3);font-variant-numeric:tabular-nums}
.bp-row .why{grid-column:1 / -1;color:#f48771;font-size:11px;white-space:normal;padding-bottom:2px}
.bp-empty{padding:18px 12px;text-align:center;color:var(--txt3);font-size:12px;line-height:1.7}
/* 弹窗只有主标题：标题与内容之间留出呼吸感 */
#batchOverlay .panel>h2{margin-bottom:14px}
.batch-sum{margin-top:10px;font-size:12px;color:var(--txt2)}
/* 窄屏：压缩列宽与间距，保持六列对齐不横向裁切 */
@media (max-width:980px){
  .page-bar{padding:10px 14px}
  .plan-table-wrap{padding:0 14px 12px}
  .plan-table{min-width:660px}
  .pt-head,.pt-row,.pg-head{grid-template-columns:34px minmax(150px,1fr) 62px 92px 92px 92px;gap:9px}
  .pt-head{padding:8px 10px}
  .pt-row{padding:0 10px;height:34px}
  .pg-head{padding:8px 10px}
  .pt-task,.pt-head .pt-task{padding-left:12px}
  .pt-pt{padding-right:2px}
  .pt-act button{padding:0 8px}
  .pg-toggle{grid-column:2 / 7}
}

/* 工作区 */
:root{--gutter:clamp(12px,2.2vw,32px)}
header{padding:22px var(--gutter) 12px;background:var(--bg);gap:12px;border:0}
header h1{margin:0;font-size:21px;font-weight:600;letter-spacing:-.5px}
header svg,.seg svg{width:16px;height:16px;fill:none;stroke:currentColor;stroke-width:1.8;stroke-linecap:round;stroke-linejoin:round;pointer-events:none}
#import,.seg-btn{display:inline-flex;align-items:center;justify-content:center;gap:7px;white-space:nowrap;font-weight:500}
#import{border-radius:20px;height:36px;padding:0 16px}
select#project{min-width:0;width:min(290px,36vw);background:var(--bg);height:36px;border-radius:10px;font-size:13px}
.subbar{padding:10px var(--gutter) 16px;gap:18px}
.seg{padding:3px;border:none;border-radius:11px;gap:2px}
.seg-btn{padding:7px 13px;border-radius:8px;font-size:13px}
.seg-btn.active{background:var(--panel);color:var(--txt);box-shadow:0 1px 4px #0002}
.legend{gap:12px}
.legend+.legend{padding-left:18px;border-left:1px solid var(--line2)}
.lg-bar,.hsw{width:9px;height:9px;flex-basis:9px;border-radius:50%}
.lg-cap{width:11px;height:11px;background:var(--soft);border-radius:3px;outline:1px solid var(--line)}
#scroll,#board{margin:0 var(--gutter);border-radius:14px;border-color:var(--line2);background:var(--bg)}
.head,.head>[class^="h-"],.bhead,.blane{background:var(--soft)}
.h-mile,.h-task,.h-who,.h-pt{align-items:center;padding-bottom:0;font-weight:500}
.month{font-weight:500;color:var(--txt);font-size:12px}
.day b{color:var(--txt)}
.day.today,.day.today b{color:var(--bg);background:var(--doing)}
.todayline{background:var(--doing)}
.row:last-child{border-bottom:1px solid var(--line)}
.row:hover,.row:hover :is(.task-cell,.who-cell,.pt-cell){background:color-mix(in srgb,var(--accent) 5%,var(--bg))}
.who-avatar,.lane-avatar{background:var(--hover)}
.card,.card.done{border-radius:11px;box-shadow:0 1px 2px #00000008;padding:12px 14px}
.card:hover{border-color:var(--txt3)}
.card-name,.task-name{font-size:13px}
.bhead{padding:14px}
.bcount{padding:1px 6px;background:var(--hover);border-radius:10px}
.bcell{padding:10px;gap:10px}
footer{padding:12px var(--gutter);background:var(--bg);border:0;font-size:12px;flex-wrap:wrap}
.status{color:var(--txt3)}
.status.err,.bp-row .why{color:light-dark(#b33226,#ff9587)}
.overlay{background:#0005}
.panel,.panel.plan-panel,.menu{box-shadow:var(--shadow)}
.panel{border-radius:18px}
:focus-visible{outline:2px solid var(--accent);outline-offset:2px}
@media(max-width:790px){
  header{gap:8px;padding-top:14px}
  .subbar,.legend{gap:9px}
  .legend+.legend{padding-left:9px}
  .lg-title{display:none}
  .seg-btn{padding:6px 9px}
}
@media(max-width:680px){

  header h1{font-size:18px}


  .subbar{padding-block:0 10px;justify-content:space-between}
  .legend{font-size:11px}
  .legend+.legend{border:0;padding:0}
  footer{font-size:11px;gap:4px}
  .hint{display:none}

}

.task-meta{display:none}
.seg-btn.active{background:light-dark(white,#404040)}
.legend .lg-title{font-size:11px}
@media(max-width:790px){
  :root{--w-mile:0px;--w-task:184px;--lane:100px;--card-min:142px}
  .h-mile,.mile-cell,.mile-spacer,.who-cell,.h-who,.pt-cell,.h-pt{display:none}
  .task-cell{flex-direction:column;align-items:stretch;justify-content:center;gap:3px}
  .task-meta{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;font-size:11px;color:var(--txt3)}
  .blane{padding:10px 6px;gap:4px;flex-wrap:wrap;align-content:flex-start}
  .bhead{padding:12px 8px}
  .card,.card.done{padding:10px}
  .bcell{padding:6px}
  .legend .lg-title{display:none}
}
@media(max-width:520px){
  .subbar .count{display:none}
}

/* 紧凑的项目导航和时间轴 */
header{flex-wrap:nowrap;padding:16px var(--gutter) 14px;gap:9px}
header h1{font-size:17px;white-space:nowrap}
.divider{color:var(--txt3);font-size:16px}
header select#project{flex:0 1 auto;min-width:0;width:254px;max-width:100%;border:0;
  color:var(--txt2);font-size:13px;padding:4px 0;height:30px;cursor:pointer}
header select#project:hover{background:var(--soft)}
#import{height:32px;padding:0 13px;font-size:12px;gap:6px}
.subbar{padding:0 var(--gutter);gap:14px;flex-wrap:nowrap}
#viewSeg{background:none;gap:19px;padding:0;border-radius:0;flex-shrink:0}
#viewSeg .seg-btn{background:none;border-radius:0;color:var(--txt3);padding:11px 1px;box-shadow:none;border-bottom:2px solid transparent}
#viewSeg .seg-btn:hover,#viewSeg .active{color:var(--txt)}
#viewSeg .active{border-color:var(--txt)}
#dates:not([hidden]){display:flex;align-items:center;border:1px solid var(--line2);border-radius:9px;margin-bottom:5px}
#dates button{background:none;color:var(--txt2);padding:0 6px;display:grid;place-items:center;height:27px;font-size:12px;white-space:nowrap}
#dates button:hover{background:var(--hover)}
#dates svg{width:15px;height:15px;stroke:currentColor;stroke-width:1.5;fill:none}
#scroll,#board{border-radius:0;border-width:1px 0;margin:0 var(--gutter);flex:0 1 auto;min-height:0}
#inner{min-height:0}
.head,.head>[class^="h-"],.blane,.bhead{background:var(--bg)}
.months,.day,.h-mile,.h-task,.h-who,.mile-cell,.task-cell,.who-cell{border-right:none}
.months{border-bottom:0}
.day.today,.day.today b{background:transparent;color:var(--accent);font-weight:700}
.day.today{box-shadow:inset 0 -2px var(--accent)}
.todayline{background:var(--accent);opacity:.65}
.wk,.day.weekend{background:light-dark(#f8f8f8,#242424)}
.task-cell,.h-task{padding-inline:7px}
.task-meta{font-size:11px;color:var(--txt3)}
.task-cell{gap:5px}
.bar{border-radius:7px;justify-content:center}
.bar span{font-size:12px}
.bar::before{width:3px}
.bar.st-doing{--bar-text:light-dark(#164b86,#c2dfff)}
.bar.st-done{--bar-text:light-dark(#155336,#c0f1d7)}
.lg-bar.st-doing,.hsw.st-doing{background:var(--accent)}
.lg-bar.st-done,.hsw.st-done{background:#4cad83}
.key{display:flex;gap:18px;align-items:center;justify-content:center;flex-wrap:wrap;color:var(--txt2);padding:16px var(--gutter);font-size:12px}
.key .legend.hidden+.legend{border:none;padding:0}
.key .lg-cap{border-radius:2px;background:var(--hover)}
footer{margin-top:auto;padding-bottom:15px;justify-content:flex-end}
footer:has(.status:empty){display:none}
#scroll::-webkit-scrollbar,#board::-webkit-scrollbar{height:6px;width:6px}
@media(max-width:420px){
  header{gap:4px}
  header h1{font-size:15px}
  #import{padding:0 9px}
  #import svg{display:none}
  .key{gap:8px}
}
</style>
</head>
<body>
<header>
  <h1>任务管理</h1>
  <span class="divider" aria-hidden="true">/</span>
  <select id="project" aria-label="签约项目" title="进行中的签约项目"></select>
  <span class="spacer"></span>
  <button id="import" type="button"><svg viewBox="0 0 24 24"><path d="M12 3v12m-5-5 5 5 5-5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/></svg>导入计划</button>
</header>
<div class="subbar">
  <div class="seg" id="viewSeg">
    <button type="button" class="seg-btn active" data-view="gantt"><svg viewBox="0 0 24 24"><path d="M3 5h9M8 12h12M5 19h10" stroke-width="3"/></svg>甘特图</button>
    <button type="button" class="seg-btn" data-view="board"><svg viewBox="0 0 24 24"><rect x="3" y="4" width="7" height="16" rx="2"/><rect x="14" y="4" width="7" height="11" rx="2"/></svg>卡片</button>
  </div>
  <span class="spacer"></span>
  <span class="count" id="count"></span>
  <div id="dates">
    <button type="button" aria-label="前一周" data-step="-7"><svg viewBox="0 0 16 16"><path d="M10 4 6 8l4 4"/></svg></button>
    <button type="button" data-step="0">今天</button>
    <button type="button" aria-label="后一周" data-step="7"><svg viewBox="0 0 16 16"><path d="m6 4 4 4-4 4"/></svg></button>
  </div>

</div>

<div id="warn" class="warn hidden"></div>

<div id="scroll">
  <div id="inner">
    <div class="head">
      <div class="h-mile">里程碑</div>
      <div class="h-task">任务</div>
      <div class="h-who">负责人</div>
      <div class="h-pt">估点</div>
      <div class="h-time">
        <div class="months" id="months"></div>
        <div class="days" id="days"></div>
      </div>
    </div>
    <div class="grid-bg" id="gridBg"></div>
    <div class="rows" id="gantt-rows"></div>
  </div>
</div>

<div id="board"></div>

<div class="key">  <div class="legend" id="legendStatus" title="主体颜色表示任务状态">
    <span class="lg-title">状态</span>
    <span><i class="lg-bar st-todo"></i>未启动</span>
    <span><i class="lg-bar st-doing"></i>进行中</span>
    <span><i class="lg-bar st-done"></i>已完成</span>
  </div>
  <div class="legend" title="左端色条表示风险等级">
    <span class="lg-title">风险</span>
    <span><i class="lg-cap risk-high"></i>高风险</span>
    <span><i class="lg-cap risk-mid"></i>中风险</span>
    <span><i class="lg-cap risk-normal"></i>正常</span>
  </div></div>
<footer role="status"><span id="status" class="status"></span></footer>

<!-- 编辑任务 -->
<div id="editOverlay" class="overlay hidden">
  <div class="panel">
    <h2>编辑任务</h2>
    <p class="sub" id="editSub"></p>
    <div class="form">
      <label class="full">里程碑<input id="eMile" type="text"></label>
      <label class="full">任务<input id="eTask" type="text"></label>
      <label>任务状态<select id="eStatus"></select></label>
      <label>估点<input id="ePoint" type="number" step="0.01" min="0"></label>
    </div>
    <div class="ro" id="eDates"></div>
    <div class="actions">
      <button id="editCancel" class="ghost" type="button">取消</button>
      <button id="editSave" type="button">确定并写入</button>
    </div>
  </div>
</div>

<!-- 导入计划：独立全屏页面（非弹窗），列表可直接维护「项目计划」表 -->
<div id="importPage" class="page hidden">
  <header class="page-head">
    <button id="importBack" class="ghost" type="button">← 返回甘特</button>
    <div class="page-title">
      <h1>项目计划</h1>
      <span class="page-sub" id="importProj"></span>
    </div>
    <span class="spacer"></span>
    <div class="field">
      <span class="field-label">第 1 天对应日期</span>
      <input id="startDate" type="date" value="__START_DATE__">
    </div>
    <div class="add-wrap">
      <button id="planAdd" class="add-btn" type="button" aria-haspopup="menu" aria-expanded="false" aria-controls="planAddMenu" title="新增计划：单个创建或批量导入">
        <svg class="plus" width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><path d="M12 5v14M5 12h14"/></svg>
        <span>新增计划</span>
        <svg class="chev" width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 9l6 6 6-6"/></svg>
      </button>
    </div>
    <button id="importConfirm" type="button">导入到任务进度</button>
  </header>

  <div class="page-bar">
    <span id="importSummary" class="muted"></span>
    <span class="spacer"></span>
    <button id="planClearSel" class="ghost" type="button" title="清空当前勾选">清空选择</button>
    <span id="importStatus" class="status"></span>
  </div>

  <div class="plan-table-wrap">
    <div class="plan-table" id="planTable">
      <div class="pt-head">
        <div class="pt-cb"></div>
        <div class="pt-mile">里程碑</div>
        <div class="pt-task">任务</div>
        <div class="pt-pt">估点</div>
        <div class="pt-day">第几天开始</div>
        <div class="pt-day">第几天结束</div>
        <div class="pt-act">操作</div>
      </div>
      <div id="planRows"></div>
    </div>
  </div>

  <div class="page-foot">
    <span class="muted">任务 / 估点 / 第几天可直接在行内改，回车或点别处即落库；「第几天」留空表示未排期，导入时该端取第 1 天日期。双击行可改里程碑。</span>
  </div>
</div>

<!-- 计划条目编辑 -->
<div id="planEditOverlay" class="overlay hidden">
  <div class="panel plan-panel" role="dialog" aria-modal="true" aria-labelledby="planEditTitle">
    <div class="pl-head">
      <h2 id="planEditTitle">编辑计划</h2>
    </div>
    <div class="pl-form">
      <div class="fld full">
        <label for="pMile">里程碑</label>
        <input id="pMile" type="text" placeholder="选填">
      </div>
      <div class="fld full">
        <label for="pTask">任务</label>
        <input id="pTask" type="text" placeholder="必填，例如：手机号登录">
      </div>
      <div class="fld">
        <label for="pPoint">估点</label>
        <input id="pPoint" type="number" step="0.01" min="0" placeholder="0">
      </div>
      <div class="fld">
        <label for="pDayStart">第几天开始</label>
        <input id="pDayStart" type="number" step="1" min="1" placeholder="留空表示未排期">
      </div>
      <div class="fld">
        <label for="pDayEnd">第几天结束</label>
        <input id="pDayEnd" type="number" step="1" min="1" placeholder="留空表示未排期">
      </div>
    </div>
    <div class="pl-actions">
      <button id="planEditCancel" class="pl-text" type="button">取消</button>
      <button id="planEditSave" class="pl-primary" type="button">保存</button>
    </div>
  </div>
</div>

<!-- 批量导入计划：上传 CSV / TSV / JSON，预览校验后逐条写入「项目计划」表 -->
<div id="batchOverlay" class="overlay hidden">
  <div class="panel wide">
    <h2>批量导入计划</h2>
    <div class="batch-drop" id="batchDrop">
      <input id="batchFile" type="file" accept=".csv,.tsv,.txt,.json" hidden>
      <button id="batchPick" class="ghost" type="button">选择文件</button>
      <span class="name" id="batchFileName">未选择文件（也可拖入到这里）</span>
      <button id="batchTpl" class="ghost" type="button">下载模板</button>
    </div>
    <div class="batch-preview" id="batchPreview">
      <div class="bp-empty">拖入或选择 CSV / TSV / JSON 文件，在此预览与校验<br>列：里程碑、任务、估点、第几天开始、第几天结束（后三列可留空）</div>
    </div>
    <div class="batch-sum" id="batchSummary"></div>
    <div class="actions">
      <button id="batchCancel" class="ghost" type="button">取消</button>
      <button id="batchWrite" type="button" disabled>写入 0 条</button>
    </div>
  </div>
</div>

<!-- 新增计划菜单：置于 body 顶层，避免被页面内层叠上下文压制 -->
<div id="planAddMenu" class="menu hidden" role="menu" aria-labelledby="planAdd">
        <button type="button" role="menuitem" data-act="single" tabindex="-1">
          <span class="ico" aria-hidden="true"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 8.5v7M8.5 12h7"/></svg></span>单个创建
        </button>
        <button type="button" role="menuitem" data-act="batch" tabindex="-1">
          <span class="ico" aria-hidden="true"><svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V4"/><path d="M7.5 8.5L12 4l4.5 4.5"/><path d="M4 16v2.5A1.5 1.5 0 005.5 20h13a1.5 1.5 0 001.5-1.5V16"/></svg></span>批量导入
        </button>
      </div>

<script src="timus-cred.js"></script>
<script>
const CONF=(function(){const raw=__CONF__;const c=(typeof window!=="undefined"&&window.__TIMUS_CRED__)||{};raw.base=c.apiBase||"";raw.token=c.token||"";raw.relay=(c&&c.relay)||raw.relay||"";return raw})();
const CRED_MISSING=!CONF.token||!CONF.base;
const DATA=__PLAN_DATA__;
const DAY=86400000;
const MIN_DAYS=30;    /* 时间轴至少铺 30 天：列宽自适应，超长任务再多则按需延长 */
const DAY_W_MAX=44;   /* 单元格宽度上限：列不再被拉宽 */
const labelWidth=()=>matchMedia("(max-width:790px)").matches?184:394;
const ROW_H=58;
document.documentElement.style.setProperty("--row-height",ROW_H+"px");
const STATUSES=(DATA.status_options&&DATA.status_options.length)?DATA.status_options:["未启动","进行中","已完成"];
const MILE_COLORS=["#4d9de0","#e0a44d","#5fbf7f","#c98be0","#e07a7a","#4dc9c9","#b0b04d"];

let currentProject=DATA.selected_project||"";
let rows=[];
let plansLoaded=false;
let dragIndex=null;
let dayWidth=28,startMs=0,dayCount=0,trackW=0;
const FIELDS=DATA.fields||{};
const F_TASK=FIELDS.task||{};
const F_PLAN=FIELDS.plan||{};
const F_PID=FIELDS.project_id||"S.项目ID";
let loadSerial=0;
let view="gantt";        /* gantt | board */

/* 记住上次选的签约项目：只存项目 ID 在本机，不进令牌、不写平台 */
const LS_PROJECT="timus.progress.project";
function lastProject(){try{return localStorage.getItem(LS_PROJECT)||""}catch(e){return ""}}
function rememberProject(id){try{if(id)localStorage.setItem(LS_PROJECT,id)}catch(e){}}

function pad(n){return String(n).padStart(2,"0")}
function parseDay(s){const m=String(s||"").match(/(\d{4})-(\d{2})-(\d{2})/);return m?Date.UTC(+m[1],+m[2]-1,+m[3]):null}
function fmtDay(ms){const d=new Date(ms);return d.getUTCFullYear()+"-"+pad(d.getUTCMonth()+1)+"-"+pad(d.getUTCDate())+" 00:00:00"}
function fmtShort(ms){return ms==null?"未排期":fmtDay(ms).slice(0,10)}
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))}
function statusClass(s){return s==="已完成"?"st-done":(s==="进行中"?"st-doing":"st-todo")}
function mileColor(m){let h=0;const s=String(m||"");for(let i=0;i<s.length;i++)h=(h*31+s.charCodeAt(i))>>>0;return MILE_COLORS[h%MILE_COLORS.length]}
function setStatus(text,isErr){const el=document.getElementById("status");el.textContent=text;el.className="status"+(isErr?" err":"")}
function dayDiff(a,b){return Math.round((b-a)/DAY)}
function todayMs(){const n=new Date();return Date.UTC(n.getFullYear(),n.getMonth(),n.getDate())}

function fieldValue(row,name){const items=(row&&row.payloadFieldList)||[];for(const item of items)if(item.name===name)return item.value;return null}
function fieldText(row,name){const value=fieldValue(row,name);if(Array.isArray(value))return (value[0]&&value[0].text)||"";return value==null?"":String(value)}
function fieldNum(row,name){const value=fieldValue(row,name);if(Array.isArray(value))return Number((value[0]&&value[0].text)||0)||0;return Number(value)||0}
function fieldRaw(row,name){const value=fieldValue(row,name);if(Array.isArray(value))return (value[0]&&value[0].text)||"";return value}
function planDay(row,name){const raw=fieldRaw(row,name);if(raw===""||raw==null)return null;const n=Math.round(Number(raw));return Number.isFinite(n)?n:null}

/* 兼容三种返回：Text/AutoNumber 直接值、Lookup/User 数组、Formula 的 {type,value:[...]} */
function fieldPicks(row,name){
  const value=fieldValue(row,name);
  if(value==null||value==="")return [];
  if(Array.isArray(value))return value.map(x=>x&&(x.text||x.name)).filter(Boolean);
  if(typeof value==="object"){
    const inner=Array.isArray(value.value)?value.value:[value.value];
    return inner.map(x=>x&&(typeof x==="object"?(x.text||x.name):x)).filter(x=>x!=null&&x!=="");
  }
  return [String(value)];
}
function fieldUserName(row,name){const value=fieldValue(row,name);if(Array.isArray(value)&&value[0])return value[0].name||value[0].en_name||value[0].text||"";return fieldPicks(row,name)[0]||""}
function fieldAvatar(row,name){const value=fieldValue(row,name);if(Array.isArray(value)&&value[0])return value[0].avatar_url||"";return ""}
/* User 字段的 open_id：写回 S.负责人 必须用它 */
function fieldUserId(row,name){const value=fieldValue(row,name);if(Array.isArray(value)&&value[0])return value[0].id||"";return ""}
/* 风险系数 → high / mid / normal（取平台值里的关键字，未配置按正常处理） */
function riskKey(row,name){
  const s=fieldPicks(row,name).join("");
  if(/高/.test(s))return "high";
  if(/中/.test(s))return "mid";
  return "normal";
}
function riskLabel(row){return row.风险==="high"?"高风险":row.风险==="mid"?"中风险":"正常"}
function fmtPoint(v){const n=Number(v);return isFinite(n)?String(Number(n.toFixed(2))):"0"}

/* ---------- 改动基线 ----------
   自动保存按字段比对：BASE_STATE 存 record id -> 上次落库时的字段快照，
   写之前只挑出变化的字段，见后面的 changedFields()。 */
const BASE_STATE=new Map();
const rowChain=new Map();   /* record id -> 该行写入串行链，连续拖动时后写覆盖前写 */

/* ---------- 分页读取：带缓存 + 计时 ----------
   网关单次往返 1.2–1.6s 且抖动大，能少发一次就少等一次。
   缓存只在同一项目重复切换时命中；任何写入后用 invalidate() 精确失效。 */
const CACHE=new Map();          /* key = table|projectId -> rows */
function cacheKey(table,pid){return table+"|"+pid}
function invalidate(table,pid){if(pid==null)CACHE.clear();else CACHE.delete(cacheKey(table,pid))}

/* 最近一次耗时，状态栏用它告诉用户「慢在网络还是慢在数据」 */
let lastTiming={tasks:null,plans:null,rows:0};
function timingText(){
  const bits=[];
  if(lastTiming.tasks!=null)bits.push("任务 "+lastTiming.rows+" 条 "+lastTiming.tasks.toFixed(1)+"s");
  if(lastTiming.plans!=null)bits.push("计划 用时 "+lastTiming.plans.toFixed(1)+"s");
  return bits.join(" · ");
}

async function fetchPage(table,fieldNames,projectId){
  const serial=loadSerial,key=cacheKey(table,projectId);
  if(CACHE.has(key))return CACHE.get(key);
  const t0=performance.now();
  const all=[];let pageNum=1;
  const fieldList=fieldNames.filter(Boolean).map(name=>({name:name}));
  while(true){
    const body={appName:CONF.app,tableName:table,record:{
      queryFieldList:[{name:F_PID,value:projectId,operator:"eq"}],
      payloadFieldList:fieldList}};
    const res=await apiPost(CONF.pagePath+"?pageNum="+pageNum+"&pageSize=200",body);
    if(serial!==loadSerial)return [];
    const batch=(res&&res.rows)||[];
    all.push(...batch);
    const total=Number((res&&res.total)||0);
    if(!batch.length||all.length>=total)break;
    pageNum++;
  }
  CACHE.set(key,all);
  const ms=performance.now()-t0;
  if(table===CONF.taskTable){lastTiming.tasks=ms/1000;lastTiming.rows=all.length}
  else lastTiming.plans=ms/1000;
  return all;
}

async function loadProject(id){
  const serial=++loadSerial;
  currentProject=id;
  rows=[];DATA.plans=[];plansLoaded=false;plansLoading=null;
  allPlans=[];checkedPlans.clear();expandedMiles.clear();currentMileGroup="";   /* 计划页状态随项目切换清空 */
  lastTiming={tasks:null,plans:null,rows:0};
  document.getElementById("warn").classList.add("hidden");
  if(!id){render();setStatus("");return}
  const projName=(DATA.projects.find(p=>p.id===id)||{}).name||id;
  /* 首屏优先吃生成页面时预取的任务：命中就是零等待直出，未命中再走 record/page */
  let taskRows=null;
  if(DATA.prefill&&DATA.prefill.project===id&&Array.isArray(DATA.prefill.rows)){
    taskRows=DATA.prefill.rows;DATA.prefill=null;
    CACHE.set(cacheKey(CONF.taskTable,id),taskRows);
    lastTiming.rows=taskRows.length;
  }
  try{
    if(!taskRows){setStatus("正在读取「"+projName+"」的任务…");taskRows=await fetchPage(CONF.taskTable,Object.values(F_TASK),id)}
    if(serial!==loadSerial)return;
    rows=taskRows.map(r=>({
      id:r.id||"",
      project_id:id,
      "里程碑":fieldText(r,F_TASK.milestone),
      "任务状态":fieldText(r,F_TASK.status),
      "任务":fieldText(r,F_TASK.task),
      "估点":Number(fieldNum(r,F_TASK.point).toFixed(2)),
      "负责人":fieldUserName(r,F_TASK.owner),
      "负责人ID":fieldUserId(r,F_TASK.owner),
      "头像":fieldAvatar(r,F_TASK.owner),
      "风险":riskKey(r,F_TASK.risk),
      "start":fieldText(r,F_TASK.start).slice(0,10),
      "end":fieldText(r,F_TASK.end).slice(0,10)
    }));
    /* 载入即视为「与平台一致」，保存时据此跳过未改动的行 */
    BASE_STATE.clear();
    rows.forEach(markClean);
    setStatus(lastTiming.tasks==null?"":timingText());
  }catch(err){
    if(serial!==loadSerial)return;
    setStatus("读取项目数据失败："+err.message,true);
  }
  render();
}

/* 项目计划按需加载：只在打开「导入计划」时读一次，之后走缓存 */
let plansLoading=null;
async function ensurePlans(){
  if(plansLoaded)return true;
  if(plansLoading)return plansLoading;
  const pid=currentProject,serial=loadSerial;
  plansLoading=(async()=>{
    try{
      const planRows=await fetchPage(CONF.planTable,Object.values(F_PLAN),pid);
      if(serial!==loadSerial)return false;
      DATA.plans=planRows.map(p=>({
        id:p.id||"",                       /* 编辑/删除要用记录 ID */
        project_id:pid,
        "里程碑":fieldText(p,F_PLAN.milestone),
        "任务":fieldText(p,F_PLAN.task),
        "估点":Number(fieldNum(p,F_PLAN.point).toFixed(2)),
        "第几天开始":planDay(p,F_PLAN.day_start),
        "第几天结束":planDay(p,F_PLAN.day_end)
      }));
      plansLoaded=true;
      return true;
    }catch(err){
      if(serial===loadSerial)setImportStatus("读取项目计划失败："+err.message,true);
      return false;
    }finally{if(serial===loadSerial)plansLoading=null}
  })();
  return plansLoading;
}

async function apiPost(path,payload){
  const urls=[];
  if(CONF.base)urls.push(CONF.base+path);
  if(CONF.relay)urls.push(CONF.relay+path);
  const tried=[];
  for(const url of urls){
    const short=url.replace(/^https?:\/\//,"").split("?")[0].slice(0,46);
    let res;
    try{res=await fetch(url,{method:"POST",headers:{"Authorization":"Bearer "+CONF.token,"Content-Type":"application/json","Accept":"application/json"},body:JSON.stringify(payload)})}
    catch(err){tried.push(short+" 连接失败("+err.name+")");continue}
    let data;
    try{data=await res.json()}
    catch(e){tried.push(short+" 返回非 JSON(HTTP "+res.status+")");continue}
    if(data.errorCode)throw new Error(data.errorMessage||data.errorCode);
    if(!res.ok){tried.push(short+" HTTP "+res.status);continue}
    return data.data||data;
  }
  const detail=tried.length?("："+tried.join("；")):"";
  throw new Error("请求未送达平台"+detail+"。请确认本地转发器已启动，或改用系统浏览器打开页面");
}

/* ---------- 转发器健康检查：避免拖完 8 条才发现写不进去 ---------- */
let RELAY_OK=null;
function relayOrigin(){return CONF.relay?CONF.relay.replace(/\/relay\/?$/,""):""}
async function checkRelay(){
  if(!relayOrigin()){RELAY_OK=false;showRelayWarn();return false}
  try{
    const res=await fetch(relayOrigin()+"/ping",{method:"GET",cache:"no-store"});
    RELAY_OK=res.ok;
  }catch(err){RELAY_OK=false}
  if(RELAY_OK)hideRelayWarn();else showRelayWarn();
  return RELAY_OK;
}
function showRelayWarn(){
  let el=document.getElementById("relayWarn");
  if(!el){
    el=document.createElement("div");el.id="relayWarn";
    el.style.cssText="position:fixed;left:0;right:0;top:0;z-index:60;background:#5c1f1f;color:#ffd9d9;font:12px/1.5 inherit;padding:8px 14px;border-bottom:1px solid #8d3b3b";
    document.body.appendChild(el);
  }
  el.textContent="⚠ 本地转发器（"+relayOrigin().replace(/^https?:\/\//,"")+"）未响应，读写平台都会失败。请让助手启动 csp_relay.py 后刷新本页，或用系统浏览器打开。";
  el.style.display="block";
}
function hideRelayWarn(){const el=document.getElementById("relayWarn");if(el)el.style.display="none"}

function computeRange(){
  let min=Infinity,max=-Infinity;
  rows.forEach(r=>{const s=parseDay(r.start),e=parseDay(r.end);if(s!=null)min=Math.min(min,s);if(e!=null)max=Math.max(max,e)});
  if(!isFinite(min)){min=todayMs();max=min+DAY*9}
  if(!isFinite(max)||max<min)max=min+DAY*9;
  min-=DAY;max+=DAY*2;
  let n=dayDiff(min,max)+1;
  if(n<MIN_DAYS)n=MIN_DAYS;          /* 不足 30 天时向后补足，起点不动 */
  const scroll=document.getElementById("scroll");
  const avail=Math.max(320,(scroll?scroll.clientWidth:900)-labelWidth()-2);
  dayWidth=Math.max(24,Math.min(DAY_W_MAX,Math.floor(avail/n)));   /* 列宽自适应：30 天更宽松，超宽则被 44px 上限约束 */
  trackW=n*dayWidth;
  startMs=min;dayCount=n;
  const todayButton=document.querySelector('#dates [data-step="0"]');
  todayButton.disabled=todayMs()<min||todayMs()>=min+n*DAY;
  todayButton.title=todayButton.disabled?"今天不在任务时间范围内":"定位到今天";
}

function renderHead(){
  const months=document.getElementById("months"),days=document.getElementById("days");
  months.innerHTML="";days.innerHTML="";
  let i=0;
  while(i<dayCount){
    const cur=new Date(startMs+i*DAY);
    const y=cur.getUTCFullYear(),m=cur.getUTCMonth();
    let len=0;
    while(i+len<dayCount){const d=new Date(startMs+(i+len)*DAY);if(d.getUTCFullYear()!==y||d.getUTCMonth()!==m)break;len++}
    const cell=document.createElement("div");
    cell.className="month";cell.style.width=(len*dayWidth)+"px";cell.style.flex="0 0 "+(len*dayWidth)+"px";
    cell.textContent=y+"年"+(m+1)+"月";
    months.appendChild(cell);
    i+=len;
  }
  const today=todayMs();
  for(let k=0;k<dayCount;k++){
    const ms=startMs+k*DAY,d=new Date(ms),wd=d.getUTCDay();
    const cell=document.createElement("div");
    cell.className="day"+((wd===0||wd===6)?" weekend":"")+(ms===today?" today":"");
    cell.style.width=dayWidth+"px";cell.style.flex="0 0 "+dayWidth+"px";
    const b=document.createElement("b");b.textContent=String(d.getUTCDate());
    const s=document.createElement("span");s.textContent="日一二三四五六"[wd];
    cell.appendChild(b);cell.appendChild(s);
    days.appendChild(cell);
  }
}

function renderBg(){
  const bg=document.getElementById("gridBg");
  bg.innerHTML="";
  bg.style.left=labelWidth()+"px";bg.style.width=trackW+"px";
  const today=todayMs();
  for(let k=0;k<dayCount;k++){
    const ms=startMs+k*DAY,wd=new Date(ms).getUTCDay();
    if(wd===0||wd===6){
      const el=document.createElement("div");el.className="wk";
      el.style.left=(k*dayWidth)+"px";el.style.width=dayWidth+"px";
      bg.appendChild(el);
    }
    if(ms===today){
      const line=document.createElement("div");line.className="todayline";
      line.style.left=(k*dayWidth+dayWidth/2)+"px";bg.appendChild(line);
    }
  }
}

function barGeom(row){
  const s=parseDay(row.start)??parseDay(row.end)??startMs;
  const e=parseDay(row.end)??s;
  return {s:s,e:e,left:dayDiff(startMs,s)*dayWidth,width:Math.max(dayWidth,dayDiff(s,e)*dayWidth+dayWidth)};
}

/* 条形文字随宽度自适应：宽条 "N天"，窄条只留数字，再窄就不显示 */
function setBarLabel(bar,width,days){
  const txt=bar.querySelector("span");
  if(!txt)return;
  if(width<26){txt.style.display="none";return}
  txt.style.display="";
  txt.textContent=width<44?String(days):days+"天";
  txt.style.paddingLeft=width<44?"8px":"13px";
}

function groupMilestones(){
  const groups=[];
  rows.forEach((row,index)=>{
    const mile=row.里程碑||"未分里程碑";
    const last=groups[groups.length-1];
    if(last&&last.mile===mile)last.count++;
    else groups.push({mile:mile,start:index,count:1});
  });
  return groups;
}

function render(){
  if(view==="board"){renderBoard();updateCount();return}
  renderGantt();
  updateCount();
}

function renderGantt(){
  computeRange();
  renderHead();
  renderBg();
  const box=document.getElementById("gantt-rows");box.innerHTML="";
  const time=document.querySelector(".h-time");
  time.style.width=trackW+"px";
  if(!rows.length){
    const d=document.createElement("div");d.className="empty";
    d.textContent=currentProject?"该项目暂无任务进度。点右上角「导入计划」从项目计划批量导入。":"请先从左上角「签约项目」下拉框选择项目";
    box.appendChild(d);
  }
  const groups=groupMilestones();
  const merged=new Map();
  groups.forEach(g=>merged.set(g.start,g.count));
  rows.forEach((row,index)=>{
    const line=document.createElement("div");line.className="row";
    const count=merged.get(index);
    if(count){
      const mc=document.createElement("div");mc.className="mile-cell";
      mc.style.height=(count*ROW_H)+"px";
      const dot=document.createElement("span");dot.className="dot";dot.style.background=mileColor(row.里程碑);
      const mt=document.createElement("span");mt.className="mile-name";mt.textContent=row.里程碑||"未分里程碑";
      mc.appendChild(dot);mc.appendChild(mt);
      line.appendChild(mc);
    }else{
      const sp=document.createElement("div");sp.className="mile-spacer";line.appendChild(sp);
    }
    const label=document.createElement("div");label.className="task-cell";label.draggable=true;
    const nm=document.createElement("span");nm.className="task-name";nm.textContent=(index+1)+". "+(row.任务||"(未命名任务)");
    label.appendChild(nm);
    const meta=document.createElement("span");meta.className="task-meta";
    meta.textContent=[row.里程碑||"未分组",row.负责人||"未指派",fmtPoint(row.估点)+" 点"].join(" · ");
    label.appendChild(meta);
    label.title=(row.里程碑||"")+" / "+(row.任务||"")+" · "+fmtShort(parseDay(row.start))+" → "+fmtShort(parseDay(row.end))
      +" · 负责人 "+(row.负责人||"未指派")+" · 估点 "+fmtPoint(row.估点)+" · 风险 "+riskLabel(row);

    const who=document.createElement("div");who.className="who-cell";
    if(row.负责人){
      if(row.头像){const img=document.createElement("img");img.className="who-avatar";img.src=row.头像;img.alt="";who.appendChild(img)}
      const wn=document.createElement("span");wn.className="who-name";wn.textContent=row.负责人;who.appendChild(wn);
    }else{
      const wn=document.createElement("span");wn.className="who-name";wn.textContent="未指派";wn.style.color="var(--txt3)";who.appendChild(wn);
    }
    who.title="负责人："+(row.负责人||"未指派");

    const pt=document.createElement("div");pt.className="pt-cell";
    pt.textContent=fmtPoint(row.估点);pt.title="估点："+fmtPoint(row.估点);

    const track=document.createElement("div");track.className="track";track.style.width=trackW+"px";track.style.flex="0 0 "+trackW+"px";
    const g=barGeom(row);
    const days=dayDiff(g.s,g.e)+1;
    const bar=document.createElement("div");
    bar.className="bar "+statusClass(row.任务状态)+" risk-"+row.风险;
    bar.dataset.rid=row.id||"";          /* 风险回查后按 id 就地改样式 */
    bar.style.left=g.left+"px";bar.style.width=g.width+"px";
    const txt=document.createElement("span");
    const left=document.createElement("div");left.className="handle l";
    const right=document.createElement("div");right.className="handle r";
    bar.appendChild(txt);bar.appendChild(left);bar.appendChild(right);
    setBarLabel(bar,g.width,days);
    bar.title=(row.任务状态||"未启动")+" · 风险"+(row.风险==="high"?"高":row.风险==="mid"?"中":"正常")+" · "+days+"天"

    left.addEventListener("mousedown",ev=>startDrag(ev,row,bar,"left"));
    right.addEventListener("mousedown",ev=>startDrag(ev,row,bar,"right"));
    bar.addEventListener("mousedown",ev=>{if(ev.target===left||ev.target===right)return;startDrag(ev,row,bar,"move")});

    track.appendChild(bar);
    line.appendChild(label);line.appendChild(who);line.appendChild(pt);line.appendChild(track);

    label.addEventListener("dragstart",ev=>{dragIndex=index;line.classList.add("dragging");ev.dataTransfer.effectAllowed="move";ev.dataTransfer.setData("text/plain",String(index))});
    label.addEventListener("dragend",()=>{line.classList.remove("dragging");dragIndex=null});
    line.addEventListener("dragover",ev=>ev.preventDefault());
    line.addEventListener("drop",ev=>{ev.preventDefault();if(dragIndex===null||dragIndex===index)return;const moved=rows.splice(dragIndex,1)[0];rows.splice(index,0,moved);render()});

    box.appendChild(line);
  });
}

/* ---------- 卡片视图：纵向负责人泳道 × 横向三状态列 ---------- */
function statusOf(row){
  const s=row.任务状态;
  return STATUSES.indexOf(s)>=0?s:STATUSES[0];
}
function mdText(s){
  const ms=parseDay(s);
  if(ms==null)return "未排期";
  const d=new Date(ms);
  return pad(d.getUTCMonth()+1)+"-"+pad(d.getUTCDate());
}
function dateText(row){
  const s=parseDay(row.start),e=parseDay(row.end);
  if(s==null&&e==null)return "未排期";
  return mdText(row.start)+" → "+mdText(row.end);
}
/* 泳道：按人数汇总，未指派固定沉底 */
function buildLanes(){
  const map=new Map(),counts=Object.fromEntries(STATUSES.map(s=>[s,0]));
  rows.forEach(r=>{
    const key=r.负责人||"";
    if(!map.has(key))map.set(key,{name:r.负责人||"",id:r.负责人ID||"",avatar:r.头像||"",count:0,pts:0,cards:new Map()});
    const lane=map.get(key),status=statusOf(r);
    counts[status]++;
    if(!lane.cards.has(status))lane.cards.set(status,[]);
    lane.cards.get(status).push(r);
    lane.count++;lane.pts+=Number(r.估点)||0;
    if(!lane.id&&r.负责人ID)lane.id=r.负责人ID;
    if(!lane.avatar&&r.头像)lane.avatar=r.头像;
  });
  const named=Array.from(map.values()).filter(l=>l.name).sort((a,b)=>b.count-a.count||a.name.localeCompare(b.name,"zh"));
  if(map.has(""))named.push(map.get(""));
  return {lanes:named,counts};
}

function renderBoard(){
  const board=document.getElementById("board");
  board.innerHTML="";
  if(!rows.length){
    const d=document.createElement("div");d.className="empty";
    d.textContent=currentProject?"该项目暂无任务进度。点右上角「导入计划」从项目计划批量导入。":"请先从左上角「签约项目」下拉框选择项目";
    board.appendChild(d);return;
  }
  const {lanes,counts}=buildLanes();
  const grid=document.createElement("div");grid.className="board-grid";
  grid.style.gridTemplateColumns="var(--lane,150px) repeat("+STATUSES.length+",minmax(var(--card-min,200px),1fr))";

  const corner=document.createElement("div");corner.className="bhead lane";corner.textContent="负责人";
  grid.appendChild(corner);
  STATUSES.forEach(st=>{
    const h=document.createElement("div");h.className="bhead";
    const sw=document.createElement("i");sw.className="hsw "+statusClass(st);
    const nm=document.createElement("span");nm.textContent=st;
    const cn=document.createElement("span");cn.className="bcount";cn.textContent=counts[st];
    h.appendChild(sw);h.appendChild(nm);h.appendChild(cn);
    grid.appendChild(h);
  });

  lanes.forEach(lane=>{
    const isNone=!lane.name;
    const label=document.createElement("div");label.className="blane";
    if(lane.avatar){const img=document.createElement("img");img.className="lane-avatar";img.src=lane.avatar;img.alt="";label.appendChild(img)}
    else{const ini=document.createElement("div");ini.className="lane-initial";ini.textContent=isNone?"?":(lane.name.slice(0,1));label.appendChild(ini)}
    const info=document.createElement("div");info.className="blane-info";
    const nm=document.createElement("div");nm.className="lane-name";nm.textContent=isNone?"未指派":lane.name;if(isNone)nm.style.color="var(--txt3)";
    const mt=document.createElement("div");mt.className="lane-meta";mt.textContent=lane.count+" 个任务 · "+fmtPoint(lane.pts)+" 点";
    info.appendChild(nm);info.appendChild(mt);label.appendChild(info);
    grid.appendChild(label);

    STATUSES.forEach(st=>{
      const cell=document.createElement("div");cell.className="bcell";
      cell.dataset.status=st;
      cell.dataset.owner=lane.name;
      cell.dataset.ownerId=lane.id||"";
      cell.dataset.avatar=lane.avatar;
      if(isNone||!lane.id)cell.dataset.nodrop="1";
      const list=(lane.cards.get(st)||[])
        .sort((a,b)=>(parseDay(a.start)??8e15)-(parseDay(b.start)??8e15));
      if(!list.length){
        const e=document.createElement("div");e.className="bempty";e.textContent="—";cell.appendChild(e);
      }else{
        list.forEach(r=>cell.appendChild(cardEl(r)));
      }
      grid.appendChild(cell);
    });
  });
  board.appendChild(grid);
}

function cardEl(row){
  const card=document.createElement("div");
  card.className="card risk-"+row.风险+(row.任务状态==="已完成"?" done":"")+(row._writing?" writing":"");
  card.dataset.rid=row.id||"";          /* 风险回查后按 id 就地改样式 */
  card.dataset.id=row.id||"";
  const top=document.createElement("div");top.className="card-top";
  const nm=document.createElement("div");nm.className="card-name";nm.textContent=row.任务||"(未命名任务)";
  top.appendChild(nm);
  if(row.风险==="high"||row.风险==="mid"){
    const chip=document.createElement("span");chip.className="risk-chip "+row.风险;
    chip.textContent=row.风险==="high"?"高":"中";top.appendChild(chip);
  }
  card.appendChild(top);

  const meta=document.createElement("div");meta.className="card-meta";
  const mile=document.createElement("span");mile.className="card-mile";
  const dot=document.createElement("i");dot.style.background=mileColor(row.里程碑);
  mile.appendChild(dot);mile.appendChild(document.createTextNode(row.里程碑||"未分里程碑"));
  const pt=document.createElement("span");pt.className="card-pt";pt.textContent=fmtPoint(row.估点)+" 点";
  meta.appendChild(mile);meta.appendChild(pt);
  card.appendChild(meta);

  const dt=document.createElement("div");dt.className="card-date";dt.textContent=dateText(row);
  card.appendChild(dt);

  card.title=(row.里程碑||"")+" / "+(row.任务||"")+"\n"+dateText(row)+" · 估点 "+fmtPoint(row.估点)
    +"\n负责人 "+(row.负责人||"未指派")+" · 状态 "+(row.任务状态||"未启动")+" · 风险 "+riskLabel(row);
  card.addEventListener("pointerdown",ev=>startCardDrag(ev,row,card));
  return card;
}

/* ---------- 卡片拖拽：改状态 / 改负责人，松手即写库 ---------- */
let cardDragState=null;
function startCardDrag(ev,row,card){
  if(ev.button!==0)return;
  if(cardDragState)return;
  ev.preventDefault();
  const startX=ev.clientX,startY=ev.clientY;
  const rect=card.getBoundingClientRect();
  const board=document.getElementById("board");
  let ghost=null,moved=false,target=null,done=false;
  cardDragState={row:row};

  function cleanup(){
    window.removeEventListener("pointermove",onMove);
    window.removeEventListener("pointerup",onUp);
    window.removeEventListener("keydown",onKey);
    if(ghost)ghost.remove();
    if(target)target.classList.remove("drop-on");
    card.classList.remove("drag-src");
    document.body.classList.remove("card-dragging");
    cardDragState=null;
  }
  function onMove(e){
    const dx=e.clientX-startX,dy=e.clientY-startY;
    if(!moved){
      if(Math.abs(dx)<5&&Math.abs(dy)<5)return;
      moved=true;
      ghost=card.cloneNode(true);
      ghost.className=card.className+" drag-ghost";
      ghost.style.cssText="position:fixed;left:"+rect.left+"px;top:"+rect.top+"px;width:"+rect.width+"px;z-index:90;pointer-events:none;margin:0";
      document.body.appendChild(ghost);
      card.classList.add("drag-src");
      document.body.classList.add("card-dragging");
    }
    ghost.style.left=(rect.left+dx)+"px";
    ghost.style.top=(rect.top+dy)+"px";
    const el=document.elementFromPoint(e.clientX,e.clientY);
    const cell=el&&el.closest?el.closest(".bcell"):null;
    const ok=cell&&!cell.dataset.nodrop?cell:null;
    if(target&&target!==ok)target.classList.remove("drop-on");
    target=ok;
    if(target)target.classList.add("drop-on");
    const br=board.getBoundingClientRect();
    if(e.clientY<br.top+46)board.scrollTop-=16;
    else if(e.clientY>br.bottom-46)board.scrollTop+=16;
    if(e.clientX<br.left+48)board.scrollLeft-=16;
    else if(e.clientX>br.right-48)board.scrollLeft+=16;
  }
  function finish(commit){
    if(done)return;
    done=true;
    const cell=target;
    cleanup();
    if(!moved){openEditor(row);return}
    if(!commit||!cell)return;
    const st=cell.dataset.status,owner=cell.dataset.owner,ownerId=cell.dataset.ownerId;
    if(st===statusOf(row)&&(row.负责人||"")===owner)return;   /* 落回原位不发请求 */
    applyCardMove(row,{status:st,owner,ownerId,avatar:cell.dataset.avatar});
  }
  function onUp(){finish(true)}
  function onKey(e){if(e.key==="Escape"){e.preventDefault();finish(false)}}
  window.addEventListener("pointermove",onMove);
  window.addEventListener("pointerup",onUp);
  window.addEventListener("keydown",onKey);
}

function applyCardMove(row,patch){
  const before={st:row.任务状态,owner:row.负责人,ownerId:row.负责人ID,avatar:row.头像};
  const changes=[];
  if(patch.status!==statusOf(row)){row.任务状态=patch.status;changes.push("状态→"+patch.status)}
  if((row.负责人||"")!==patch.owner&&patch.ownerId){
    row.负责人=patch.owner;row.负责人ID=patch.ownerId;row.头像=patch.avatar;changes.push("负责人→"+patch.owner);
  }
  if(!changes.length)return;
  const fields=[];
  if(row.任务状态!==before.st)fields.push({name:"S.任务状态",value:row.任务状态});
  if(row.负责人!==before.owner)fields.push({name:"S.负责人",value:[{id:row.负责人ID}]});
  const label=row.任务||"";
  if(CRED_MISSING||!row.id){
    setStatus("已移动「"+label+"」（只读模式，未写入平台）",true);
    render();return;
  }
  row._writing=true;
  render();
  const prev=rowChain.get(row.id)||Promise.resolve();
  const task=prev.then(async()=>{
    try{
      await apiPost(CONF.editPath,{appName:CONF.app,tableName:CONF.taskTable,record:{id:row.id,payloadFieldList:fields}});
      markClean(row);        /* 状态已落库，基线跟上，避免被判成待保存 */
      row._writing=false;
      setStatus("已保存「"+label+"」："+changes.join("，"));
      render();
      /* 状态/负责人变了，平台风险系数会重算，回查刷新 */
      await refreshRisk(row,true);
      return;
    }catch(err){
      row.任务状态=before.st;row.负责人=before.owner;row.负责人ID=before.ownerId;row.头像=before.avatar;
      row._writing=false;
      setStatus("写入失败，已还原「"+label+"」："+err.message,true);
    }
    render();
  });
  rowChain.set(row.id,task.catch(()=>{}));
}

function updateCount(){
  const total=rows.reduce((s,r)=>s+(Number(r.估点)||0),0);
  document.getElementById("count").textContent=rows.length?(rows.length+" 个任务 · "+Number(total.toFixed(2))+" 点"):"";
}

/* 按开始时间升序重排；未排期沉底，同开始时间按结束时间，再按原顺序（保持稳定） */
function sortByStart(){
  rows=rows.map((r,i)=>({r:r,i:i})).sort(function(a,b){
    const sa=parseDay(a.r.start),sb=parseDay(b.r.start);
    if(sa==null&&sb==null)return a.i-b.i;
    if(sa==null)return 1;
    if(sb==null)return -1;
    if(sa!==sb)return sa-sb;
    const ea=parseDay(a.r.end),eb=parseDay(b.r.end);
    if(ea!=null&&eb!=null&&ea!==eb)return ea-eb;
    return a.i-b.i;
  }).map(x=>x.r);
}

function startDrag(event,row,bar,mode){
  event.preventDefault();event.stopPropagation();
  const ox=event.clientX,s0=parseDay(row.start),e0=parseDay(row.end);
  let moved=false;
  function move(evt){
    const dx=evt.clientX-ox;
    if(!moved&&Math.abs(dx)<4)return;
    moved=true;
    const delta=Math.round(dx/dayWidth)*DAY;
    if(mode==="move"){
      const dur=e0-s0,s=Math.max(startMs,s0+delta);
      row.start=fmtDay(s);row.end=fmtDay(s+dur);
    }
    else if(mode==="left"){row.start=fmtDay(Math.min(e0,Math.max(startMs,s0+delta)))}
    else{row.end=fmtDay(Math.max(s0,e0+delta))}
    const g=barGeom(row);
    bar.style.left=g.left+"px";bar.style.width=g.width+"px";
    setBarLabel(bar,g.width,dayDiff(g.s,g.e)+1);
    updateCount();
  }
  function up(){
    window.removeEventListener("mousemove",move);window.removeEventListener("mouseup",up);
    if(!moved){openEditor(row);return}
    const name=row.任务||"";
    sortByStart();
    render();
    /* 松手即落库：只提交真正变化的起止/状态字段 */
    autoSaveRow(row).then(ok=>{
      if(ok)setStatus("已保存「"+name+"」的排期，并按开始时间重排（早的在上）");
    });
  }
  window.addEventListener("mousemove",move);window.addEventListener("mouseup",up);
}

/* ---------- 编辑弹框 ---------- */
let editing=null;
function openEditor(row){
  editing=row;
  document.getElementById("editSub").textContent=(row.记录来源==="新增"?"新增记录（尚未写入平台）":"记录 ID："+(row.id||"-"));
  document.getElementById("eMile").value=row.里程碑||"";
  document.getElementById("eTask").value=row.任务||"";
  const sel=document.getElementById("eStatus");sel.innerHTML="";
  STATUSES.forEach(s=>{const o=document.createElement("option");o.value=s;o.textContent=s;if(s===row.任务状态)o.selected=true;sel.appendChild(o)});
  if(!row.任务状态)sel.value="未启动";
  document.getElementById("ePoint").value=Number(row.估点||0).toFixed(2);
  const s=parseDay(row.start),e=parseDay(row.end);
  document.getElementById("eDates").textContent="起止日期："+fmtShort(s)+" → "+fmtShort(e)+"（"+(dayDiff(s,e)+1)+" 天）· 起止请拖动甘特图条形调整";
  document.getElementById("editOverlay").classList.remove("hidden");
  document.getElementById("eTask").focus();
}
function closeEditor(){document.getElementById("editOverlay").classList.add("hidden");editing=null}

document.getElementById("editCancel").addEventListener("click",closeEditor);
document.getElementById("editOverlay").addEventListener("click",ev=>{if(ev.target.id==="editOverlay")closeEditor()});

document.getElementById("editSave").addEventListener("click",async()=>{
  if(!editing)return;
  const mile=document.getElementById("eMile").value.trim();
  const task=document.getElementById("eTask").value.trim();
  const state=document.getElementById("eStatus").value||"未启动";
  const point=Number(document.getElementById("ePoint").value||0);
  if(!task){setStatus("任务名不能为空",true);return}
  if(!isFinite(point)||point<0){setStatus("估点必须是非负数字",true);return}
  const row=editing;
  const btn=document.getElementById("editSave");btn.disabled=true;
  const before={里程碑:row.里程碑,任务:row.任务,任务状态:row.任务状态,估点:row.估点};
  row.里程碑=mile;row.任务=task;row.任务状态=state;row.估点=Number(point.toFixed(2));
  /* 一个字段都没改：直接关窗，不发请求 */
  const touched=before.里程碑!==mile||before.任务!==task||before.任务状态!==state
    ||Number(before.估点||0)!==Number(point.toFixed(2));
  if(!touched){
    btn.disabled=false;closeEditor();
    setStatus("「"+task+"」未改动");
    return;
  }
  await autoSaveRow(row);
  btn.disabled=false;
  closeEditor();
  render();
});

function textVal(v){return [{text:String(v==null?"":v),type:"text"}]}

/* 网关的 DateTime 字段只认数字时间戳（毫秒），传 "YYYY-MM-DD HH:mm:ss" 会 403
   （kits_lowcode_error_table_data_update_failed）。这里统一转成本地零点毫秒。 */
function dateVal(v){
  if(v==null||v==="")return null;
  if(typeof v==="number")return isFinite(v)?v:null;
  const m=String(v).match(/(\d{4})-(\d{2})-(\d{2})/);
  if(!m)return null;
  const t=new Date(+m[1],+m[2]-1,+m[3]).getTime();
  return isFinite(t)?t:null;
}
function dateFields(start,end){
  const out=[],s=dateVal(start),e=dateVal(end);
  if(s!=null)out.push({name:"S.开始时间",value:s});
  if(e!=null)out.push({name:"S.结束时间",value:e});
  return out;
}
function dayOf(base,n){return base+(Number(n)-1)*DAY}

/* ---------- 项目计划页（导入计划）：列表可直接增删改 ----------
   改动直接落「项目计划」表，改完即写；删除是真实删记录，先复述再确认。 */
let allPlans=[];              /* 当前项目全部计划行（含已导入的） */
let checkedPlans=new Set();   /* 勾选的计划行（按 id 或临时 key） */

function planKey(p){return p.id?("id:"+p.id):("new:"+p._key)}
function planDayOf(v){const n=Number(v);return (v==null||v===""||!isFinite(n))?null:Math.round(n)}

function setImportStatus(text,isErr){
  const el=document.getElementById("importStatus");
  el.textContent=text||"";el.className="status"+(isErr?" err":"");
}

/* ---------- 列表按里程碑分组 ----------
   里程碑是「单选」：同一时刻只有一个里程碑被选中，导入只针对它；
   里程碑下的任务可多选。列表默认全部收起，点组头展开。 */
const expandedMiles=new Set();      /* 处于展开状态的里程碑名（默认空＝全部收起） */
let currentMileGroup="";            /* 当前选中的里程碑（单选） */

function pendingPlanItems(){
  const key=p=>String(p.里程碑||"").trim()+"\u0000"+String(p.任务||"").trim();
  const used=new Set(rows.filter(r=>r.project_id===currentProject).map(key));
  const items=[];
  allPlans.forEach((p,idx)=>{if(!used.has(key(p)))items.push({p,idx})});
  return items;
}
function planGroupName(p){return String(p.里程碑||"").trim()||"(未分里程碑)"}
function groupPlans(items){
  const groups=new Map();
  items.forEach(it=>{
    const g=planGroupName(it.p);
    if(!groups.has(g))groups.set(g,[]);
    groups.get(g).push(it);
  });
  return groups;
}

/* 选中一个里程碑（单选）：切换时清空上一组的勾选，并自动勾选本组全部任务
   （等价于原来的「全选本组」，按钮已去掉：单选即全选，逐条取消可跳过个别任务） */
function selectMileGroup(mile,ids){
  if(currentMileGroup===mile)return false;
  currentMileGroup=mile;
  checkedPlans.clear();
  expandedMiles.add(mile);           /* 选中即展开，省一次点击 */
  ids.forEach(id=>checkedPlans.add(id));
  return true;
}

/* ---------- 行内编辑：单元格输入框 ----------
   一次只写一个字段：校验通过才发 record/edit，payload 只带这一列，避免整行覆盖。 */
function planCell(idx,field,val,opt){
  opt=opt||{};
  const inp=document.createElement("input");
  inp.type=opt.type||"text";
  inp.className="ci "+(opt.cls||"");
  inp.value=val;
  if(opt.placeholder)inp.placeholder=opt.placeholder;
  if(inp.type==="number"){inp.step=opt.step||"1";inp.min=opt.min||"0"}
  inp.dataset.field=field;
  inp.title=(field==="第几天开始"||field==="第几天结束")
    ?"留空＝未排期；导入时该端取第 1 天日期"
    :(field==="估点"?"数字，保留两位小数":"可直接修改；回车或点别处即保存");
  inp.addEventListener("keydown",ev=>{
    if(ev.key==="Enter"){ev.preventDefault();inp.blur()}
    else if(ev.key==="Escape"){ev.preventDefault();ev.stopPropagation();inp.value=val;inp.blur()}
  });
  inp.addEventListener("change",()=>{savePlanField(idx,field,inp.value)});
  return inp;
}

async function savePlanField(idx,field,raw){
  const p=allPlans[idx];if(!p)return;
  const oldTask=p.任务||"",oldPt=Number(p.估点||0);
  const oldA=planDayOf(p.第几天开始),oldB=planDayOf(p.第几天结束);
  let value,payload;
  if(field==="任务"){
    value=String(raw==null?"":raw).trim();
    if(!value){setImportStatus("任务名不能为空",true);renderPlanTable();return}
    if(value===oldTask){renderPlanTable();return}
    payload={name:"S.任务",value:textVal(value)};
  }else if(field==="估点"){
    const n=Number(String(raw==null?"":raw).trim()===""?"0":raw);
    if(!Number.isFinite(n)||n<0){setImportStatus("估点必须是非负数字",true);renderPlanTable();return}
    value=Number(n.toFixed(2));
    if(value===oldPt){renderPlanTable();return}
    payload={name:"S.估点",value:value};
  }else{
    const t=String(raw==null?"":raw).trim();
    if(t===""){value=null}
    else{
      const n=Math.round(Number(t));
      if(!Number.isFinite(n)||n<1){setImportStatus(field+"须为 ≥1 的整数，留空表示未排期",true);renderPlanTable();return}
      value=n;
    }
    const a=field==="第几天开始"?value:oldA;
    const b=field==="第几天结束"?value:oldB;
    if(a!=null&&b!=null&&b<a){setImportStatus("第几天结束不能早于开始",true);renderPlanTable();return}
    if((field==="第几天开始"?oldA:oldB)===value){renderPlanTable();return}
    payload={name:field==="第几天开始"?"S.第几天开始":"S.第几天结束",value:value==null?0:value};
  }
  const backup=p[field];
  p[field]=value;                       /* 先落本页，写平台失败再回滚 */
  const label=p.任务||"(未命名)";
  if(CRED_MISSING||!p.id){
    setImportStatus(CRED_MISSING?"未加载凭证，改动仅在本页生效（未写入平台）":"已改本页（该行尚未落库）",true);
    renderPlanTable();return;
  }
  try{
    await apiPost(CONF.editPath,{appName:CONF.app,tableName:CONF.planTable,
      record:{id:p.id,payloadFieldList:[payload]}});
    syncPlansBackend();
    renderPlanTable();
    setImportStatus("已保存「"+label+"」："+payload.name.replace(/^S\./,""));
  }catch(err){
    p[field]=backup;
    setImportStatus("保存失败："+err.message,true);
    renderPlanTable();
  }
}

function renderPlanTable(){
  const box=document.getElementById("planRows");box.innerHTML="";
  const items=pendingPlanItems();

  /* 勾选集合只保留当前选中里程碑下、仍可见的已落库行 */
  const visibleKeys=new Set(items.filter(it=>it.p.id&&planGroupName(it.p)===currentMileGroup).map(it=>planKey(it.p)));
  for(const k of checkedPlans)if(!visibleKeys.has(k))checkedPlans.delete(k);

  if(!allPlans.length){
    const d=document.createElement("div");d.className="pt-empty";
    d.textContent="该项目暂无计划：点右上角「+ 新增计划」可单个创建，或从文件批量导入。";
    box.appendChild(d);updateImportSummary(items.length);return;
  }
  if(!items.length){
    const d=document.createElement("div");d.className="pt-empty";
    d.textContent="该项目计划已全部进入任务进度，没有待处理的条目。点右上角「+ 新增计划」可单个创建或批量导入。";
    box.appendChild(d);updateImportSummary(items.length);return;
  }

  const groups=groupPlans(items);
  /* 单选语义：选中项必须存在，切换项目后若已失效则清空 */
  if(currentMileGroup&&!groups.has(currentMileGroup)){currentMileGroup="";checkedPlans.clear()}

  groups.forEach((list,mile)=>{
    const expanded=expandedMiles.has(mile);      /* 默认收起 */
    const selected=mile===currentMileGroup;
    const ids=list.filter(it=>it.p.id).map(it=>planKey(it.p));

    const group=document.createElement("div");
    group.className="pt-group";group.dataset.mile=mile;

    const head=document.createElement("div");
    head.className="pg-head"+(selected?" selected":"")+(expanded?"":" collapsed");

    /* 单选按钮：选中该里程碑（唯一） */
    const cbWrap=document.createElement("div");cbWrap.className="pt-cb";
    const radio=document.createElement("input");radio.type="radio";radio.name="mileGroup";
    radio.checked=selected;radio.disabled=!ids.length;
    radio.title=ids.length?"选择该里程碑（单选），自动全选其下 "+ids.length+" 条计划":"该里程碑暂无可导入的计划";
    radio.addEventListener("click",ev=>{
      ev.stopPropagation();
      if(!selectMileGroup(mile,ids))return;
      renderPlanTable();
    });
    cbWrap.appendChild(radio);

    const toggle=document.createElement("button");
    toggle.type="button";toggle.className="pg-toggle";
    toggle.setAttribute("aria-expanded",String(expanded));
    toggle.title=expanded?"收起该里程碑":"展开该里程碑";
    const caret=document.createElement("span");caret.className="pg-caret";caret.textContent="▼";
    const name=document.createElement("span");name.className="pg-name";name.textContent=mile;name.title=mile;
    const count=document.createElement("span");count.className="pg-count";
    function updateCount(){
      const picked=selected?checkedPlans.size:0;
      count.textContent=list.length+" 条"+(picked?(" · 已选 "+picked):"");
    }
    updateCount();

    /* 条数紧跟里程碑名称，避免掉到中段空列里 */
    toggle.appendChild(caret);toggle.appendChild(name);toggle.appendChild(count);

    head.appendChild(cbWrap);head.appendChild(toggle);

    /* 点组头：未选中→选中并展开；已选中→收起/展开切换 */
    head.addEventListener("click",ev=>{
      if(ev.target.closest("input"))return;
      if(selectMileGroup(mile,ids)){renderPlanTable();return}
      if(expandedMiles.has(mile))expandedMiles.delete(mile);else expandedMiles.add(mile);
      renderPlanTable();
    });

    group.appendChild(head);

    if(expanded){
      list.forEach(({p,idx})=>{
        const key=planKey(p);
        const row=document.createElement("div");row.className="pt-row";row.dataset.key=key;

        const cbWrap2=document.createElement("div");cbWrap2.className="pt-cb";
        const cb=document.createElement("input");cb.type="checkbox";cb.checked=selected&&checkedPlans.has(key);
        cb.disabled=!p.id||!selected;
        cb.title=!selected?"先选中所属里程碑（选中后默认全选）":(p.id?"勾选即导入；取消勾选可跳过这条":"先保存这条计划再勾选");
        cb.addEventListener("click",ev=>{
          ev.stopPropagation();
          if(cb.checked)checkedPlans.add(key);else checkedPlans.delete(key);
          updateCount();
          updateImportSummary(items.length);
        });
        cbWrap2.appendChild(cb);

        const mileCell=document.createElement("div");mileCell.className="pt-mile";
        /* 行内直接编辑：任务 / 估点 / 第几天开始 / 第几天结束；失焦或回车即写库 */
        const task=planCell(idx,"任务",p.任务||"",{cls:"ci-task",type:"text",placeholder:"任务名"});
        const pt=planCell(idx,"估点",Number(p.估点||0).toFixed(2),{cls:"ci-pt",type:"number",step:"0.01",min:"0"});
        const a=planDayOf(p.第几天开始),b=planDayOf(p.第几天结束);
        const ds=planCell(idx,"第几天开始",a==null?"":String(a),{cls:"",type:"number",step:"1",min:"1",placeholder:"未排期"});
        const de=planCell(idx,"第几天结束",b==null?"":String(b),{cls:"",type:"number",step:"1",min:"1",placeholder:"未排期"});

        const act=document.createElement("div");act.className="pt-act";
        const db=document.createElement("button");db.type="button";db.className="ghost";db.textContent="删除";
        db.addEventListener("click",()=>removePlan(idx));
        act.appendChild(db);

        row.appendChild(cbWrap2);row.appendChild(mileCell);row.appendChild(task);
        row.appendChild(pt);row.appendChild(ds);row.appendChild(de);row.appendChild(act);
        /* 双击行（非输入框处）打开完整编辑框：里程碑改名仍走这里 */
        row.title="双击可打开完整编辑框（含里程碑），也可直接改任务/估点/天数";
        row.addEventListener("dblclick",ev=>{if(ev.target.tagName!=="INPUT")openPlanEditor(idx)});
        group.appendChild(row);
      });
    }
    box.appendChild(group);
  });
  updateImportSummary(items.length);
}

/* 顶部：清空选择（「全选本组」已并入单选里程碑，不再单独提供） */
document.getElementById("planClearSel").addEventListener("click",()=>{
  checkedPlans.clear();renderPlanTable();
});

function updateImportSummary(pendingCount){
  const panel=document.getElementById("importSummary");
  if(panel){
    const pick=currentMileGroup
      ? (" · 里程碑「"+currentMileGroup+"」已选 "+checkedPlans.size+" 条")
      : " · 未选里程碑";
    panel.textContent="待处理 "+pendingCount+" 条 · 已在进度 "+(allPlans.length-pendingCount)+" 条"+pick;
  }
  const btn=document.getElementById("importConfirm");
  if(btn){
    btn.textContent=checkedPlans.size?("导入到任务进度（"+checkedPlans.size+"）"):"导入到任务进度";
    btn.disabled=!checkedPlans.size;
  }
  const clearBtn=document.getElementById("planClearSel");
  if(clearBtn)clearBtn.disabled=!checkedPlans.size;
}
/* 打开独立页面：惰性读项目计划 */
async function openImport(){
  if(!currentProject){setStatus("请先选择签约项目",true);return}
  const sd=document.getElementById("startDate");
  if(!sd.value){const n=new Date();sd.value=n.getFullYear()+"-"+pad(n.getMonth()+1)+"-"+pad(n.getDate())}
  document.getElementById("importPage").classList.remove("hidden");
  const proj=DATA.projects.find(p=>p.id===currentProject)||{};
  document.getElementById("importProj").textContent=(proj.name||"")+"（"+currentProject+"）"+(proj.unit?" · "+proj.unit:"");
  setImportStatus("");
  checkedPlans.clear();
  if(!plansLoaded){
    document.getElementById("planRows").innerHTML='<div class="pt-empty">正在读取项目计划…</div>';
    setImportStatus("首次进入需读取该项目全部计划，约 1–2 秒");
    const ok=await ensurePlans();
    if(!ok)return;
    setImportStatus("");
  }
  allPlans=DATA.plans.filter(p=>p.project_id===currentProject);
  renderPlanTable();
}
function closeImport(){
  document.getElementById("importPage").classList.add("hidden");
  render();   /* 回到甘特时把可能新增的任务进度显示出来 */
}

/* 计划表被改动后：同步 DATA.plans 与读取缓存，避免返回后看到旧数据 */
function syncPlansBackend(){
  DATA.plans=allPlans.filter(p=>p.id).map(p=>({
    id:p.id,project_id:p.project_id,里程碑:p.里程碑,任务:p.任务,
    估点:p.估点,第几天开始:p.第几天开始,第几天结束:p.第几天结束
  }));
  invalidate(CONF.planTable,currentProject);
  /* 顺手把本地缓存也刷成最新，下次进页面不必再发请求 */
  CACHE.set(cacheKey(CONF.planTable,currentProject),DATA.plans.map(p=>{
    const fl=[
      {name:F_PLAN.milestone,value:[{text:p.里程碑,type:"text"}]},
      {name:F_PLAN.task,value:[{text:p.任务,type:"text"}]},
      {name:F_PLAN.point,value:p.估点}
    ];
    if(p.第几天开始!=null)fl.push({name:F_PLAN.day_start,value:p.第几天开始});
    if(p.第几天结束!=null)fl.push({name:F_PLAN.day_end,value:p.第几天结束});
    return {id:p.id,payloadFieldList:fl};
  }));
}

/* ---- 增 ---- */
function addPlan(){
  allPlans.push({project_id:currentProject,_key:"n"+Date.now()+Math.random().toString(36).slice(2,6),
    里程碑:"",任务:"",估点:0,第几天开始:null,第几天结束:null});
  const idx=allPlans.length-1;
  renderPlanTable();
  openPlanEditor(idx,true);
}

/* ================= 批量导入计划 =================
   文件不经过任何后端：浏览器内解析成行 → 校验 → 逐条 record/add 写「项目计划」表。
   Excel 导出的 CSV 多为 GBK，UTF-8 解码出现替换符时自动回退按 GBK 再解一次。 */
const BATCH_ALIAS={
  "里程碑":["里程碑","milestone","模块","功能区块","阶段"],
  "任务":["任务","task","任务名","任务名称","需求","工作项"],
  "估点":["估点","point","点位","点数","storypoint","故事点"],
  "第几天开始":["第几天开始","开始天","开始天数","起始天","开始","startday","daystart","start"],
  "第几天结束":["第几天结束","结束天","结束天数","截止天","结束","endday","dayend","end"]
};
let batchRows=[];

function normHead(s){return String(s||"").replace(/[\s\u3000]/g,"").toLowerCase()}
function batchSetStatus(text,isErr){
  const el=document.getElementById("importStatus");
  if(el){el.textContent=text||"";el.className="status"+(isErr?" err":"")}
}
function batchSyncButton(){
  const btn=document.getElementById("batchWrite");
  const ok=batchRows.filter(r=>!r.why.length).length;
  btn.textContent=ok?("写入 "+ok+" 条"):"写入 0 条";
  btn.disabled=!ok;
}

/* 分隔符：取首行出现最多的制表符 / 逗号 / 分号，都没有才退回逗号 */
function batchDelim(line){
  const cands=[["\t",(line.match(/\t/g)||[]).length],
               [",",(line.match(/,/g)||[]).length],
               [";",(line.match(/;/g)||[]).length]];
  cands.sort((a,b)=>b[1]-a[1]);
  return cands[0][1]>0?cands[0][0]:",";
}
/* 解析 CSV/TSV：支持双引号包裹、字段内逗号与换行、"" 转义 */
function batchParseDelimited(text){
  const clean=String(text||"").replace(/^\uFEFF/,"").replace(/\r\n?/g,"\n");
  if(!clean.trim())return [];
  const d=batchDelim(clean.split("\n")[0]||"");
  const out=[];let row=[],field="",inQuote=false;
  for(let i=0;i<clean.length;i++){
    const c=clean[i];
    if(inQuote){
      if(c==='"'){if(clean[i+1]==='"'){field+='"';i++}else inQuote=false}
      else field+=c;
    }else if(c==='"')inQuote=true;
    else if(c===d){row.push(field);field=""}
    else if(c==="\n"){row.push(field);out.push(row);row=[];field=""}
    else field+=c;
  }
  if(field!==""||row.length){row.push(field);out.push(row)}
  return out.filter(r=>r.some(c=>String(c==null?"":c).trim()!==""));
}
/* 表头识别：命中任一别名即认列；没有「任务」列则按固定列序（里程碑,任务,估点,开始,结束） */
function batchHeaderMap(cells){
  const map={};
  cells.forEach((cell,i)=>{
    const key=normHead(cell);
    for(const col in BATCH_ALIAS){
      if(map[col]!=null)continue;
      if(BATCH_ALIAS[col].some(a=>normHead(a)===key)){map[col]=i;break}
    }
  });
  return map;
}
function batchJsonRows(list){
  return list.map(o=>{
    const pick=(...names)=>{
      for(const n of names){
        for(const k in o){
          if(normHead(k)===normHead(n))return String(o[k]==null?"":o[k]).trim();
        }
      }
      return "";
    };
    return {里程碑:pick("里程碑","milestone"),任务:pick("任务","task","任务名"),
      估点:pick("估点","point","点位"),第几天开始:pick("第几天开始","开始","startDay","start"),
      第几天结束:pick("第几天结束","结束","endDay","end")};
  });
}
/* 校验：任务必填、估点非负数字、天数为 ≥1 的整数（可留空）、结束不早于开始 */
function batchValidate(raw){
  return raw.map(r=>{
    const why=[];
    const task=String(r.任务||"").trim();
    if(!task)why.push("任务为空");
    const pointRaw=String(r.估点==null?"":r.估点).replace(/[^\d.\-]/g,"");
    let point=pointRaw===""?0:Number(pointRaw);
    if(!isFinite(point)||point<0){why.push("估点不是非负数字");point=0}
    const dayCell=(v,label)=>{
      const s=String(v==null?"":v).trim();
      if(s==="")return null;
      const digits=s.replace(/[^\d]/g,"");
      if(digits==="")return null;           /* 「未排期」这类无数字文本按留空处理 */
      const n=Math.round(Number(digits));
      if(!isFinite(n)||n<1){why.push(label+"须为 ≥1 的整数或留空");return null}
      return n;
    };
    const a=dayCell(r.第几天开始,"第几天开始"),b=dayCell(r.第几天结束,"第几天结束");
    if(a!=null&&b!=null&&b<a)why.push("第几天结束早于开始");
    return {里程碑:String(r.里程碑||"").trim(),任务:task,估点:Number(point.toFixed(2)),
      第几天开始:a,第几天结束:b,why};
  });
}

function batchRender(){
  const box=document.getElementById("batchPreview");box.innerHTML="";
  if(!batchRows.length){
    const d=document.createElement("div");d.className="bp-empty";
    d.textContent="拖入或选择 CSV / TSV / JSON 文件，在此预览与校验";
    box.appendChild(d);
  }else{
    const head=document.createElement("div");head.className="bp-head";
    ["#","里程碑","任务","估点","开始","结束"].forEach(t=>{
      const c=document.createElement("div");c.textContent=t;if(t==="估点")c.className="num";
      head.appendChild(c);
    });
    box.appendChild(head);
    batchRows.forEach((r,i)=>{
      const row=document.createElement("div");
      row.className="bp-row"+(r.why.length?" bad":"");
      const cell=(text,cls)=>{const d=document.createElement("div");d.textContent=text;if(cls)d.className=cls;d.title=text;return d};
      row.appendChild(cell(String(i+1),"idx"));
      row.appendChild(cell(r.里程碑||"—"));
      row.appendChild(cell(r.任务||"(空)"));
      row.appendChild(cell(Number(r.估点||0).toFixed(2),"num"));
      row.appendChild(cell(r.第几天开始==null?"未排期":"第 "+r.第几天开始+" 天"));
      row.appendChild(cell(r.第几天结束==null?"未排期":"第 "+r.第几天结束+" 天"));
      if(r.why.length){
        const w=document.createElement("div");w.className="why";w.textContent="跳过："+r.why.join("；");
        row.appendChild(w);
      }
      box.appendChild(row);
    });
  }
  const ok=batchRows.filter(r=>!r.why.length).length;
  document.getElementById("batchSummary").textContent=batchRows.length
    ? ("共 "+batchRows.length+" 行 · 可写入 "+ok+" 行"+(batchRows.length-ok?(" · 跳过 "+(batchRows.length-ok)+" 行"):""))
    : "";
  batchSyncButton();
}

function batchAcceptText(text,name,asJson){
  let raw=[];
  try{
    if(asJson||/\.json$/i.test(name)){
      const parsed=JSON.parse(text);
      const list=Array.isArray(parsed)?parsed:(Array.isArray(parsed&&parsed.rows)?parsed.rows:
        (Array.isArray(parsed&&parsed.data)?parsed.data:[]));
      if(!list.length)throw new Error("JSON 里没有数组数据（支持 [{里程碑,任务,...}] 或 {rows:[...]}）");
      raw=batchJsonRows(list);
    }else{
      const matrix=batchParseDelimited(text);
      if(!matrix.length)throw new Error("文件为空或无法解析出表格");
      const map=batchHeaderMap(matrix[0]);
      const hasHeader=map["任务"]!=null;
      const body=hasHeader?matrix.slice(1):matrix;
      const idx=hasHeader?map:{"里程碑":0,"任务":1,"估点":2,"第几天开始":3,"第几天结束":4};
      raw=body.map(cells=>{
        const pick=col=>{const i=idx[col];return i==null?"":String(cells[i]==null?"":cells[i]).trim()};
        return {"里程碑":pick("里程碑"),"任务":pick("任务"),"估点":pick("估点"),
          "第几天开始":pick("第几天开始"),"第几天结束":pick("第几天结束")};
      });
    }
  }catch(err){
    batchRows=[];batchRender();
    document.getElementById("batchSummary").textContent="解析失败："+err.message;
    return;
  }
  batchRows=batchValidate(raw);
  batchRender();
  document.getElementById("batchFileName").textContent=name+"（"+batchRows.length+" 行）";
}

/* UTF-8 优先，出现替换符则按 GBK 重解（Excel 中文 CSV 常见编码） */
function batchReadFile(file){
  const reader=new FileReader();
  reader.onload=()=>{
    const buf=reader.result;
    let text=new TextDecoder("utf-8").decode(buf);
    if(/\uFFFD/.test(text)){
      try{text=new TextDecoder("gbk").decode(buf)}catch(e){/* 浏览器不支持 gbk 时保留 utf-8 结果 */}
    }
    batchAcceptText(text,file.name,/\.json$/i.test(file.name));
  };
  reader.onerror=()=>{document.getElementById("batchSummary").textContent="读取文件失败"};
  reader.readAsArrayBuffer(file);
}

function openBatchImport(){
  if(!currentProject){setStatus("请先选择签约项目",true);return}
  batchRows=[];
  document.getElementById("batchFile").value="";
  document.getElementById("batchFileName").textContent="未选择文件（也可拖入到这里）";
  batchRender();
  document.getElementById("batchOverlay").classList.remove("hidden");
  batchSetStatus("");
}
function closeBatchImport(){document.getElementById("batchOverlay").classList.add("hidden")}

document.getElementById("batchPick").addEventListener("click",()=>document.getElementById("batchFile").click());
document.getElementById("batchFile").addEventListener("change",ev=>{
  const f=ev.target.files&&ev.target.files[0];if(f)batchReadFile(f);
});
document.getElementById("batchCancel").addEventListener("click",closeBatchImport);
document.getElementById("batchOverlay").addEventListener("click",ev=>{
  if(ev.target.id==="batchOverlay")closeBatchImport();
});
/* 拖拽上传 */
(function(){
  const drop=document.getElementById("batchDrop");
  ["dragenter","dragover"].forEach(t=>drop.addEventListener(t,ev=>{ev.preventDefault();drop.classList.add("drag")}));
  ["dragleave","drop"].forEach(t=>drop.addEventListener(t,ev=>{ev.preventDefault();drop.classList.remove("drag")}));
  drop.addEventListener("drop",ev=>{
    const f=ev.dataTransfer&&ev.dataTransfer.files&&ev.dataTransfer.files[0];
    if(f)batchReadFile(f);
  });
})();
/* 模板：带 BOM 的 CSV，Excel 双击打开不乱码 */
document.getElementById("batchTpl").addEventListener("click",()=>{
  const content="\uFEFF里程碑,任务,估点,第几天开始,第几天结束\n示例里程碑,示例任务,3,1,2\n";
  const blob=new Blob([content],{type:"text/csv;charset=utf-8"});
  const a=document.createElement("a");
  a.href=URL.createObjectURL(blob);a.download="项目计划导入模板.csv";
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000);
});

/* 写入：串行 record/add，逐条回报进度 */
document.getElementById("batchWrite").addEventListener("click",async()=>{
  const picked=batchRows.filter(r=>!r.why.length);
  if(!picked.length)return;
  if(CRED_MISSING){batchSetStatus("未加载凭证，无法写入平台",true);return}
  const btn=document.getElementById("batchWrite");btn.disabled=true;
  let ok=0;const failed=[];
  for(let i=0;i<picked.length;i++){
    const r=picked[i];
    batchSetStatus("写入中 "+(i+1)+"/"+picked.length+"："+r.任务);
    try{
      /* 空值不传字段：payload 里出现 value:null 会让网关 500 */
      const fields=[
        {name:F_PLAN.project_id||"S.项目ID",value:textVal(currentProject)},
        {name:F_PLAN.task||"S.任务",value:textVal(r.任务)},
        {name:F_PLAN.point||"S.估点",value:Number(r.估点||0)}
      ];
      if(r.里程碑)fields.push({name:F_PLAN.milestone||"S.里程碑",value:textVal(r.里程碑)});
      if(r.第几天开始!=null)fields.push({name:F_PLAN.day_start||"S.第几天开始",value:r.第几天开始});
      if(r.第几天结束!=null)fields.push({name:F_PLAN.day_end||"S.第几天结束",value:r.第几天结束});
      const res=await apiPost(CONF.addPath,{appName:CONF.app,tableName:CONF.planTable,
        record:{payloadFieldList:fields}});
      const id=(typeof res==="string")?res:(res&&(res.recordId||res.id||(res.data&&(typeof res.data==="string"?res.data:res.data.recordId)))||"");
      allPlans.push({id,_key:"b"+Date.now()+Math.random().toString(36).slice(2,6),project_id:currentProject,
        里程碑:r.里程碑,任务:r.任务,估点:r.估点,第几天开始:r.第几天开始,第几天结束:r.第几天结束});
      ok++;
    }catch(err){failed.push(r.任务+"："+err.message)}
  }
  btn.disabled=false;
  syncPlansBackend();
  renderPlanTable();
  const msg=failed.length?("批量导入完成：成功 "+ok+" 条，失败 "+failed.length+" 条（"+failed.join("；")+"）"):("批量导入完成：成功写入 "+ok+" 条");
  batchSetStatus(msg,!!failed.length);
  setImportStatus(msg,!!failed.length);
  if(!failed.length){
    /* 全部成功：关弹窗回列表，失败则留在弹窗里方便看原因 */
    setTimeout(()=>{if(!failed.length)closeBatchImport()},900);
    batchRows=[];batchRender();
  }
});

/* ---- 改 / 增 共用编辑框 ---- */
let planEditingIndex=-1;
function openPlanEditor(idx,isNew){
  planEditingIndex=idx;
  const p=allPlans[idx];if(!p)return;
  document.getElementById("planEditTitle").textContent=isNew?"新增计划":"编辑计划";
  const saveBtn=document.getElementById("planEditSave");
  saveBtn.textContent=isNew?"创建":"保存";
  saveBtn.disabled=false;
  document.getElementById("pMile").value=p.里程碑||"";
  document.getElementById("pTask").value=p.任务||"";
  document.getElementById("pPoint").value=Number(p.估点||0).toFixed(2);
  const a=planDayOf(p.第几天开始),b=planDayOf(p.第几天结束);
  document.getElementById("pDayStart").value=a==null?"":a;
  document.getElementById("pDayEnd").value=b==null?"":b;
  document.getElementById("planEditOverlay").classList.remove("hidden");
  document.getElementById("pTask").focus();
}
function closePlanEditor(){document.getElementById("planEditOverlay").classList.add("hidden");planEditingIndex=-1}

/* 新增中途取消：把这条未落库的临时行丢掉，别留在列表里 */
function cancelPlanEdit(){
  const p=allPlans[planEditingIndex];
  if(p&&!p.id){allPlans.splice(planEditingIndex,1);renderPlanTable()}
  closePlanEditor();
}
document.getElementById("planEditCancel").addEventListener("click",cancelPlanEdit);
document.getElementById("planEditOverlay").addEventListener("click",ev=>{
  if(ev.target.id==="planEditOverlay")cancelPlanEdit();
});
document.addEventListener("keydown",ev=>{
  if(ev.key!=="Escape")return;
  const ov=document.getElementById("planEditOverlay");
  if(!ov.classList.contains("hidden"))cancelPlanEdit();
});

document.getElementById("planEditSave").addEventListener("click",async()=>{
  const p=allPlans[planEditingIndex];if(!p)return;
  const mile=document.getElementById("pMile").value.trim();
  const task=document.getElementById("pTask").value.trim();
  const point=Number(document.getElementById("pPoint").value||0);
  const ds=document.getElementById("pDayStart").value.trim();
  const de=document.getElementById("pDayEnd").value.trim();
  if(!task){setImportStatus("任务名不能为空",true);return}
  if(!isFinite(point)||point<0){setImportStatus("估点必须是非负数字",true);return}
  const dayA=ds===""?null:Math.round(Number(ds));
  const dayB=de===""?null:Math.round(Number(de));
  if(ds!==""&&(!isFinite(dayA)||dayA<1)){setImportStatus("第几天开始须为 ≥1 的整数，或留空",true);return}
  if(de!==""&&(!isFinite(dayB)||dayB<1)){setImportStatus("第几天结束须为 ≥1 的整数，或留空",true);return}
  if(dayA!=null&&dayB!=null&&dayB<dayA){setImportStatus("第几天结束不能早于开始",true);return}

  const before={里程碑:p.里程碑,任务:p.任务,估点:p.估点,第几天开始:p.第几天开始,第几天结束:p.第几天结束};
  p.里程碑=mile;p.任务=task;p.估点=Number(point.toFixed(2));
  p.第几天开始=dayA;p.第几天结束=dayB;

  if(CRED_MISSING){
    setImportStatus("未加载凭证，改动仅在本页生效（未写入平台）",true);
    closePlanEditor();renderPlanTable();return;
  }
  const btn=document.getElementById("planEditSave");btn.disabled=true;
  const isNew=!p.id;
  try{
    /* 网关实测：payload 里出现 value:null 会 500（网络不稳定，请稍后再试）。
       「第几天」留空就不传这个字段，让它保持平台原值/空。 */
    const dayFields=[];
    if(dayA!=null)dayFields.push({name:"S.第几天开始",value:dayA});
    if(dayB!=null)dayFields.push({name:"S.第几天结束",value:dayB});
    const base6=[
      {name:"S.项目ID",value:textVal(currentProject)},
      {name:"S.里程碑",value:textVal(mile)},
      {name:"S.任务",value:textVal(task)},
      {name:"S.估点",value:Number(point.toFixed(2))}
    ];
    if(isNew){
      const res=await apiPost(CONF.addPath,{appName:CONF.app,tableName:CONF.planTable,
        record:{payloadFieldList:base6.concat(dayFields)}});
      const id=(typeof res==="string")?res:(res&&(res.recordId||res.id||(res.data&&(typeof res.data==="string"?res.data:res.data.recordId)))||"");
      p.id=id;
      setImportStatus("已新增「"+task+"」"+(id?("，记录 ID："+id):""));
    }else{
      /* 只提真正变化的字段；清空「第几天」时传 0 表示未排期（不传 null） */
      const diff=[];
      if(before.里程碑!==mile)diff.push({name:"S.里程碑",value:textVal(mile)});
      if(before.任务!==task)diff.push({name:"S.任务",value:textVal(task)});
      if(Number(before.估点||0)!==Number(point.toFixed(2)))diff.push({name:"S.估点",value:Number(point.toFixed(2))});
      const oldA=planDayOf(before.第几天开始),oldB=planDayOf(before.第几天结束);
      if(oldA!==dayA)diff.push({name:"S.第几天开始",value:dayA==null?0:dayA});
      if(oldB!==dayB)diff.push({name:"S.第几天结束",value:dayB==null?0:dayB});
      if(!diff.length){setImportStatus("未改动");btn.disabled=false;closePlanEditor();return}
      await apiPost(CONF.editPath,{appName:CONF.app,tableName:CONF.planTable,
        record:{id:p.id,payloadFieldList:diff}});
      setImportStatus("已保存「"+task+"」："+diff.map(f=>f.name.replace(/^S\./,"")).join("、"));
    }
    syncPlansBackend();
    btn.disabled=false;
    closePlanEditor();
    renderPlanTable();
  }catch(err){
    btn.disabled=false;
    setImportStatus((isNew?"新增":"保存")+"失败："+err.message,true);
  }
});

/* ---- 删：真实删除记录，先复述再确认 ---- */
async function removePlan(idx){
  const p=allPlans[idx];if(!p)return;
  const label=(p.里程碑?p.里程碑+" / ":"")+(p.任务||"(未命名)");
  if(!p.id){allPlans.splice(idx,1);renderPlanTable();setImportStatus("已移除未保存的条目「"+label+"」");return}
  if(CRED_MISSING){setImportStatus("未加载凭证，无法删除平台记录",true);return}
  if(!confirm("确认从「项目计划」表删除这条计划？\n\n"+label+"\n记录 ID："+p.id+"\n\n删除后不可恢复；已导入到任务进度的记录不受影响。"))return;
  try{
    await apiPost(CONF.removePath,{appName:CONF.app,tableName:CONF.planTable,record:{id:p.id}});
    checkedPlans.delete(planKey(p));
    allPlans.splice(idx,1);
    syncPlansBackend();
    renderPlanTable();
    setImportStatus("已删除「"+label+"」");
  }catch(err){
    setImportStatus("删除失败："+err.message,true);
  }
}

/* ---- 导入勾选：写任务进度 ---- */
document.getElementById("importConfirm").addEventListener("click",async()=>{
  if(CRED_MISSING){setImportStatus("未加载凭证，无法写入",true);return}
  const startVal=document.getElementById("startDate").value;
  const base=parseDay(startVal);
  if(base==null){setImportStatus("请填写第 1 天对应日期",true);return}
  const picked=allPlans.filter(p=>checkedPlans.has(planKey(p))&&p.id);
  if(!picked.length){setImportStatus("未勾选任何可导入的计划",true);return}
  DATA.start_date=startVal;
  const btn=document.getElementById("importConfirm");btn.disabled=true;
  setImportStatus("导入中 0/"+picked.length+"…");
  let ok=0;const failed=[];
  for(const p of picked){
    try{
      const fallback=startVal+" 00:00:00";
      const a=planDayOf(p.第几天开始),b=planDayOf(p.第几天结束);
      const start=a==null?fallback:fmtDay(dayOf(base,a));
      const end=b==null?fallback:fmtDay(dayOf(base,b));
      /* add 接口的 DateTime 只认 "YYYY-MM-DD HH:mm:ss" 字符串（传数字会 500） */
      const fields=[
        {name:"S.项目ID",value:textVal(currentProject)},
        {name:"S.里程碑",value:textVal(p.里程碑)},
        {name:"S.任务",value:textVal(p.任务)},
        {name:"S.估点",value:Number(Number(p.估点||0).toFixed(2))},
        {name:"S.开始时间",value:start},
        {name:"S.结束时间",value:end}
      ];
      const res=await apiPost(CONF.addPath,{appName:CONF.app,tableName:CONF.taskTable,record:{payloadFieldList:fields}});
      const id=(typeof res==="string")?res:(res&&(res.recordId||res.id||(res.data&&(typeof res.data==="string"?res.data:res.data.recordId)))||"");
      const added={id:id,project_id:currentProject,里程碑:p.里程碑,任务状态:"未启动",任务:p.任务,估点:Number(p.估点||0),
        负责人:"",负责人ID:"",头像:"",风险:"normal",start:start||"",end:end||""};
      rows.push(added);
      markClean(added);
      ok++;setImportStatus("导入中 "+ok+"/"+picked.length+"…");
    }catch(err){failed.push((p.任务||"-")+"："+err.message)}
  }
  btn.disabled=false;
  checkedPlans.clear();
  if(ok)invalidate(CONF.taskTable,currentProject);
  const msg=failed.length?("导入成功 "+ok+" 条，失败 "+failed.length+" 条："+failed.join("；")):("导入成功 "+ok+" 条");
  setImportStatus(msg,!!failed.length);setStatus(msg,!!failed.length);
  renderPlanTable();
});

/* ---------- 自动保存：无保存按钮，改动即落库，只写真正变了的字段 ----------
   BASE_STATE 存每行「上次落库时的字段快照」，写之前逐字段比对，
   只把差异字段发给 record/edit，避免整行重写把别人的改动覆盖掉。 */
function rowSnapshot(r){
  return {
    milestone:r.里程碑||"",
    status:r.任务状态||"",
    task:r.任务||"",
    point:Number(Number(r.估点||0).toFixed(2)),
    start:r.start||"",
    end:r.end||""
  };
}
function markClean(r){if(r&&r.id)BASE_STATE.set(r.id,rowSnapshot(r))}

/* 平台字段名统一从语义包解析结果取，取不到才用字面值兜底 */
function fTask(key,fallback){return F_TASK[key]||fallback}

const FIELD_MAP=[
  ["milestone","S.里程碑"],["status","S.任务状态"],["task","S.任务"],
  ["point","S.估点"],["start","S.开始时间"],["end","S.结束时间"]
];

/* 返回该行与基线相比真正变化的字段；无基线（如界面新增未落库）返回 null */
function changedFields(row){
  const base=BASE_STATE.get(row.id);
  if(!base)return null;
  const cur=rowSnapshot(row);
  const out=[];
  if(cur.milestone!==base.milestone)out.push({name:fTask("milestone","S.里程碑"),value:textVal(cur.milestone)});
  if(cur.status!==base.status)out.push({name:fTask("status","S.任务状态"),value:cur.status||"未启动"});
  if(cur.task!==base.task)out.push({name:fTask("task","S.任务"),value:textVal(cur.task)});
  if(cur.point!==base.point)out.push({name:fTask("point","S.估点"),value:cur.point});
  /* 日期允许清空：原值有、现值为空时也提交，传 null 让平台清掉 */
  if(cur.start!==base.start)out.push({name:fTask("start","S.开始时间"),value:cur.start?dateVal(cur.start):null});
  if(cur.end!==base.end)out.push({name:fTask("end","S.结束时间"),value:cur.end?dateVal(cur.end):null});
  return out;
}

/* 单行自动保存：按 row.id 串行，避免连续拖动时后发请求被先发请求覆盖 */
/* 风险系数是 Formula 字段，只有 page 接口返回 {type,value:["正常"]} 这种可读值；
   record/info 返回的是 ["optQrDn50W"] 选项 ID，不能用。
   实测平台重算有 ~0.5s 延迟：保存后立刻查可能拿不到该字段，所以按 0 / 400 / 900ms 重试。
   拿到后用整个项目的最新结果回写缓存，顺带保证其他行也是最新。 */
const RISK_RETRY=[0,450,900];
function sleep(ms){return new Promise(r=>setTimeout(r,ms))}

async function refreshRisk(row,quiet){
  if(!row||!row.id||CRED_MISSING)return false;
  const name=F_TASK.risk;
  if(!name)return false;
  const prev=row.风险;
  for(let i=0;i<RISK_RETRY.length;i++){
    if(RISK_RETRY[i])await sleep(RISK_RETRY[i]);
    let raw;
    try{
      /* 只取风险字段：9 字段要 6.7KB，单字段 0.9KB，且不必失效整表缓存 */
      raw=await apiPost(CONF.pagePath+"?pageNum=1&pageSize=200",{
        appName:CONF.app,tableName:CONF.taskTable,
        record:{queryFieldList:[{name:F_PID,value:currentProject,operator:"eq"}],
                payloadFieldList:[{name:name}]}});
    }catch(err){
      return false;
    }
    const fresh=((raw&&raw.rows)||[]).find(x=>x.id===row.id);
    if(!fresh)return false;
    if(fieldValue(fresh,name)==null)continue;      /* Formula 还没算完，重试 */
    const next=riskKey(fresh,name);
    if(next===prev)return true;
    row.风险=next;
    patchRowRisk(row);                             /* 只改这一条形/卡片，不重建整个 DOM */
    if(!quiet)setStatus("「"+(row.任务||"")+"」已保存，风险更新为"+riskLabel(row));
    return true;
  }
  return false;
}

/* 风险变化只改一个条形/一张卡片的 class（与卡片角标），不重建 DOM */
function patchRowRisk(row){
  const el=document.querySelector('[data-rid="'+row.id+'"]');
  if(!el)return render();
  el.classList.remove("risk-high","risk-mid","risk-normal");
  el.classList.add("risk-"+row.风险);
  if(!el.classList.contains("card"))return;      /* 甘特条形只有左端色条，无需角标 */
  const top=el.querySelector(".card-top");
  if(!top)return;
  let chip=top.querySelector(".risk-chip");
  if(row.风险==="normal"){
    if(chip)chip.remove();
  }else{
    if(!chip){
      chip=document.createElement("span");
      top.appendChild(chip);
    }
    chip.className="risk-chip "+row.风险;
    chip.textContent=row.风险==="high"?"高":"中";
  }
}

function autoSaveRow(row,opts){
  opts=opts||{};
  const label=row.任务||row.id||"";
  if(CRED_MISSING||!row.id){
    setStatus("已修改「"+label+"」（只读模式，未写入平台）",true);
    return Promise.resolve(false);
  }
  const fields=changedFields(row);
  if(!fields)return Promise.resolve(false);
  if(!fields.length)return Promise.resolve(true);          /* 值与平台一致，不发请求 */
  const prev=rowChain.get(row.id)||Promise.resolve();
  const task=prev.then(async()=>{
    row._writing=true;render();                            /* 写入中提示（唯一一次前置渲染） */
    const now=changedFields(row);
    if(!now||!now.length){row._writing=false;render();return true}
    try{
      await apiPost(CONF.editPath,{appName:CONF.app,tableName:CONF.taskTable,
        record:{id:row.id,payloadFieldList:now}});
      markClean(row);
      const names=now.map(f=>String(f.name).replace(/^S\./,"")).join("、");
      if(!opts.quiet)setStatus("已保存「"+label+"」："+names);
      row._writing=false;
      render();                    /* 清掉「写入中」描边，顺带修正可能变化的样式 */
      await refreshRisk(row,opts.quiet);   /* 风险变了会就地补一次局部更新 */
      return true;
    }catch(err){
      row._writing=false;
      setStatus("「"+label+"」保存失败："+err.message,true);
      render();
      return false;
    }
  });
  rowChain.set(row.id,task.catch(()=>{}));
  return task;
}

/* 批量兜底：只有卡在「有改动但没赶上自动保存」时才用（切视图、切项目、关页面前） */
function isDirty(row){
  if(!row||!row.id)return false;
  const diff=changedFields(row);
  return !!(diff&&diff.length);      /* 无基线（尚未落库）也视为不脏 */
}
async function flushDirty(){
  const dirty=rows.filter(isDirty);
  if(!dirty.length)return true;
  await Promise.all(dirty.map(r=>autoSaveRow(r,{quiet:true})));
  return rows.every(r=>!isDirty(r));
}

function isDirtyAny(){return rows.some(isDirty)}

/* ---------- 视图切换 ---------- */
function applyView(next){
  view=next;
  document.querySelectorAll(".seg-btn").forEach(b=>b.classList.toggle("active",b.dataset.view===next));
  document.getElementById("scroll").classList.toggle("hidden",next!=="gantt");
  document.getElementById("board").classList.toggle("on",next==="board");
  document.getElementById("dates").hidden=next==="board";
  document.getElementById("legendStatus").classList.toggle("hidden",next==="board");
  render();
}
async function switchView(next){
  if(next===view)return;
  /* 两种视图都是改完即写，不再有「未保存改动」需要确认；只把在途写入收尾一下 */
  await flushDirty();
  applyView(next);
}
document.querySelectorAll(".seg-btn").forEach(btn=>{
  btn.addEventListener("click",()=>switchView(btn.dataset.view));
});

document.querySelectorAll("#dates button").forEach(btn=>btn.addEventListener("click",()=>{
  const el=document.getElementById("scroll"),step=Number(btn.dataset.step);
  const left=step?el.scrollLeft+step*dayWidth:
    (dayDiff(startMs,todayMs())+.5)*dayWidth-(el.clientWidth-labelWidth())/2;
  el.scrollTo({left,behavior:"smooth"});
}));
/* ---------- init ---------- */
(function init(){
  const sel=document.getElementById("project");
  /* 默认选中「上一次选过的项目」：localStorage 记住；失效（项目结项/删掉）则回落到构建预选，再回落第一个 */
  const savedProject=lastProject();
  if(savedProject&&DATA.projects.some(p=>p.id===savedProject))currentProject=savedProject;
  if(!currentProject&&DATA.projects.length)currentProject=DATA.projects[0].id;
  rememberProject(currentProject);
  DATA.projects.forEach(p=>{
    const o=document.createElement("option");o.value=p.id;
    o.textContent=p.name+"（"+p.id+"）"+(p.unit?"· "+p.unit:"");
    o.title=p.name+"（"+p.id+"）"+(p.unit?" · 交付单元 "+p.unit:"");
    if(p.id===currentProject)o.selected=true;sel.appendChild(o);
  });
  sel.value=currentProject||"";
  sel.addEventListener("change",async()=>{
    /* 切项目前把在途改动写完，避免掉数据 */
    if(isDirtyAny()){setStatus("正在保存当前项目的改动…");await flushDirty()}
    rememberProject(sel.value);
    loadProject(sel.value);
  });
  /* 关页/刷新前提醒：仍有未落库改动时浏览器会拦一次 */
  window.addEventListener("beforeunload",ev=>{
    if(!isDirtyAny())return;
    flushDirty();
    ev.preventDefault();ev.returnValue="";
  });
  document.getElementById("import").addEventListener("click",openImport);
  document.getElementById("importBack").addEventListener("click",closeImport);
  /* ---------- 新增计划菜单：鼠标与键盘都能操作 ---------- */
  const addBtn=document.getElementById("planAdd");
  const addMenu=document.getElementById("planAddMenu");
  const addItems=()=>Array.from(addMenu.querySelectorAll("button[data-act]"));
  function openAddMenu(pos){
    const r=addBtn.getBoundingClientRect();
    addMenu.style.top=(r.bottom+8)+"px";
    addMenu.style.right=Math.max(8,window.innerWidth-r.right)+"px";
    addMenu.classList.remove("hidden");
    addBtn.setAttribute("aria-expanded","true");
    const items=addItems();
    if(pos==="first"&&items[0])items[0].focus();
    else if(pos==="last"&&items.length)items[items.length-1].focus();
  }
  function closeAddMenu(refocus){
    if(addMenu.classList.contains("hidden"))return;
    addMenu.classList.add("hidden");
    addBtn.setAttribute("aria-expanded","false");
    if(refocus)addBtn.focus();
  }
  addBtn.addEventListener("click",ev=>{
    ev.stopPropagation();
    if(addMenu.classList.contains("hidden"))openAddMenu("none");
    else closeAddMenu(false);
  });
  addBtn.addEventListener("keydown",ev=>{
    if(ev.key==="ArrowDown"){ev.preventDefault();openAddMenu("first")}
    else if(ev.key==="ArrowUp"){ev.preventDefault();openAddMenu("last")}
  });
  addMenu.addEventListener("keydown",ev=>{
    const items=addItems();if(!items.length)return;
    const i=items.indexOf(document.activeElement);
    if(ev.key==="Escape"){ev.preventDefault();closeAddMenu(true)}
    else if(ev.key==="Tab"){closeAddMenu(false)}
    else if(ev.key==="ArrowDown"){ev.preventDefault();items[(i+1)%items.length].focus()}
    else if(ev.key==="ArrowUp"){ev.preventDefault();items[(i-1+items.length)%items.length].focus()}
    else if(ev.key==="Home"){ev.preventDefault();items[0].focus()}
    else if(ev.key==="End"){ev.preventDefault();items[items.length-1].focus()}
  });
  addMenu.addEventListener("click",ev=>{
    const btn=ev.target.closest("button[data-act]");if(!btn)return;
    closeAddMenu(false);
    if(btn.dataset.act==="single")addPlan();
    else openBatchImport();
  });
  document.addEventListener("click",ev=>{
    if(addMenu.classList.contains("hidden"))return;
    if(ev.target.closest(".add-wrap")||addMenu.contains(ev.target))return;
    closeAddMenu(false);
  });
  document.addEventListener("keydown",ev=>{
    if(ev.key==="Escape"&&!addMenu.classList.contains("hidden"))closeAddMenu(true);
  });
  /* 菜单是 fixed 定位：滚动或改变窗口尺寸时直接收起，避免脱离按钮 */
  window.addEventListener("resize",()=>closeAddMenu(false));
  document.addEventListener("scroll",()=>closeAddMenu(false),true);
  if(CRED_MISSING){const w=document.getElementById("warn");w.textContent="未加载同目录 timus-cred.js，当前为只读预览（可拖动、可编辑，但不会写入平台）。需要写入时让助手重新生成页面。";w.classList.remove("hidden");document.getElementById("import").disabled=true}
  loadProject(currentProject);
  checkRelay();
  let t=null;window.addEventListener("resize",()=>{clearTimeout(t);t=setTimeout(render,150)});
})();
</script>
</body>
</html>
