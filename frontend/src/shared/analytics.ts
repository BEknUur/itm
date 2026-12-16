import { getAnalytics, isSupported, logEvent, type Analytics } from 'firebase/analytics'
import { firebaseApp } from './auth/firebase'

export type AnalyticsEvent =
  | 'sign_up'
  | 'login'
  | 'payment_submitted'
  | 'payment_held'
  | 'merchant_qr_scanned'
  | 'merchant_qr_scan_failed'
  | 'qr_verification_issued'
  | 'qr_verification_opened'
  | 'qr_verification_decided'
  | 'operator_hold_alert'

type EventParameters = Record<string, string | number>

const measurementId = import.meta.env.VITE_FIREBASE_MEASUREMENT_ID
let analyticsClient: Promise<Analytics | null> | undefined

async function getClient(): Promise<Analytics | null> {
  const app = firebaseApp
  if (!app || !measurementId) return null
  analyticsClient ??= isSupported().then((supported) =>
    supported ? getAnalytics(app) : null,
  )
  return analyticsClient
}

export async function trackAnalyticsEvent(
  name: AnalyticsEvent,
  parameters: EventParameters = {},
): Promise<void> {
  try {
    const analytics = await getClient()
    if (!analytics) return
    if (name === 'sign_up') {
      logEvent(analytics, 'sign_up', { method: String(parameters.method ?? 'unknown') })
      return
    }
    if (name === 'login') {
      logEvent(analytics, 'login', { method: String(parameters.method ?? 'unknown') })
      return
    }
    logEvent(analytics, name, parameters)
  } catch (error) {
    console.warn('Firebase Analytics event could not be recorded.', error)
  }
}
