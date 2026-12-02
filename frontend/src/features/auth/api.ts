import { requestJson } from '../../api/client'
import type { AuthResponse, LoginInput, RegisterInput, UserSummary } from './types'

export function registerAccount(input: RegisterInput): Promise<AuthResponse> {
  return requestJson<AuthResponse>('/api/v1/auth/register', {
    method: 'POST',
    body: input,
  })
}

export function loginAccount(input: LoginInput): Promise<AuthResponse> {
  return requestJson<AuthResponse>('/api/v1/auth/login', {
    method: 'POST',
    body: input,
  })
}

export function refreshSession(signal?: AbortSignal): Promise<AuthResponse> {
  return requestJson<AuthResponse>('/api/v1/auth/refresh', {
    method: 'POST',
    signal,
  })
}

export function logoutAccount(): Promise<void> {
  return requestJson<void>('/api/v1/auth/logout', {
    method: 'POST',
  })
}

export function fetchCurrentUser(): Promise<UserSummary> {
  return requestJson<UserSummary>('/api/v1/auth/me', {
    method: 'GET',
    auth: true,
  })
}
