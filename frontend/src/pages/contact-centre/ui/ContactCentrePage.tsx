import { useState } from 'react'
import { downloadAuditCsv } from '@/entities/audit'
import { useAuth } from '@/shared/auth'
import { errorText, useI18n } from '@/shared/i18n'
import { Icon } from '@/shared/ui'
import { NafcFeed } from '@/widgets/nafc-feed'
import { PaymentsQueue, useOperatorPayments } from '@/widgets/payments-queue'

export function ContactCentrePage() {
  const { t } = useI18n()
  const { user } = useAuth()
  const [soundEnabled, setSoundEnabled] = useState(true)
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState<string | null>(null)
  const operatorLabel = user?.email ?? user?.uid ?? 'operator'
  const {
    payments: data,
    error,
    realtimeMode,
    highlightedIds,
    newHeldAlert,
    dismissNewHeldAlert,
    reload,
  } = useOperatorPayments(soundEnabled)

  const total = data?.length ?? 0
  const held = data?.filter((payment) => payment.status === 'HELD').length ?? 0
  const resolved =
    data?.filter(
      (payment) =>
        payment.status === 'RELEASED' ||
        payment.status === 'CANCELLED' ||
        payment.status === 'EXPIRED',
    ).length ?? 0

  async function handleExportCsv() {
    setExporting(true)
    setExportError(null)
    try {
      await downloadAuditCsv()
    } catch (e) {
      setExportError(errorText(e, t))
    } finally {
      setExporting(false)
    }
  }

  return (
    <div className="contact-centre-page stack">
      {newHeldAlert && (
        <div className="operator-new-held-alert" role="status">
          <div className="operator-new-held-alert__content">
            <span className="live-pulse" />
            <Icon name="alert-triangle" />
            <span>{t('queue.newHeldAlert')}</span>
          </div>
          <button
            type="button"
            className="btn btn--ghost btn--sm"
            onClick={dismissNewHeldAlert}
          >
            <Icon name="x" />
          </button>
        </div>
      )}

      {data && (
        <div className="operator-kpi-grid">
          <div className="operator-kpi-card operator-kpi-card--total">
            <div className="operator-kpi-card__header">
              <span className="operator-kpi-card__label">{t('operator.total')}</span>
              <Icon name="database" className="operator-kpi-card__icon" />
            </div>
            <strong className="operator-kpi-card__val">{total}</strong>
            <span className="operator-kpi-card__desc">Simulated transaction ledger</span>
          </div>

          <div className="operator-kpi-card operator-kpi-card--held">
            <div className="operator-kpi-card__header">
              <span className="operator-kpi-card__label">{t('operator.held')}</span>
              <span className="kpi-pulse-badge">
                <span className="live-pulse" />
                <Icon name="clock" />
              </span>
            </div>
            <strong className="operator-kpi-card__val">{held}</strong>
            <span className="operator-kpi-card__desc">Requires immediate manual verification</span>
          </div>

          <div className="operator-kpi-card operator-kpi-card--resolved">
            <div className="operator-kpi-card__header">
              <span className="operator-kpi-card__label">{t('operator.resolved')}</span>
              <Icon name="check-circle" className="operator-kpi-card__icon" />
            </div>
            <strong className="operator-kpi-card__val">{resolved}</strong>
            <span className="operator-kpi-card__desc">Interventions concluded successfully</span>
          </div>
        </div>
      )}

      <div className="operator-toolbar-card card">
        <div className="operator-identity-group">
          <div className="operator-avatar-badge">
            <Icon name="user" />
            <span className="operator-online-dot" />
          </div>
          <div className="operator-name-field">
            <span className="operator-field-label">{t('centre.agent')}</span>
            <strong className="operator-name-readonly">{operatorLabel}</strong>
          </div>
          <span className="operator-hint-pill">
            <Icon name="shield" />
            <span>{t('decision.agentHint')}</span>
          </span>
        </div>

        <div className="operator-toolbar-actions">
          <button
            type="button"
            className={`btn btn--sm btn--sound-toggle ${soundEnabled ? 'btn--sound-on' : 'btn--ghost'}`}
            onClick={() => setSoundEnabled((prev) => !prev)}
          >
            <Icon name="activity" />
            <span>{t(soundEnabled ? 'queue.soundOn' : 'queue.soundOff')}</span>
          </button>
          <button
            type="button"
            className="btn btn--export-csv"
            disabled={exporting}
            onClick={() => void handleExportCsv()}
          >
            {exporting ? <Icon name="refresh" className="spin" /> : <Icon name="download" />}
            <span>{t('centre.export')}</span>
          </button>
        </div>
      </div>

      {exportError && (
        <div className="error-alert" role="alert">
          <Icon name="alert-triangle" />
          <span>{exportError}</span>
        </div>
      )}

      <PaymentsQueue
        payments={data}
        error={error}
        realtimeMode={realtimeMode}
        highlightedIds={highlightedIds}
        reload={reload}
      />
      <NafcFeed />
    </div>
  )
}
