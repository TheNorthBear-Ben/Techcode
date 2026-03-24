"""
Beemint.ai — Report Agent (ReACT-based report generation)
"""
import json
import os
import time
import uuid
import threading
from dataclasses import dataclass, field, asdict
from typing import Dict, List, Optional, Callable

from app.config import Config
from app.utils.llm_client import get_llm_client
from app.utils.logger import get_logger

logger = get_logger('report_agent')

_REPORTS_DIR = os.path.join(Config.UPLOAD_FOLDER, '_reports')


@dataclass
class ReportMeta:
    id: str
    simulation_id: str
    requirement: str = ''
    status: str = 'pending'
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    outline: List[Dict] = field(default_factory=list)
    section_count: int = 0
    error: Optional[str] = None

    def to_dict(self) -> Dict:
        return asdict(self)


class ReportLogger:
    def __init__(self, report_dir: str):
        self.log_path = os.path.join(report_dir, 'agent_log.jsonl')
        self.console_path = os.path.join(report_dir, 'console_log.txt')

    def log(self, event_type: str, data: Dict):
        entry = {'timestamp': time.time(), 'event': event_type, 'data': data}
        with open(self.log_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry, ensure_ascii=False) + '\n')
        with open(self.console_path, 'a', encoding='utf-8') as f:
            f.write(f"[{time.strftime('%H:%M:%S')}] {event_type}: {data.get('message', '')}\n")


