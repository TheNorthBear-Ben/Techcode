"""
Beemint.ai — Task Manager (thread-safe background task tracking)
"""
import time
import uuid
import threading
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional, Any, Dict, List


class TaskStatus(Enum):
    PENDING = 'pending'
    PROCESSING = 'processing'
    COMPLETED = 'completed'
    FAILED = 'failed'


@dataclass
class Task:
    task_id: str
    task_type: str
    status: str = TaskStatus.PENDING.value
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    progress: float = 0.0
    message: str = ''
    result: Optional[Any] = None
    error: Optional[str] = None
    metadata: Dict = field(default_factory=dict)
    progress_detail: Optional[Dict] = None

    def to_dict(self) -> Dict:
        return asdict(self)


class TaskManager:
    _instance = None
    _lock = threading.Lock()

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._tasks: Dict[str, Task] = {}
            cls._instance._task_lock = threading.Lock()
        return cls._instance

    def create_task(self, task_type: str, metadata: Dict = None) -> Task:
        task_id = str(uuid.uuid4())[:12]
        task = Task(task_id=task_id, task_type=task_type, metadata=metadata or {})
        with self._task_lock:
            self._tasks[task_id] = task
        return task

    def update_task(self, task_id: str, **kwargs) -> Optional[Task]:
        with self._task_lock:
            task = self._tasks.get(task_id)
            if not task:
                return None
            for k, v in kwargs.items():
                if hasattr(task, k):
                    setattr(task, k, v)
            task.updated_at = time.time()
        return task

    def complete_task(self, task_id: str, result: Any = None) -> Optional[Task]:
        return self.update_task(task_id, status=TaskStatus.COMPLETED.value, progress=100.0, result=result)

    def fail_task(self, task_id: str, error: str) -> Optional[Task]:
        return self.update_task(task_id, status=TaskStatus.FAILED.value, error=error)

    def get_task(self, task_id: str) -> Optional[Task]:
        with self._task_lock:
            return self._tasks.get(task_id)

    def list_tasks(self, task_type: str = None) -> List[Task]:
        with self._task_lock:
            tasks = list(self._tasks.values())
        if task_type:
            tasks = [t for t in tasks if t.task_type == task_type]
        return tasks

    def cleanup_old(self, max_age_seconds: int = 3600) -> None:
        cutoff = time.time() - max_age_seconds
        with self._task_lock:
            to_delete = [
                tid for tid, t in self._tasks.items()
                if t.status in (TaskStatus.COMPLETED.value, TaskStatus.FAILED.value)
                and t.updated_at < cutoff
            ]
            for tid in to_delete:
                del self._tasks[tid]


# Singleton
task_manager = TaskManager()
