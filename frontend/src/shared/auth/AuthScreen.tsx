import { useState, type FormEvent } from 'react'
import { useI18n } from '@/shared/i18n'
import { Icon } from '@/shared/ui'
import { useAuth } from './useAuth'

export function AuthScreen() {
  const { t } = useI18n()
  const { configurationError, sessionError, signIn, signUp, signInWithGoogle } = useAuth()
  const [isSignUp, setIsSignUp] = useState(false)
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [working, setWorking] = useState(false)

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError('')
    setWorking(true)
    try {
      await (isSignUp ? signUp : signIn)(email, password)
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      setWorking(false)
    }
  }

  const googleSignIn = async () => {
    setError('')
    setWorking(true)
    try {
      await signInWithGoogle()
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason))
    } finally {
      setWorking(false)
    }
  }

  if (configurationError) {
    return (
      <main className="auth-page">
        <section className="auth-card" role="alert">
          <div className="auth-brand"><Icon name="shield" /></div>
          <h1>{t('auth.title')}</h1>
          <p>{t('auth.configMissing')}</p>
          <code className="auth-config">{configurationError}</code>
        </section>
      </main>
    )
  }

  return (
    <main className="auth-page">
      <section className="auth-card">
        <div className="auth-brand"><Icon name="shield" /></div>
        <h1>{isSignUp ? t('auth.signUp') : t('auth.title')}</h1>
        <p>{t('auth.subtitle')}</p>
        {sessionError && <p className="auth-error" role="alert">{sessionError}</p>}
        <form className="auth-form" onSubmit={submit}>
          <label>
            <span>{t('auth.email')}</span>
            <input
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              required
            />
          </label>
          <label>
            <span>{t('auth.password')}</span>
            <input
              type="password"
              autoComplete={isSignUp ? 'new-password' : 'current-password'}
              minLength={6}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              required
            />
          </label>
          {error && <p className="auth-error" role="alert">{error}</p>}
          <button className="auth-primary" type="submit" disabled={working}>
            {working ? t('auth.working') : isSignUp ? t('auth.signUp') : t('auth.signIn')}
          </button>
        </form>
        <div className="auth-divider"><span>{t('auth.or')}</span></div>
        <button className="auth-google" type="button" onClick={googleSignIn} disabled={working}>
          <span className="auth-google__mark" aria-hidden="true">G</span>
          {t('auth.google')}
        </button>
        <button
          className="auth-switch"
          type="button"
          onClick={() => {
            setIsSignUp((current) => !current)
            setError('')
          }}
        >
          {isSignUp ? t('auth.switchToSignIn') : t('auth.switchToSignUp')}
        </button>
      </section>
    </main>
  )
}
