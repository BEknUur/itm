export type UserRole = 'customer' | 'operator'

export function roleFromClaims(claims: Record<string, unknown>): UserRole {
  return claims.role === 'operator' ? 'operator' : 'customer'
}
