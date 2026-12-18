import type { HoldWarning, Payment } from '@/entities/payment'
import type { Locale } from '@/shared/i18n/dictionaries'
import { http } from '@/shared/api'

export type QrVerificationChallenge = {
  token: string
  expires_at: string
}

export type QrVerificationDetails = {
  payment: Payment
  warning: HoldWarning
}

export type QrVerificationDecision = 'approve' | 'deny'

export const createQrVerification = (paymentId: string) =>
  http<QrVerificationChallenge>(`/payments/${paymentId}/qr-verification`, { method: 'POST' })

export const lookupQrVerification = (token: string, language: Locale) =>
  http<QrVerificationDetails>('/qr-verifications/lookup', {
    body: { token, language },
  })

export const decideQrVerification = (
  token: string,
  decision: QrVerificationDecision,
) =>
  http<Payment>('/qr-verifications/decision', {
    body: { token, decision },
  })
