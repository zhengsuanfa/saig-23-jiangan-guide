import fs from 'node:fs'
import { expect, test } from './fixtures'

test.use({ viewport: { width: 1440, height: 900 } })

test('J-E1 judge page: public overview + status without a token', async ({ page }) => {
  await page.goto('/judge')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('江岸')
  // each external service shows the state the API reports, in words (whether it is configured depends on the machine)
  const ready = await (await page.request.get('/api/v1/ready')).json()
  const words: Record<string, string> = { not_configured: '未配置', disabled: '已配置·本环境停用', configured_unused: '已配置·未接入', configured_unchecked: '已配置·未调用', real: '真实可用', upstream_error: '上游故障' }
  for (const [k, v] of Object.entries(ready.checks.external as Record<string, { state: string }>)) {
    expect(words[v.state], `unlabelled state ${v.state}`).toBeTruthy()
    await expect(page.getByTestId(`ext-${k}`)).toContainText(words[v.state])
  }
  await expect(page.getByTestId('system-status')).toContainText('faster')
  await expect(page.getByTestId('enter-product')).toBeVisible()
  await expect(page.locator('[data-testid^="case-"]')).toHaveCount(20)
  // filters
  await page.getByTestId('filter-language').selectOption('en')
  await expect(page.locator('[data-testid^="case-"]')).toHaveCount(10)
  await page.getByTestId('filter-language').selectOption('')
})

test('J-E2 demo: start, load samples, script links carry demo id, batch blind run, exports parse, reset with confirm', async ({ page }) => {
  await page.goto('/judge')
  await page.getByTestId('start-demo').click()
  await expect(page.getByTestId('demo-id')).toBeVisible()
  const demoId = new URL(page.url()).searchParams.get('demo')
  expect(demoId).toBeTruthy()
  await expect(page.getByTestId('script-2')).toHaveAttribute('href', new RegExp(`demo=${demoId}`))
  await page.getByTestId('load-samples').click()
  await expect(page.getByTestId('demo-id')).toContainText('问答 3', { timeout: 30_000 })

  await page.getByTestId('batch-run').click()
  const summary = page.getByTestId('run-summary')
  await expect(summary).toBeVisible({ timeout: 90_000 })
  await expect(page.locator('.summary div').nth(1).locator('b')).toHaveText('20', { timeout: 90_000 })
  await expect(page.getByText('示例分不是老师打分').first()).toBeVisible()

  const [dj] = await Promise.all([page.waitForEvent('download'), page.getByTestId('export-json').click()])
  const json = JSON.parse(fs.readFileSync((await dj.path())!, 'utf-8'))
  expect(json.items).toHaveLength(20)
  expect(JSON.stringify(json)).not.toMatch(/demoToken|X-Demo-Token|admin/i)
  expect(json.note || json.disclaimer || JSON.stringify(json)).toContain('不是老师打分')

  const [dc] = await Promise.all([page.waitForEvent('download'), page.getByTestId('export-csv').click()])
  const csv = fs.readFileSync((await dc.path())!, 'utf-8')
  expect(csv).toContain('不是老师打分')
  expect(csv.trim().split('\n').length).toBeGreaterThanOrEqual(21)

  // reset only after confirmation, only this demo
  await page.getByTestId('reset-demo').click()
  await expect(page.getByTestId('reset-confirm-ok')).toBeVisible()
  await page.getByTestId('reset-confirm-ok').click()
  await expect(page.getByTestId('demo-id')).toContainText('问答 0', { timeout: 30_000 })
})

test('J-E3 import new material CSV: executed without answers, marked for human review', async ({ page }) => {
  await page.goto('/judge')
  await page.getByTestId('start-demo').click()
  await expect(page.getByTestId('demo-id')).toBeVisible()
  await page.getByTestId('import-material').setInputFiles({
    name: 'teacher.csv',
    mimeType: 'text/csv',
    buffer: Buffer.from('id,language,question\nT1,zh,汉口电话局旧址在哪里？\nT2,en,Who designed the Xintai Building?\n'),
  })
  await expect(page.getByTestId('judge-msg')).toContainText('已导入 teacher.csv：2 题')
  await page.getByRole('button', { name: '执行这批新材料' }).click()
  await expect(page.getByTestId('run-summary')).toBeVisible({ timeout: 60_000 })
  await expect(page.locator('.summary div').nth(0).locator('b')).toHaveText('2')
  // new material has no answer key: never auto-passed, both wait for a human verdict
  await expect(page.locator('.summary div').nth(5).locator('b')).toHaveText('2', { timeout: 60_000 })
  await expect(page.locator('.summary div').nth(2).locator('b')).toHaveText('0')
})
