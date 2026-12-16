import { useEffect, useRef, useState } from 'react'
import { QRCodeSVG } from 'qrcode.react'
import type { Payment } from '@/entities/payment'
import { trackAnalyticsEvent } from '@/shared/analytics'
import { errorText, useI18n } from '@/shared/i18n'
import { useCountdown } from '@/shared/lib/hooks'
import { Icon } from '@/shared/ui'
import { createQrVerification, type QrVerificationChallenge } from '../api/qrVerification'

export function HoldQrChallenge({ payment }: { payment: Payment }) {
  const { t } = useI18n()
  const [challenge, setChallenge] = useState<QrVerificationChallenge | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [retry, setRetry] = useState(0)
  const translateRef = useRef(t)
  const secondsRemaining = useCountdown(challenge?.expires_at ?? null)

  useEffect(() => {
    translateRef.current = t
  }, [t])

  useEffect(() => {
    let active = true
    createQrVerification(payment.id).then(
      (value) => {
        if (!active) return
        setChallenge(value)
        setLoading(false)
        void trackAnalyticsEvent('qr_verification_issued')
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
  }, [payment.id, retry])

  const verificationUrl = challenge
    ? `${window.location.origin}/#verify=${encodeURIComponent(challenge.token)}`
    : ''

  return (
    <section className="hold-qr-challenge" aria-labelledby="hold-qr-title">
      <div className="hold-qr-challenge__heading">
        <Icon name="smartphone" />
        <div>
          <h3 id="hold-qr-title">{t('qr.challengeTitle')}</h3>
          <p>{t('qr.challengeDescription')}</p>
        </div>
      </div>
      {loading ? (
        <p className="muted" role="status">{t('qr.challengeLoading')}</p>
      ) : error ? (
        <div className="qr-challenge-error" role="alert">
          <p>{error || t('qr.challengeUnavailable')}</p>
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => {
              setChallenge(null)
              setError('')
              setLoading(true)
              setRetry((value) => value + 1)
            }}
          >
            <Icon name="refresh" />
            <span>{t('common.retry')}</span>
          </button>
        </div>
      ) : challenge && secondsRemaining > 0 ? (
        <div className="hold-qr-challenge__content">
          <QRCodeSVG value={verificationUrl} size={180} level="M" includeMargin />
          <div className="hold-qr-challenge__details">
            <p className="hold-qr-challenge__expiry">
              {t('qr.challengeExpires', { seconds: secondsRemaining })}
            </p>
            <p className="muted">{t('qr.demoDisclaimer')}</p>
          </div>
        </div>
      ) : (
        <div className="qr-challenge-error" role="status">
          <p>{t('qr.challengeExpired')}</p>
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={() => {
              setChallenge(null)
              setError('')
              setLoading(true)
              setRetry((value) => value + 1)
            }}
          >
            <Icon name="refresh" />
            <span>{t('qr.challengeRefresh')}</span>
          </button>
        </div>
      )}
    </section>
  )
}
