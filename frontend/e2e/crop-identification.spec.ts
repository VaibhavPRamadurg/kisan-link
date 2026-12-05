import { expect, test } from '@playwright/test'

const DEMO_PASSWORD = process.env.DEV_SEED_PASSWORD ?? 'DemoPass123!'

// Minimal valid 1x1 PNG bytes for E2E upload testing (test fixture only).
const SAMPLE_PNG_BUFFER = Buffer.from(
  'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=',
  'base64',
)

test.describe('Phase 4 & 12 crop photo scanner E2E', () => {
  test('farmer reviews honest preview disclosure & consent, scans photo, and sees clean non-diagnostic result', async ({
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

    // 2. Verify clean farmer-friendly heading and honest preview disclosure
    const cropSection = page.locator('section', {
      has: page.getByRole('heading', { name: /crop photo scanner/i }),
    })
    await expect(cropSection).toBeVisible()
    await expect(
      cropSection.getByText(/sample preview mode — live crop ai is not connected yet/i),
    ).toBeVisible()
    // Ensure raw internal model jargon is never shown to farmers on screen
    await expect(cropSection.getByText(/gemini-4-hydrogen|store=False/i)).toHaveCount(0)

    // 3. Upload valid PNG image with explicit permission checked
    await cropSection.getByLabel(/crop photo/i).setInputFiles({
      name: uniqueFilename,
      mimeType: 'image/png',
      buffer: SAMPLE_PNG_BUFFER,
    })
    await cropSection.getByLabel(/i agree to save this crop photo privately/i).check()
    await cropSection.getByRole('button', { name: /scan crop photo/i }).click()

    // 4. Verify honest non-diagnostic output and collapsible provenance details
    const resultCard = cropSection.locator('article').first()
    await expect(resultCard).toBeVisible()
    await expect(
      resultCard.getByText(/sample preview — not a real diagnosis/i),
    ).toBeVisible()
    await expect(
      resultCard.getByText(/do not use this output for crop diagnosis/i),
    ).toBeVisible()

    // Expand optional "Scan details" disclosure to verify provenance is preserved
    await resultCard.getByText(/scan details/i).click()
    await expect(resultCard.getByText(uniqueFilename)).toBeVisible()
    await expect(resultCard.getByText(/demo-fallback-0\.1/i)).toBeVisible()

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
