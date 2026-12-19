/*
 * 评委演示视频用的全屏幻灯片（1920×1080）。
 *   titleSlide(q)  题目开场：题号、标题、场景、要求、评分标准、红线
 *   dirSlide(opts) 项目目录：前端 / 共享核心 / 后端，文件与行数在调用时从磁盘实时读取
 *   endSlide(q)    评分点回顾：每个评分点怎么演示的、测试结果、说明文档
 * 每个函数返回完整 HTML 文档字符串；图片用应用自己的绝对路径 /assets/img/…（由录屏器或应用服务提供）。
 * 底部 120px 留给录屏器叠加的字幕条，这里不放重要内容。
 */
import fs from 'node:fs';
import path from 'node:path';

/* ---------------- 工具 ---------------- */
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const fmt = (n) => Number(n).toLocaleString('en-US');
const delay = (i, step = 0.08, base = 0.05) => `--d:${Math.min(base + i * step, 0.6).toFixed(2)}s`;

const BASE_CSS = `
:root{
  --ink:#15172A; --ink-2:#3A3F52; --ink-3:#6B7183; --ink-4:#9AA1B3;
  --blue:#C8522B; --blue-ink:#963D22; --blue-soft:#F8E2D0;
  --green:#1F9D5B; --green-soft:#DDF5E7; --red:#E04A3F; --red-soft:#FDE7E5;
  --c-core:#7B6FE8; --c-core-soft:#ECEAFD;
  --c-server:#1F9D5B; --c-server-soft:#DDF5E7;
  --c-data:#C27A12; --c-data-soft:#FFF1D9;
  --orange:#EE6A12; --orange-soft:#FFEBDD; --orange-line:#F8B27E;
  --glass:rgba(255,255,255,.76); --glass-line:rgba(255,255,255,.95);
  --shadow:0 14px 36px rgba(110,70,40,.13), 0 2px 6px rgba(110,70,40,.07);
  --bg:linear-gradient(180deg,#F3E8D9 0%,#F8F3ED 40%,#FBF6F0 75%,#FFFAF5 100%);
  --font:"PingFang SC","HarmonyOS Sans SC","Microsoft YaHei",system-ui,sans-serif;
  --mono:"SF Mono","JetBrains Mono",Menlo,Consolas,monospace;
}
*{box-sizing:border-box}
html,body{margin:0;width:1920px;height:1080px;overflow:hidden}
body{font-family:var(--font);color:var(--ink);background:var(--bg);-webkit-font-smoothing:antialiased;position:relative;font-size:22px;line-height:1.5}
body::before,body::after{content:"";position:absolute;border-radius:50%;pointer-events:none;filter:blur(10px)}
body::before{width:900px;height:900px;left:-260px;top:-380px;background:radial-gradient(closest-side,rgba(255,255,255,.75),rgba(255,255,255,0))}
body::after{width:1100px;height:1100px;right:-380px;top:120px;background:radial-gradient(closest-side,rgba(232,196,168,.42),rgba(232,196,168,0))}
.stage{position:absolute;left:0;top:0;width:1920px;height:960px;padding:44px 64px 24px;z-index:1}
.card{background:var(--glass);border:1px solid var(--glass-line);border-radius:20px;box-shadow:var(--shadow)}
code,.mono{font-family:var(--mono)}
.in{opacity:0;animation:rise .62s cubic-bezier(.22,1,.36,1) forwards;animation-delay:var(--d,0s)}
.pop{opacity:0;animation:pop .7s cubic-bezier(.34,1.56,.64,1) forwards;animation-delay:var(--d,0s)}
@keyframes rise{from{opacity:0;transform:translateY(26px)}to{opacity:1;transform:none}}
@keyframes pop{from{opacity:0;transform:scale(.82) translateY(14px)}to{opacity:1;transform:none}}
.mascot{object-fit:contain;-webkit-mask-image:linear-gradient(90deg,transparent 0,#000 14%,#000 86%,transparent 100%),linear-gradient(180deg,transparent 0,#000 14%,#000 86%,transparent 100%);-webkit-mask-composite:source-in;mask-image:linear-gradient(90deg,transparent 0,#000 14%,#000 86%,transparent 100%),linear-gradient(180deg,transparent 0,#000 14%,#000 86%,transparent 100%);mask-composite:intersect}
.brand{display:flex;align-items:center;gap:14px;font-size:24px;font-weight:700;color:var(--ink-2)}
.brand img{width:46px;height:51px;object-fit:contain}
.brand span{font-weight:500;color:var(--ink-3);font-size:21px}
.chip{display:inline-flex;align-items:center;gap:8px;height:42px;padding:0 18px;border-radius:999px;font-size:21px;font-weight:700;white-space:nowrap;background:rgba(255,255,255,.8);border:1px solid var(--glass-line);box-shadow:0 4px 12px rgba(110,70,40,.08);color:var(--ink-2)}
`;

function doc(title, css, body) {
  return `<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>${esc(title)}</title>
<style>${BASE_CSS}${css}</style></head>
<body>${body}</body></html>`;
}

