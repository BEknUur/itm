export type MerchantInvoice = {
  format: 'safestep-payment'
  version: 1
  merchant_id: string
  payee: string
  amount: number
  currency: 'KZT'
  product_id: string
  product_name: {
    ru: string
    kk: string
  }
}

export type InvoiceParseResult =
  | { ok: true; invoice: MerchantInvoice }
  | { ok: false; reason: 'invalid' | 'unsupported' }

export const DEMO_INVOICES: MerchantInvoice[] = [
  {
    format: 'safestep-payment',
    version: 1,
    merchant_id: 'safestep-demo-market',
    payee: 'SafeStep Market',
    amount: 1200,
    currency: 'KZT',
    product_id: 'coffee',
    product_name: { ru: 'Кофе', kk: 'Кофе' },
  },
  {
    format: 'safestep-payment',
    version: 1,
    merchant_id: 'safestep-demo-market',
    payee: 'SafeStep Market',
    amount: 3500,
    currency: 'KZT',
    product_id: 'lunch',
    product_name: { ru: 'Обед', kk: 'Түскі ас' },
  },
  {
    format: 'safestep-payment',
    version: 1,
    merchant_id: 'safestep-demo-market',
    payee: 'SafeStep Market',
    amount: 2490,
    currency: 'KZT',
    product_id: 'groceries',
    product_name: { ru: 'Продукты', kk: 'Азық-түлік' },
  },
]

export function encodeMerchantInvoice(invoice: MerchantInvoice): string {
  return JSON.stringify(invoice)
}

function isNonBlank(value: unknown, maxLength: number): value is string {
  return typeof value === 'string' && value.trim().length > 0 && value.length <= maxLength
}

function asRecord(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? value as Record<string, unknown>
    : null
}

export function parseMerchantInvoice(raw: string): InvoiceParseResult {
  let value: Record<string, unknown> | null
  try {
    value = asRecord(JSON.parse(raw))
  } catch {
    return { ok: false, reason: 'invalid' }
  }

  if (!value) return { ok: false, reason: 'invalid' }
  if (value.format !== 'safestep-payment' || value.version !== 1) {
    return { ok: false, reason: 'unsupported' }
  }

  const productName = asRecord(value.product_name)
  const amount = value.amount
  if (
    !isNonBlank(value.merchant_id, 80) ||
    !isNonBlank(value.payee, 120) ||
    typeof amount !== 'number' ||
    !Number.isSafeInteger(amount) ||
    amount <= 0 ||
    amount > 1_000_000_000_000 ||
    value.currency !== 'KZT' ||
    !isNonBlank(value.product_id, 80) ||
    !productName ||
    !isNonBlank(productName.ru, 120) ||
    !isNonBlank(productName.kk, 120)
  ) {
    return { ok: false, reason: 'invalid' }
  }

  const registeredInvoice = DEMO_INVOICES.find((invoice) =>
    invoice.merchant_id === value.merchant_id &&
    invoice.payee === value.payee &&
    invoice.amount === amount &&
    invoice.currency === value.currency &&
    invoice.product_id === value.product_id &&
    invoice.product_name.ru === productName.ru &&
    invoice.product_name.kk === productName.kk,
  )

  return registeredInvoice
    ? { ok: true, invoice: registeredInvoice }
    : { ok: false, reason: 'invalid' }
}
