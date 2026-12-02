export type UserRole = 'farmer' | 'consumer' | 'admin'
export type SelfRegisterRole = 'farmer' | 'consumer'

export interface UserSummary {
  id: string
  email: string
  role: UserRole
  is_active: boolean
  full_name: string
  created_at: string
}

export interface AuthResponse {
  access_token: string
  token_type: 'bearer'
  expires_in: number
  user: UserSummary
}

export interface RegisterInput {
  email: string
  password: string
  full_name: string
  role: SelfRegisterRole
}

export interface LoginInput {
  email: string
  password: string
}
