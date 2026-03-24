/**
 * Beemint.ai — Firestore Progress Composable
 *
 * Ersetzt useSSE.js vollständig.
 * Firestore onSnapshot → Browser bekommt Updates sofort gepusht,
 * sobald der Celery-Worker das Dokument updatet.
 *
 * Kein Polling. Kein SSE. Kein WebSocket-Server nötig.
 *
 * Verwendung:
 *   const { progress, message, status, done, stop }
 *         = useFirestoreProgress('TASK_ID')
 */
import { ref, onUnmounted } from 'vue'
import { db } from '../firebase.js'
import { doc, onSnapshot } from 'firebase/firestore'

export function useFirestoreProgress(taskId, { onComplete, onError } = {}) {
  const progress = ref(0)
  const message  = ref('Initialisiere...')
  const status   = ref('pending')
  const done     = ref(false)
  let   unsubscribe = null

  function start(id) {
    stop()
    const tid = id || taskId
    if (!tid) return

    // Lauscht auf job_progress/{taskId}
    // Sobald der Worker das Dokument updatet, läuft diese Funktion
    unsubscribe = onSnapshot(doc(db, 'job_progress', tid), (snap) => {
      if (!snap.exists()) return

      const data = snap.data()
      progress.value = data.pct  ?? progress.value
      message.value  = data.message ?? message.value
      status.value   = data.status  ?? status.value

      if (data.status === 'completed') {
        done.value = true
        stop()
        onComplete?.(data.result || {})
      } else if (data.status === 'failed') {
        done.value = true
        stop()
        onError?.(data.error || 'Unbekannter Fehler')
      }
    })
  }

  function stop() {
    if (unsubscribe) {
      unsubscribe()
      unsubscribe = null
    }
  }

  if (taskId) start(taskId)

  onUnmounted(stop)

  return { progress, message, status, done, start, stop }
}


/**
 * Live-Subscription auf ein beliebiges Firestore-Dokument.
 * Wird z.B. für Simulations-Echtzeit-Ticks verwendet:
 *   const sim = useFirestoreDoc('simulations', sim_id)
 *   sim.data.value.live_round  // aktualisiert sich automatisch
 */
export function useFirestoreDoc(collection, docId) {
  const data   = ref(null)
  const exists = ref(false)
  let   unsub  = null

  function start(id) {
    stop()
    const did = id || docId
    if (!did) return
    unsub = onSnapshot(doc(db, collection, did), (snap) => {
      exists.value = snap.exists()
      data.value   = snap.exists() ? snap.data() : null
    })
  }

  function stop() {
    if (unsub) { unsub(); unsub = null }
  }

  if (docId) start(docId)

  onUnmounted(stop)

  return { data, exists, start, stop }
}
