export type UserRole = 'customer' | 'operator'
export type UserView = 'client' | 'profile' | 'operator' | 'analytics' | 'demo'
export type ViewSelection = { role: UserRole; view: UserView } | null

export function roleFromClaims(claims: Record<string, unknown>): UserRole {
  return claims.role === 'operator' ? 'operator' : 'customer'
}

export function viewsForRole(role: UserRole): readonly UserView[] {
  return role === 'operator'
    ? ['operator', 'analytics', 'demo', 'profile']
    : ['client', 'profile']
}

export function resolveViewForRole(role: UserRole, selection: ViewSelection): UserView {
  const availableViews = viewsForRole(role)
  if (selection?.role === role && availableViews.includes(selection.view)) {
    return selection.view
  }
  return role === 'operator' ? 'operator' : 'client'
}
