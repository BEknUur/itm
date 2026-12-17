import { http } from '@/shared/api'

export type QrGenerateInput = {
  payee: string
  amount?: string
  purpose?: string
  currency?: string
  expires_in_seconds?: number
}

export type QrGenerateResponse = {
  qr_id: string
  payee: string
  amount: string | null
  amount_minor: number | null
  currency: string
  purpose: string
  expires_at: string
  sig: string
  payload: Record<string, unknown>
  qr_text: string
}

export type QrVerifyResponse = {
  valid: boolean
  qr_id: string
  payee: string
  amount: string | null
  amount_minor: number | null
  currency: string
  purpose: string
  expires_at: string
}

export const generateQr = (input: QrGenerateInput) =>
  http<QrGenerateResponse>('/qr/generate', { body: input })

export const verifyQr = (qrText: string) =>
  http<QrVerifyResponse>('/qr/verify', { body: { qr_text: qrText } })
