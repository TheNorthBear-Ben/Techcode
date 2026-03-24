"""
Beemint.ai — Ontology Generator
Generates GraphRAG ontology (entity types + relation types) from documents.
"""
import json
from typing import Dict, List, Optional

from app.utils.llm_client import get_llm_client
from app.utils.logger import get_logger

logger = get_logger('ontology')

SYSTEM_PROMPT = """You are an expert knowledge graph ontologist for Beemint.ai swarm intelligence simulations.
Your task is to analyze documents and generate an ontology for social media agent simulation.

Rules:
- Entity types must be REAL-WORLD ACTORS (people, organizations, groups) that can voice opinions on social media
- Do NOT use abstract concepts (sentiment, discourse, trend) as entity types
- Generate EXACTLY 10 entity types: 8 domain-specific + Person + Organization (fallbacks)
- Generate 6-10 relation types (verbs: WORKS_FOR, OPPOSES, SUPPORTS, REPORTS_ON, etc.)
- Output valid JSON only"""

USER_PROMPT = """Document content (truncated to 50000 chars):
{text}

Simulation requirement: {requirement}

Generate the ontology as JSON:
{{
  "entity_types": [
    {{"type": "TypeName", "description": "what this type represents", "attributes": ["attr1", "attr2"], "examples": ["Example1", "Example2"]}}
  ],
  "relation_types": [
    {{"type": "RELATION_NAME", "description": "what this relation means", "source_types": ["Type1"], "target_types": ["Type2"]}}
  ],
  "summary": "brief analysis of the domain"
}}"""


class OntologyGenerator:
    def __init__(self):
        self.llm = get_llm_client()

    def generate(self, texts: List[str], requirement: str) -> Dict:
        combined = '\n\n'.join(texts)[:50000]
        messages = [
            {'role': 'system', 'content': SYSTEM_PROMPT},
            {'role': 'user', 'content': USER_PROMPT.format(text=combined, requirement=requirement)}
        ]
        result = self.llm.chat_json(messages, temperature=0.3)
        return self._validate(result)

    def _validate(self, ontology: Dict) -> Dict:
        entity_types = ontology.get('entity_types', [])
        relation_types = ontology.get('relation_types', [])

        # Ensure Person and Organization exist as fallbacks
        existing_types = {et.get('type', '').lower() for et in entity_types}
        if 'person' not in existing_types:
            entity_types.append({'type': 'Person', 'description': 'Individual person', 'attributes': ['name', 'role'], 'examples': []})
        if 'organization' not in existing_types:
            entity_types.append({'type': 'Organization', 'description': 'Company or institution', 'attributes': ['name', 'sector'], 'examples': []})

        # Cap at 10
        ontology['entity_types'] = entity_types[:10]
        ontology['relation_types'] = relation_types[:10]
        return ontology

    def generate_pydantic_code(self, ontology: Dict) -> str:
        """Generate Pydantic model code for Zep ontology."""
        lines = ['from pydantic import BaseModel', 'from typing import Optional', '']

        for et in ontology.get('entity_types', []):
            class_name = et['type'].replace(' ', '_').replace('-', '_')
            lines.append(f'class {class_name}(BaseModel):')
            attrs = et.get('attributes', ['name'])
            for attr in attrs[:5]:
                safe_attr = attr.replace(' ', '_').replace('-', '_').lower()
                if safe_attr in ('type', 'id', 'class'):
                    safe_attr = f'entity_{safe_attr}'
                lines.append(f'    {safe_attr}: Optional[str] = None')
            lines.append('')

        return '\n'.join(lines)
