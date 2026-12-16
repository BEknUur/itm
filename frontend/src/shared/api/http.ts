import { firebaseAuth } from '@/shared/auth/firebase'

const BASE = '/api'

export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

export const apiUrl = (path: string) => BASE + path

export async function revokeSessions(): Promise<void> {
  await http<{ revoked: boolean }>('/account/revoke-sessions', { method: 'POST' })
}

export async function http<T>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const hasBody = init.body !== undefined
  const user = firebaseAuth?.currentUser
  if (!user) throw new ApiError(401, 'Authentication required')
  const token = await user.getIdToken()
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(), 15_000)
  let res: Response
  try {
    res = await fetch(apiUrl(path), {
      method: init.method ?? (hasBody ? 'POST' : 'GET'),
      cache: 'no-store',
      signal: controller.signal,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(hasBody ? { 'Content-Type': 'application/json' } : {}),
      },
      body: hasBody ? JSON.stringify(init.body) : undefined,
    })
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') {
      throw new ApiError(504, 'Request timed out')
    }
    throw new ApiError(503, 'API is temporarily unavailable')
  } finally {
    window.clearTimeout(timeout)
  }
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new ApiError(res.status, typeof data.detail === 'string' ? data.detail : res.statusText)
  }
  return res.json() as Promise<T>
}
