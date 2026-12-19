// Real screenshots of the running app (default dev stack 5123/8123) for evidence/screenshots/.
// Usage: node tools/capture-evidence.mjs [baseUrl]   — every screen is driven by real clicks against the real API.
import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const BASE = process.argv[2] || 'http://127.0.0.1:5123'
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../evidence/screenshots')
fs.mkdirSync(OUT, { recursive: true })
const log = []
const browser = await chromium.launch({ channel: 'chrome', args: ['--autoplay-policy=no-user-gesture-required'] })
const ctx = await browser.newContext({ viewport: { width: 426, height: 923 }, deviceScaleFactor: 2, locale: 'zh-CN' })
const page = await ctx.newPage()
page.on('console', (m) => m.type() === 'error' && log.push(`console: ${m.text()}`))
page.on('pageerror', (e) => log.push(`pageerror: ${e.message}`))
const shot = async (name) => { await page.waitForTimeout(400); await page.screenshot({ path: path.join(OUT, name) }); console.log('saved', name) }

await page.goto(BASE + '/')
await page.evaluate(() => { localStorage.clear(); sessionStorage.clear(); localStorage.setItem('jg.micConsent', '1') })
await page.goto(BASE + '/')
await page.getByTestId('building-list').locator('li').nth(9).waitFor()
await shot('01-catalog.png')

await page.goto(BASE + '/b/bagong')
await page.getByTestId('play').click()
await page.getByTestId('time-total').filter({ hasNotText: '--:--' }).waitFor({ timeout: 60000 })
await page.getByTestId('fwd').click()
await page.waitForTimeout(2500)
await shot('02-narration.png')
await page.getByTestId('play').click()

await page.goto(BASE + '/b/bagong/ask')
const ask = async (q) => {
  const input = page.getByTestId('question-input')
  if (!(await input.isVisible())) await page.getByTestId('mode-toggle').click()
  await input.fill(q)
  await page.getByTestId('send').click()
  await page.waitForTimeout(800)
}
await ask('巴公房子是哪年建成的？')
await ask('How many floors does it have?')
await shot('03-ask-zh-en.png')

await page.getByTestId('answer').first().getByTestId('citation-chip').first().click()
await page.getByTestId('screen-source').waitFor()
await shot('04-source.png')

await page.goto(BASE + '/b/bagong/ask?q=' + encodeURIComponent('第一块砖是谁铺的？'))
await page.locator('[data-testid="answer"][data-status="unknown"]').last().waitFor()
await shot('05-unknown.png')

// judge page at desktop size: start an isolated demo and run the 20-question blind batch
await page.setViewportSize({ width: 1440, height: 900 })
await page.goto(BASE + '/judge')
await page.getByTestId('start-demo').click()
await page.getByTestId('demo-id').waitFor()
await page.getByTestId('batch-run').click()
await page.getByTestId('run-summary').waitFor({ timeout: 120000 })
await page.waitForFunction(() => document.querySelector('[data-testid="run-summary"] div:nth-child(2) b')?.textContent === '20', null, { timeout: 120000 })
await page.waitForTimeout(1500)
await page.screenshot({ path: path.join(OUT, '06-judge-overview.png') })
await page.getByTestId('run-summary').scrollIntoViewIfNeeded()
await page.screenshot({ path: path.join(OUT, '07-judge-batch-run.png') })
console.log('saved 06-judge-overview.png, 07-judge-batch-run.png')
fs.writeFileSync(path.join(OUT, 'capture-log.json'), JSON.stringify({ base: BASE, at: new Date().toISOString(), browserErrors: log }, null, 1))
await browser.close()
console.log('browser errors:', log.length)
