// Real browser chain for Doubao TTS: browser -> our backend -> Doubao (Volcengine) -> WAV -> <audio> playing.
// 1) Chinese narration of one building: synthesised by Doubao, played, paused, +15 s, and the "voice source" line shown.
// 2) An English answer read aloud: synthesised by Doubao and played.
// The browser never sees the key. Usage (dev stack running with TTS_ENGINE=doubao or auto):
//   node tools/doubao-evidence.mjs [baseUrl]  -> evidence/volc/*.png + browser-evidence.json
import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const BASE = process.argv[2] || 'http://127.0.0.1:5123'
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../evidence/volc')
fs.mkdirSync(OUT, { recursive: true })
const log = { base: BASE, capturedAt: new Date().toISOString(), steps: [], errors: [], failedRequests: [] }
const browser = await chromium.launch({ channel: 'chrome', args: ['--autoplay-policy=no-user-gesture-required'] })
const ctx = await browser.newContext({ viewport: { width: 426, height: 923 }, deviceScaleFactor: 2, locale: 'zh-CN' })
const page = await ctx.newPage()
page.on('console', (m) => m.type() === 'error' && log.errors.push(`console: ${m.text()}`))
page.on('pageerror', (e) => log.errors.push(`pageerror: ${e.message}`))
page.on('response', (r) => r.status() >= 400 && log.failedRequests.push(`${r.status()} ${r.url()}`))
const synthOf = (p) => p.waitForResponse((r) => r.url().includes('/api/v1/speech/synthesize') && r.request().method() === 'POST', { timeout: 120000 })
const pick = (j) => ({ engine: j.engine, mode: j.mode, voice: j.voice, mime: j.mime, bytes: j.bytes, sha256: j.sha256, durationMs: j.durationMs,
  segments: j.segments?.length, cached: j.cached, doubao: j.doubao, fallbackFrom: j.fallbackFrom || null, fallbackReason: j.fallbackReason || null })
const clock = () => page.getByTestId('time-current').textContent()

// 1) Chinese narration
await page.goto(BASE + '/')
await page.evaluate(() => { localStorage.clear(); localStorage.setItem('jg.micConsent', '1') })
await page.goto(BASE + '/b/jingming')
const t0 = Date.now()
const [synth] = await Promise.all([synthOf(page), page.getByTestId('play').click()])
const s1 = pick(await synth.json())
await page.waitForFunction(() => { const t = document.querySelector('[data-testid="time-current"]')?.textContent; return t && t >= '00:03' }, null, { timeout: 120000 })
const audioResp = await page.request.get(BASE + (await synth.json()).url)
const playingAt = await clock()
await page.getByTestId('play').click()                      // pause
await page.waitForTimeout(800)
const pausedA = await clock()
await page.waitForTimeout(1200)
const pausedB = await clock()
await page.getByTestId('fwd').click()                       // +15 s
await page.waitForTimeout(300)
const afterFwd = await clock()
await page.getByTestId('play').click()                      // resume
await page.waitForTimeout(1500)
const src = await page.getByTestId('audio-engine').textContent()
await page.screenshot({ path: path.join(OUT, 'narration-zh-doubao.png') })
log.steps.push({ step: 'narration zh (jingming)', synth: s1, msToFirstSound: Date.now() - t0, audioGet: { status: audioResp.status(),
  contentType: audioResp.headers()['content-type'], sha256Header: audioResp.headers()['x-content-sha256'], bytes: (await audioResp.body()).length },
  clock: { playingAt, pausedA, pausedB, afterFwd }, voiceSourceShown: src })
await page.getByTestId('play').click()
console.log('narration', JSON.stringify(log.steps.at(-1)))

// 2) English answer read aloud
await page.goto(BASE + '/b/jingming/ask')
const input = page.getByTestId('question-input')
if (!(await input.isVisible())) await page.getByTestId('mode-toggle').click()
await input.fill('When was the Jingming Building completed?')
await page.getByTestId('send').click()
await page.getByTestId('answer').last().waitFor({ timeout: 90000 })
const [synth2] = await Promise.all([synthOf(page), page.getByTestId('answer-play').last().click()])
const s2 = pick(await synth2.json())
await page.getByTestId('answer-voice').last().waitFor({ timeout: 60000 })
await page.waitForFunction(() => !!document.querySelector('[data-testid="answer-play"][aria-label="Pause answer audio"], [data-testid="answer-play"][aria-label="暂停朗读"]'), null, { timeout: 60000 })
await page.waitForTimeout(1500)
const src2 = await page.getByTestId('answer-voice').last().textContent()
await page.screenshot({ path: path.join(OUT, 'answer-en-doubao.png') })
log.steps.push({ step: 'answer en read aloud', synth: s2, voiceSourceShown: src2 })
console.log('answer', JSON.stringify(log.steps.at(-1)))

const ready = await (await page.request.get(BASE + '/api/v1/ready')).json()
const v = ready.checks.external.volcengine_tts
log.readyAfter = { tts: { engine: ready.checks.tts.engine, mode: ready.checks.tts.mode }, volcengine_tts: { state: v.state, calls_since_start: v.calls_since_start,
  failures_since_start: v.failures_since_start, cache_hits_since_start: v.cache_hits_since_start } }
fs.writeFileSync(path.join(OUT, 'browser-evidence.json'), JSON.stringify(log, null, 1))
console.log('ready', JSON.stringify(log.readyAfter), 'errors', log.errors.length, 'failed', log.failedRequests.length)
await browser.close()
