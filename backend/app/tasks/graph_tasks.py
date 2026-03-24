"""
Beemint.ai — Graph Celery Tasks (Firebase-Version)
Progress → Firestore → Browser (onSnapshot) — kein SSE mehr nötig!
"""
import os
from celery import shared_task
from app.utils.firebase_progress import make_progress_fn
from app.models.firestore_models import ProjectStore, ProgressStore
from app.utils.logger import get_logger

logger = get_logger('tasks.graph')


@shared_task(bind=True, name='app.tasks.graph_tasks.run_ontology_and_build',
             max_retries=2, default_retry_delay=30)
def run_ontology_and_build(self, project_id: str, file_paths: list,
                           requirement: str):
    """
    Pipeline: Text extrahieren → Ontologie → Zep Graph bauen.
    Läuft im Worker, schreibt Fortschritt live in Firestore.
    """
    job_id = self.request.id
    progress = make_progress_fn(job_id, project_id)

    try:
        from app.utils.file_parser import FileParser
        from app.services.ontology_generator import OntologyGenerator
        from app.services.graph_builder import GraphBuilderService

        progress(5, 'Texte aus Dokumenten extrahieren...')
        texts = []
        for fp in file_paths:
            try:
                texts.append(FileParser.extract_text(fp))
            except Exception as e:
                logger.warning(f'Extract failed: {fp} — {e}')

        combined = '\n\n---\n\n'.join(texts)

        # Extrahierten Text speichern
        text_path = os.path.join(os.path.dirname(file_paths[0]), 'extracted_text.txt')
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(combined)

        progress(15, 'Ontologie-Schema generieren...')
        gen = OntologyGenerator()
        ontology = gen.generate(texts, requirement)

        # Firestore Update
        ProjectStore.update(project_id, ontology=ontology, status='ontology_ready')

        progress(25, 'Wissensgraph aufbauen...')
        graph_id = f'beemint_{project_id}'

        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        sub_progress = make_progress_fn(job_id, project_id, base_pct=25, range_pct=70)

        async def build():
            from app.services.graph_builder import GraphBuilderService
            b = GraphBuilderService()
            await b._build_async(project_id, graph_id, combined, ontology,
                                 job_id, sub_progress)

        loop.run_until_complete(build())
        loop.close()

        # Finales Firestore Update
        ProjectStore.update(project_id,
                            graph_id=graph_id,
                            status='ready',
                            build_task_id=job_id)

        # Fertig → Browser wird automatisch durch onSnapshot benachrichtigt
        ProgressStore.complete(job_id, {'graph_id': graph_id, 'project_id': project_id})
        logger.info(f'Graph fertig: project={project_id} graph={graph_id}')
        return {'graph_id': graph_id, 'project_id': project_id}

    except Exception as exc:
        logger.error(f'Graph task failed [{project_id}]: {exc}')
        ProgressStore.fail(job_id, str(exc))
        try:
            self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            ProjectStore.update(project_id, status='failed', error=str(exc))
        raise
