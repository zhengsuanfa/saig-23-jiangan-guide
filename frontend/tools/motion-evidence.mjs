// Screenshots of the narration sound field (three.js) while narration plays, at the widths the brief asks to check,
// plus the reduced-motion fallback. Usage: node tools/motion-evidence.mjs [baseUrl]  → evidence/motion/*.png + log.json
import { chromium } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const BASE = process.argv[2] || 'http://127.0.0.1:5123'
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../evidence/motion')
fs.mkdirSync(OUT, { recursive: true })
const log = { base: BASE, capturedAt: new Date().toISOString(), shots: [], errors: [] }
const browser = await chromium.launch({ channel: 'chrome', args: ['--autoplay-policy=no-user-gesture-required'] })
for (const [w, h, name, reduced] of [[426, 923, '426'], [390, 844, '390'], [375, 812, '375'], [320, 640, '320'], [1280, 800, '1280'], [1440, 900, '1440'], [426, 923, '426-reduced-motion', true]]) {
  const ctx = await browser.newContext({ viewport: { width: w, height: h }, deviceScaleFactor: 2, locale: 'zh-CN', reducedMotion: reduced ? 'reduce' : 'no-preference' })
  const page = await ctx.newPage()
  page.on('console', (m) => m.type() === 'error' && log.errors.push(`${name} console: ${m.text()}`))
  page.on('pageerror', (e) => log.errors.push(`${name} pageerror: ${e.message}`))
  await page.goto(BASE + '/')
  await page.evaluate(() => { localStorage.clear(); localStorage.setItem('jg.micConsent', '1') })
  await page.goto(BASE + '/b/bagong')
  await page.getByTestId('play').click()
  await page.waitForFunction(() => {
    const t = document.querySelector('[data-testid="time-current"]')?.textContent
    return t && t !== '00:00'
  }, null, { timeout: 90000 })
  await page.waitForTimeout(1800)
  const f = page.getByTestId('sound-field')
  const info = await page.evaluate(() => {
    const el = document.querySelector('[data-testid="sound-field"]')
    return { mode: el?.getAttribute('data-mode'), reason: el?.getAttribute('data-reason'), running: el?.getAttribute('data-running'),
      overflowX: document.documentElement.scrollWidth > window.innerWidth }
  })
  await page.screenshot({ path: path.join(OUT, `narration-${name}.png`) })
  log.shots.push({ name, width: w, ...info })
  await page.getByTestId('play').click()
  await ctx.close()
  console.log(name, JSON.stringify(info))
}
fs.writeFileSync(path.join(OUT, 'log.json'), JSON.stringify(log, null, 1))
console.log('errors', log.errors.length)
await browser.close()
