import { useState, type FormEvent } from 'react'
import { revokeSessions } from '@/shared/api'
import { useAuth } from '@/shared/auth'
import { useI18n } from '@/shared/i18n'
import { Icon } from '@/shared/ui'

export function ClientProfile() {
  const { t } = useI18n()
  const { user, role, changePassword, signOut } = useAuth()
  const [passwordOpen, setPasswordOpen] = useState(false)
  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [message, setMessage] = useState('')
  const [error, setError] = useState('')

  const hasPasswordProvider = user?.providerData.some(
    (provider) => provider.providerId === 'password',
  ) ?? false

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault()
    setError('')
    setMessage('')
    try {
      await changePassword(currentPassword, newPassword)
      setMessage(t('profile.passwordChanged'))
      setCurrentPassword('')
      setNewPassword('')
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    }
  }

  const revokeAllSessions = async () => {
    setError('')
    setMessage('')
    try {
      await revokeSessions()
      await signOut()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    }
  }

  return (
    <section className="profile-page" aria-labelledby="profile-page-title">
      <header className="profile-page__heading">
        <div>
          <span className="eyebrow">{t('profile.eyebrow')}</span>
          <h1 id="profile-page-title">{t('profile.title')}</h1>
          <p>{t('profile.subtitle')}</p>
        </div>
        <span className="profile-page__badge">
          <Icon name="shield" />
          {t('profile.secure')}
        </span>
      </header>

      <div className="profile-page__grid">
        <article className="profile-card profile-card--account">
          <div className="profile-card__heading">
            <span className="profile-card__icon"><Icon name="user" /></span>
            <div>
              <h2>{t('profile.account')}</h2>
              <p>{t('profile.accountText')}</p>
            </div>
          </div>

          <div className="profile-identity">
            <span className="profile-identity__avatar">
              {(user?.email?.[0] ?? 'U').toUpperCase()}
            </span>
            <div>
              <strong>{user?.email ?? '—'}</strong>
              <span>{t('profile.verified')}</span>
            </div>
          </div>

          <dl className="profile-details">
            <div>
              <dt>{t('profile.email')}</dt>
              <dd>{user?.email ?? '—'}</dd>
            </div>
            <div>
              <dt>{t('profile.role')}</dt>
              <dd>
                <span className="profile-role">
                  {role === 'operator' ? t('profile.operatorRole') : t('profile.customerRole')}
                </span>
              </dd>
            </div>
            <div>
              <dt>{t('profile.provider')}</dt>
              <dd>{hasPasswordProvider ? 'Email / password' : 'Google'}</dd>
            </div>
          </dl>
        </article>

        <article className="profile-card profile-card--security">
          <div className="profile-card__heading">
            <span className="profile-card__icon"><Icon name="lock" /></span>
            <div>
              <h2>{t('profile.security')}</h2>
              <p>{t('profile.securityText')}</p>
            </div>
          </div>

          <div className="profile-security-list">
            <div className="profile-security-row">
              <span className="profile-security-row__icon"><Icon name="lock" /></span>
              <div>
                <strong>{t('profile.password')}</strong>
                <p>{t('profile.passwordText')}</p>
              </div>
              <button
                type="button"
                className="profile-link-button"
                onClick={() => setPasswordOpen((open) => !open)}
              >
                {t('profile.changePassword')}
              </button>
            </div>

            <div className="profile-security-row profile-security-row--danger">
              <span className="profile-security-row__icon"><Icon name="refresh" /></span>
              <div>
                <strong>{t('profile.sessions')}</strong>
                <p>{t('profile.sessionsText')}</p>
              </div>
              <button type="button" className="profile-danger-button" onClick={revokeAllSessions}>
                {t('profile.revokeSessions')}
              </button>
            </div>
          </div>

          {passwordOpen && (
            hasPasswordProvider ? (
              <form className="profile-password-form" onSubmit={submitPassword}>
                <label>
                  <span>{t('profile.currentPassword')}</span>
                  <input
                    type="password"
                    autoComplete="current-password"
                    value={currentPassword}
                    onChange={(event) => setCurrentPassword(event.target.value)}
                    required
                  />
                </label>
                <label>
                  <span>{t('profile.newPassword')}</span>
                  <input
                    type="password"
                    autoComplete="new-password"
                    minLength={6}
                    value={newPassword}
                    onChange={(event) => setNewPassword(event.target.value)}
                    required
                  />
                </label>
                <button type="submit" className="btn btn--primary">
                  {t('profile.savePassword')}
                </button>
              </form>
            ) : (
              <p className="profile-provider-note">{t('profile.googlePasswordHint')}</p>
            )
          )}

          {error && <p className="auth-error" role="alert">{error}</p>}
          {message && <p className="profile-success" role="status">{message}</p>}
        </article>
      </div>
    </section>
  )
}
