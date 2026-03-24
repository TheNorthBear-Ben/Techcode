"""
Beemint.ai — Simulation Runner (OASIS process management)
"""
import json
import os
import queue
import subprocess
import sys
import threading
import time
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('sim_runner')

_SIM_DIR = os.path.join(Config.UPLOAD_FOLDER, '_simulations')


@dataclass
class AgentAction:
    id: str
    simulation_id: str
    platform: str
    agent_name: str
    agent_id: int
    action_type: str
    content: str = ''
    target: str = ''
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> Dict:
        return {
            'id': self.id,
            'simulation_id': self.simulation_id,
            'platform': self.platform,
            'agent_name': self.agent_name,
            'agent_id': self.agent_id,
            'action_type': self.action_type,
            'content': self.content,
            'target': self.target,
            'time': time.strftime('%H:%M:%S', time.localtime(self.timestamp))
        }


@dataclass
class SimulationRunState:
    simulation_id: str
    status: str = 'idle'
    round: int = 0
    total_rounds: int = 0
    active_agents: int = 0
    total_actions: int = 0
    posts: int = 0
    start_time: float = field(default_factory=time.time)

    def to_dict(self) -> Dict:
        return {
            'simulation_id': self.simulation_id,
            'status': self.status,
            'round': self.round,
            'total_rounds': self.total_rounds,
            'active_agents': self.active_agents,
            'total_actions': self.total_actions,
            'posts': self.posts,
            'elapsed': int(time.time() - self.start_time)
        }


