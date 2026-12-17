import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchPayments, type Payment } from '@/entities/payment'
import { useSseWithFallback } from '@/shared/lib'

function playHeldChime() {
  try {
    const AudioCtx =
      window.AudioContext ||
      (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
    if (!AudioCtx) return
    const ctx = new AudioCtx()
    const osc = ctx.createOscillator()
    const gain = ctx.createGain()
    osc.type = 'sine'
    osc.frequency.setValueAtTime(880, ctx.currentTime)
    osc.frequency.exponentialRampToValueAtTime(1174.66, ctx.currentTime + 0.12)
    gain.gain.setValueAtTime(0.08, ctx.currentTime)
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35)
    osc.connect(gain)
    gain.connect(ctx.destination)
    osc.start()
    osc.stop(ctx.currentTime + 0.35)
    osc.onended = () => void ctx.close()
  } catch {
    /* audio alert is best-effort */
  }
}

function upsertPayment(list: Payment[], incoming: Payment): Payment[] {
  const idx = list.findIndex((item) => item.id === incoming.id)
  if (idx === -1) return [incoming, ...list]
  const next = list.slice()
  next[idx] = incoming
  return next
}

export function useOperatorPayments(soundEnabled: boolean) {
  const [payments, setPayments] = useState<Payment[] | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)
  const [highlightedIds, setHighlightedIds] = useState<Record<string, true>>({})
  const [newHeldAlert, setNewHeldAlert] = useState(false)

  const seenHeldIdsRef = useRef<Set<string> | null>(null)
  const soundRef = useRef(soundEnabled)
  useEffect(() => {
    soundRef.current = soundEnabled
  }, [soundEnabled])

  const markNewHeld = useCallback((ids: string[]) => {
    if (ids.length === 0) return
    setHighlightedIds((prev) => {
      const next = { ...prev }
      for (const id of ids) next[id] = true
      return next
    })
    setNewHeldAlert(true)
    if (soundRef.current) playHeldChime()
    window.setTimeout(() => {
      setHighlightedIds((prev) => {
        const next = { ...prev }
        for (const id of ids) delete next[id]
        return next
      })
    }, 6000)
  }, [])

  const applyList = useCallback(
    (fresh: Payment[]) => {
      const currentHeld = new Set(fresh.filter((p) => p.status === 'HELD').map((p) => p.id))
      if (seenHeldIdsRef.current !== null) {
        const newlyHeld = [...currentHeld].filter((id) => !seenHeldIdsRef.current!.has(id))
        markNewHeld(newlyHeld)
      }
      seenHeldIdsRef.current = currentHeld
      setPayments(fresh)
      setLoadError(null)
    },
    [markNewHeld],
  )

  const reload = useCallback(async () => {
    try {
      const list = await fetchPayments()
      applyList(list)
    } catch (e) {
      setLoadError(e instanceof Error ? e.message : String(e))
    }
  }, [applyList])

  useEffect(() => {
    let alive = true
    void fetchPayments().then(
      (list) => {
        if (alive) applyList(list)
      },
      (e) => {
        if (alive) setLoadError(e instanceof Error ? e.message : String(e))
      },
    )
    return () => {
      alive = false
    }
  }, [applyList])

  const { mode: realtimeMode, error: streamError } = useSseWithFallback({
    path: '/agent/events',
    enabled: true,
    onEvent: (eventName, data) => {
      if (!data || typeof data !== 'object' || !('payment' in data)) return
      const incoming = (data as { payment?: Payment }).payment
      if (!incoming) return

      setPayments((prev) => upsertPayment(prev ?? [], incoming))
      setLoadError(null)

      if (incoming.status === 'HELD' && (eventName === 'held' || !seenHeldIdsRef.current?.has(incoming.id))) {
        if (!seenHeldIdsRef.current) seenHeldIdsRef.current = new Set()
        seenHeldIdsRef.current.add(incoming.id)
        markNewHeld([incoming.id])
      } else if (incoming.status !== 'HELD') {
        seenHeldIdsRef.current?.delete(incoming.id)
      }
    },
    poll: reload,
    pollIntervalMs: 2000,
  })

  return {
    payments,
    error: loadError ?? (streamError ? 'Polling error' : null),
    realtimeMode,
    highlightedIds,
    newHeldAlert,
    dismissNewHeldAlert: () => setNewHeldAlert(false),
    reload,
  }
}
