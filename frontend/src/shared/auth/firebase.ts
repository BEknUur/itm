import { getApp, getApps, initializeApp } from 'firebase/app'
import { getAuth, GoogleAuthProvider } from 'firebase/auth'

export const firebaseMeasurementId =
  import.meta.env.VITE_FIREBASE_MEASUREMENT_ID || 'G-TDQFWCBKG2'

const config = {
  apiKey: import.meta.env.VITE_FIREBASE_API_KEY,
  authDomain: import.meta.env.VITE_FIREBASE_AUTH_DOMAIN,
  projectId: import.meta.env.VITE_FIREBASE_PROJECT_ID,
  appId: import.meta.env.VITE_FIREBASE_APP_ID,
  measurementId: firebaseMeasurementId,
}

const missingConfig = Object.entries(config)
  .filter(([, value]) => !value)
  .map(([key]) => `VITE_FIREBASE_${key.replace(/[A-Z]/g, (letter) => `_${letter}`).toUpperCase()}`)

export const firebaseConfigurationError =
  missingConfig.length > 0 ? missingConfig.join(', ') : null

export const firebaseApp =
  firebaseConfigurationError === null
    ? getApps().length > 0
      ? getApp()
      : initializeApp(config)
    : null

export const firebaseAuth = firebaseApp ? getAuth(firebaseApp) : null
export const googleProvider = firebaseAuth ? new GoogleAuthProvider() : null
