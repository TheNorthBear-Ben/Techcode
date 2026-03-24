"""
Beemint.ai — Zep Graph Memory Updater
Updates the knowledge graph with agent activities during simulation.
"""
import asyncio
import queue
import threading
import time
from dataclasses import dataclass
from typing import Dict, List, Optional

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('zep_memory_updater')

ACTION_TEMPLATES = {
    'post': '{agent} created a post: "{content}"',
    'like': '{agent} liked a post by {target}',
    'comment': '{agent} commented on {target}: "{content}"',
    'repost': '{agent} reposted content from {target}',
    'follow': '{agent} followed {target}',
    'unfollow': '{agent} unfollowed {target}',
    'upvote': '{agent} upvoted a post by {target}',
    'downvote': '{agent} downvoted a post by {target}',
    'search': '{agent} searched for: "{content}"',
}


@dataclass
class AgentActivity:
    agent_name: str
    action_type: str
    platform: str
    content: str = ''
    target: str = ''
    timestamp: float = None

    def __post_init__(self):
        if self.timestamp is None:
            self.timestamp = time.time()

    def to_text(self) -> str:
        template = ACTION_TEMPLATES.get(self.action_type, '{agent} performed {action_type}')
        return template.format(
            agent=self.agent_name,
            target=self.target or 'another user',
            content=self.content[:200],
            action_type=self.action_type
        )


class ZepGraphMemoryUpdater:
    def __init__(self, simulation_id: str, graph_id: str):
        self.simulation_id = simulation_id
        self.graph_id = graph_id
        self._queue: queue.Queue = queue.Queue()
        self._buffers: Dict[str, List[AgentActivity]] = {'twitter': [], 'reddit': []}
        self._batch_size = 5
        self._processed = 0
        self._failed = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._worker, daemon=True)
        self._thread.start()

    def add_activity(self, activity: AgentActivity):
        try:
            self._queue.put_nowait(activity)
        except queue.Full:
            pass  # Drop if queue full

    def _worker(self):
        while not self._stop.is_set():
            try:
                activity = self._queue.get(timeout=1.0)
                platform = activity.platform if activity.platform in self._buffers else 'twitter'
                self._buffers[platform].append(activity)
                if len(self._buffers[platform]) >= self._batch_size:
                    self._flush(platform)
            except queue.Empty:
                for platform in self._buffers:
                    if self._buffers[platform]:
                        self._flush(platform)

    def _flush(self, platform: str):
        activities = self._buffers[platform][:]
        self._buffers[platform].clear()
        if not activities:
            return
        try:
            loop = asyncio.new_event_loop()
            loop.run_until_complete(self._send_to_zep(activities))
            loop.close()
            self._processed += len(activities)
        except Exception as e:
            logger.warning(f'Zep memory update failed: {e}')
            self._failed += len(activities)

    async def _send_to_zep(self, activities: List[AgentActivity]):
        from zep_cloud.client import AsyncZep
        from zep_cloud.types import Episode
        zep = AsyncZep(api_key=Config.ZEP_API_KEY)

        text = '\n'.join(a.to_text() for a in activities)
        episode = Episode(
            content=text,
            description=f'Beemint simulation {self.simulation_id} — agent activities'
        )
        await zep.graph.add_episodes(graph_id=self.graph_id, episodes=[episode])

    def stop(self):
        self._stop.set()
        # Flush remaining
        for platform in self._buffers:
            if self._buffers[platform]:
                try:
                    self._flush(platform)
                except Exception:
                    pass

    def get_stats(self) -> Dict:
        return {'processed': self._processed, 'failed': self._failed}


class ZepGraphMemoryManager:
    """Singleton manager for multiple simulation updaters."""
    _updaters: Dict[str, ZepGraphMemoryUpdater] = {}
    _lock = threading.Lock()

    @classmethod
    def get_or_create(cls, simulation_id: str, graph_id: str) -> ZepGraphMemoryUpdater:
        with cls._lock:
            if simulation_id not in cls._updaters:
                cls._updaters[simulation_id] = ZepGraphMemoryUpdater(simulation_id, graph_id)
            return cls._updaters[simulation_id]

    @classmethod
    def stop(cls, simulation_id: str):
        with cls._lock:
            updater = cls._updaters.pop(simulation_id, None)
        if updater:
            updater.stop()
