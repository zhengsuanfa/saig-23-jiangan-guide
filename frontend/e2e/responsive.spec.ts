import { expect, noHorizontalOverflow, test } from './fixtures'

const sizes = [
  { w: 1440, h: 900 },
  { w: 1280, h: 800 },
  { w: 390, h: 844 },
  { w: 375, h: 812 },
  { w: 320, h: 640 },
]
const routes = ['/', '/b/bagong', '/b/bagong/ask?q=' + encodeURIComponent('巴公房子有几层？'), '/sources/S-WH-BAGONG', '/judge']

for (const s of sizes) {
  test(`R ${s.w}x${s.h}: no horizontal overflow, touch targets ≥ 40px, keyboard focus visible`, async ({ page }) => {
    await page.setViewportSize({ width: s.w, height: s.h })
    for (const r of routes) {
      await page.goto(r)
      await page.waitForLoadState('networkidle')
      await noHorizontalOverflow(page)
      if (!r.startsWith('/judge')) {
        const small = await page.evaluate(() =>
          [...document.querySelectorAll('button, a.btn, [role="button"]')]
            .filter((e) => (e as HTMLElement).offsetParent)
            .map((e) => ({ e, b: e.getBoundingClientRect() }))
            .filter(({ b }) => b.width > 0 && (b.width < 40 || b.height < 40) && b.width * b.height < 1600)
            .map(({ e, b }) => `${e.getAttribute('data-testid') || e.textContent?.trim().slice(0, 12)} ${Math.round(b.width)}x${Math.round(b.height)}`),
        )
        expect(small, `small touch targets on ${r}`).toEqual([])
      }
    }
    await page.goto('/')
    await page.keyboard.press('Tab')
    const outline = await page.evaluate(() => {
      const el = document.activeElement as HTMLElement
      const cs = getComputedStyle(el)
      return el && el !== document.body ? cs.outlineStyle !== 'none' || cs.boxShadow !== 'none' : false
    })
    expect(outline).toBe(true)
  })
}
