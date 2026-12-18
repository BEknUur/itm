import { useState, type FormEvent } from 'react'
import type { Payment } from '@/entities/payment'
import { useI18n } from '@/shared/i18n'
import { Icon } from '@/shared/ui'

type Props = {
  payment: Payment | null
  history: Payment[]
  onClearHistory: () => void
}

type Notice = {
  id: number
  title: string
  text: string
  kind: 'info' | 'success'
}

function statusLabel(payment: Payment | null, t: ReturnType<typeof useI18n>['t']) {
  if (!payment) return t('client.dashboard.emptyStatus')
  if (payment.status === 'HELD') return t('client.dashboard.needsAction')
  if (payment.status === 'RELEASED') return t('client.dashboard.confirmed')
  if (payment.status === 'CANCELLED') return t('client.dashboard.cancelled')
  if (payment.status === 'EXPIRED') return t('client.dashboard.expired')
  return t('client.dashboard.sent')
}

function statusTone(payment: Payment | null) {
  if (!payment) return 'idle'
  if (payment.status === 'HELD') return 'warning'
  if (payment.status === 'CANCELLED' || payment.status === 'EXPIRED') return 'danger'
  return 'success'
}

export function ClientDashboard({ payment, history, onClearHistory }: Props) {
  const { t } = useI18n()
  const [supportOpen, setSupportOpen] = useState(false)
  const [supportMessage, setSupportMessage] = useState('')
  const [notices, setNotices] = useState<Notice[]>([
    {
      id: 1,
      title: t('client.dashboard.noticeTitle'),
      text: t('client.dashboard.noticeText'),
      kind: 'info',
    },
  ])

  const currentStatus = statusLabel(payment, t)
  const currentTone = statusTone(payment)
  const submitSupport = (event: FormEvent) => {
    event.preventDefault()
    setSupportOpen(false)
    setSupportMessage('')
    setNotices((current) => [
      {
        id: Date.now(),
        title: t('client.dashboard.supportSent'),
        text: t('client.dashboard.supportSentText'),
        kind: 'success',
      },
      ...current,
    ])
  }

  return (
    <section className="client-dashboard" aria-labelledby="client-dashboard-title">
      <div className="client-dashboard__heading">
        <div>
          <span className="eyebrow">{t('client.dashboard.eyebrow')}</span>
          <h2 id="client-dashboard-title">{t('client.dashboard.title')}</h2>
          <p>{t('client.dashboard.subtitle')}</p>
        </div>
        <span className="client-demo-badge">
          <Icon name="info" />
          {t('client.dashboard.demo')}
        </span>
      </div>

      <div className="client-dashboard__grid">
        <article className={`client-status-card client-status-card--${currentTone}`}>
          <div className="client-status-card__top">
            <span className="client-status-card__icon">
              <Icon name={currentTone === 'warning' ? 'alert-triangle' : 'shield'} />
            </span>
            <span className="client-status-card__label">{t('client.dashboard.currentStatus')}</span>
          </div>
          <h3>{currentStatus}</h3>
          <p>
            {payment
              ? t('client.dashboard.statusText', {
                  payee: payment.payee,
                  amount: new Intl.NumberFormat('ru-RU').format(payment.amount),
                })
              : t('client.dashboard.emptyStatusText')}
          </p>
          <div className="client-status-card__actions">
            <button type="button" className="btn btn--primary" onClick={() => setSupportOpen(true)}>
              <Icon name="headset" />
              {t('client.dashboard.support')}
            </button>
            {payment?.status === 'HELD' && (
              <span className="client-status-card__hint">{t('client.dashboard.confirmInPhone')}</span>
            )}
          </div>
        </article>

        <article className="client-panel">
          <div className="client-panel__heading">
            <span className="client-panel__icon"><Icon name="clock" /></span>
            <div>
              <h3>{t('client.dashboard.timeline')}</h3>
              <p>{t('client.dashboard.timelineText')}</p>
            </div>
          </div>
          <ol className="client-timeline">
            {(['submitted', 'checked', 'review', 'complete'] as const).map((step, index) => {
              const active = payment
                ? index <= (payment.status === 'HELD' ? 2 : 3)
                : index === 0
              return (
                <li key={step} className={active ? 'client-timeline__item--active' : ''}>
                  <span className="client-timeline__dot">
                    {active ? <Icon name="check" /> : index + 1}
                  </span>
                  <div>
                    <strong>{t(`client.dashboard.step.${step}`)}</strong>
                    <span>{t(`client.dashboard.step.${step}.text`)}</span>
                  </div>
                </li>
              )
            })}
          </ol>
        </article>

        <article className="client-panel client-notices">
          <div className="client-panel__heading">
            <span className="client-panel__icon"><Icon name="activity" /></span>
            <div>
              <h3>{t('client.dashboard.notifications')}</h3>
              <p>{t('client.dashboard.notificationsText')}</p>
            </div>
          </div>
          <div className="client-notice-list">
            {notices.map((notice) => (
              <div key={notice.id} className={`client-notice client-notice--${notice.kind}`}>
                <span className="client-notice__dot" />
                <div>
                  <strong>{notice.title}</strong>
                  <p>{notice.text}</p>
                </div>
              </div>
            ))}
          </div>
        </article>

        <article className="client-panel client-history">
          <div className="client-panel__heading client-panel__heading--row">
            <div className="client-panel__heading-main">
              <span className="client-panel__icon"><Icon name="calendar" /></span>
              <div>
                <h3>{t('client.dashboard.history')}</h3>
                <p>{t('client.dashboard.historyText')}</p>
              </div>
            </div>
            {history.length > 0 && (
              <button type="button" className="client-text-button" onClick={onClearHistory}>
                {t('client.dashboard.clear')}
              </button>
            )}
          </div>
          <div className="client-history__list">
            {history.map((item) => (
              <div key={item.id} className="client-history__item">
                <span className={`client-history__status client-history__status--${item.status.toLowerCase()}`}>
                  <Icon
                    name={
                      item.status === 'CANCELLED'
                        ? 'alert-triangle'
                        : item.status === 'EXPIRED'
                          ? 'clock'
                          : 'check-circle'
                    }
                  />
                </span>
                <div className="client-history__main">
                  <strong>{item.payee}</strong>
                  <span>{new Intl.NumberFormat('ru-RU').format(item.amount)} ₸</span>
                </div>
                <div className="client-history__meta">
                  <span>{t(`status.${item.status}`)}</span>
                  <time dateTime={item.created_at}>
                    {new Intl.DateTimeFormat('ru-RU', { dateStyle: 'short' }).format(new Date(item.created_at))}
                  </time>
                </div>
              </div>
            ))}
          </div>
        </article>

      </div>

      {supportOpen && (
        <div className="client-support-modal" role="dialog" aria-modal="true" aria-labelledby="support-title">
          <div className="client-support-modal__card">
            <div className="client-support-modal__heading">
              <div>
                <span className="eyebrow">{t('client.dashboard.support')}</span>
                <h3 id="support-title">{t('client.dashboard.supportTitle')}</h3>
              </div>
              <button type="button" aria-label={t('client.dashboard.close')} onClick={() => setSupportOpen(false)}>
                <Icon name="x" />
              </button>
            </div>
            <p>{t('client.dashboard.supportText')}</p>
            <form onSubmit={submitSupport}>
              <label>
                <span>{t('client.dashboard.message')}</span>
                <textarea
                  value={supportMessage}
                  onChange={(event) => setSupportMessage(event.target.value)}
                  required
                  rows={4}
                />
              </label>
              <button type="submit" className="btn btn--primary">
                <Icon name="headset" />
                {t('client.dashboard.send')}
              </button>
            </form>
          </div>
        </div>
      )}
    </section>
  )
}