/* ---------------- 1. 题目开场 ---------------- */
export function titleSlide(q = {}) {
  const reqs = q.reqs || [];
  const criteria = q.criteria || [];
  const red = q.red || [];
  const maxPts = Math.max(1, ...criteria.map((c) => Number(c[1]) || 0));
  const total = criteria.reduce((s, c) => s + (Number(c[1]) || 0), 0);
  const product = q.product || '江岸听街';

  const css = `
.wrap{height:892px;display:flex;flex-direction:column;justify-content:center}
.grid{display:grid;grid-template-columns:790px 1fr;gap:40px;align-items:start}
.left{display:flex;flex-direction:column;min-height:0}
.right{display:flex;flex-direction:column;gap:24px;min-height:0}
.qrow{display:flex;align-items:center;gap:14px;margin-top:44px}
.qno{display:inline-flex;align-items:center;height:56px;padding:0 26px;border-radius:16px;background:var(--blue);color:#fff;font-size:32px;font-weight:800;letter-spacing:1px;box-shadow:0 10px 22px rgba(200,82,43,.28)}
.lv{background:var(--c-core-soft);color:var(--c-core);border-color:#fff}
.sc{background:var(--green-soft);color:var(--green);border-color:#fff}
h1{margin:26px 0 0;font-size:66px;line-height:1.18;font-weight:800;letter-spacing:.5px}
.scene{position:relative;margin-top:34px;padding:28px 32px 30px;min-height:0}
.lbl{display:inline-flex;align-items:center;gap:10px;font-size:20px;font-weight:700;color:var(--blue-ink);letter-spacing:1px}
.lbl::before{content:"";width:10px;height:10px;border-radius:50%;background:currentColor}
.scene p{margin:12px 0 0;font-size:29px;line-height:1.62;color:var(--ink-2);padding-right:190px}
.scene img{position:absolute;right:16px;bottom:16px;width:206px;height:144px}
.reds{margin-top:30px;display:flex;flex-wrap:wrap;gap:14px}
.redb{display:inline-flex;align-items:center;gap:12px;height:50px;padding:0 20px 0 8px;border-radius:999px;background:#fff;border:1.5px solid #F6C2BD;color:#B4372E;font-size:22px;font-weight:700;box-shadow:0 4px 12px rgba(224,74,63,.10)}
.redb b{display:inline-flex;align-items:center;height:34px;padding:0 12px;border-radius:999px;background:var(--red);color:#fff;font-size:18px;letter-spacing:1px}
.box{padding:28px 34px 30px}
.box h2{display:flex;align-items:baseline;justify-content:space-between;margin:0 0 18px;font-size:31px;font-weight:800}
.box h2 small{font-size:20px;font-weight:600;color:var(--ink-3)}
ol{list-style:none;margin:0;padding:0;display:flex;flex-direction:column;gap:16px}
ol li{display:grid;grid-template-columns:44px 1fr;gap:16px;align-items:start;font-size:26px;line-height:1.5;color:var(--ink-2)}
ol li i{font-style:normal;display:inline-flex;align-items:center;justify-content:center;width:42px;height:42px;border-radius:12px;background:var(--blue-soft);color:var(--blue-ink);font-weight:800;font-size:22px;margin-top:-1px}
.crit{display:flex;flex-direction:column;gap:20px}
.cr{display:grid;grid-template-columns:1fr 250px 100px;gap:18px;align-items:center;font-size:26px;color:var(--ink)}
.cr .bar{height:14px;border-radius:7px;background:rgba(200,82,43,.10);overflow:hidden}
.cr .bar span{display:block;height:100%;border-radius:7px;background:linear-gradient(90deg,#E8A07D,var(--blue));transform-origin:left center;transform:scaleX(0);animation:grow .8s cubic-bezier(.22,1,.36,1) forwards;animation-delay:var(--d,0s)}
.cr b{text-align:right;font-size:28px;font-weight:800;color:var(--blue-ink);font-variant-numeric:tabular-nums}
.cr b small{font-size:18px;font-weight:700;margin-left:2px}
@keyframes grow{to{transform:scaleX(1)}}
.hero-tt{position:absolute;right:70px;top:30px;width:150px;height:128px}
`;

  const body = `
<div class="stage"><div class="wrap">
  <div class="grid">
    <div class="left">
      <div class="brand in" style="${delay(0)}">${esc(product)}${q.tagline ? `<span>· ${esc(q.tagline)}</span>` : ''}</div>
      <div class="qrow in" style="${delay(1)}">
        <span class="qno">第 ${esc(q.no)} 题</span>
        ${q.level ? `<span class="chip lv">${esc(q.level)} 级</span>` : ''}
        ${q.score != null ? `<span class="chip sc">满分 ${esc(q.score)}</span>` : ''}
      </div>
      <h1 class="in" style="${delay(2)}">${esc(q.title)}</h1>
      ${q.bg ? `<div class="card scene in" style="${delay(3)}">
        <span class="lbl">题目场景</span>
        <p>${esc(q.bg)}</p>
        
      </div>` : ''}
      ${red.length ? `<div class="reds in" style="${delay(5)}">${red.map((r) => `<span class="redb"><b>红线</b>${esc(r)}</span>`).join('')}</div>` : ''}
    </div>
    <div class="right">
      <div class="card box in" style="${delay(3)}">
        <h2>题目要求<small>${reqs.length} 项</small></h2>
        <ol>${reqs.map((r, i) => `<li><i>${i + 1}</i><span>${esc(r)}</span></li>`).join('')}</ol>
      </div>
      <div class="card box in" style="${delay(4)}">
        <h2>评分标准<small>合计 ${esc(total)} 分</small></h2>
        <div class="crit">${criteria.map((c, i) => `
          <div class="cr"><span>${esc(c[0])}</span><div class="bar"><span style="width:${((Number(c[1]) || 0) / maxPts * 100).toFixed(1)}%;${delay(i, 0.07, 0.45)}"></span></div><b>${esc(c[1])}<small>分</small></b></div>`).join('')}
        </div>
      </div>
    </div>
  </div>
</div></div>`;
  return doc(`第 ${q.no} 题 · ${q.title || ''}`, css, body);
}
