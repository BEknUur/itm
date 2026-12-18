import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  createUserWithEmailAndPassword,
  EmailAuthProvider,
  onAuthStateChanged,
  reauthenticateWithCredential,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  updatePassword,
  type User,
} from 'firebase/auth'
import { firebaseAuth, firebaseConfigurationError, googleProvider } from './firebase'
import { AuthContext, type AuthContextValue } from './context'
import { roleFromClaims, type UserRole } from './role'
import { trackAnalyticsEvent } from '@/shared/analytics'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [role, setRole] = useState<UserRole>('customer')
  const [loading, setLoading] = useState(firebaseAuth !== null)
  const [sessionError, setSessionError] = useState('')

  useEffect(() => {
    if (!firebaseAuth) return

    let active = true
    let request = 0

    const unsubscribe = onAuthStateChanged(
      firebaseAuth,
      async (currentUser) => {
        const currentRequest = ++request
        if (!active) return

        setUser(currentUser)
        setSessionError('')

        if (!currentUser) {
          setRole('customer')
          setLoading(false)
          return
        }

        setLoading(true)
        try {
          const timeout = new Promise<never>((_, reject) => {
            window.setTimeout(() => reject(new Error('Authentication timed out')), 15_000)
          })
          const tokenResult = await Promise.race([
            currentUser.getIdTokenResult(true),
            timeout,
          ])
          if (!active || currentRequest !== request) return
          setRole(roleFromClaims(tokenResult.claims))
        } catch (error) {
          if (!active || currentRequest !== request) return
          setRole('customer')
          setSessionError(error instanceof Error ? error.message : String(error))
        } finally {
          if (active && currentRequest === request) setLoading(false)
        }
      },
      (error) => {
        if (!active) return
        setSessionError(error.message)
        setLoading(false)
      },
    )

    return () => {
      active = false
      unsubscribe()
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      role,
      loading,
      sessionError,
      configurationError: firebaseConfigurationError,
      signIn: async (email, password) => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await signInWithEmailAndPassword(firebaseAuth, email, password)
        void trackAnalyticsEvent('login', { method: 'password' })
      },
      signUp: async (email, password) => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await createUserWithEmailAndPassword(firebaseAuth, email, password)
        void trackAnalyticsEvent('sign_up', { method: 'password' })
      },
      signInWithGoogle: async () => {
        if (!firebaseAuth || !googleProvider) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await signInWithPopup(firebaseAuth, googleProvider)
        void trackAnalyticsEvent('login', { method: 'google' })
      },
      signOut: async () => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await firebaseSignOut(firebaseAuth)
      },
      changePassword: async (currentPassword, newPassword) => {
        const currentUser = firebaseAuth?.currentUser
        if (!currentUser?.email) throw new Error('Password change is unavailable')
        const credential = EmailAuthProvider.credential(currentUser.email, currentPassword)
        await reauthenticateWithCredential(currentUser, credential)
        await updatePassword(currentUser, newPassword)
      },
    }),
    [user, role, loading, sessionError],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
