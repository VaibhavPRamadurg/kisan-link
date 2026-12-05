import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

test.describe('Phase 9A Leaflet + OpenStreetMap E2E', () => {
  test('farmer uses OpenStreetMap location picker in Address Book and sees privacy disclosure', async ({
    page,
  }) => {
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)

    await page.goto('/profile')
    await expect(
      page.getByRole('region', { name: /interactive openstreetmap location picker/i }),
    ).toBeVisible()
    await expect(
      page.getByText(/exact farm pickup coordinates are used only for admin shared-delivery/i),
    ).toBeVisible()

    // Clicking on the map canvas populates latitude and longitude inputs
    const mapRegion = page.getByRole('region', {
      name: /interactive openstreetmap location picker/i,
    })
    await mapRegion.click({ position: { x: 120, y: 120 } })
    await expect(page.getByLabel(/latitude/i)).not.toHaveValue('')
    await expect(page.getByLabel(/longitude/i)).not.toHaveValue('')
  })

  test('admin opens shared-delivery dispatch map and sees non-live-GPS disclosure', async ({
    page,
  }) => {
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('admin.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/admin/)
    await page.getByRole('tab', { name: /delivery & map/i }).click()

    const mapButtons = page.getByRole('button', { name: /view dispatch map/i })
    if ((await mapButtons.count()) > 0) {
      await mapButtons.first().click()
      await expect(
        page.getByRole('region', { name: /openstreetmap dispatch view for batch/i }),
      ).toBeVisible()
      await expect(page.getByText(/not live vehicle GPS tracking/i)).toBeVisible()
      await expect(page.getByText(/farmer pickup/i).first()).toBeVisible()
      await expect(page.getByText(/consumer dropoff/i).first()).toBeVisible()
    }
  })
})
