import { expect, test } from '@playwright/test'

test.describe('Phase 11 multi-language switcher (EN/KN/HI/TA/TE) E2E', () => {
  test('switches UI across English, Kannada, Hindi, Tamil, and Telugu and persists across reload', async ({
    page,
  }) => {
    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
    await expect(page.getByRole('heading', { name: /verified mandi prices today/i })).toBeVisible()

    const langSelect = page.locator('#kisan-lang-select')

    // Switch to Kannada (ಕನ್ನಡ)
    await langSelect.selectOption('kn')
    await expect(page.locator('html')).toHaveAttribute('lang', 'kn')
    await expect(page.getByText('ಕಿಸಾನ್ ಲಿಂಕ್').first()).toBeVisible()
    await expect(page.getByRole('heading', { name: 'ಇಂದಿನ ದೃಢೀಕೃತ ಮಂಡಿ ದರಗಳು' })).toBeVisible()

    // Reload page -> Kannada preference persists via localStorage
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', 'kn')
    await expect(page.getByText('ಕಿಸಾನ್ ಲಿಂಕ್').first()).toBeVisible()

    // Switch to Hindi (हिन्दी)
    await page.locator('#kisan-lang-select').selectOption('hi')
    await expect(page.locator('html')).toHaveAttribute('lang', 'hi')
    await expect(page.getByRole('heading', { name: 'आज के सत्यापित मंडी भाव' })).toBeVisible()

    // Switch to Tamil (தமிழ்)
    await page.locator('#kisan-lang-select').selectOption('ta')
    await expect(page.locator('html')).toHaveAttribute('lang', 'ta')
    await expect(page.getByRole('heading', { name: 'இன்றைய சரிபார்க்கப்பட்ட மண்டி விலைகள்' })).toBeVisible()

    // Switch to Telugu (తెలుగు)
    await page.locator('#kisan-lang-select').selectOption('te')
    await expect(page.locator('html')).toHaveAttribute('lang', 'te')
    await expect(page.getByRole('heading', { name: 'నేటి ధృవీకరించబడిన మండి ధరలు' })).toBeVisible()

    // Return to English
    await page.locator('#kisan-lang-select').selectOption('en')
    await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  })
})
