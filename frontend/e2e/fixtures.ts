import { test as base, expect } from '@playwright/test'
import type { Page } from '@playwright/test'

// Every test records browser console errors and failed/5xx requests; a test fails if any appear unexpectedly.
export const test = base.extend<{ problems: string[]; allowProblems: (re: RegExp) => void }>({
  problems: async ({ page }, use) => {
    const list: string[] = []
    page.on('console', (m) => m.type() === 'error' && list.push(`console: ${m.text()}`))
    page.on('pageerror', (e) => list.push(`pageerror: ${e.message}`))
    // net::ERR_ABORTED = the page itself cancelled the load (navigation, AbortController, released blob URL): not a failure
    page.on('requestfailed', (r) => r.failure()?.errorText !== 'net::ERR_ABORTED' && list.push(`requestfailed: ${r.url()} ${r.failure()?.errorText}`))
    page.on('response', (r) => r.status() >= 500 && list.push(`http ${r.status()}: ${r.url()}`))
    await use(list)
  },
  allowProblems: [
    async ({ problems }, use, info) => {
      const allowed: RegExp[] = []
      await use((re) => allowed.push(re))
      const unexpected = problems.filter((p) => !allowed.some((re) => re.test(p)))
      await info.attach('browser-problems', { body: JSON.stringify(problems, null, 1), contentType: 'application/json' })
      expect(unexpected, 'unexpected browser errors / failed requests').toEqual([])
    },
    { auto: true },
  ],
})
export { expect }

export async function ask(page: Page, q: string) {
  const input = page.getByTestId('question-input')
  if (!(await input.isVisible())) await page.getByTestId('mode-toggle').click()
  await input.fill(q)
  await page.getByTestId('send').click()
}

export async function noHorizontalOverflow(page: Page) {
  const r = await page.evaluate(() => ({ sw: document.documentElement.scrollWidth, w: window.innerWidth }))
  expect(r.sw, `page is ${r.sw}px wide in a ${r.w}px viewport`).toBeLessThanOrEqual(r.w)
}
