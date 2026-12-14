import type { Payment } from '@/entities/payment'

const DEMO_HISTORY: Payment[] = [
  {
    id: 'demo-2403',
    customer_id: 'aigerim',
    payee: 'KZ12 Mother',
    amount: 20_000,
    device_id: 'phone-1',
    score: 18,
    signals: [],
    status: 'SENT',
    hold_until: null,
    step_up_attempts: 0,
    created_at: '2026-12-14T10:20:00Z',
  },
  {
    id: 'demo-2402',
    customer_id: 'aigerim',
    payee: 'KZ24 Rent',
    amount: 150_000,
    device_id: 'phone-1',
    score: 62,
    signals: ['UNUSUAL_AMOUNT'],
    status: 'RELEASED',
    hold_until: null,
    step_up_attempts: 1,
    created_at: '2026-12-13T16:10:00Z',
  },
]

export function readClientHistory(): Payment[] {
  try {
    const saved = sessionStorage.getItem('safestep.client-history')
    if (saved) return JSON.parse(saved) as Payment[]
  } catch {
    // Session storage is optional.
  }
  return DEMO_HISTORY
}

export function saveClientHistory(history: Payment[]) {
  try {
    sessionStorage.setItem('safestep.client-history', JSON.stringify(history))
  } catch {
    // Application still works when storage is blocked.
  }
}

export function addPaymentToHistory(history: Payment[], payment: Payment): Payment[] {
  return [
    payment,
    ...history.filter((item) => item.id !== payment.id),
  ].slice(0, 12)
}
