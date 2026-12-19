#!/usr/bin/env node
// Export the snapshots the online static demo replays (frontend VITE_STATIC_DEMO=1) from a REAL local run.
//   node scripts/static_demo/export.mjs [--api http://127.0.0.1:8123] [--out var/static-demo/demo] [--no-audio]
// - buildings, narrations (zh/en), sources, judge overview and cases: read-only GETs on the local backend;
// - answers: the frozen real responses of benchmark round 4 (SAIG path), evidence/benchmark/r4-saig-benchmark-report.json,
//   only if their knowledge-base version is the one the backend serves now (no question is asked here, no model is called);
// - audio: a few sample narrations synthesised by the local backend (Doubao when configured, labelled), converted to AAC;
// - every string that names a local address, a local path or an e-mail address is replaced before writing.
// Writes under var/ (gitignored). Prints counts only; never reads .env.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const API = arg('--api', 'http://127.0.0.1:8123');
const OUT = path.resolve(ROOT, arg('--out', 'var/static-demo/demo'));
const AUDIO = process.argv.includes('--no-audio') ? [] : [['bagong', 'zh'], ['bagong', 'en']];
const SEARCHES = ['Yokohama', 'Bagong', '巴公', 'HSBC', '汇丰', 'Citibank', '花旗', 'Telephone', '天主堂', '景明'];
const ANSWERS = path.join(ROOT, 'evidence/benchmark/r4-saig-benchmark-report.json');

let scrubbed = 0;
const BAD = [/127\.0\.0\.1(:\d+)?/g, /localhost(:\d+)?/g, /https?:\/\/llm\.markyin\.com[^\s"']*/g, /llm\.markyin\.com/g,
  /\/Users\/[^\s"']*/g, /\/private\/[^\s"']*/g, /\/var\/folders\/[^\s"']*/g, /[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}/g];
function scrub(v) {
  if (typeof v === 'string') {
    let s = v;
    for (const re of BAD) s = s.replace(re, () => { scrubbed++; return '[本地]'; });
    return s;
  }
  if (Array.isArray(v)) return v.map(scrub);
  if (v && typeof v === 'object') return Object.fromEntries(Object.entries(v).map(([k, x]) => [k, scrub(x)]));
  return v;
}
let files = 0;
function write(rel, obj) {
  const f = path.join(OUT, rel);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, JSON.stringify(scrub(obj)));
  files++;
}
async function get(p) {
  const r = await fetch(API + p, { headers: { Accept: 'application/json' } });
  if (!r.ok) throw new Error(`GET ${p} → HTTP ${r.status}`);
  return r.json();
}
const safe = (s) => /^[A-Za-z0-9_.-]+$/.test(s);

fs.rmSync(OUT, { recursive: true, force: true });
fs.mkdirSync(OUT, { recursive: true });
const ready = await get('/api/v1/ready');
if (ready.status !== 'ready') throw new Error('local backend is not ready');
const kb = ready.checks.knowledge.version;
const exportedAt = new Date().toISOString().replace(/\.\d+Z$/, 'Z');
console.log(`backend ${ready.env} · git ${ready.git} · ${kb}`);

const list = await get('/api/v1/buildings');
write('buildings.json', list);
for (const b of list.items) {
  if (!safe(b.id)) throw new Error('unexpected building id ' + b.id);
  write(`buildings/${b.id}.json`, await get(`/api/v1/buildings/${b.id}`));
  for (const lang of ['zh', 'en']) write(`narrations/${b.id}.${lang}.json`, await get(`/api/v1/narrations?building_id=${b.id}&lang=${lang}`));
}
const srcs = await get('/api/v1/sources');
write('sources.json', srcs);
for (const s of srcs.items) {
  if (!safe(s.id)) throw new Error('unexpected source id ' + s.id);
  write(`sources/${s.id}.json`, await get(`/api/v1/sources/${s.id}`));
}
const searches = {};
for (const q of SEARCHES) {
  const key = `search/${crypto.createHash('sha1').update(q).digest('hex').slice(0, 12)}.json`;
  write(key, await get(`/api/v1/buildings?q=${encodeURIComponent(q)}`));
  searches[q] = key;
}
const ov = await get('/api/v1/judge/overview');
write('judge/overview.json', { ...ov, exportedAt });
write('judge/cases.json', await get('/api/v1/judge/cases'));
// public judge materials, byte for byte (the build scan also opens kit.zip)
for (const m of [...(ov.materials || []), 'sources-list.md']) {
  if (!safe(m)) throw new Error('unexpected material ' + m);
  const r = await fetch(`${API}/api/v1/judge/materials/${m}`);
  if (!r.ok) throw new Error(`material ${m} → HTTP ${r.status}`);
  const f = path.join(OUT, 'judge/materials', m);
  fs.mkdirSync(path.dirname(f), { recursive: true });
  fs.writeFileSync(f, Buffer.from(await r.arrayBuffer()));
  files++;
}

