import type { UserRole } from './types'

export function getHomePathForRole(role: UserRole): string {
  switch (role) {
    case 'farmer':
      return '/farmer'
    case 'consumer':
      return '/consumer'
    case 'admin':
      return '/admin'
  }
}
