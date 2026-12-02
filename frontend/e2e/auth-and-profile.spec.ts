import { expect, test } from '@playwright/test'

test.describe('Phase 1 — Identity, RBAC & Profile Journey', () => {
  test('farmer registers, updates profile & geo-address, is blocked from admin, and consumer sees isolated book', async ({
    page,
  }) => {
    const stamp = Date.now()
    const farmerEmail = `farmer.${stamp}@example.com`
    const consumerEmail = `consumer.${stamp}@example.com`

    // 1. Register as Farmer
    await page.goto('/register')
    await page.getByLabel('Full name').fill('Asha Patil')
    await page.getByLabel('Email address').fill(farmerEmail)
    await page.getByLabel('Password').fill('FarmerPass123!')
    await page.getByRole('button', { name: 'Create account' }).click()

    await expect(page).toHaveURL(/\/farmer$/)
    await expect(page.getByRole('heading', { name: 'Farmer workspace' })).toBeVisible()

    // 2. Role restriction: Farmer cannot access Admin operations
    await page.goto('/admin')
    await expect(
      page.getByRole('heading', { name: 'You do not have permission to view this page' }),
    ).toBeVisible()

    // 3. Profile & geo-ready address persistence across reload
    await page.goto('/profile')
    await page.getByLabel('Farm name (optional)').fill('Green Valley Farm')
    await page.getByRole('button', { name: 'Save profile' }).click()
    await expect(page.getByText('Profile saved.')).toBeVisible()

    await page.getByLabel('Label').fill('Main Farm')
    await page.getByLabel('Postal code').fill('590001')
    await page.getByLabel('Address line 1').fill('Survey 42, River Road')
    await page.getByLabel('City / Village').fill('Belagavi')
    await page.getByLabel('District').fill('Belagavi')
    await page.getByLabel('State').fill('Karnataka')
    await page.getByLabel('Latitude (optional)').fill('15.849700')
    await page.getByLabel('Longitude (optional)').fill('74.497700')
    await page.getByRole('button', { name: 'Add address' }).click()

    await expect(page.getByText('Address saved.')).toBeVisible()
    await expect(page.getByText('Main Farm')).toBeVisible()

    await page.reload()
    await expect(page.getByLabel('Farm name (optional)')).toHaveValue('Green Valley Farm')
    await expect(page.getByText('Main Farm')).toBeVisible()

    // 4. Sign out and register as Consumer; confirm isolated address book
    await page.getByRole('button', { name: 'Sign out' }).click()
    await page.goto('/register')
    await page.getByLabel('consumer').check()
    await page.getByLabel('Full name').fill('Ravi Kumar')
    await page.getByLabel('Email address').fill(consumerEmail)
    await page.getByLabel('Password').fill('ConsumerPass123!')
    await page.getByRole('button', { name: 'Create account' }).click()

    await expect(page).toHaveURL(/\/consumer$/)
    await page.goto('/profile')
    await expect(page.getByText('No addresses saved yet. Add one below.')).toBeVisible()
    await expect(page.getByText('Main Farm')).toHaveCount(0)
  })
})