class SimulationRunner:
    _instances: Dict[str, 'SimulationRunner'] = {}
    _lock = threading.Lock()

    def __init__(self, simulation_id: str):
        self.simulation_id = simulation_id
        self.processes: List[subprocess.Popen] = []
        self.run_state = SimulationRunState(simulation_id=simulation_id)
        self.action_queue: queue.Queue = queue.Queue(maxsize=1000)
        self._actions: List[AgentAction] = []
        self._stop_event = threading.Event()
        self._monitor_thread: Optional[threading.Thread] = None

    @classmethod
    def get_or_create(cls, simulation_id: str) -> 'SimulationRunner':
        with cls._lock:
            if simulation_id not in cls._instances:
                cls._instances[simulation_id] = cls(simulation_id)
            return cls._instances[simulation_id]

    @classmethod
    def cleanup_all(cls):
        for runner in cls._instances.values():
            runner.stop()

    def start(self) -> bool:
        sim_data_dir = os.path.join(_SIM_DIR, self.simulation_id)
        scripts_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'scripts')

        self.run_state.status = 'running'
        self.run_state.start_time = time.time()
        self._stop_event.clear()

        try:
            # Try to launch OASIS scripts
            config_path = os.path.join(sim_data_dir, 'sim_config.json')
            if not os.path.exists(config_path):
                logger.warning(f'No config found for {self.simulation_id}, running in mock mode')
                self._start_mock()
                return True

            for platform in ['twitter', 'reddit']:
                script = os.path.join(scripts_dir, f'run_{platform}.py')
                if os.path.exists(script):
                    proc = subprocess.Popen(
                        [sys.executable, script, '--config', config_path,
                         '--sim-id', self.simulation_id, '--data-dir', sim_data_dir],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        encoding='utf-8', errors='replace'
                    )
                    self.processes.append(proc)

            if not self.processes:
                self._start_mock()

            self._monitor_thread = threading.Thread(target=self._monitor, daemon=True)
            self._monitor_thread.start()
            return True

        except Exception as e:
            logger.error(f'Failed to start simulation {self.simulation_id}: {e}')
            self.run_state.status = 'failed'
            return False

    def _start_mock(self):
        """Run a mock simulation for demo/testing purposes."""
        def mock_run():
            platforms = ['twitter', 'reddit']
            action_types = ['post', 'like', 'comment', 'repost', 'follow']
            agent_names = ['Alice_B', 'Bob_Bee', 'Carol_Hive', 'Dave_Honey', 'Eve_Swarm']
            import random
            round_num = 0

            while not self._stop_event.is_set():
                round_num += 1
                self.run_state.round = round_num
                for _ in range(random.randint(3, 8)):
                    if self._stop_event.is_set():
                        break
                    action = AgentAction(
                        id=f'{self.simulation_id}_{self.run_state.total_actions}',
                        simulation_id=self.simulation_id,
                        platform=random.choice(platforms),
                        agent_name=random.choice(agent_names),
                        agent_id=random.randint(1, 5),
                        action_type=random.choice(action_types),
                        content=f'Simulated agent action in round {round_num}'
                    )
                    self._actions.append(action)
                    self.run_state.total_actions += 1
                    if action.action_type == 'post':
                        self.run_state.posts += 1
                    self.run_state.active_agents = len(agent_names)
                    time.sleep(0.5)

                if round_num >= Config.SIMULATION_MAX_ROUNDS:
                    break
                time.sleep(3)

            self.run_state.status = 'completed'
            from app.services.simulation_manager import SimulationManager, SimulationStatus
            SimulationManager.update(self.simulation_id, status=SimulationStatus.COMPLETED.value)

        thread = threading.Thread(target=mock_run, daemon=True)
        thread.start()

    def _monitor(self):
        actions_file = os.path.join(_SIM_DIR, self.simulation_id, 'actions.jsonl')
        processed = 0

        while not self._stop_event.is_set():
            if os.path.exists(actions_file):
                with open(actions_file, 'r', encoding='utf-8') as f:
                    lines = f.readlines()
                for line in lines[processed:]:
                    try:
                        data = json.loads(line.strip())
                        action = AgentAction(
                            id=str(time.time()),
                            simulation_id=self.simulation_id,
                            platform=data.get('platform', 'unknown'),
                            agent_name=data.get('agent_name', ''),
                            agent_id=data.get('agent_id', 0),
                            action_type=data.get('action_type', ''),
                            content=data.get('content', '')
                        )
                        self._actions.append(action)
                        self.run_state.total_actions += 1
                        if action.action_type in ('post', 'create_post'):
                            self.run_state.posts += 1
                        if 'simulation_end' in data:
                            self.run_state.status = 'completed'
                    except Exception:
                        pass
                processed = len(lines)

            # Check if processes are done
            if self.processes and all(p.poll() is not None for p in self.processes):
                self.run_state.status = 'completed'
                break
            time.sleep(2)

    def stop(self):
        self._stop_event.set()
        for proc in self.processes:
            try:
                if sys.platform == 'win32':
                    proc.terminate()
                else:
                    import signal
                    os.killpg(os.getpgid(proc.pid), signal.SIGTERM)
            except Exception:
                try:
                    proc.terminate()
                except Exception:
                    pass
        self.processes.clear()
        if self.run_state.status == 'running':
            self.run_state.status = 'stopped'

    def get_actions(self, limit: int = 50, offset: int = 0, platform: str = None) -> List[Dict]:
        actions = self._actions
        if platform:
            actions = [a for a in actions if a.platform == platform]
        return [a.to_dict() for a in actions[offset:offset + limit]]

    def get_timeline(self) -> List[Dict]:
        """Aggregate actions by round."""
        timeline = []
        chunk = 10
        for i in range(0, len(self._actions), chunk):
            batch = self._actions[i:i + chunk]
            timeline.append({
                'round': i // chunk + 1,
                'action_count': len(batch),
                'platforms': list({a.platform for a in batch})
            })
        return timeline

    def get_agent_stats(self) -> Dict[str, Dict]:
        stats: Dict[str, Dict] = {}
        for action in self._actions:
            name = action.agent_name
            if name not in stats:
                stats[name] = {'actions': 0, 'posts': 0, 'platform': action.platform}
            stats[name]['actions'] += 1
            if action.action_type in ('post', 'create_post'):
                stats[name]['posts'] += 1
        return stats
