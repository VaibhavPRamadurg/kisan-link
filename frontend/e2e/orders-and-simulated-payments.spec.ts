import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 5 cart, orders & simulated payments E2E', () => {
  test('consumer places simulated order -> completes simulated payment -> farmer advances fulfillment', async ({
    page,
  }) => {
    const uniqueTitle = `E2E Order Tomato ${Date.now()}`

    // 1. Farmer creates a listing
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)

    await page.getByRole('button', { name: /new listing/i }).click()
    await page.getByLabel(/listing title/i).fill(uniqueTitle)
    await page.getByLabel(/price \(inr per unit\)/i).fill('40.00')
    await page.getByLabel(/available quantity/i).fill('15')
    await page.getByLabel(/general location/i).fill('Belagavi, Karnataka')
    await page.getByRole('button', { name: /create listing/i }).click()
    await expect(page.getByText(uniqueTitle)).toBeVisible()

    // 2. Admin approves the listing
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await page.getByRole('tab', { name: /moderation/i }).click()

    const modCard = page.locator('article', { hasText: uniqueTitle })
    await expect(modCard).toBeVisible()
    await modCard.getByRole('button', { name: /^approve$/i }).click()

    // 3. Consumer adds listing to cart, checks out, and completes clearly labelled simulated payment
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)

    const catalogCard = page.locator('article', { hasText: uniqueTitle })
    await expect(catalogCard).toBeVisible()
    await catalogCard.getByRole('link', { name: /view details/i }).click()
    await page.getByLabel(/quantity/i).fill('2')
    await page.getByRole('button', { name: /add to cart/i }).click()
    await expect(page.getByText(/added 2/i)).toBeVisible()

    await page.getByRole('link', { name: /go to cart & checkout/i }).click()
    await expect(page).toHaveURL(/\/consumer/)
    await expect(page.getByText(/simulated payments only — no real money moves/i)).toBeVisible()

    await page.getByRole('button', { name: /place order \(simulated payment\)/i }).click()
    const orderCard = page.locator('article', { hasText: uniqueTitle }).first()
    await expect(orderCard).toBeVisible()
    await expect(orderCard.getByText(/awaiting simulated payment/i)).toBeVisible()

    await orderCard.getByRole('button', { name: /simulate payment success/i }).click()
    await expect(orderCard.getByText(/simulated receipt: SIM-RCPT-/i)).toBeVisible()
    await expect(orderCard.getByText(/simulated payment succeeded \(no real charge\)/i)).toBeVisible()

    // 4. Farmer sees confirmed order and advances fulfillment through completion
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)
    await page.getByRole('tab', { name: /incoming orders/i }).click()

    const farmerOrders = page.locator('section', {
      has: page.getByRole('heading', { name: /incoming produce orders/i }),
    })
    const farmerOrderCard = farmerOrders.locator('article', { hasText: uniqueTitle }).first()
    await expect(farmerOrderCard).toBeVisible()

    await farmerOrderCard.getByRole('button', { name: /start preparing/i }).click()
    await expect(farmerOrderCard.getByText(/^preparing$/i)).toBeVisible()

    await farmerOrderCard.getByRole('button', { name: /mark ready for pickup \/ delivery/i }).click()
    await expect(farmerOrderCard.getByText(/ready for pickup \/ delivery/i)).toBeVisible()

    await farmerOrderCard.getByRole('button', { name: /mark completed/i }).click()
    await expect(farmerOrderCard.getByText(/^completed$/i)).toBeVisible()
  })
})
