import { useCallback, useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import QRCode from 'qrcode'
import type { Customer } from '@/entities/customer'
import type { Payment } from '@/entities/payment'
import { confirmPayment, UNKNOWN_DEVICE } from '@/features/confirm-payment'
import { ApiError } from '@/shared/api'
import { errorText, useI18n } from '@/shared/i18n'
import { formatMoney, formatTime } from '@/shared/lib'
import { Icon } from '@/shared/ui'
import {
  generateQr,
  verifyQr,
  type QrGenerateResponse,
  type QrVerifyResponse,
} from '../api/qrApi'
import { decodeQrFromFile, decodeQrFromVideo } from '../lib/decodeQr'

type Props = {
  customers: Customer[]
  demo?: boolean
  onConfirmed: (payment: Payment) => void
}

export function QrTransferPanel({ customers, demo = false, onConfirmed }: Props) {
  const { t } = useI18n()
  const [customerId, setCustomerId] = useState(customers[0]?.id ?? 'aigerim')
  const [deviceId, setDeviceId] = useState(customers[0]?.trusted_devices[0] ?? UNKNOWN_DEVICE)
  const [cameraActive, setCameraActive] = useState(false)
  const [qrText, setQrText] = useState<string | null>(null)
  const [verified, setVerified] = useState<QrVerifyResponse | null>(null)
  const [customAmount, setCustomAmount] = useState('5000')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [demoOpen, setDemoOpen] = useState(false)
  const [demoPayee, setDemoPayee] = useState('KZ12 Mother')
  const [demoAmount, setDemoAmount] = useState('15000')
  const [demoPurpose, setDemoPurpose] = useState('Оплата по QR')
  const [demoQr, setDemoQr] = useState<QrGenerateResponse | null>(null)
  const [demoQrDataUrl, setDemoQrDataUrl] = useState<string | null>(null)

  const videoRef = useRef<HTMLVideoElement | null>(null)
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const streamRef = useRef<MediaStream | null>(null)
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  const stopCamera = useCallback(() => {
    if (streamRef.current) {
      for (const track of streamRef.current.getTracks()) {
        track.stop()
      }
      streamRef.current = null
    }
    if (videoRef.current) {
      videoRef.current.srcObject = null
    }
    setCameraActive(false)
  }, [])

  useEffect(() => stopCamera, [stopCamera])

  const handleDecodedText = useCallback(
    async (raw: string) => {
      stopCamera()
      setBusy(true)
      setError(null)
      try {
        const res = await verifyQr(raw)
        setQrText(raw)
        setVerified(res)
        if (res.amount !== null) {
          setCustomAmount(res.amount)
        }
      } catch (err) {
        setQrText(null)
        setVerified(null)
        if (err instanceof ApiError && err.status === 404) {
          setError(t('qr.routeNotFound'))
        } else if (err instanceof ApiError && err.status === 503) {
          setError(t('qr.serviceUnavailable'))
        } else if (err instanceof ApiError && (err.status === 400 || err.status === 410)) {
          setError(t('qr.invalidError'))
        } else {
          setError(errorText(err, t))
        }
      } finally {
        setBusy(false)
      }
    },
    [stopCamera, t],
  )

  const startCamera = async () => {
    setError(null)
    if (!navigator.mediaDevices?.getUserMedia) {
      setError(t('qr.cameraError'))
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        video: { facingMode: { ideal: 'environment' } },
        audio: false,
      })
      streamRef.current = stream
      setCameraActive(true)
    } catch {
      setError(t('qr.cameraError'))
      stopCamera()
    }
  }

  useEffect(() => {
    if (!cameraActive || !streamRef.current || !videoRef.current) return
    const video = videoRef.current
    video.srcObject = streamRef.current
    void video.play().catch(() => {
      setError(t('qr.cameraError'))
      stopCamera()
    })

    let active = true
    const canvas = canvasRef.current ?? document.createElement('canvas')
    canvasRef.current = canvas
    const timer = window.setInterval(() => {
      if (!active || !videoRef.current || videoRef.current.readyState < 2) return
      const decoded = decodeQrFromVideo(videoRef.current, canvas)
      if (decoded) {
        active = false
        void handleDecodedText(decoded)
      }
    }, 250)

    return () => {
      active = false
      window.clearInterval(timer)
    }
  }, [cameraActive, handleDecodedText, stopCamera, t])

  const onFileChange = async (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]
    event.target.value = ''
    if (!file) return
    setBusy(true)
    setError(null)
    try {
      const decoded = await decodeQrFromFile(file)
      if (!decoded) {
        setError(t('qr.decodeError'))
        return
      }
      await handleDecodedText(decoded)
    } catch {
      setError(t('qr.decodeError'))
    } finally {
      setBusy(false)
    }
  }

  const handleGenerateDemoQr = async () => {
    setBusy(true)
    setError(null)
    try {
      const normalizedAmount = demoAmount.trim().replace(/\s+/g, '').replace(',', '.')
      const generated = await generateQr({
        payee: demoPayee.trim() || 'KZ12 Mother',
        ...(normalizedAmount ? { amount: normalizedAmount } : {}),
        purpose: demoPurpose.trim(),
      })
      const dataUrl = await QRCode.toDataURL(generated.qr_text, {
        width: 200,
        margin: 1,
      })
      setDemoQr(generated)
      setDemoQrDataUrl(dataUrl)
    } catch (err) {
      if (err instanceof ApiError && err.status === 404) {
        setError(t('qr.routeNotFound'))
      } else if (err instanceof ApiError && err.status === 503) {
        setError(t('qr.serviceUnavailable'))
      } else {
        setError(errorText(err, t))
      }
    } finally {
      setBusy(false)
    }
  }

  const submitQrPayment = async (event: FormEvent) => {
    event.preventDefault()
    if (!qrText || !verified) return
    setBusy(true)
    setError(null)
    try {
      const payment = await confirmPayment({
        customer_id: customerId,
        device_id: deviceId,
        failed_otp: 0,
        qr_text: qrText,
        ...(verified.amount === null ? { amount: customAmount.trim() } : {}),
      })
      onConfirmed(payment)
    } catch (err) {
      if (err instanceof ApiError && (err.status === 400 || err.status === 410)) {
        setError(t('qr.invalidError'))
      } else {
        setError(errorText(err, t))
      }
    } finally {
      setBusy(false)
    }
  }

  const customer = customers.find((c) => c.id === customerId)
  const devices = [...(customer?.trusted_devices ?? []), UNKNOWN_DEVICE]

  return (
    <div className="qr-transfer-panel stack">
      <div className="form-card">
        <label className="form-field">
          <span className="form-field__label">
            <Icon name="user" />
            {t('client.profile')}
          </span>
          <select
            aria-label={t('client.profile')}
            value={customerId}
            className="custom-select"
            onChange={(e) => {
              const next = customers.find((c) => c.id === e.target.value)
              setCustomerId(e.target.value)
              setDeviceId(next?.trusted_devices[0] ?? UNKNOWN_DEVICE)
            }}
          >
            {customers.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.id})
              </option>
            ))}
          </select>
        </label>

        {demo && (
          <label className="form-field">
            <span className="form-field__label">
              <Icon name="smartphone" />
              {t('form.device')}
            </span>
            <select
              aria-label={t('form.device')}
              value={deviceId}
              className="custom-select"
              onChange={(e) => setDeviceId(e.target.value)}
            >
              {devices.map((d) => (
                <option key={d} value={d}>
                  {d === UNKNOWN_DEVICE ? `⚠️ ${d} (${t('form.notTrusted')})` : `🛡️ ${d}`}
                </option>
              ))}
            </select>
          </label>
        )}
      </div>

      {!verified && (
        <div className="qr-scanner-box stack">
          <div className="qr-actions-row">
            <button
              type="button"
              className="btn btn--primary"
              disabled={busy}
              onClick={() => (cameraActive ? stopCamera() : void startCamera())}
            >
              <Icon name="camera" />
              <span>{t(cameraActive ? 'qr.stopCamera' : 'qr.scanCamera')}</span>
            </button>

            <button
              type="button"
              className="btn btn--ghost"
              disabled={busy}
              onClick={() => fileInputRef.current?.click()}
            >
              <Icon name="upload" />
              <span>{t('qr.uploadPhoto')}</span>
            </button>

            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              className="sr-only"
              onChange={onFileChange}
            />
          </div>

          {cameraActive && (
            <div className="qr-video-wrap">
              <video ref={videoRef} className="qr-video" playsInline muted />
              <p className="muted qr-camera-hint">{t('qr.cameraHint')}</p>
            </div>
          )}

          <div className="qr-demo-box">
            <button
              type="button"
              className="qr-demo-toggle"
              onClick={() => setDemoOpen((open) => !open)}
            >
              <Icon name="qr-code" />
              <span>{t('qr.demoToggle')}</span>
            </button>

            {demoOpen && (
              <div className="qr-demo-body stack">
                <input
                  value={demoPayee}
                  placeholder={t('qr.demoPayeePlaceholder')}
                  className="custom-input"
                  onChange={(e) => setDemoPayee(e.target.value)}
                />
                <input
                  value={demoAmount}
                  placeholder={t('qr.demoAmountPlaceholder')}
                  className="custom-input"
                  onChange={(e) => setDemoAmount(e.target.value)}
                />
                <input
                  value={demoPurpose}
                  placeholder={t('qr.demoPurposePlaceholder')}
                  className="custom-input"
                  onChange={(e) => setDemoPurpose(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn--ghost btn--sm"
                  disabled={busy}
                  onClick={() => void handleGenerateDemoQr()}
                >
                  <Icon name="sparkles" />
                  <span>{t('qr.demoGenerate')}</span>
                </button>

                {demoQr && demoQrDataUrl && (
                  <div className="qr-demo-result">
                    <img
                      src={demoQrDataUrl}
                      alt={`QR ${demoQr.payee}`}
                      className="qr-demo-img"
                    />
                    <button
                      type="button"
                      className="btn btn--primary btn--sm"
                      disabled={busy}
                      onClick={() => void handleDecodedText(demoQr.qr_text)}
                    >
                      <Icon name="check-circle" />
                      <span>{t('qr.demoUse')}</span>
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {verified && (
        <form className="qr-preview-card stack" onSubmit={submitQrPayment}>
          <div className="qr-verified-badge">
            <Icon name="shield" />
            <span>{t('qr.verifiedBadge')}</span>
          </div>

          <dl className="qr-details-list">
            <div>
              <dt>{t('qr.payee')}</dt>
              <dd>{verified.payee}</dd>
            </div>
            <div>
              <dt>{t('qr.purpose')}</dt>
              <dd>{verified.purpose || t('qr.purposeEmpty')}</dd>
            </div>
            <div>
              <dt>{t('qr.expiresAt')}</dt>
              <dd>{formatTime(verified.expires_at)}</dd>
            </div>
            <div>
              <dt>{t('qr.amount')}</dt>
              <dd>
                {verified.amount !== null ? (
                  <strong>{formatMoney(Number(verified.amount))} ₸</strong>
                ) : (
                  <div className="stack">
                    <span className="muted">{t('qr.openAmountHint')}</span>
                    <input
                      type="number"
                      min={1}
                      step="0.01"
                      value={customAmount}
                      className="custom-input"
                      onChange={(e) => setCustomAmount(e.target.value)}
                      required
                    />
                  </div>
                )}
              </dd>
            </div>
          </dl>

          <div className="qr-confirm-actions">
            <button type="submit" className="btn btn--primary" disabled={busy}>
              {busy ? <Icon name="refresh" className="spin" /> : <Icon name="arrow" />}
              <span>{t('qr.confirmBtn')}</span>
            </button>
            <button
              type="button"
              className="btn btn--ghost"
              disabled={busy}
              onClick={() => {
                setVerified(null)
                setQrText(null)
                setError(null)
              }}
            >
              <span>{t('qr.reset')}</span>
            </button>
          </div>
        </form>
      )}

      {error && (
        <div className="error-alert" role="alert">
          <Icon name="alert-triangle" />
          <span>{error}</span>
        </div>
      )}
    </div>
  )
}
