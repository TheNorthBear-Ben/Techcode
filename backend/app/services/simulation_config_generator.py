"""
Beemint.ai — Simulation Config Generator
Generates OASIS simulation parameters via LLM.
"""
import json
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Optional, Callable

from app.utils.llm_client import get_llm_client
from app.utils.logger import get_logger

logger = get_logger('sim_config')


@dataclass
class AgentActivityConfig:
    user_id: int
    initial_topic: str = ''
    attitude: str = 'neutral'
    activity_level: float = 1.0


@dataclass
class TimeSimulationConfig:
    start_time: str = '08:00'
    rounds_per_hour: int = 4
    active_hours: List[int] = field(default_factory=lambda: list(range(8, 23)))
    activity_multipliers: Dict[int, float] = field(default_factory=dict)


@dataclass
class EventConfig:
    name: str
    description: str
    trigger_round: int = 0
    platforms: List[str] = field(default_factory=lambda: ['twitter', 'reddit'])


@dataclass
class SimulationParameters:
    simulation_id: str
    requirement: str
    max_rounds: int = 20
    time_config: Optional[TimeSimulationConfig] = None
    events: List[EventConfig] = field(default_factory=list)
    agent_configs: List[AgentActivityConfig] = field(default_factory=list)
    platforms: List[str] = field(default_factory=lambda: ['twitter', 'reddit'])


class SimulationConfigGenerator:
    def __init__(self):
        self.llm = get_llm_client()

    def generate(self, simulation_id: str, requirement: str, profiles: List[Dict],
                 max_rounds: int = 20, progress_callback: Optional[Callable] = None) -> Dict:
        if progress_callback:
            progress_callback(10, 'Generating time configuration...')

        time_config = self._gen_time_config(requirement)
        if progress_callback:
            progress_callback(30, 'Generating event configuration...')

        events = self._gen_events(requirement)
        if progress_callback:
            progress_callback(60, 'Generating agent configurations...')

        agent_configs = self._gen_agent_configs(profiles, requirement)
        if progress_callback:
            progress_callback(90, 'Finalizing configuration...')

        config = SimulationParameters(
            simulation_id=simulation_id,
            requirement=requirement,
            max_rounds=max_rounds,
            time_config=time_config,
            events=events,
            agent_configs=agent_configs
        )
        return asdict(config)

    def _gen_time_config(self, requirement: str) -> TimeSimulationConfig:
        try:
            messages = [{
                'role': 'user',
                'content': f'''Generate time simulation config for: "{requirement}"
Output JSON:
{{"start_time": "08:00", "rounds_per_hour": 4, "active_hours": [8,9,10,11,12,13,14,15,16,17,18,19,20,21,22],
"activity_multipliers": {{"8": 0.5, "12": 1.3, "18": 1.2, "20": 1.5, "23": 0.05}}}}'''
            }]
            data = self.llm.chat_json(messages, temperature=0.3)
            return TimeSimulationConfig(**data)
        except Exception as e:
            logger.warning(f'Time config generation failed: {e}, using defaults')
            return TimeSimulationConfig()

    def _gen_events(self, requirement: str) -> List[EventConfig]:
        try:
            messages = [{
                'role': 'user',
                'content': f'''Generate 2-3 key events for simulation: "{requirement}"
Output JSON array:
[{{"name": "Event Name", "description": "what happens", "trigger_round": 5, "platforms": ["twitter", "reddit"]}}]'''
            }]
            data = self.llm.chat_json(messages, temperature=0.5)
            if isinstance(data, list):
                return [EventConfig(**e) for e in data[:3]]
        except Exception as e:
            logger.warning(f'Events generation failed: {e}')
        return []

    def _gen_agent_configs(self, profiles: List[Dict], requirement: str) -> List[AgentActivityConfig]:
        configs = []
        batch_size = 15

        for i in range(0, len(profiles), batch_size):
            batch = profiles[i:i + batch_size]
            try:
                agent_summaries = [
                    f"ID:{p.get('user_id')}, Name:{p.get('name')}, Type:{p.get('profession')}"
                    for p in batch
                ]
                messages = [{
                    'role': 'user',
                    'content': f'''Generate activity configs for these agents regarding: "{requirement}"
Agents: {chr(10).join(agent_summaries)}
Output JSON array, one per agent:
[{{"user_id": 1, "initial_topic": "their stance/topic", "attitude": "positive/negative/neutral", "activity_level": 1.0}}]'''
                }]
                data = self.llm.chat_json(messages, temperature=0.6)
                if isinstance(data, list):
                    for item in data:
                        try:
                            configs.append(AgentActivityConfig(**item))
                        except Exception:
                            pass
            except Exception as e:
                logger.warning(f'Agent config batch failed: {e}')
                for p in batch:
                    configs.append(AgentActivityConfig(user_id=p.get('user_id', 0)))

        return configs
