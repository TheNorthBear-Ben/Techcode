"""
Beemint.ai — Simulation IPC (agent interview via running OASIS process)
"""
import json
import sqlite3
import time
import os
import uuid
from typing import Dict, List, Optional

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('sim_ipc')

_SIM_DIR = os.path.join(Config.UPLOAD_FOLDER, '_simulations')


class SimulationIPC:
    """Inter-process communication for interviewing agents during live simulation."""

    @classmethod
    def _db_path(cls, sim_id: str) -> str:
        return os.path.join(_SIM_DIR, sim_id, 'interviews.db')

    @classmethod
    def _ensure_db(cls, sim_id: str):
        db = cls._db_path(sim_id)
        os.makedirs(os.path.dirname(db), exist_ok=True)
        conn = sqlite3.connect(db)
        conn.execute('''CREATE TABLE IF NOT EXISTS interviews (
            id TEXT PRIMARY KEY,
            simulation_id TEXT,
            agent_id INTEGER,
            agent_name TEXT,
            question TEXT,
            response TEXT,
            timestamp REAL,
            platform TEXT
        )''')
        conn.commit()
        conn.close()

    @classmethod
    def interview_agent(cls, sim_id: str, agent_id: int, question: str,
                        runner=None) -> Optional[Dict]:
        """Interview a single agent."""
        from app.services.simulation_runner import SimulationRunner
        runner = runner or SimulationRunner.get_or_create(sim_id)
        agent_stats = runner.get_agent_stats()

        # Find agent name by ID
        agent_name = None
        for name, stats in agent_stats.items():
            if stats.get('agent_id') == agent_id:
                agent_name = name
                break

        if not agent_name and agent_stats:
            # Fallback: pick from list
            names = list(agent_stats.keys())
            if agent_id - 1 < len(names):
                agent_name = names[agent_id - 1]

        if not agent_name:
            return None

        # Generate LLM response as the agent
        try:
            from app.utils.llm_client import get_llm_client
            llm = get_llm_client()
            response = llm.chat([
                {'role': 'system', 'content': f'You are {agent_name}, an AI agent in a Beemint swarm simulation. Answer in-character.'},
                {'role': 'user', 'content': question}
            ], temperature=0.8, max_tokens=500)
        except Exception:
            response = f'[Agent {agent_name} response unavailable]'

        result = {
            'id': str(uuid.uuid4())[:8],
            'simulation_id': sim_id,
            'agent_id': agent_id,
            'agent_name': agent_name,
            'question': question,
            'response': response,
            'timestamp': time.time()
        }

        try:
            cls._ensure_db(sim_id)
            conn = sqlite3.connect(cls._db_path(sim_id))
            conn.execute(
                'INSERT INTO interviews VALUES (?,?,?,?,?,?,?,?)',
                (result['id'], sim_id, agent_id, agent_name, question, response, result['timestamp'], 'all')
            )
            conn.commit()
            conn.close()
        except Exception as e:
            logger.warning(f'DB save failed: {e}')

        return result

    @classmethod
    def interview_all(cls, sim_id: str, question: str) -> List[Dict]:
        from app.services.simulation_runner import SimulationRunner
        runner = SimulationRunner.get_or_create(sim_id)
        agent_stats = runner.get_agent_stats()
        results = []
        for i, (name, stats) in enumerate(list(agent_stats.items())[:20]):
            result = cls.interview_agent(sim_id, i + 1, question, runner)
            if result:
                result['agent_name'] = name
                result['platform'] = stats.get('platform', 'unknown')
                results.append(result)
        return results

    @classmethod
    def get_history(cls, sim_id: str, limit: int = 50) -> List[Dict]:
        try:
            cls._ensure_db(sim_id)
            conn = sqlite3.connect(cls._db_path(sim_id))
            rows = conn.execute(
                'SELECT id, agent_id, agent_name, question, response, timestamp, platform FROM interviews ORDER BY timestamp DESC LIMIT ?',
                (limit,)
            ).fetchall()
            conn.close()
            return [{'id': r[0], 'agent_id': r[1], 'agent_name': r[2], 'question': r[3],
                     'response': r[4], 'timestamp': r[5], 'platform': r[6]} for r in rows]
        except Exception as e:
            logger.error(f'History query failed: {e}')
            return []
