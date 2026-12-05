import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'

import type { UserRole } from '../auth/types'
import type { ProduceUnit } from '../listings/types'
import { LanguageContext, type LanguageContextValue } from './languageContextValue'
import { en, type TranslationDict, type TranslationKey } from './translations/en'
import { hi } from './translations/hi'
import { kn } from './translations/kn'
import { ta } from './translations/ta'
import { te } from './translations/te'
import { DEFAULT_LANGUAGE, LANGUAGE_STORAGE_KEY, type LanguageCode } from './types'

const DICTIONARIES: Record<LanguageCode, TranslationDict> = {
  en,
  kn,
  hi,
  ta,
  te,
}

const VALID_CODES = new Set<string>(['en', 'kn', 'hi', 'ta', 'te'])

function readInitialLanguage(): LanguageCode {
  if (typeof window === 'undefined') {
    return DEFAULT_LANGUAGE
  }
  try {
    const saved = window.localStorage.getItem(LANGUAGE_STORAGE_KEY)
    if (saved && VALID_CODES.has(saved)) {
      return saved as LanguageCode
    }
  } catch {
    // Ignore storage access restrictions
  }
  return DEFAULT_LANGUAGE
}

export function LanguageProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<LanguageCode>(readInitialLanguage)

  useEffect(() => {
    document.documentElement.lang = lang
    try {
      window.localStorage.setItem(LANGUAGE_STORAGE_KEY, lang)
    } catch {
      // Ignore storage access restrictions
    }
  }, [lang])

  const setLang = useCallback((code: LanguageCode) => {
    setLangState(code)
  }, [])

  const t = useCallback(
    (key: TranslationKey, params?: Record<string, string | number>): string => {
      const dict = DICTIONARIES[lang] ?? en
      let value = dict[key] ?? en[key]
      if (params) {
        for (const [k, v] of Object.entries(params)) {
          value = value.replaceAll(`{${k}}`, String(v))
        }
      }
      return value
    },
    [lang],
  )

  const translateRole = useCallback(
    (role: UserRole): string => {
      const key = `role.${role}` as TranslationKey
      return t(key)
    },
    [t],
  )

  const translateUnit = useCallback(
    (unit: ProduceUnit): string => {
      const key = `unit.${unit}` as TranslationKey
      return t(key)
    },
    [t],
  )

  const translateProduct = useCallback(
    (slug: string, fallbackName: string): string => {
      const key = `product.${slug.toLowerCase()}` as TranslationKey
      const dict = DICTIONARIES[lang] ?? en
      if (key in dict) {
        return dict[key]
      }
      return fallbackName
    },
    [lang],
  )

  const value = useMemo<LanguageContextValue>(
    () => ({ lang, setLang, t, translateRole, translateUnit, translateProduct }),
    [lang, setLang, t, translateRole, translateUnit, translateProduct],
  )

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>
}
