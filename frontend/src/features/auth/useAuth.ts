import { createContext, useContext } from 'react'

import type { LoginInput, RegisterInput, UserSummary } from './types'

export type AuthStatus = 'loading' | 'authenticated' | 'unauthenticated'

export interface AuthContextValue {
  status: AuthStatus
  user: UserSummary | null
  login: (input: LoginInput) => Promise<UserSummary>
  register: (input: RegisterInput) => Promise<UserSummary>
  logout: () => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) {
    throw new Error('useAuth must be used inside an AuthProvider.')
  }
  return ctx
}
