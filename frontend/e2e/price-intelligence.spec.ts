import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 3 price intelligence provenance E2E', () => {
  test('admin ingests verified & estimated observations; consumer/farmer sees distinct provenance and unavailable state', async ({
    page,
  }) => {
    const suffix = Date.now()
    const manualSlug = `e2e-apmc-${suffix}`
    const manualName = `E2E Belagavi APMC Bulletin ${suffix}`
    const marketName = `E2E Belagavi Yard ${suffix}`

    // 1. Sign in as admin and register a manual price source
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await page.getByRole('tab', { name: /mandi prices/i }).click()

    const sourceForm = page.getByRole('form', { name: /1\. register price source/i })
    await sourceForm.getByLabel(/source slug/i).fill(manualSlug)
    await sourceForm.getByLabel(/source name/i).fill(manualName)
    await sourceForm.getByLabel(/source kind/i).selectOption('manual')
    await sourceForm.getByRole('button', { name: /register price source/i }).click()
    await expect(sourceForm.getByText(new RegExp(manualName))).toBeVisible()

    // 2. Record a verified observation for the first product
    const obsForm = page.getByRole('form', { name: /2\. record market price observation/i })
    await obsForm.getByLabel(/^status/i).selectOption('verified')
    await obsForm.getByLabel(/price \(inr\)/i).fill('44.00')
    await obsForm.getByLabel(/market \/ mandi/i).fill(marketName)
    await obsForm.getByLabel(/district/i).fill('Belagavi')
    await obsForm.getByLabel(/state/i).fill('Karnataka')
    await obsForm.getByRole('button', { name: /record price observation/i }).click()
    await expect(obsForm.getByText(/verified market price/i)).toBeVisible()

    // 3. Record a separate estimated observation with explicit provenance
    await obsForm.getByLabel(/^status/i).selectOption('estimated')
    await obsForm.getByLabel(/price \(inr\)/i).fill('46.50')
    await obsForm.getByLabel(/method/i).fill('e2e_median_7d')
    await obsForm.getByLabel(/version/i).fill('2026.1')
    await obsForm.getByLabel(/confidence \(0–1\)/i).fill('0.74')
    await obsForm.getByLabel(/input sample count/i).fill('5')
    await obsForm.getByRole('button', { name: /record price observation/i }).click()
    await expect(obsForm.getByText(/estimated \(not verified\)/i)).toBeVisible()

    // 4. Sign in as consumer and inspect provenance badges, source, market, and estimate disclosure
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)
    await page.getByRole('tab', { name: /live mandi prices/i }).click()

    const pricesSection = page.locator('section', {
      has: page.getByRole('heading', { name: /market price intelligence/i }),
    })
    await expect(pricesSection).toBeVisible()
    await expect(pricesSection.getByText(marketName).first()).toBeVisible()
    await expect(pricesSection.getByText(manualName).first()).toBeVisible()
    await expect(pricesSection.getByText(/verified market price/i).first()).toBeVisible()
    await expect(pricesSection.getByText(/estimated \(not verified\)/i).first()).toBeVisible()
    await expect(pricesSection.getByText(/e2e_median_7d/i).first()).toBeVisible()

    // 5. Filter to a produce item without observations (Spinach) -> honest Unavailable state
    const productFilter = pricesSection.getByLabel(/produce item/i)
    const spinachOption = await productFilter
      .locator('option', { hasText: /spinach/i })
      .first()
      .getAttribute('value')
    if (spinachOption) {
      await productFilter.selectOption(spinachOption)
      await expect(pricesSection.getByText(/market price unavailable/i)).toBeVisible()
    }
  })
})
