"""
Beemint.ai — Graph Builder Service (Zep Cloud)
"""
import asyncio
import threading
import time
from typing import Dict, List, Optional, Callable

from app.config import Config
from app.models.task import task_manager, TaskStatus
from app.utils.logger import get_logger
from app.utils.file_parser import chunk_text
from app.utils.zep_paging import get_all_nodes_paged, get_all_edges_paged

logger = get_logger('graph_builder')


class GraphBuilderService:
    def __init__(self):
        from zep_cloud.client import AsyncZep
        self.zep = AsyncZep(api_key=Config.ZEP_API_KEY)

    def build_graph_async(self, project_id: str, graph_id: str, text: str,
                          ontology: Dict, task_id: str,
                          progress_callback: Optional[Callable] = None) -> None:
        """Start async graph building in a background thread."""
        thread = threading.Thread(
            target=self._run_build,
            args=(project_id, graph_id, text, ontology, task_id, progress_callback),
            daemon=True
        )
        thread.start()

    def _run_build(self, project_id, graph_id, text, ontology, task_id, progress_callback):
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            loop.run_until_complete(
                self._build_async(project_id, graph_id, text, ontology, task_id, progress_callback)
            )
        except Exception as e:
            logger.error(f'Graph build failed: {e}')
            task_manager.fail_task(task_id, str(e))
        finally:
            loop.close()

    async def _build_async(self, project_id, graph_id, text, ontology, task_id, progress_callback):
        def update(progress, msg):
            task_manager.update_task(task_id, progress=progress, message=msg,
                                     status=TaskStatus.PROCESSING.value)
            if progress_callback:
                progress_callback(progress, msg)
            logger.info(f'[{project_id}] {msg} ({progress}%)')

        update(5, 'Creating Zep graph...')
        graph = await self.zep.graph.add(name=f'beemint_{project_id}')
        actual_graph_id = graph.uuid if hasattr(graph, 'uuid') else graph_id

        update(15, 'Configuring ontology schema...')
        await self._set_ontology(actual_graph_id, ontology)

        update(25, 'Chunking documents...')
        chunks = chunk_text(text, Config.CHUNK_SIZE, Config.CHUNK_OVERLAP)
        logger.info(f'Created {len(chunks)} chunks')

        update(30, f'Adding {len(chunks)} text chunks to graph...')
        batch_size = 10
        for i in range(0, len(chunks), batch_size):
            batch = chunks[i:i + batch_size]
            await self._add_batch(actual_graph_id, batch, project_id)
            pct = 30 + int((i / len(chunks)) * 50)
            update(pct, f'Processed {min(i + batch_size, len(chunks))}/{len(chunks)} chunks')

        update(80, 'Waiting for graph processing...')
        await self._wait_for_completion(actual_graph_id)

        update(90, 'Fetching graph data...')
        graph_data = await self.get_graph_data(actual_graph_id)

        task_manager.complete_task(task_id, result={
            'graph_id': actual_graph_id,
            'node_count': len(graph_data.get('nodes', [])),
            'edge_count': len(graph_data.get('edges', []))
        })
        update(100, f'Graph complete: {len(graph_data.get("nodes", []))} nodes, {len(graph_data.get("edges", []))} edges')

    async def _set_ontology(self, graph_id: str, ontology: Dict):
        try:
            entity_types = [{'name': et['type'], 'description': et.get('description', '')}
                            for et in ontology.get('entity_types', [])]
            edge_types = [{'name': rt['type'], 'description': rt.get('description', '')}
                          for rt in ontology.get('relation_types', [])]
            await self.zep.graph.set_entity_types(graph_id=graph_id, entity_types=entity_types)
            await self.zep.graph.set_edge_types(graph_id=graph_id, edge_types=edge_types)
        except Exception as e:
            logger.warning(f'Ontology setup warning: {e}')

    async def _add_batch(self, graph_id: str, chunks: List[str], project_id: str):
        from zep_cloud.types import Episode
        episodes = [Episode(content=chunk, description=f'Document chunk from project {project_id}')
                    for chunk in chunks]
        try:
            await self.zep.graph.add_episodes(graph_id=graph_id, episodes=episodes)
        except Exception as e:
            logger.warning(f'Batch add warning: {e}')

    async def _wait_for_completion(self, graph_id: str, timeout: int = 600):
        start = time.time()
        while time.time() - start < timeout:
            try:
                status = await self.zep.graph.get_status(graph_id=graph_id)
                if getattr(status, 'is_complete', False):
                    return
            except Exception:
                pass
            await asyncio.sleep(10)

    async def get_graph_data(self, graph_id: str) -> Dict:
        try:
            nodes = await get_all_nodes_paged(self.zep, graph_id)
            edges = await get_all_edges_paged(self.zep, graph_id)
            return {
                'graph_id': graph_id,
                'nodes': [self._node_to_dict(n) for n in nodes],
                'edges': [self._edge_to_dict(e) for e in edges]
            }
        except Exception as e:
            logger.error(f'get_graph_data error: {e}')
            return {'graph_id': graph_id, 'nodes': [], 'edges': []}

    def _node_to_dict(self, node) -> Dict:
        return {
            'uuid': getattr(node, 'uuid', str(id(node))),
            'name': getattr(node, 'name', ''),
            'labels': getattr(node, 'labels', []),
            'summary': getattr(node, 'summary', ''),
            'attributes': getattr(node, 'attributes', {})
        }

    def _edge_to_dict(self, edge) -> Dict:
        return {
            'uuid': getattr(edge, 'uuid', str(id(edge))),
            'source': getattr(edge, 'source_node_uuid', ''),
            'target': getattr(edge, 'target_node_uuid', ''),
            'type': getattr(edge, 'fact', ''),
            'weight': getattr(edge, 'weight', 1.0)
        }
