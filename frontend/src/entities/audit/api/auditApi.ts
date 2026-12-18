import { ApiError, apiUrl, http } from '@/shared/api'
import { firebaseAuth } from '@/shared/auth/firebase'
import type { AuditEvent } from '../model/types'

export const fetchAuditTrail = (paymentId: string) => http<AuditEvent[]>(`/audit/${paymentId}`)

export const auditExportUrl = apiUrl('/audit/export.csv')

export async function downloadAuditCsv(): Promise<void> {
  const user = firebaseAuth?.currentUser
  if (!user) throw new ApiError(401, 'Authentication required')
  const token = await user.getIdToken()

  const res = await fetch(auditExportUrl, {
    method: 'GET',
    cache: 'no-store',
    headers: { Authorization: `Bearer ${token}` },
  })
  if (!res.ok) {
    const data = await res.json().catch(() => ({}))
    throw new ApiError(res.status, typeof data.detail === 'string' ? data.detail : res.statusText)
  }

  const blob = await res.blob()
  const objectUrl = URL.createObjectURL(blob)
  try {
    const link = document.createElement('a')
    link.href = objectUrl
    link.download = 'safestep-audit.csv'
    document.body.appendChild(link)
    link.click()
    link.remove()
  } finally {
    URL.revokeObjectURL(objectUrl)
  }
}
