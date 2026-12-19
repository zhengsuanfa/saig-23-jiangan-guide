#!/usr/bin/env node
// Verify the online static demo with real Chrome clicks, at 426x923 and 390x844.
//   node scripts/static_demo/verify.mjs local            serve var/static-demo/dist on 127.0.0.1:7234 (SPA fallback) and test it
//   node scripts/static_demo/verify.mjs https://<site>   test the deployed copy
// Checks: banner on every page, 10 buildings, preset search, narration text + sample audio playing (labelled AI speech),
// citation → source detail, preset question → frozen real answer with citations, free question / microphone → "run it
// locally", sources list, judge snapshot note; 0 console errors; no request to a local address, to the model gateway or
// to /api/. Screenshots → evidence/deploy/<label>-<width>-<page>.png; summary → evidence/deploy/<label>-verify.json.
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const { chromium } = createRequire(path.join(ROOT, 'frontend', 'package.json'))('playwright-core');
const target = process.argv[2] || 'local';
const label = target === 'local' ? 'local' : 'online';
const EVID = path.join(ROOT, 'evidence/deploy');
fs.mkdirSync(EVID, { recursive: true });
const BANNER = '线上为静态演示版：数据为预置演示数据，不调用模型，完整功能需本地运行（见 README）';

let server = null;
let base = target.replace(/\/$/, '');
if (target === 'local') {
  const dist = path.join(ROOT, 'var/static-demo/dist');
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.json': 'application/json', '.m4a': 'audio/mp4', '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
  server = http.createServer((req, res) => {
    const u = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    let f = path.join(dist, u);
    if (!f.startsWith(dist) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(dist, 'index.html');
    if (u.startsWith('/demo/') && f.endsWith('index.html')) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'content-type': types[path.extname(f)] || 'application/octet-stream' });
    fs.createReadStream(f).pipe(res);
  }).listen(7234, '127.0.0.1');
  base = 'http://127.0.0.1:7234';
}

