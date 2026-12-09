import { useEffect, useMemo, useState, type ReactNode } from 'react'
import {
  createUserWithEmailAndPassword,
  onAuthStateChanged,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut as firebaseSignOut,
  type User,
} from 'firebase/auth'
import { firebaseAuth, firebaseConfigurationError, googleProvider } from './firebase'
import { AuthContext, type AuthContextValue } from './context'

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(firebaseAuth !== null)
  const [sessionError, setSessionError] = useState('')

  useEffect(() => {
    if (!firebaseAuth) return

    return onAuthStateChanged(
      firebaseAuth,
      (currentUser) => {
        setUser(currentUser)
        setLoading(false)
      },
      (error) => {
        setSessionError(error.message)
        setLoading(false)
      },
    )
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      loading,
      sessionError,
      configurationError: firebaseConfigurationError,
      signIn: async (email, password) => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await signInWithEmailAndPassword(firebaseAuth, email, password)
      },
      signUp: async (email, password) => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await createUserWithEmailAndPassword(firebaseAuth, email, password)
      },
      signInWithGoogle: async () => {
        if (!firebaseAuth || !googleProvider) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await signInWithPopup(firebaseAuth, googleProvider)
      },
      signOut: async () => {
        if (!firebaseAuth) throw new Error('Firebase Auth is not configured')
        setSessionError('')
        await firebaseSignOut(firebaseAuth)
      },
    }),
    [user, loading, sessionError],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
