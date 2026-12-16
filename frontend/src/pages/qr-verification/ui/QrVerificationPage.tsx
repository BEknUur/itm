import { useEffect, useRef, useState } from 'react'
import type { Payment } from '@/entities/payment'
import {
  decideQrVerification,
  lookupQrVerification,
  type QrVerificationDetails,
  type QrVerificationDecision,
} from '@/features/qr-verification/api/qrVerification'
import { trackAnalyticsEvent } from '@/shared/analytics'
import { errorText, useI18n } from '@/shared/i18n'
import { formatMoney } from '@/shared/lib'
import { Icon } from '@/shared/ui'

type Props = { token: string; onClose: () => void }

export function QrVerificationPage({ token, onClose }: Props) {
  const { locale, t } = useI18n()
  const [details, setDetails] = useState<QrVerificationDetails | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [decisionError, setDecisionError] = useState('')
  const [busy, setBusy] = useState(false)
  const [completed, setCompleted] = useState(false)
  const completedRef = useRef(false)
  const translateRef = useRef(t)

  useEffect(() => {
    translateRef.current = t
  }, [t])

  useEffect(() => {
    if (completedRef.current) return
    let active = true
    lookupQrVerification(token, locale).then(
      (value) => {
        if (!active) return
        setDetails(value)
        setError('')
        setLoading(false)
        void trackAnalyticsEvent('qr_verification_opened')
      },
      (reason: unknown) => {
        if (!active) return
        setError(errorText(reason, translateRef.current))
        setLoading(false)
      },
    )
    return () => {
      active = false
    }
  }, [token, locale])

  async function submitDecision(decision: QrVerificationDecision) {
    if (!details) return
    setBusy(true)
    setDecisionError('')
    try {
      const payment: Payment = await decideQrVerification(token, decision)
      setDetails((current) => current ? { ...current, payment } : current)
      setCompleted(true)
      completedRef.current = true
      window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}`)
      void trackAnalyticsEvent('qr_verification_decided', { decision })
    } catch (reason) {
      setDecisionError(errorText(reason, t))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="qr-review-page" aria-labelledby="qr-review-title">
      <header className="qr-review-page__header">
        <span className="qr-review-page__icon"><Icon name="shield" /></span>
        <div>
          <h1 id="qr-review-title">{t('qr.reviewTitle')}</h1>
          <p>{t('qr.reviewDescription')}</p>
        </div>
        <button type="button" className="btn btn--ghost btn--sm" onClick={onClose}>
          {t('qr.close')}
        </button>
      </header>

      {loading ? (
        <p className="muted" role="status">{t('qr.reviewLoading')}</p>
      ) : error ? (
        <div className="qr-review-error" role="alert">
          <p>{t('qr.reviewError')}</p>
          <p className="muted">{t('qr.reviewSameAccount')}</p>
          <span className="sr-only">{error}</span>
        </div>
      ) : details ? (
        <>
          <div className="qr-review-payment">
            <div className="qr-review-payment__amount">{formatMoney(details.payment.amount)}</div>
            <div className="qr-review-payment__payee">{details.payment.payee}</div>
            <p className="muted">{t('qr.demoDisclaimer')}</p>
          </div>

          <div className="qr-review-warning" role="alert">
            <h2>{details.warning.title}</h2>
            <p>{details.warning.body}</p>
            {details.warning.reasons.length > 0 && (
              <ul>
                {details.warning.reasons.map((reason) => <li key={reason}>{reason}</li>)}
              </ul>
            )}
            <p>{details.warning.action}</p>
          </div>

          {completed ? (
            <p className="qr-review-complete" role="status">
              <Icon name="check-circle" />
              <span>{t('qr.reviewComplete')}</span>
            </p>
          ) : (
            <div className="qr-review-actions">
              <button
                type="button"
                className="btn btn--primary"
                disabled={busy}
                onClick={() => void submitDecision('approve')}
              >
                {busy ? t('qr.reviewWorking') : details.warning.confirm_label}
              </button>
              <button
                type="button"
                className="btn btn--danger"
                disabled={busy}
                onClick={() => void submitDecision('deny')}
              >
                {details.warning.deny_label}
              </button>
            </div>
          )}
          {decisionError && <p className="error" role="alert">{decisionError}</p>}
        </>
      ) : null}
    </section>
  )
}
