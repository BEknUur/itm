import { useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import { trackAnalyticsEvent } from '@/shared/analytics'
import { useI18n } from '@/shared/i18n'
import { Icon } from '@/shared/ui'
import {
  DEMO_INVOICES,
  encodeMerchantInvoice,
  parseMerchantInvoice,
  type MerchantInvoice,
} from '../model/invoice'
import { CameraQrScanner } from './CameraQrScanner'

type Props = { onInvoice: (invoice: MerchantInvoice) => void }

export function MerchantQrTools({ onInvoice }: Props) {
  const { locale, t } = useI18n()
  const [cameraOpen, setCameraOpen] = useState(false)
  const [catalogOpen, setCatalogOpen] = useState(false)
  const [scanError, setScanError] = useState(false)

  function handleRead(value: string) {
    const result = parseMerchantInvoice(value)
    setCameraOpen(false)
    if (!result.ok) {
      setScanError(true)
      void trackAnalyticsEvent('merchant_qr_scan_failed', {
        reason: result.reason === 'unsupported' ? 'unsupported_format' : 'invalid_payload',
      })
      return
    }
    setScanError(false)
    onInvoice(result.invoice)
    void trackAnalyticsEvent('merchant_qr_scanned', { currency: 'KZT' })
  }

  return (
    <section className="merchant-qr-tools" aria-label={t('qr.merchantTitle')}>
      <div className="merchant-qr-tools__heading">
        <span className="merchant-qr-tools__icon"><Icon name="scan" /></span>
        <div>
          <h3>{t('qr.merchantTitle')}</h3>
          <p className="muted">{t('qr.merchantDescription')}</p>
        </div>
      </div>
      <div className="merchant-qr-tools__actions">
        <button type="button" className="btn btn--secondary" onClick={() => setCameraOpen(true)}>
          <Icon name="scan" />
          <span>{t('qr.scan')}</span>
        </button>
        <button
          type="button"
          className="btn btn--ghost"
          aria-expanded={catalogOpen}
          onClick={() => setCatalogOpen((open) => !open)}
        >
          <span>{t(catalogOpen ? 'qr.hideSamples' : 'qr.showSamples')}</span>
        </button>
      </div>
      {scanError && <p className="error" role="alert">{t('qr.invalidInvoice')}</p>}
      {catalogOpen && (
        <div className="merchant-qr-catalog">
          <p className="muted">{t('qr.sampleHint')}</p>
          <div className="merchant-qr-catalog__grid">
            {DEMO_INVOICES.map((invoice) => (
              <article className="merchant-qr-product" key={invoice.product_id}>
                <QRCodeSVG value={encodeMerchantInvoice(invoice)} size={132} level="M" />
                <strong>{invoice.product_name[locale]}</strong>
                <span>{new Intl.NumberFormat(locale).format(invoice.amount)} ₸</span>
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  onClick={() => {
                    onInvoice(invoice)
                    setScanError(false)
                    void trackAnalyticsEvent('merchant_qr_scanned', { source: 'sample' })
                  }}
                >
                  {t('qr.useSample')}
                </button>
              </article>
            ))}
          </div>
        </div>
      )}
      {cameraOpen && (
        <CameraQrScanner
          onRead={handleRead}
          onClose={() => setCameraOpen(false)}
        />
      )}
    </section>
  )
}
