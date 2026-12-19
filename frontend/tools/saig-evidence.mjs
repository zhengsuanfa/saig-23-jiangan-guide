// Real SAIG chain evidence: browser -> our backend -> SAIG gateway. Uses the running dev stack (5123/8123).
// 1. judge page: create a demo session, click “实测 SAIG 连通”, which sends the fixed prompt “只回复 SAIG OK”;
// 2. product page: ask one question with the SAIG path and record which path produced the answer.
// Saves evidence/saig/probe.json (redacted: no key, no tokens), a screenshot of each, and the call count.
// Usage: node tools/saig-evidence.mjs [baseUrl]    — makes 1 probe call + 2-4 calls for the question (NLU, wording, repairs).
import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const BASE = process.argv[2] || 'http://127.0.0.1:5123'
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../evidence/saig')
fs.mkdirSync(OUT, { recursive: true })
const errors = []
const exchanges = []
const redact = (o) => JSON.parse(JSON.stringify(o, (k, v) => (/token|authorization|api[_-]?key/i.test(k) ? '[redacted]' : v)))

const browser = await chromium.launch({ channel: 'chrome' })
const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, locale: 'zh-CN' })
const page = await ctx.newPage()
page.on('console', (m) => m.type() === 'error' && errors.push(`console: ${m.text()}`))
page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
page.on('response', async (r) => {
  const u = new URL(r.url())
  if (!/\/api\/v1\/(llm\/probe|questions)$/.test(u.pathname)) return
  let body = null
  try { body = await r.json() } catch { body = null }
  exchanges.push({ at: new Date().toISOString(), method: r.request().method(), path: u.pathname, status: r.status(),
    requestBody: redact(JSON.parse(r.request().postData() || 'null')), requestHeaders: redact(r.request().headers()), response: redact(body) })
})

await page.goto(BASE + '/judge')
await page.getByTestId('start-demo').click()
await page.getByTestId('demo-id').waitFor({ timeout: 15000 })
await page.getByTestId('saig-probe-run').click()
const res = page.getByTestId('saig-probe-result')
await res.waitFor({ timeout: 60000 })
const probeText = await res.innerText()
await page.getByTestId('system-status').scrollIntoViewIfNeeded()
await page.waitForTimeout(800)
await page.getByTestId('system-status').screenshot({ path: path.join(OUT, 'judge-saig-probe.png') })
console.log('probe:', probeText)

const m = await browser.newContext({ viewport: { width: 426, height: 923 }, deviceScaleFactor: 2, locale: 'zh-CN' })
const p2 = await m.newPage()
p2.on('console', (x) => x.type() === 'error' && errors.push(`console: ${x.text()}`))
p2.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`))
p2.on('response', async (r) => {
  const u = new URL(r.url())
  if (!/\/api\/v1\/questions$/.test(u.pathname)) return
  let body = null
  try { body = await r.json() } catch { body = null }
  exchanges.push({ at: new Date().toISOString(), method: 'POST', path: u.pathname, status: r.status(),
    requestBody: redact(JSON.parse(r.request().postData() || 'null')), response: redact(body) })
})
await p2.goto(BASE + '/')
await p2.evaluate(() => { localStorage.setItem('jg.micConsent', '1') })
await p2.goto(BASE + '/b/xintai/ask')
const input = p2.getByTestId('question-input')
if (!(await input.isVisible())) await p2.getByTestId('mode-toggle').click()
await input.fill('新泰大楼一共几层？是什么结构的？')
await p2.getByTestId('send').click()
const note = p2.getByTestId('answer-path').last()
await note.waitFor({ timeout: 90000 })
const pathText = await note.innerText()
await p2.waitForTimeout(600)
await p2.screenshot({ path: path.join(OUT, 'product-saig-answer.png') })
console.log('answer path:', pathText)

fs.writeFileSync(path.join(OUT, 'probe.json'), JSON.stringify({ base: BASE, capturedAt: new Date().toISOString(), probeText, answerPathNote: pathText,
  browserErrors: errors, exchanges }, null, 2))
console.log('browser errors:', errors.length)
await browser.close()
