import { useEffect, useRef, useState } from 'react'
import QrScanner from 'qr-scanner'
import workerPath from 'qr-scanner/qr-scanner-worker.min.js?url'
import { useI18n } from '@/shared/i18n'

QrScanner.WORKER_PATH = workerPath

type Props = {
  onRead: (value: string) => void
  onClose: () => void
}

export function CameraQrScanner({ onRead, onClose }: Props) {
  const { t } = useI18n()
  const videoRef = useRef<HTMLVideoElement>(null)
  const onReadRef = useRef(onRead)
  const [cameraError, setCameraError] = useState(false)

  useEffect(() => {
    onReadRef.current = onRead
  }, [onRead])

  useEffect(() => {
    const video = videoRef.current
    if (!video) return

    let active = true
    const scanner = new QrScanner(
      video,
      (result) => {
        if (!active) return
        scanner.stop()
        onReadRef.current(result.data)
      },
      {
        preferredCamera: 'environment',
        maxScansPerSecond: 8,
        highlightScanRegion: true,
        returnDetailedScanResult: true,
      },
    )

    scanner.start().catch(() => {
      if (active) setCameraError(true)
    })

    return () => {
      active = false
      scanner.destroy()
    }
  }, [])

  return (
    <div className="qr-scanner-overlay" role="dialog" aria-modal="true" aria-labelledby="qr-scanner-title">
      <section className="qr-scanner-card">
        <div className="qr-scanner-card__header">
          <h3 id="qr-scanner-title">{t('qr.cameraTitle')}</h3>
          <button type="button" className="btn btn--ghost btn--sm" onClick={onClose}>
            {t('qr.close')}
          </button>
        </div>
        <video ref={videoRef} className="qr-scanner-video" muted playsInline />
        {cameraError ? (
          <p className="error" role="alert">{t('qr.cameraError')}</p>
        ) : (
          <p className="muted" role="status">{t('qr.cameraHint')}</p>
        )}
      </section>
    </div>
  )
}
