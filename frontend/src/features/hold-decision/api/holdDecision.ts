import type { Payment } from '@/entities/payment'
import { http } from '@/shared/api'

export type HoldDecision = 'release' | 'cancel'

export const decideHold = (paymentId: string, decision: HoldDecision, reason: string) =>
  http<Payment>(`/agent/holds/${paymentId}/${decision}`, { body: { reason } })
