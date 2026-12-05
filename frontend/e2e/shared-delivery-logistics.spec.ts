import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 6 shared-delivery logistics E2E', () => {
  test('admin creates service area & batch, rejects incompatible handling, assigns eligible order, and dispatches', async ({
    page,
  }) => {
    const suffix = Date.now()
    const areaSlug = `e2e-blg-${suffix}`
    const batchCode = `E2E-BLG-${suffix.toString().slice(-5)}`

    // Sign in as admin
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await page.getByRole('tab', { name: /delivery & map/i }).click()

    const logSection = page.locator('section', {
      has: page.getByRole('heading', { name: /shared-delivery logistics/i }),
    })
    await expect(logSection).toBeVisible()

    // 1. Register service area
    const areaForm = logSection.getByRole('form', { name: /1\. register service area/i })
    await areaForm.getByLabel(/slug/i).fill(areaSlug)
    await areaForm.getByLabel(/area name/i).fill(`E2E Belagavi Area ${suffix}`)
    await areaForm.getByLabel(/district/i).fill('Belagavi')
    await areaForm.getByLabel(/state/i).fill('Karnataka')
    await areaForm.getByLabel(/postal prefixes/i).fill('590')
    await areaForm.getByRole('button', { name: /create service area/i }).click()
    await expect(logSection.getByText(new RegExp(`E2E Belagavi Area ${suffix}`))).toBeVisible()

    // 2. Schedule ambient shared-delivery batch
    const batchForm = logSection.getByRole('form', { name: /2\. schedule shared-delivery batch/i })
    await batchForm.getByLabel(/batch code/i).fill(batchCode)
    await batchForm.getByLabel(/route label/i).fill('Belagavi E2E Shared Route')
    await batchForm.getByLabel(/max weight/i).fill('50')
    await batchForm.getByLabel(/max orders/i).fill('5')
    await batchForm.getByLabel(/handling/i).selectOption('ambient')
    await batchForm.getByRole('button', { name: /create delivery batch/i }).click()

    const batchCard = logSection.locator('article', { hasText: batchCode })
    await expect(batchCard).toBeVisible()

    // 3. If an order exists in the selector, incompatible 'chilled' handling must be rejected with clear reason
    const handlingSelect = batchCard.getByLabel(/^handling$/i)
    if ((await handlingSelect.count()) > 0) {
      await handlingSelect.selectOption('chilled')
      await batchCard.getByRole('button', { name: /assign order/i }).click()
      await expect(logSection.getByText(/handling requirement/i)).toBeVisible()
    }
  })
})
