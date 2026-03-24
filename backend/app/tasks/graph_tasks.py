"""
Beemint.ai — Graph Celery Tasks
Runs in a dedicated 'graph' queue worker.
"""
import os
from celery import shared_task
from app.utils.redis_client import set_progress, push_event
from app.utils.logger import get_logger

logger = get_logger('tasks.graph')


@shared_task(bind=True, name='app.tasks.graph_tasks.run_ontology_and_build',
             max_retries=2, default_retry_delay=30)
def run_ontology_and_build(self, project_id: str, file_paths: list,
                           requirement: str):
    """
    Full pipeline: extract text → generate ontology → build Zep graph.
    Runs in a separate worker process — never blocks the API.
    """
    job_id = self.request.id

    def progress(pct, msg):
        set_progress(job_id, pct, msg)
        push_event(project_id, 'progress', {'pct': pct, 'message': msg, 'job_id': job_id})
        logger.info(f'[{project_id}] {pct}% — {msg}')

    try:
        from app.database import db
        from app.models.db_models import Project
        from app.utils.file_parser import FileParser
        from app.services.ontology_generator import OntologyGenerator
        from app.services.graph_builder import GraphBuilderService

        progress(5, 'Extracting text from documents...')
        texts = []
        for fp in file_paths:
            try:
                texts.append(FileParser.extract_text(fp))
            except Exception as e:
                logger.warning(f'Extract failed: {fp} — {e}')

        combined = '\n\n---\n\n'.join(texts)

        # Persist extracted text
        text_path = os.path.join(os.path.dirname(file_paths[0]), 'extracted_text.txt')
        with open(text_path, 'w', encoding='utf-8') as f:
            f.write(combined)

        progress(15, 'Generating ontology schema...')
        gen = OntologyGenerator()
        ontology = gen.generate(texts, requirement)

        # Update DB
        project = db.session.get(Project, project_id)
        if project:
            project.ontology = ontology
            project.status = 'ontology_ready'
            db.session.commit()

        progress(25, 'Building knowledge graph...')
        graph_id = f'beemint_{project_id}'
        builder = GraphBuilderService()

        import asyncio
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)

        async def build():
            from app.services.graph_builder import GraphBuilderService
            b = GraphBuilderService()
            await b._build_async(project_id, graph_id, combined, ontology,
                                 job_id, lambda pct, msg: progress(25 + int(pct * 0.7), msg))
        loop.run_until_complete(build())
        loop.close()

        # Final DB update
        project = db.session.get(Project, project_id)
        if project:
            project.graph_id = graph_id
            project.status = 'ready'
            project.build_task_id = job_id
            db.session.commit()

        progress(100, 'Graph complete ✓')
        push_event(project_id, 'complete', {'graph_id': graph_id, 'project_id': project_id})
        return {'graph_id': graph_id, 'project_id': project_id}

    except Exception as exc:
        logger.error(f'Graph task failed for {project_id}: {exc}')
        set_progress(job_id, 0, str(exc), status='failed')
        push_event(project_id, 'error', {'message': str(exc)})
        try:
            self.retry(exc=exc)
        except self.MaxRetriesExceededError:
            from app.database import db
            from app.models.db_models import Project
            p = db.session.get(Project, project_id)
            if p:
                p.status = 'failed'
                p.error = str(exc)
                db.session.commit()
        raise
