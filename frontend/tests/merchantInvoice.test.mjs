import test from 'node:test'
import assert from 'node:assert/strict'
import {
  DEMO_INVOICES,
  encodeMerchantInvoice,
  parseMerchantInvoice,
} from '../src/features/merchant-qr/model/invoice.ts'

test('SafeStep merchant invoices round-trip the item and KZT amount', () => {
  for (const invoice of DEMO_INVOICES) {
    assert.deepEqual(parseMerchantInvoice(encodeMerchantInvoice(invoice)), {
      ok: true,
      invoice,
    })
  }
})

test('merchant QR parser rejects non-JSON and unsupported QR formats', () => {
  assert.deepEqual(parseMerchantInvoice('not-json'), { ok: false, reason: 'invalid' })
  assert.deepEqual(
    parseMerchantInvoice(JSON.stringify({ format: 'other-payment', version: 1 })),
    { ok: false, reason: 'unsupported' },
  )
})

test('merchant QR parser rejects invalid prices and missing localized names', () => {
  const invoice = { ...DEMO_INVOICES[0], amount: 0 }
  assert.deepEqual(parseMerchantInvoice(JSON.stringify(invoice)), {
    ok: false,
    reason: 'invalid',
  })

  const missingName = { ...DEMO_INVOICES[0], product_name: { ru: 'Кофе' } }
  assert.deepEqual(parseMerchantInvoice(JSON.stringify(missingName)), {
    ok: false,
    reason: 'invalid',
  })
})

test('merchant QR parser rejects values that do not match a demo catalog invoice', () => {
  const changedPrice = { ...DEMO_INVOICES[0], amount: 1 }
  assert.deepEqual(parseMerchantInvoice(JSON.stringify(changedPrice)), {
    ok: false,
    reason: 'invalid',
  })
})
