"""
Beemint.ai — Zep Entity Reader
"""
import asyncio
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any

from app.config import Config
from app.utils.logger import get_logger
from app.utils.zep_paging import get_all_nodes_paged, get_all_edges_paged
from app.utils.retry import retry_async

logger = get_logger('zep_entity_reader')


@dataclass
class EntityNode:
    uuid: str
    name: str
    labels: List[str] = field(default_factory=list)
    summary: str = ''
    attributes: Dict = field(default_factory=dict)
    related_nodes: List[Dict] = field(default_factory=list)
    related_edges: List[Dict] = field(default_factory=list)


@dataclass
class FilteredEntities:
    entities: List[EntityNode]
    entity_type_counts: Dict[str, int]
    total_count: int


class ZepEntityReader:
    def __init__(self):
        from zep_cloud.client import AsyncZep
        self.zep = AsyncZep(api_key=Config.ZEP_API_KEY)

    def get_filtered_entities(self, graph_id: str, ontology: Dict) -> FilteredEntities:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self._get_filtered_async(graph_id, ontology))
        finally:
            loop.close()

    async def _get_filtered_async(self, graph_id: str, ontology: Dict) -> FilteredEntities:
        nodes = await get_all_nodes_paged(self.zep, graph_id)
        edges = await get_all_edges_paged(self.zep, graph_id)

        defined_types = {et['type'].lower() for et in ontology.get('entity_types', [])}
        edge_map: Dict[str, List] = {}
        for edge in edges:
            src = getattr(edge, 'source_node_uuid', '')
            if src not in edge_map:
                edge_map[src] = []
            edge_map[src].append(edge)

        entities = []
        type_counts: Dict[str, int] = {}

        for node in nodes:
            labels = getattr(node, 'labels', [])
            entity_labels = [l for l in labels if l.lower() not in ('entity', 'node')]
            if not entity_labels:
                continue
            if not any(l.lower() in defined_types for l in entity_labels):
                continue

            node_edges = edge_map.get(getattr(node, 'uuid', ''), [])
            entity = EntityNode(
                uuid=getattr(node, 'uuid', ''),
                name=getattr(node, 'name', ''),
                labels=labels,
                summary=getattr(node, 'summary', ''),
                attributes=getattr(node, 'attributes', {}),
                related_edges=[{
                    'type': getattr(e, 'fact', ''),
                    'target': getattr(e, 'target_node_uuid', '')
                } for e in node_edges[:10]]
            )
            entities.append(entity)
            primary_type = entity_labels[0] if entity_labels else 'Unknown'
            type_counts[primary_type] = type_counts.get(primary_type, 0) + 1

        return FilteredEntities(entities=entities, entity_type_counts=type_counts, total_count=len(entities))

    def get_entity_with_context(self, graph_id: str, entity_uuid: str) -> Optional[EntityNode]:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self._get_entity_async(graph_id, entity_uuid))
        finally:
            loop.close()

    async def _get_entity_async(self, graph_id: str, entity_uuid: str) -> Optional[EntityNode]:
        try:
            node = await self.zep.graph.node.get(graph_id=graph_id, node_uuid=entity_uuid)
            edges = await get_all_edges_paged(self.zep, graph_id)
            node_edges = [e for e in edges if getattr(e, 'source_node_uuid', '') == entity_uuid]
            return EntityNode(
                uuid=entity_uuid,
                name=getattr(node, 'name', ''),
                labels=getattr(node, 'labels', []),
                summary=getattr(node, 'summary', ''),
                attributes=getattr(node, 'attributes', {}),
                related_edges=[{'type': getattr(e, 'fact', ''), 'target': getattr(e, 'target_node_uuid', '')} for e in node_edges]
            )
        except Exception as e:
            logger.error(f'get_entity_with_context error: {e}')
            return None
