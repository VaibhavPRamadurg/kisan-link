import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

// Minimal valid 1x1 PNG bytes for E2E upload testing (test fixture only).
const SAMPLE_PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
  'base64',
)

test.describe('Phase 4 crop identification foundation E2E', () => {
  test('farmer reviews demo disclosure & consent, uploads image, and sees unmistakable demo placeholder result', async ({
    page,
  }) => {
    const uniqueFilename = `e2e-crop-${Date.now()}.png`

    // 1. Sign in as demo farmer
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('farmer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/farmer/)
    await page.getByRole('tab', { name: /crop ai scanner/i }).click()

    // 2. Verify prominent demo disclosure is visible before upload
    const cropSection = page.locator('section', {
      has: page.getByRole('heading', { name: /crop identification/i }),
    })
    await expect(cropSection).toBeVisible()
    await expect(
      cropSection.getByText(/demo placeholder mode — no trained ai model is active/i),
    ).toBeVisible()

    // 3. Upload valid PNG image with explicit consent checked
    await cropSection.getByLabel(/crop image/i).setInputFiles({
      name: uniqueFilename,
      mimeType: 'image/png',
      buffer: SAMPLE_PNG_BUFFER,
    })
    await cropSection.getByLabel(/i consent to upload and store this crop image/i).check()
    await cropSection.getByRole('button', { name: /submit crop photo/i }).click()

    // 4. Verify unmistakably labelled demo placeholder output (never verified diagnosis)
    const resultCard = cropSection.locator('article', { hasText: uniqueFilename })
    await expect(resultCard).toBeVisible()
    await expect(
      resultCard.getByText(/demo placeholder — not a verified diagnosis/i),
    ).toBeVisible()
    await expect(resultCard.getByText(/demo-fallback-0\.1/i)).toBeVisible()
    await expect(
      resultCard.getByText(/do not use this output for crop diagnosis/i),
    ).toBeVisible()

    // 5. Verify consumer role cannot access farmer crop-ID UI
    await page.getByRole('button', { name: /sign out/i }).click()
    await page.goto('/login')
    await page.getByLabel(/email/i).fill('consumer.demo@kisanlink.local')
    await page.getByLabel(/password/i).fill(DEMO_PASSWORD)
    await page.getByRole('button', { name: /sign in/i }).click()
    await expect(page).toHaveURL(/\/consumer/)
    await expect(page.getByText(uniqueFilename)).toHaveCount(0)
  })
})
