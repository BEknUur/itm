import { useCallback, useEffect, useRef, useState } from 'react'
import { streamSse } from '@/shared/api'

/** Seconds left until an ISO timestamp; re-renders every second. */
export function useCountdown(until: string | null): number {
  const [now, setNow] = useState(Date.now)

  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 1000)
    return () => clearInterval(id)
  }, [])

  return until ? Math.max(0, Math.round((Date.parse(until) - now) / 1000)) : 0
}

/** Loads data now and every `ms`, so both screens see each other's actions live. */
export function usePolling<T>(load: () => Promise<T>, ms = 2000) {
  const [data, setData] = useState<T | null>(null)
  const [error, setError] = useState<string | null>(null)
  const loadRef = useRef(load)

  useEffect(() => {
    loadRef.current = load
  })

  const reload = useCallback(async () => {
    try {
      setData(await loadRef.current())
      setError(null)
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e))
    }
  }, [])

  useEffect(() => {
    void reload()
    const id = setInterval(reload, ms)
    return () => clearInterval(id)
  }, [reload, ms])

  return { data, error, reload }
}

export type RealtimeMode = 'sse' | 'polling'

/**
 * Subscribes to an SSE endpoint via fetch stream (with Bearer auth),
 * automatically falling back to polling if the stream drops or is unavailable.
 */
export function useSseWithFallback(options: {
  path: string | null
  enabled: boolean
  onEvent: (event: string, data: unknown) => void
  poll: () => Promise<void>
  pollIntervalMs?: number
}) {
  const { path, enabled, onEvent, poll, pollIntervalMs = 2000 } = options
  const [mode, setMode] = useState<RealtimeMode>('sse')
  const [error, setError] = useState(false)
  const onEventRef = useRef(onEvent)
  const pollRef = useRef(poll)

  useEffect(() => {
    onEventRef.current = onEvent
    pollRef.current = poll
  })

  useEffect(() => {
    if (!enabled || !path) return
    let alive = true
    const controller = new AbortController()
    let pollTimer: number | null = null
    let reconnectTimer: number | null = null

    const stopPolling = () => {
      if (pollTimer !== null) {
        window.clearInterval(pollTimer)
        pollTimer = null
      }
    }

    const startPolling = () => {
      if (!alive || pollTimer !== null) return
      setMode('polling')
      const runPoll = () => {
        void pollRef.current().then(
          () => {
            if (alive) setError(false)
          },
          () => {
            if (alive) setError(true)
          },
        )
      }
      runPoll()
      pollTimer = window.setInterval(runPoll, pollIntervalMs)
    }

    const connect = () => {
      if (!alive || controller.signal.aborted) return
      void streamSse(path, {
        signal: controller.signal,
        onOpen: () => {
          if (!alive) return
          stopPolling()
          setMode('sse')
          setError(false)
        },
        onEvent: (ev) => {
          if (!alive) return
          onEventRef.current(ev.event, ev.data)
        },
      }).then(
        () => {
          if (!alive || controller.signal.aborted) return
          startPolling()
          reconnectTimer = window.setTimeout(connect, 5000)
        },
        () => {
          if (!alive || controller.signal.aborted) return
          startPolling()
          reconnectTimer = window.setTimeout(connect, 5000)
        },
      )
    }

    connect()

    return () => {
      alive = false
      controller.abort()
      stopPolling()
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
    }
  }, [path, enabled, pollIntervalMs])

  return { mode, error }
}
