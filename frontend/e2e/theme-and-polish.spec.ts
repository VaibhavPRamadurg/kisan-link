import { expect, test } from '@playwright/test'

test.describe('Phase 12 dark/light theme & polished marketplace E2E', () => {
  test('toggles dark and light theme, persists across reload, and renders clean homepage copy', async ({
    page,
  }) => {
    await page.emulateMedia({ colorScheme: 'light' })
    await page.goto('/')

    const html = page.locator('html')
    const themeToggle = page.getByTestId('theme-toggle')

    // Starts in light mode matching OS emulation
    await expect(html).not.toHaveClass(/\bdark\b/)
    await expect(themeToggle).toHaveAttribute('aria-pressed', 'false')

    // Ensure no raw internal developer strings leak onto the public homepage
    await expect(page.getByText(/gemini-4-hydrogen|store=False|demo-fallback-0\.1/i)).toHaveCount(0)

    // Switch to dark theme
    await themeToggle.click()
    await expect(html).toHaveClass(/\bdark\b/)
    await expect(themeToggle).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('meta[name="color-scheme"]')).toHaveAttribute('content', 'dark')

    // Reload -> dark theme persists via localStorage before paint
    await page.reload()
    await expect(html).toHaveClass(/\bdark\b/)
    await expect(page.getByTestId('theme-toggle')).toHaveAttribute('aria-pressed', 'true')

    // Toggle back to light theme -> clears override back to system default
    await page.getByTestId('theme-toggle').click()
    await expect(html).not.toHaveClass(/\bdark\b/)
    await expect(page.getByTestId('theme-toggle')).toHaveAttribute('aria-pressed', 'false')
  })
})
