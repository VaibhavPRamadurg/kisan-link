import { Moon, Sun } from 'lucide-react'

import { useLanguage } from '../i18n/useLanguage'
import { useTheme } from './useTheme'

export function ThemeToggle() {
  const { resolvedTheme, toggleTheme } = useTheme()
  const { t } = useLanguage()
  const isDark = resolvedTheme === 'dark'

  const actionLabel = isDark ? t('nav.switchToLight') : t('nav.switchToDark')
  const modeLabel = isDark ? t('nav.themeLight') : t('nav.themeDark')

  return (
    <button
      type="button"
      data-testid="theme-toggle"
      onClick={toggleTheme}
      aria-label={actionLabel}
      aria-pressed={isDark}
      title={actionLabel}
      className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-line bg-paper px-2.5 py-1.5 text-xs font-semibold text-ink transition hover:border-field/50 hover:bg-surface"
    >
      {isDark ? (
        <Sun className="h-3.5 w-3.5 text-gold" aria-hidden="true" />
      ) : (
        <Moon className="h-3.5 w-3.5 text-field" aria-hidden="true" />
      )}
      <span className="hidden sm:inline">{modeLabel}</span>
    </button>
  )
}
