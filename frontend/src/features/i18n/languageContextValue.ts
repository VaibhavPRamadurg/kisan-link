import { createContext } from 'react'

import type { UserRole } from '../auth/types'
import type { ProduceUnit } from '../listings/types'
import type { TranslationKey } from './translations/en'
import type { LanguageCode } from './types'

export interface LanguageContextValue {
  lang: LanguageCode
  setLang: (code: LanguageCode) => void
  t: (key: TranslationKey, params?: Record<string, string | number>) => string
  translateRole: (role: UserRole) => string
  translateUnit: (unit: ProduceUnit) => string
  translateProduct: (slugOrName: string, fallbackName: string) => string
}

export const LanguageContext = createContext<LanguageContextValue | null>(null)
