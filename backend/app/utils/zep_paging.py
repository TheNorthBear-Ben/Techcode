"""
Beemint.ai — Zep API pagination utilities
"""
import asyncio
from typing import List, Any


async def get_all_nodes_paged(zep_client, graph_id: str, page_size: int = 100) -> List[Any]:
    """Fetch all nodes from Zep with pagination."""
    all_nodes = []
    cursor = None
    while True:
        try:
            kwargs = {'graph_id': graph_id, 'limit': page_size}
            if cursor:
                kwargs['cursor'] = cursor
            result = await zep_client.graph.node.get_all(**kwargs)
            nodes = result.nodes or []
            all_nodes.extend(nodes)
            if len(nodes) < page_size:
                break
            cursor = getattr(result, 'cursor', None)
            if not cursor:
                break
        except Exception:
            break
    return all_nodes


async def get_all_edges_paged(zep_client, graph_id: str, page_size: int = 100) -> List[Any]:
    """Fetch all edges from Zep with pagination."""
    all_edges = []
    cursor = None
    while True:
        try:
            kwargs = {'graph_id': graph_id, 'limit': page_size}
            if cursor:
                kwargs['cursor'] = cursor
            result = await zep_client.graph.edge.get_all(**kwargs)
            edges = result.edges or []
            all_edges.extend(edges)
            if len(edges) < page_size:
                break
            cursor = getattr(result, 'cursor', None)
            if not cursor:
                break
        except Exception:
            break
    return all_edges
