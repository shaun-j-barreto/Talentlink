import { useEffect, useRef } from 'react'

import { api, parseEvent } from './client'
import type { SearchEvent } from './types'

export function useSearchEvents(
  searchId: string | null,
  onEvent: (event: SearchEvent) => void,
) {
  const handler = useRef(onEvent)

  useEffect(() => {
    handler.current = onEvent
  }, [onEvent])

  useEffect(() => {
    if (!searchId) return
    let closed = false
    const source = new EventSource(api.eventsUrl(searchId))

    source.onmessage = (event) => {
      if (closed) return
      const parsed = parseEvent(event)
      if (!parsed) return
      handler.current(parsed)
      if (parsed.type === 'run.done') {
        closed = true
        source.close()
      }
    }

    source.onerror = () => {
      // EventSource reconnects on its own, but an ended stream (run.done or
      // server restart) just looks like an error. Polling remains as fallback.
      if (!closed) {
        closed = true
        source.close()
      }
    }

    return () => {
      closed = true
      source.close()
    }
  }, [searchId])
}
