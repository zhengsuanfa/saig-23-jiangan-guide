import { expect, test } from './fixtures'
import type { Page } from '@playwright/test'

// M01-M05: the three.js sound field on the narration page. It must load lazily, run only while narration plays,
// stop when paused / hidden / switched off, fall back to a static picture (reduced motion, no WebGL), release its
// WebGL context on leave, and never get in the way of clicks, keyboard focus or audio.

test.beforeEach(async ({ page }) => {
  await page.goto('/')
  await page.evaluate(() => {
    localStorage.clear()
    sessionStorage.clear()
  })
})

const field = (page: Page) => page.getByTestId('sound-field')

async function startNarration(page: Page) {
  await page.getByTestId('play').click()
  // the first play synthesises the whole narration with the local TTS (real, not cached in a fresh test database):
  // wait for playback itself, as M01 does, not for the duration label (it reads 00:00 while synthesis runs)
  await expect(page.getByTestId('play')).toHaveAttribute('aria-label', '暂停', { timeout: 60_000 })
  await expect(page.getByTestId('time-total')).not.toHaveText(/^(--:--|00:00)$/)
}

test('M01 sound field: three.js loads only on the narration page, runs while playing, stops on pause / hidden / off', async ({ page }) => {
  const scripts: string[] = []
  page.on('request', (r) => r.resourceType() === 'script' && scripts.push(r.url()))
  await page.goto('/')
  await expect(page.getByTestId('building-list').locator('li')).toHaveCount(10)
  expect(scripts.some((u) => /three/.test(u)), 'three.js must not load on the catalog').toBe(false)

  await page.goto('/b/bagong')
  await expect(field(page)).toHaveAttribute('data-mode', 'webgl')
  expect(scripts.some((u) => /three/.test(u)), 'three.js loads lazily on the narration page').toBe(true)
  await expect(field(page)).toHaveAttribute('data-running', 'false')      // nothing drawn before play

  await startNarration(page)
  await expect(field(page)).toHaveAttribute('data-running', 'true')
  // the narration really advances while the field runs
  const t1 = (await page.getByTestId('time-current').textContent())!
  await expect.poll(async () => page.getByTestId('time-current').textContent(), { timeout: 8000 }).not.toBe(t1)

  // the tab goes to the background: the loop stops
  await page.evaluate(() => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'hidden' })
    document.dispatchEvent(new Event('visibilitychange'))
  })
  await expect(field(page)).toHaveAttribute('data-running', 'false')
  await page.evaluate(() => {
    Object.defineProperty(document, 'visibilityState', { configurable: true, get: () => 'visible' })
    document.dispatchEvent(new Event('visibilitychange'))
  })
  await expect(field(page)).toHaveAttribute('data-running', 'true')

  // the visitor switches motion off (kept for next time), then pauses the narration
  await page.getByTestId('motion-toggle').click()
  await expect(page.getByTestId('motion-toggle')).toHaveAttribute('aria-pressed', 'false')
  await expect(field(page)).toHaveAttribute('data-running', 'false')
  await expect(field(page)).toHaveAttribute('data-reason', 'motion-off')
  expect(await page.evaluate(() => localStorage.getItem('jg.motion'))).toBe('off')
  await page.getByTestId('motion-toggle').click()
  await expect(field(page)).toHaveAttribute('data-running', 'true')
  await page.getByTestId('play').click()
  await expect(page.getByTestId('play')).toHaveAttribute('aria-label', '播放')
  await expect(field(page)).toHaveAttribute('data-running', 'false')
})

test('M02 the field never blocks clicks or keyboard focus', async ({ page }) => {
  await page.goto('/b/bagong')
  await expect(field(page)).toHaveAttribute('data-mode', 'webgl')
  const hit = await page.evaluate(() => {
    const f = document.querySelector('[data-testid="sound-field"]') as HTMLElement
    const r = f.getBoundingClientRect()
    const el = document.elementFromPoint(r.left + r.width / 2, r.top + r.height * 0.8)
    return { pe: getComputedStyle(f).pointerEvents, insideField: !!el && f.contains(el), canvasTab: (f.querySelector('canvas') as HTMLCanvasElement | null)?.tabIndex }
  })
  expect(hit.pe).toBe('none')
  expect(hit.insideField).toBe(false)
  expect(hit.canvasTab).toBe(-1)
  // keyboard: Tab reaches the back button, language toggle, play button; focus never lands in the field
  for (let i = 0; i < 8; i++) {
    await page.keyboard.press('Tab')
    const inField = await page.evaluate(() => !!document.activeElement?.closest('[data-testid="sound-field"]'))
    expect(inField).toBe(false)
  }
  await page.getByTestId('play').focus()
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('play')).toHaveAttribute('aria-label', '暂停', { timeout: 60_000 })
  await page.keyboard.press('Enter')
  await expect(page.getByTestId('play')).toHaveAttribute('aria-label', '播放')
})

test('M03 prefers-reduced-motion gives the static picture and no three.js download', async ({ page }) => {
  const scripts: string[] = []
  page.on('request', (r) => r.resourceType() === 'script' && scripts.push(r.url()))
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/b/hsbc')
  await expect(field(page)).toHaveAttribute('data-mode', 'static')
  await expect(field(page)).toHaveAttribute('data-reason', 'reduced-motion')
  await expect(field(page).locator('svg')).toBeVisible()
  expect(scripts.some((u) => /three/.test(u))).toBe(false)
  await startNarration(page)                               // audio still works
  await expect(field(page)).toHaveAttribute('data-running', 'false')
})

test('M04 without WebGL the static picture is shown and narration still plays', async ({ page }) => {
  await page.addInitScript(() => {
    const orig = HTMLCanvasElement.prototype.getContext
    // @ts-expect-error test override: no WebGL on this device
    HTMLCanvasElement.prototype.getContext = function (type: string, ...rest: unknown[]) {
      if (/webgl/.test(type)) return null
      // @ts-expect-error pass-through
      return orig.call(this, type, ...rest)
    }
  })
  await page.goto('/b/catholic')
  await expect(field(page)).toHaveAttribute('data-mode', 'static')
  await expect(field(page)).toHaveAttribute('data-reason', 'no-webgl')
  await startNarration(page)
})

test('M05 leaving the narration page releases the WebGL context', async ({ page }) => {
  await page.goto('/b/bagong')
  await expect(field(page)).toHaveAttribute('data-mode', 'webgl')
  await page.evaluate(() => {
    const c = document.querySelector('[data-testid="sound-field"] canvas') as HTMLCanvasElement
    ;(window as unknown as { __lost: boolean }).__lost = false
    c.addEventListener('webglcontextlost', () => ((window as unknown as { __lost: boolean }).__lost = true))
  })
  await startNarration(page)
  await page.getByTestId('back').click()
  await expect(page.getByTestId('building-list').locator('li')).toHaveCount(10)
  await expect.poll(() => page.evaluate(() => (window as unknown as { __lost: boolean }).__lost)).toBe(true)
  expect(await page.locator('[data-testid="sound-field"] canvas').count()).toBe(0)
})