const results = [];
const ok = (cond, what) => { results.push({ ok: !!cond, what }); console.log((cond ? '✓ ' : '✗ ') + what); };
const browser = await chromium.launch({ channel: 'chrome', headless: true, args: ['--autoplay-policy=no-user-gesture-required'] });
try {
  for (const [w, h] of [[426, 923], [390, 844]]) {
    const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 2, isMobile: false });
    const page = await ctx.newPage();
    const consoleErrors = [];
    const badRequests = [];
    page.on('console', (m) => { if (m.type() === 'error') consoleErrors.push(m.text().slice(0, 200)); });
    page.on('pageerror', (e) => consoleErrors.push(String(e).slice(0, 200)));
    page.on('request', (r) => {
      const u = new URL(r.url());
      const local = target !== 'local' && /^(127\.0\.0\.1|localhost|\[::1\])$/.test(u.hostname);
      if (local || /llm\.markyin\.com/.test(u.hostname) || u.pathname.startsWith('/api/')) badRequests.push(r.method() + ' ' + u.origin + u.pathname);
    });
    const shot = (name) => page.screenshot({ path: path.join(EVID, `${label}-${w}-${name}.png`) });
    const banner = async (where) => ok((await page.getByTestId('static-banner').innerText()).replace(/\s/g, '') === BANNER.replace(/\s/g, ''), `${w}px ${where}：顶部横幅可见、文字准确`);

    await page.goto(base + '/', { waitUntil: 'networkidle' });
    await page.getByTestId('building-list').waitFor({ timeout: 20000 });
    await banner('目录');
    const rows = page.locator('[data-testid="building-list"] li');
    ok(await rows.count() === 10, `${w}px 目录列出 10 栋建筑`);
    await shot('01-catalog');
    await page.getByTestId('search-toggle').click();
    await page.getByTestId('search-input').fill('Yokohama');
    await page.waitForFunction(() => document.querySelectorAll('[data-testid="building-list"] li').length === 1, null, { timeout: 10000 }).catch(() => {});
    ok(/横滨正金银行旧址/.test(await rows.first().innerText()), `${w}px 预置检索词 Yokohama → 横滨正金银行旧址`);
    await page.getByTestId('search-input').fill('');

    await page.goto(base + '/b/bagong', { waitUntil: 'networkidle' });
    await page.getByTestId('screen-narration').waitFor({ timeout: 20000 });
    await banner('讲解');
    ok((await page.getByTestId('sync-text').innerText()).length > 50, `${w}px 巴公房子讲解文字可读`);
    await page.getByTestId('play').click();
    let playing = false;
    try { await page.waitForFunction(() => document.querySelector('[data-testid="play"]')?.getAttribute('aria-label') === '暂停', null, { timeout: 15000 }); playing = true; } catch {}
    ok(playing, `${w}px 巴公房子中文讲解音频（预置）开始播放`);
    const engine = await page.getByTestId('audio-engine').innerText().catch(() => '');
    ok(/AI 合成语音/.test(engine) && /豆包/.test(engine) && /预先生成/.test(engine), `${w}px 讲解页写明 AI 合成语音、预先生成：${engine.replace(/\s+/g, ' ').slice(0, 40)}`);
    await shot('02-narration');
    if (playing) await page.getByTestId('play').click();
    await page.getByTestId('citation-chip').first().click();
    await page.getByTestId('screen-source').waitFor({ timeout: 15000 });
    await banner('来源详情');
    const info = await page.getByTestId('source-info').innerText();
    ok(/长江日报|武汉/.test(info) && await page.getByTestId('open-original').count() > 0, `${w}px 引用 → 来源详情（机构、原文链接）`);
    await shot('03-source');

    await page.goto(base + '/b/bagong/ask', { waitUntil: 'networkidle' });
    await page.getByTestId('screen-ask').waitFor({ timeout: 20000 });
    await banner('问答');
    const presets = page.getByTestId('static-preset');
    ok(await presets.count() > 0, `${w}px 问答页列出本楼的预置问题（${await presets.count()} 个）`);
    await presets.filter({ hasText: '巴公房子是哪一年建成的' }).first().click();
    const ans = page.getByTestId('answer').last();
    await ans.waitFor({ timeout: 15000 });
    ok(await ans.getAttribute('data-status') === 'direct' && /1910/.test(await ans.innerText()) && await ans.getByTestId('citation-chip').count() > 0, `${w}px 预置问题 → 真实冻结回答（1910 年建成，带引用）`);
    await shot('04-answer');
    // like a visitor: scroll to the end of the conversation, where the input bar sits above the host's badge
    const toEnd = () => page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await toEnd();
    await page.getByTestId('question-input').fill('巴公房子的门牌号是多少？');
    await toEnd();
    await page.getByTestId('send').click();
    await page.getByTestId('error-card').last().waitFor({ timeout: 10000 });
    ok(/请本地运行/.test(await page.getByTestId('error-card').last().innerText()), `${w}px 自由提问 → 明确提示“演示版不可用，请本地运行”`);
    await toEnd();
    await page.getByTestId('mode-toggle').click();
    ok(/请本地运行|需本地运行/.test(await page.getByTestId('notice').innerText().catch(() => '')), `${w}px 麦克风 → 明确提示录音和识别需本地运行`);
    await shot('05-ask-unavailable');

    await page.goto(base + '/sources', { waitUntil: 'networkidle' });
    await page.getByTestId('screen-sources').waitFor({ timeout: 20000 });
    await banner('出处清单');
    ok(await page.locator('a[data-testid^="source-"]').count() === 40, `${w}px 出处清单 40 个来源`);
    await shot('06-sources');

    await page.goto(base + '/judge', { waitUntil: 'networkidle' });
    await page.getByTestId('system-status').waitFor({ timeout: 20000 });
    await banner('评委页');
    ok(await page.getByTestId('static-status-note').isVisible(), `${w}px 评委页写明状态是导出快照、实测需本地运行`);
    ok(await page.locator('[data-testid="cases-table"] tbody tr').count() >= 20, `${w}px 评委页列出 cases.json 的考题`);
    await shot('07-judge');
    const [dl] = await Promise.all([page.waitForEvent('download', { timeout: 15000 }), page.locator('.jmaterials button', { hasText: 'questions.csv' }).click()]);
    const csv = fs.readFileSync(await dl.path(), 'utf8');
    ok(csv.split('\n').filter((l) => l.trim()).length === 21 && /^id,/.test(csv.replace(/^\uFEFF/, '')), `${w}px 评委页下载 questions.csv 并解析：表头 + 20 题`);

    ok(consoleErrors.length === 0, `${w}px 控制台报错 ${consoleErrors.length}${consoleErrors.length ? '：' + consoleErrors.slice(0, 3).join(' | ') : ''}`);
    ok(badRequests.length === 0, `${w}px 发往本地地址 / 模型网关 / /api/ 的请求 ${badRequests.length}${badRequests.length ? '：' + badRequests.slice(0, 3).join(' | ') : ''}`);
    await ctx.close();
  }
} catch (e) {
  ok(false, '验证中断：' + String(e).slice(0, 300));
} finally {
  await browser.close();
  if (server) server.close();
}
const pass = results.filter((r) => r.ok).length;
fs.writeFileSync(path.join(EVID, `${label}-verify.json`), JSON.stringify({ target: label === 'local' ? 'local dist (127.0.0.1:7234)' : base, at: new Date().toISOString(), pass, fail: results.length - pass, results }, null, 2));
console.log(`${pass}/${results.length} passed`);
process.exit(pass === results.length ? 0 : 1);