// frozen real answers: benchmark round 4, SAIG path (never regenerated here)
const rep = JSON.parse(fs.readFileSync(ANSWERS, 'utf8'));
const answers = [];
for (const x of rep.raw) {
  const r = x.response;
  if (!r || x.httpStatus !== 200) continue;
  if (r.kbVersion !== kb) throw new Error(`frozen answer ${x.caseId} is from ${r.kbVersion}, backend serves ${kb}: re-run the benchmark first`);
  const bid = r.building && typeof r.building === 'object' ? r.building.id : r.building || null;
  const file = `answers/${x.caseId}.json`;
  write(file, r);
  answers.push({ caseId: x.caseId, buildingId: bid, lang: r.language, question: x.question, status: r.status, file });
}

// a few sample narrations with audio (AI speech synthesis, labelled by the engine the backend reports)
const audio = {};
let audioBytes = 0;
const tmp = path.join(ROOT, 'var/static-demo/tmp');
fs.mkdirSync(tmp, { recursive: true });
for (const [id, lang] of AUDIO) {
  const r = await fetch(API + '/api/v1/speech/synthesize', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ kind: 'narration', building_id: id, lang }) });
  if (!r.ok) throw new Error(`synthesize ${id}.${lang} → HTTP ${r.status}`);
  const m = await r.json();
  const wav = Buffer.from(await (await fetch(API + m.url)).arrayBuffer());
  if (wav.length !== m.bytes) throw new Error(`audio ${id}.${lang}: ${wav.length} bytes, expected ${m.bytes}`);
  const wf = path.join(tmp, `${id}.${lang}.wav`), af = path.join(OUT, 'audio', `${id}.${lang}.m4a`);
  fs.mkdirSync(path.dirname(af), { recursive: true });
  fs.writeFileSync(wf, wav);
  execFileSync('afconvert', ['-f', 'm4af', '-d', 'aac', '-b', '64000', wf, af]);
  fs.rmSync(wf);
  const buf = fs.readFileSync(af);
  audioBytes += buf.length;
  const label = m.engine === 'doubao' ? 'AI 合成语音（豆包语音合成）' : `AI 合成语音（${m.engine}）`;
  write(`audio/${id}.${lang}.json`, { ...m, url: `/demo/audio/${id}.${lang}.m4a`, bytes: buf.length, sha256: crypto.createHash('sha256').update(buf).digest('hex'), mime: 'audio/mp4', format: 'aac 64 kbps (converted from the backend WAV)', label });
  audio[`${id}.${lang}`] = `audio/${id}.${lang}.json`;
  console.log(`audio ${id}.${lang}: engine ${m.engine}, ${m.segments ? m.segments.length : '?'} sentences, ${(buf.length / 1e6).toFixed(2)} MB`);
}
fs.rmSync(tmp, { recursive: true, force: true });

write('index.json', {
  exportedAt, git: ready.git, kbVersion: kb,
  answersFrom: `基准 20 问第 4 轮 SAIG 路径的真实冻结回答（${rep.meta.run_id}，提交 ${rep.meta.git}，${rep.meta.frozen_at}）`,
  searches, answers, audio,
});
console.log(`wrote ${files} JSON files + ${Object.keys(audio).length} audio (${(audioBytes / 1e6).toFixed(2)} MB) to ${path.relative(ROOT, OUT)}; ${answers.length} frozen answers; ${scrubbed} local strings replaced`);
