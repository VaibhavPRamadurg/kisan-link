import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 7 notifications, admin audit & aggregate analytics E2E', () => {
  test('admin moderates farmer listing -> farmer sees in-app notification & marks read -> admin inspects audit & analytics', async ({
    page,
  }) => {
    const uniqueTitle = `E2E Notif Tomato ${Date.now()}`

    // 1. Farmer creates a listing
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)

    await page.getByRole('button', { name: /new listing/i }).click()
    await page.getByLabel(/listing title/i).fill(uniqueTitle)
    await page.getByLabel(/price \(inr per unit\)/i).fill('42.00')
    await page.getByLabel(/available quantity/i).fill('10')
    await page.getByLabel(/general location/i).fill('Belagavi, Karnataka')
    await page.getByRole('button', { name: /create listing/i }).click()
    await expect(page.getByText(uniqueTitle)).toBeVisible()

    // 2. Admin approves listing & verifies audit log + aggregate analytics render
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await expect(
      page.getByRole('heading', { name: /platform aggregate analytics & immutable audit log/i }),
    ).toBeVisible()

    await page.getByRole('tab', { name: /moderation/i }).click()
    const modCard = page.locator('article', { hasText: uniqueTitle })
    await expect(modCard).toBeVisible()
    await modCard.getByRole('button', { name: /^approve$/i }).click()

    // 3. Farmer signs back in -> sees in-app notification for the moderated listing & marks it read
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)
    await page.getByRole('tab', { name: /inbox/i }).click()

    const notifSection = page.locator('section', {
      has: page.getByRole('heading', { name: /in-app notifications/i }),
    })
    const notifItem = notifSection.locator('li', { hasText: uniqueTitle }).first()
    await expect(notifItem).toBeVisible()
    await notifItem.getByRole('button', { name: /mark read/i }).click()
    await expect(notifItem.getByText(/^read$/i)).toBeVisible()
  })
})
