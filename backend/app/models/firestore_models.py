"""
Beemint.ai — Firestore Data Models
Ersetzt SQLAlchemy / PostgreSQL komplett.

Firestore-Struktur:
  projects/{project_id}
    ├── simulations/{sim_id}
    └── (subcollection)

  simulations/{sim_id}
    └── reports/{report_id}

  job_progress/{task_id}   ← Live-Updates für den Browser via onSnapshot
"""
import time
import uuid
from app.firebase_admin_app import get_db


def _id():
    return uuid.uuid4().hex[:12]


# ── Hilfsfunktion ────────────────────────────────────────────────────────────

def _ref(collection, doc_id=None):
    db = get_db()
    col = db.collection(collection)
    return col.document(doc_id) if doc_id else col


# ── Projects ─────────────────────────────────────────────────────────────────

class ProjectStore:

    @staticmethod
    def create(name: str, requirement: str, file_meta: list = None) -> dict:
        project_id = _id()
        data = {
            'id': project_id,
            'name': name,
            'requirement': requirement,
            'status': 'created',
            'file_meta': file_meta or [],
            'ontology': None,
            'graph_id': None,
            'build_task_id': None,
            'error': None,
            'created_at': time.time(),
            'updated_at': time.time(),
        }
        _ref('projects', project_id).set(data)
        return data

    @staticmethod
    def get(project_id: str) -> dict | None:
        doc = _ref('projects', project_id).get()
        return doc.to_dict() if doc.exists else None

    @staticmethod
    def update(project_id: str, **fields):
        fields['updated_at'] = time.time()
        _ref('projects', project_id).update(fields)

    @staticmethod
    def list_all(limit: int = 50) -> list:
        docs = _ref('projects').order_by('created_at',
               direction='DESCENDING').limit(limit).stream()
        return [d.to_dict() for d in docs]

    @staticmethod
    def delete(project_id: str):
        _ref('projects', project_id).delete()


# ── Simulations ───────────────────────────────────────────────────────────────

class SimulationStore:

    @staticmethod
    def create(project_id: str, graph_id: str, requirement: str) -> dict:
        sim_id = _id()
        data = {
            'id': sim_id,
            'project_id': project_id,
            'graph_id': graph_id,
            'requirement': requirement,
            'status': 'created',
            'profile_count': 0,
            'twitter_ready': False,
            'reddit_ready': False,
            'config_ready': False,
            'prepare_task_id': None,
            'run_task_id': None,
            'error': None,
            'created_at': time.time(),
            'updated_at': time.time(),
        }
        _ref('simulations', sim_id).set(data)
        return data

    @staticmethod
    def get(sim_id: str) -> dict | None:
        doc = _ref('simulations', sim_id).get()
        return doc.to_dict() if doc.exists else None

    @staticmethod
    def update(sim_id: str, **fields):
        fields['updated_at'] = time.time()
        _ref('simulations', sim_id).update(fields)

    @staticmethod
    def list_all(limit: int = 50) -> list:
        docs = _ref('simulations').order_by('created_at',
               direction='DESCENDING').limit(limit).stream()
        return [d.to_dict() for d in docs]


# ── Reports ───────────────────────────────────────────────────────────────────

class ReportStore:

    @staticmethod
    def create(simulation_id: str, requirement: str) -> dict:
        report_id = _id()
        data = {
            'id': report_id,
            'simulation_id': simulation_id,
            'requirement': requirement,
            'status': 'pending',
            'outline': [],
            'section_count': 0,
            'gen_task_id': None,
            'error': None,
            'created_at': time.time(),
            'updated_at': time.time(),
        }
        _ref('reports', report_id).set(data)
        return data

    @staticmethod
    def get(report_id: str) -> dict | None:
        doc = _ref('reports', report_id).get()
        return doc.to_dict() if doc.exists else None

    @staticmethod
    def get_by_simulation(sim_id: str) -> dict | None:
        docs = list(_ref('reports').where('simulation_id', '==', sim_id).limit(1).stream())
        return docs[0].to_dict() if docs else None

    @staticmethod
    def update(report_id: str, **fields):
        fields['updated_at'] = time.time()
        _ref('reports', report_id).update(fields)

    @staticmethod
    def list_all(limit: int = 20) -> list:
        docs = _ref('reports').order_by('created_at',
               direction='DESCENDING').limit(limit).stream()
        return [d.to_dict() for d in docs]

    @staticmethod
    def delete(report_id: str):
        _ref('reports', report_id).delete()


# ── Job Progress (Live-Updates für den Browser) ───────────────────────────────
# Der Browser abonniert job_progress/{task_id} via onSnapshot →
# bekommt sofort Push wenn der Worker updatet. Kein SSE, kein Polling!

class ProgressStore:

    @staticmethod
    def set(task_id: str, pct: float, message: str,
            status: str = 'processing', extra: dict = None):
        data = {
            'task_id': task_id,
            'pct': round(pct, 1),
            'message': message,
            'status': status,
            'ts': time.time(),
            **(extra or {})
        }
        _ref('job_progress', task_id).set(data, merge=True)

    @staticmethod
    def get(task_id: str) -> dict | None:
        doc = _ref('job_progress', task_id).get()
        return doc.to_dict() if doc.exists else None

    @staticmethod
    def complete(task_id: str, result: dict = None):
        ProgressStore.set(task_id, 100, 'Complete', status='completed',
                          extra={'result': result or {}})

    @staticmethod
    def fail(task_id: str, error: str):
        ProgressStore.set(task_id, 0, error, status='failed',
                          extra={'error': error})
