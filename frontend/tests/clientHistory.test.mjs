import test from 'node:test'
import assert from 'node:assert/strict'
import { addPaymentToHistory } from '../src/pages/mobile-banking/model/clientHistory.ts'

const payment = (id, status = 'HELD') => ({
  id,
  customer_id: 'aigerim',
  payee: 'KZ12 Mother',
  amount: 20_000,
  device_id: 'phone-1',
  score: 62,
  signals: [],
  status,
  hold_until: null,
  step_up_attempts: 0,
  created_at: '2026-12-14T10:20:00Z',
})

test('CH-01 history replaces an existing payment with its latest status', () => {
  const history = [payment('p-1', 'HELD'), payment('p-2', 'SENT')]
  const next = addPaymentToHistory(history, payment('p-1', 'RELEASED'))

  assert.deepEqual(next.map((item) => item.id), ['p-1', 'p-2'])
  assert.equal(next[0].status, 'RELEASED')
  assert.equal(history[0].status, 'HELD')
})

test('CH-02 history keeps only the twelve latest payments', () => {
  const history = Array.from({ length: 12 }, (_, index) => payment(`p-${index}`))
  const next = addPaymentToHistory(history, payment('new'))

  assert.equal(next.length, 12)
  assert.equal(next[0].id, 'new')
  assert.equal(next.at(-1).id, 'p-10')
})
