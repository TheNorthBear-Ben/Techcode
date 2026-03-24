"""
Beemint.ai — Zep Search Tools for Report Agent
"""
import asyncio
from typing import Dict, List, Optional

from app.config import Config
from app.utils.logger import get_logger

logger = get_logger('zep_tools')


class ZepSearchTools:
    def __init__(self, graph_id: str):
        from zep_cloud.client import AsyncZep
        self.zep = AsyncZep(api_key=Config.ZEP_API_KEY)
        self.graph_id = graph_id

    def search(self, query: str, limit: int = 10) -> List[Dict]:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self._search_async(query, limit))
        finally:
            loop.close()

    async def _search_async(self, query: str, limit: int) -> List[Dict]:
        try:
            results = await self.zep.graph.search(
                graph_id=self.graph_id,
                query=query,
                limit=limit
            )
            edges = getattr(results, 'edges', []) or []
            return [{'fact': getattr(e, 'fact', ''), 'score': getattr(e, 'score', 0)} for e in edges]
        except Exception as e:
            logger.error(f'Zep search error: {e}')
            return []

    def get_statistics(self, entity_type: str = None) -> Dict:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(self._get_stats_async(entity_type))
        finally:
            loop.close()

    async def _get_stats_async(self, entity_type: str = None) -> Dict:
        from app.utils.zep_paging import get_all_nodes_paged, get_all_edges_paged
        nodes = await get_all_nodes_paged(self.zep, self.graph_id)
        edges = await get_all_edges_paged(self.zep, self.graph_id)

        if entity_type:
            nodes = [n for n in nodes if entity_type.lower() in [l.lower() for l in getattr(n, 'labels', [])]]

        type_counts: Dict[str, int] = {}
        for n in nodes:
            for label in getattr(n, 'labels', []):
                if label.lower() not in ('entity', 'node'):
                    type_counts[label] = type_counts.get(label, 0) + 1

        return {
            'total_nodes': len(nodes),
            'total_edges': len(edges),
            'entity_type_counts': type_counts
        }
