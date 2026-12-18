import { firebaseAuth } from '@/shared/auth/firebase'
import { ApiError, apiUrl } from './http'

export type SseEvent = {
  event: string
  data: unknown
}

export type SseStreamOptions = {
  onOpen?: () => void
  onEvent: (ev: SseEvent) => void
  onError?: (err: unknown) => void
  signal: AbortSignal
}

export async function streamSse(path: string, options: SseStreamOptions): Promise<void> {
  const user = firebaseAuth?.currentUser
  if (!user) throw new ApiError(401, 'Authentication required')
  const token = await user.getIdToken()

  const response = await fetch(apiUrl(path), {
    method: 'GET',
    cache: 'no-store',
    signal: options.signal,
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: 'text/event-stream',
    },
  })

  if (!response.ok || !response.body) {
    throw new ApiError(response.status || 503, response.statusText || 'SSE connection failed')
  }

  options.onOpen?.()
  const reader = response.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''

  try {
    while (!options.signal.aborted) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      buffer = buffer.replace(/\r\n/g, '\n')

      let separatorIndex = buffer.indexOf('\n\n')
      while (separatorIndex !== -1) {
        const rawFrame = buffer.slice(0, separatorIndex)
        buffer = buffer.slice(separatorIndex + 2)
        separatorIndex = buffer.indexOf('\n\n')

        let eventName = 'message'
        const dataLines: string[] = []
        for (const line of rawFrame.split('\n')) {
          if (!line || line.startsWith(':')) continue
          if (line.startsWith('event:')) {
            eventName = line.slice(6).trim()
          } else if (line.startsWith('data:')) {
            dataLines.push(line.slice(5).trim())
          }
        }
        if (dataLines.length > 0) {
          const rawData = dataLines.join('\n')
          try {
            options.onEvent({ event: eventName, data: JSON.parse(rawData) })
          } catch {
            options.onEvent({ event: eventName, data: rawData })
          }
        }
      }
    }
  } catch (err) {
    if (!options.signal.aborted) {
      options.onError?.(err)
      throw err
    }
  } finally {
    try {
      await reader.cancel()
    } catch {
      /* ignore cancel errors on closed stream */
    }
  }
}