class ReportManager:
    @classmethod
    def _report_dir(cls, report_id: str) -> str:
        path = os.path.join(_REPORTS_DIR, report_id)
        os.makedirs(path, exist_ok=True)
        return path

    @classmethod
    def create(cls, simulation_id: str, requirement: str) -> ReportMeta:
        report_id = str(uuid.uuid4())[:12]
        meta = ReportMeta(id=report_id, simulation_id=simulation_id, requirement=requirement)
        cls._save_meta(meta)
        return meta

    @classmethod
    def _meta_path(cls, report_id: str) -> str:
        return os.path.join(cls._report_dir(report_id), 'meta.json')

    @classmethod
    def _save_meta(cls, meta: ReportMeta):
        meta.updated_at = time.time()
        with open(cls._meta_path(meta.id), 'w', encoding='utf-8') as f:
            json.dump(meta.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def get(cls, report_id: str) -> Optional[ReportMeta]:
        path = cls._meta_path(report_id)
        if not os.path.exists(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return ReportMeta(**data)

    @classmethod
    def list_all(cls) -> List[ReportMeta]:
        os.makedirs(_REPORTS_DIR, exist_ok=True)
        reports = []
        for name in os.listdir(_REPORTS_DIR):
            r = cls.get(name)
            if r:
                reports.append(r)
        return sorted(reports, key=lambda r: r.created_at, reverse=True)

    @classmethod
    def find_by_simulation(cls, simulation_id: str) -> Optional[ReportMeta]:
        for r in cls.list_all():
            if r.simulation_id == simulation_id:
                return r
        return None

    @classmethod
    def save_section(cls, report_id: str, index: int, title: str, content: str):
        path = os.path.join(cls._report_dir(report_id), f'section_{index}.json')
        with open(path, 'w', encoding='utf-8') as f:
            json.dump({'index': index, 'title': title, 'content': content, 'status': 'completed'}, f, ensure_ascii=False)

    @classmethod
    def get_sections(cls, report_id: str) -> List[Dict]:
        report_dir = cls._report_dir(report_id)
        sections = []
        for fname in sorted(os.listdir(report_dir)):
            if fname.startswith('section_') and fname.endswith('.json'):
                with open(os.path.join(report_dir, fname), 'r', encoding='utf-8') as f:
                    sections.append(json.load(f))
        return sections

    @classmethod
    def get_section(cls, report_id: str, index: int) -> Optional[Dict]:
        path = os.path.join(cls._report_dir(report_id), f'section_{index}.json')
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return None

    @classmethod
    def assemble_full_report(cls, report_id: str) -> str:
        sections = cls.get_sections(report_id)
        parts = []
        meta = cls.get(report_id)
        if meta:
            parts.append(f'# Beemint.ai Prediction Report\n\n**Requirement:** {meta.requirement}\n')
        for sec in sections:
            parts.append(f"\n## {sec.get('title', 'Section')}\n\n{sec.get('content', '')}")
        full = '\n'.join(parts)
        report_dir = cls._report_dir(report_id)
        with open(os.path.join(report_dir, 'full_report.md'), 'w', encoding='utf-8') as f:
            f.write(full)
        return full

    @classmethod
    def get_agent_log(cls, report_id: str) -> List[Dict]:
        path = os.path.join(cls._report_dir(report_id), 'agent_log.jsonl')
        if not os.path.exists(path):
            return []
        entries = []
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                try:
                    entries.append(json.loads(line))
                except Exception:
                    pass
        return entries

    @classmethod
    def get_console_log(cls, report_id: str) -> str:
        path = os.path.join(cls._report_dir(report_id), 'console_log.txt')
        if not os.path.exists(path):
            return ''
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()

    @classmethod
    def delete(cls, report_id: str) -> bool:
        import shutil
        path = cls._report_dir(report_id)
        if os.path.exists(path):
            shutil.rmtree(path)
            return True
        return False


class ReportAgent:
    def __init__(self, report_id: str, simulation_id: str, graph_id: str, requirement: str):
        self.report_id = report_id
        self.simulation_id = simulation_id
        self.graph_id = graph_id
        self.requirement = requirement
        self.llm = get_llm_client()
        self.report_dir = ReportManager._report_dir(report_id)
        self.logger = ReportLogger(self.report_dir)

        from app.services.zep_tools import ZepSearchTools
        self.zep_tools = ZepSearchTools(graph_id)

    def generate(self, progress_callback: Optional[Callable] = None):
        """Generate the full report."""
        def progress(pct, msg):
            if progress_callback:
                progress_callback(pct, msg)
            self.logger.log('progress', {'message': msg, 'pct': pct})

        try:
            ReportManager._save_meta(ReportManager.get(self.report_id))  # touch updated_at

            # Step 1: Plan outline
            progress(5, 'Planning report structure...')
            outline = self._plan_outline()
            meta = ReportManager.get(self.report_id)
            meta.outline = outline
            meta.status = 'generating'
            meta.section_count = len(outline)
            ReportManager._save_meta(meta)
            progress(15, f'Outline ready: {len(outline)} sections')

            # Step 2: Generate each section
            for i, section in enumerate(outline):
                title = section.get('title', f'Section {i + 1}')
                focus = section.get('focus', title)
                pct = 15 + int((i / len(outline)) * 75)
                progress(pct, f'Writing section: {title}')

                content = self._generate_section(title, focus, i)
                ReportManager.save_section(self.report_id, i, title, content)

            # Step 3: Assemble
            progress(92, 'Assembling full report...')
            ReportManager.assemble_full_report(self.report_id)

            meta = ReportManager.get(self.report_id)
            meta.status = 'completed'
            ReportManager._save_meta(meta)
            progress(100, 'Report generation complete ✓')

        except Exception as e:
            logger.error(f'Report generation failed: {e}')
            meta = ReportManager.get(self.report_id)
            if meta:
                meta.status = 'failed'
                meta.error = str(e)
                ReportManager._save_meta(meta)

    def _plan_outline(self) -> List[Dict]:
        # Gather context from Zep
        search_results = self.zep_tools.search(self.requirement, limit=5)
        context = '\n'.join(r.get('fact', '') for r in search_results)
        stats = self.zep_tools.get_statistics()

        messages = [{
            'role': 'user',
            'content': f'''Plan a prediction report for: "{self.requirement}"

Knowledge graph context:
{context}

Graph stats: {stats.get("total_nodes")} nodes, {stats.get("total_edges")} edges

Generate 5-7 report sections as JSON array:
[{{"title": "Executive Summary", "focus": "key findings and predictions"}}, ...]'''
        }]
        try:
            outline = self.llm.chat_json(messages, temperature=0.4)
            if isinstance(outline, list):
                return outline
        except Exception as e:
            logger.warning(f'Outline generation failed: {e}')
        return [
            {'title': 'Executive Summary', 'focus': 'overview and key predictions'},
            {'title': 'Swarm Analysis', 'focus': 'agent behavior and dynamics'},
            {'title': 'Key Findings', 'focus': 'main insights from simulation'},
            {'title': 'Predictions', 'focus': 'forecast based on agent interactions'},
            {'title': 'Conclusion', 'focus': 'summary and recommendations'}
        ]

    def _generate_section(self, title: str, focus: str, index: int) -> str:
        # Search for relevant data
        search_results = self.zep_tools.search(f'{focus} {self.requirement}', limit=8)
        facts = '\n'.join(f'- {r.get("fact", "")}' for r in search_results if r.get('fact'))

        # Get simulation actions context
        try:
            from app.services.simulation_runner import SimulationRunner
            runner = SimulationRunner.get_or_create(self.simulation_id)
            actions = runner.get_actions(limit=20)
            action_summary = f'{len(actions)} agent actions recorded'
        except Exception:
            action_summary = 'Simulation data processed'

        messages = [
            {'role': 'system', 'content': 'You are a Beemint.ai analyst writing a prediction report section. Be specific, data-driven, and insightful.'},
            {'role': 'user', 'content': f'''Write the "{title}" section for a report on: "{self.requirement}"

Focus: {focus}

Knowledge graph facts:
{facts or "No specific facts found."}

Simulation summary: {action_summary}

Write 3-5 paragraphs with specific insights. Use markdown formatting. Cite evidence from the facts above.'''}
        ]

        content = self.llm.chat(messages, temperature=0.7, max_tokens=1500)
        self.logger.log('section_generated', {'title': title, 'length': len(content)})
        return content

    def chat(self, message: str, history: List[Dict]) -> str:
        """Interactive chat about the report."""
        search_results = self.zep_tools.search(message, limit=5)
        context = '\n'.join(r.get('fact', '') for r in search_results)

        sections = ReportManager.get_sections(self.report_id)
        report_summary = '\n'.join(f"- {s['title']}: {s.get('content', '')[:200]}" for s in sections[:3])

        system = f'''You are Beemint.ai, an AI swarm intelligence analyst.
You have analyzed a simulation about: "{self.requirement}"

Report summary:
{report_summary}

Relevant knowledge graph facts:
{context}

Answer questions based on the simulation data.'''

        messages = [{'role': 'system', 'content': system}]
        for h in history[-8:]:
            messages.append({'role': h.get('role', 'user'), 'content': h.get('content', '')})
        messages.append({'role': 'user', 'content': message})

        return self.llm.chat(messages, temperature=0.7, max_tokens=800)


def generate_report_async(report_id: str, simulation_id: str, graph_id: str,
                          requirement: str, progress_callback: Optional[Callable] = None):
    agent = ReportAgent(report_id, simulation_id, graph_id, requirement)
    thread = threading.Thread(target=agent.generate, args=(progress_callback,), daemon=True)
    thread.start()
