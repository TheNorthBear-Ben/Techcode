/**
 * Beemint.ai — SSE composable
 * Replaces interval polling with a push-based EventSource connection.
 *
 * Usage:
 *   const { progress, status, events, stop } = useSSE('/api/events/progress/JOB_ID')
 */
import { ref, onUnmounted } from 'vue'

export function useSSE(url, { onComplete, onError } = {}) {
  const progress = ref(0)
  const message  = ref('')
  const status   = ref('pending')
  const events   = ref([])
  let   es       = null

  function start(streamUrl) {
    stop()
    const target = streamUrl || url
    if (!target) return

    es = new EventSource(target)

    es.addEventListener('progress', (e) => {
      const data = JSON.parse(e.data)
      progress.value = data.pct ?? progress.value
      message.value  = data.message ?? message.value
      status.value   = data.status ?? status.value
      events.value.push({ type: 'progress', ...data })
    })

    es.addEventListener('complete', (e) => {
      const data = JSON.parse(e.data)
      progress.value = 100
      status.value   = 'completed'
      events.value.push({ type: 'complete', ...data })
      stop()
      onComplete?.(data)
    })

    es.addEventListener('error', (e) => {
      try {
        const data = JSON.parse(e.data)
        status.value = 'failed'
        events.value.push({ type: 'error', ...data })
        onError?.(data)
      } catch {
        // Connection error (network issue) — EventSource auto-reconnects
      }
      stop()
    })

    // Simulation-specific events
    es.addEventListener('sim_tick', (e) => {
      const data = JSON.parse(e.data)
      events.value.push({ type: 'sim_tick', ...data })
    })

    es.addEventListener('sim_complete', (e) => {
      const data = JSON.parse(e.data)
      status.value = 'completed'
      events.value.push({ type: 'sim_complete', ...data })
      stop()
      onComplete?.(data)
    })

    es.addEventListener('ping', () => {
      // Heartbeat — do nothing
    })

    es.onerror = () => {
      // EventSource reconnects automatically on network errors
    }
  }

  function stop() {
    if (es) {
      es.close()
      es = null
    }
  }

  // Auto-start if URL provided
  if (url) start(url)

  onUnmounted(stop)

  return { progress, message, status, events, start, stop }
}
