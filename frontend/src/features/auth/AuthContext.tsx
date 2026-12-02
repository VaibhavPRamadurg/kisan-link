import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

import { configureAuthClient } from '../../api/client'
import { loginAccount, logoutAccount, refreshSession, registerAccount } from './api'
import type { LoginInput, RegisterInput, UserSummary } from './types'
import { AuthContext, type AuthContextValue, type AuthStatus } from './useAuth'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [user, setUser] = useState<UserSummary | null>(null)
  const accessTokenRef = useRef<string | null>(null)

  const applySession = useCallback((token: string, nextUser: UserSummary) => {
    accessTokenRef.current = token
    setUser(nextUser)
    setStatus('authenticated')
  }, [])

  const clearSession = useCallback(() => {
    accessTokenRef.current = null
    setUser(null)
    setStatus('unauthenticated')
  }, [])

  const tryRefresh = useCallback(async (): Promise<string | null> => {
    try {
      const response = await refreshSession()
      applySession(response.access_token, response.user)
      return response.access_token
    } catch {
      clearSession()
      return null
    }
  }, [applySession, clearSession])

  useEffect(() => {
    configureAuthClient({
      getAccessToken: () => accessTokenRef.current,
      refreshAccessToken: tryRefresh,
    })
    return () => configureAuthClient(null)
  }, [tryRefresh])

  useEffect(() => {
    const controller = new AbortController()
    refreshSession(controller.signal)
      .then((response) => {
        applySession(response.access_token, response.user)
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === 'AbortError') {
          return
        }
        clearSession()
      })
    return () => controller.abort()
  }, [applySession, clearSession])

  const login = useCallback(
    async (input: LoginInput): Promise<UserSummary> => {
      const response = await loginAccount(input)
      applySession(response.access_token, response.user)
      return response.user
    },
    [applySession],
  )

  const register = useCallback(
    async (input: RegisterInput): Promise<UserSummary> => {
      const response = await registerAccount(input)
      applySession(response.access_token, response.user)
      return response.user
    },
    [applySession],
  )

  const logout = useCallback(async (): Promise<void> => {
    try {
      await logoutAccount()
    } finally {
      clearSession()
    }
  }, [clearSession])

  const value = useMemo<AuthContextValue>(
    () => ({ status, user, login, register, logout }),
    [status, user, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
