import { Globe } from 'lucide-react'

import { LANGUAGE_OPTIONS, type LanguageCode } from './types'
import { useLanguage } from './useLanguage'

export function LanguageSwitcher() {
  const { lang, setLang, t } = useLanguage()

  return (
    <div className="inline-flex items-center gap-1.5 rounded-lg border border-line bg-paper px-2 py-1.5 text-xs transition hover:border-field/50">
      <Globe className="h-3.5 w-3.5 shrink-0 text-field-ink" aria-hidden="true" />
      <label htmlFor="kisan-lang-select" className="sr-only">
        {t('nav.languageLabel')}
      </label>
      <select
        id="kisan-lang-select"
        aria-label={t('nav.languageLabel')}
        value={lang}
        onChange={(e) => setLang(e.target.value as LanguageCode)}
        className="cursor-pointer bg-transparent pr-1 text-xs font-semibold text-ink focus:outline-none"
      >
        {LANGUAGE_OPTIONS.map((opt) => (
          <option key={opt.code} value={opt.code} className="bg-card text-ink">
            {opt.nativeLabel}
          </option>
        ))}
      </select>
    </div>
  )
}
