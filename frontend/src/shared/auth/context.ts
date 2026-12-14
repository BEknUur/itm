import { createContext } from 'react'
import type { User } from 'firebase/auth'
import type { UserRole } from './role'

export type AuthContextValue = {
  user: User | null
  role: UserRole
  loading: boolean
  sessionError: string
  configurationError: string | null
  signIn: (email: string, password: string) => Promise<void>
  signUp: (email: string, password: string) => Promise<void>
  signInWithGoogle: () => Promise<void>
  signOut: () => Promise<void>
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
}

export const AuthContext = createContext<AuthContextValue | null>(null)
