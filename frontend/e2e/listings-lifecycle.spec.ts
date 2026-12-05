import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 2 produce listing lifecycle & moderation E2E', () => {
  test('farmer creates listing -> hidden until admin approves -> hidden again when farmer pauses', async ({
    page,
  }) => {
    const uniqueTitle = `E2E Farm Tomatoes ${Date.now()}`

    // 1. Sign in as demo farmer and create a new listing
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)

    await page.getByRole('button', { name: /new listing/i }).click()
    await page.getByLabel(/listing title/i).fill(uniqueTitle)
    await page.getByLabel(/price \(inr per unit\)/i).fill('45.00')
    await page.getByLabel(/available quantity/i).fill('20')
    await page.getByLabel(/general location/i).fill('Belagavi, Karnataka')
    await page.getByRole('button', { name: /create listing/i }).click()

    await expect(page.getByText(uniqueTitle)).toBeVisible()
    await expect(page.getByText(/pending admin review/i).first()).toBeVisible()

    // 2. Sign out and verify consumer CANNOT see pending_review listing
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)
    await expect(page.getByText(uniqueTitle)).toHaveCount(0)

    // 3. Sign in as admin and approve the listing
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await page.getByRole('tab', { name: /moderation/i }).click()

    const card = page.locator('article', { hasText: uniqueTitle })
    await expect(card).toBeVisible()
    await card.getByRole('button', { name: /^approve$/i }).click()
    await expect(page.getByRole('status')).toContainText(uniqueTitle)

    // 4. Sign in as consumer and verify listing IS now visible and detail page loads
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)

    const consumerCard = page.locator('article', { hasText: uniqueTitle })
    await expect(consumerCard).toBeVisible()
    await consumerCard.getByRole('link', { name: /view details/i }).click()
    await expect(page.getByRole('heading', { name: uniqueTitle })).toBeVisible()
    await expect(page.getByRole('button', { name: /add to cart/i })).toBeVisible()

    // 5. Farmer pauses listing -> consumer can no longer see it
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)

    const farmerCard = page.locator('article', { hasText: uniqueTitle })
    await farmerCard.getByRole('button', { name: /^pause$/i }).click()
    await expect(farmerCard.getByText(/paused by farmer/i)).toBeVisible()

    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)
    await expect(page.getByText(uniqueTitle)).toHaveCount(0)
  })
})
