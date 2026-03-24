"""
Beemint.ai — Simulation Manager
"""
import json
import os
import time
import uuid
import threading
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Dict, List, Optional, Callable

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('sim_manager')

_SIM_DIR = os.path.join(Config.UPLOAD_FOLDER, '_simulations')


class SimulationStatus(Enum):
    CREATED = 'created'
    PREPARING = 'preparing'
    READY = 'ready'
    RUNNING = 'running'
    COMPLETED = 'completed'
    STOPPED = 'stopped'
    FAILED = 'failed'


@dataclass
class SimulationState:
    id: str
    project_id: str
    graph_id: str
    requirement: str = ''
    status: str = SimulationStatus.CREATED.value
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    profile_count: int = 0
    twitter_ready: bool = False
    reddit_ready: bool = False
    config_ready: bool = False
    error: Optional[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)

    def to_api_dict(self) -> Dict:
        d = self.to_dict()
        return d


class SimulationManager:
    _lock = threading.Lock()

    @classmethod
    def _ensure_dir(cls) -> str:
        os.makedirs(_SIM_DIR, exist_ok=True)
        return _SIM_DIR

    @classmethod
    def _sim_path(cls, sim_id: str) -> str:
        return os.path.join(cls._ensure_dir(), f'{sim_id}.json')

    @classmethod
    def _sim_data_dir(cls, sim_id: str) -> str:
        path = os.path.join(_SIM_DIR, sim_id)
        os.makedirs(path, exist_ok=True)
        return path

    @classmethod
    def create(cls, project_id: str, graph_id: str, requirement: str = '') -> SimulationState:
        sim_id = str(uuid.uuid4())[:12]
        sim = SimulationState(id=sim_id, project_id=project_id, graph_id=graph_id, requirement=requirement)
        cls._save(sim)
        return sim

    @classmethod
    def get(cls, sim_id: str) -> Optional[SimulationState]:
        path = cls._sim_path(sim_id)
        if not os.path.exists(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return SimulationState(**data)

    @classmethod
    def _save(cls, sim: SimulationState) -> None:
        sim.updated_at = time.time()
        with cls._lock:
            with open(cls._sim_path(sim.id), 'w', encoding='utf-8') as f:
                json.dump(sim.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def update(cls, sim_id: str, **kwargs) -> Optional[SimulationState]:
        sim = cls.get(sim_id)
        if not sim:
            return None
        for k, v in kwargs.items():
            if hasattr(sim, k):
                setattr(sim, k, v)
        cls._save(sim)
        return sim

    @classmethod
    def list_all(cls) -> List[SimulationState]:
        cls._ensure_dir()
        sims = []
        for fname in os.listdir(_SIM_DIR):
            if fname.endswith('.json'):
                sim_id = fname[:-5]
                sim = cls.get(sim_id)
                if sim:
                    sims.append(sim)
        return sorted(sims, key=lambda s: s.created_at, reverse=True)

    @classmethod
    def prepare_async(cls, sim_id: str, ontology: Dict, progress_callback: Optional[Callable] = None):
        """Start preparation in a background thread."""
        thread = threading.Thread(
            target=cls._prepare_thread,
            args=(sim_id, ontology, progress_callback),
            daemon=True
        )
        thread.start()

    @classmethod
    def _prepare_thread(cls, sim_id: str, ontology: Dict, progress_callback: Optional[Callable]):
        try:
            from app.services.zep_entity_reader import ZepEntityReader
            from app.services.oasis_profile_generator import OasisProfileGenerator
            from app.services.simulation_config_generator import SimulationConfigGenerator

            cls.update(sim_id, status=SimulationStatus.PREPARING.value)
            sim = cls.get(sim_id)
            data_dir = cls._sim_data_dir(sim_id)

            def progress(pct, msg):
                if progress_callback:
                    progress_callback(sim_id, pct, msg)
                logger.info(f'[{sim_id}] {msg} ({pct}%)')

            progress(5, 'Reading entities from knowledge graph...')
            reader = ZepEntityReader()
            filtered = reader.get_filtered_entities(sim.graph_id, ontology)
            entities = filtered.entities
            progress(30, f'Found {len(entities)} entities')

            progress(35, 'Generating agent profiles...')
            generator = OasisProfileGenerator()

            def prof_progress(done, total):
                pct = 35 + int((done / max(total, 1)) * 40)
                if progress_callback:
                    progress_callback(sim_id, pct, f'Generated {done}/{total} profiles')

            profiles = generator.generate_profiles(entities, sim.requirement, data_dir, prof_progress)
            cls.update(sim_id, profile_count=len(profiles))
            progress(75, f'Generated {len(profiles)} agent profiles')

            progress(80, 'Generating simulation configuration...')
            config_gen = SimulationConfigGenerator()

            def cfg_progress(pct, msg):
                actual = 80 + int(pct * 0.15)
                if progress_callback:
                    progress_callback(sim_id, actual, msg)

            profile_dicts = [vars(p) for p in profiles]
            sim_config = config_gen.generate(sim_id, sim.requirement, profile_dicts, Config.SIMULATION_MAX_ROUNDS, cfg_progress)

            config_path = os.path.join(data_dir, 'sim_config.json')
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(sim_config, f, ensure_ascii=False, indent=2)

            cls.update(sim_id,
                       status=SimulationStatus.READY.value,
                       twitter_ready=True,
                       reddit_ready=True,
                       config_ready=True)
            progress(100, 'Preparation complete ✓')

        except Exception as e:
            logger.error(f'Preparation failed for {sim_id}: {e}')
            cls.update(sim_id, status=SimulationStatus.FAILED.value, error=str(e))

    @classmethod
    def get_profiles(cls, sim_id: str, platform: str = 'reddit') -> List[Dict]:
        data_dir = cls._sim_data_dir(sim_id)
        if platform == 'twitter':
            path = os.path.join(data_dir, 'profiles_twitter.csv')
            if os.path.exists(path):
                import csv
                with open(path, 'r', encoding='utf-8') as f:
                    return list(csv.DictReader(f))
        else:
            path = os.path.join(data_dir, 'profiles_reddit.json')
            if os.path.exists(path):
                with open(path, 'r', encoding='utf-8') as f:
                    return json.load(f)
        return []

    @classmethod
    def get_config(cls, sim_id: str) -> Optional[Dict]:
        path = os.path.join(cls._sim_data_dir(sim_id), 'sim_config.json')
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None
