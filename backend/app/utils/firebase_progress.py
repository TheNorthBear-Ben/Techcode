"""
Beemint.ai — Firebase Progress Helper
Celery-Worker schreiben Fortschritt in Firestore.
Browser empfängt Updates sofort via onSnapshot — kein SSE nötig!
"""
from app.models.firestore_models import ProgressStore
from app.utils.logger import get_logger

logger = get_logger('firebase.progress')


def make_progress_fn(task_id: str, entity_id: str, base_pct: float = 0,
                     range_pct: float = 100):
    """
    Erstellt eine progress(pct, msg)-Funktion für einen Celery-Task.

    base_pct + range_pct erlaubt es, Sub-Tasks in einem Gesamt-Fortschritt
    einzubetten, z.B.:
      graph_build: base=0,  range=100
      sub-step:    base=25, range=50  → mappt 0-100% auf 25-75%
    """
    def progress(pct: float, message: str, status: str = 'processing'):
        mapped = base_pct + (pct / 100) * range_pct
        try:
            ProgressStore.set(task_id, mapped, message, status,
                              extra={'entity_id': entity_id})
        except Exception as e:
            logger.warning(f'Progress write failed: {e}')
        logger.info(f'[{entity_id}] {mapped:.0f}% — {message}')

    return progress
