"""
Beemint.ai — Report Celery Tasks (Firebase-Version)
"""
from celery import shared_task
from app.utils.firebase_progress import make_progress_fn
from app.models.firestore_models import ReportStore, ProgressStore
from app.utils.logger import get_logger

logger = get_logger('tasks.report')


@shared_task(bind=True, name='app.tasks.report_tasks.generate_report',
             max_retries=1, default_retry_delay=30)
def generate_report(self, report_id: str):
    job_id = self.request.id
    progress = make_progress_fn(job_id, report_id)

    try:
        from app.services.report_agent import ReportAgent, ReportManager

        report = ReportStore.get(report_id)
        if not report:
            raise ValueError(f'Report {report_id} nicht gefunden')

        from app.models.firestore_models import SimulationStore
        sim = SimulationStore.get(report['simulation_id'])
        graph_id = sim.get('graph_id', '') if sim else ''

        ReportStore.update(report_id, status='generating', gen_task_id=job_id)

        agent = ReportAgent(report_id, report['simulation_id'], graph_id, report['requirement'])
        agent.generate(progress_callback=progress)

        meta = ReportManager.get(report_id)
        if meta:
            ReportStore.update(report_id,
                               status=meta.status,
                               section_count=meta.section_count,
                               outline=meta.outline,
                               error=meta.error)

        ProgressStore.complete(job_id, {'report_id': report_id})
        return {'report_id': report_id}

    except Exception as exc:
        logger.error(f'Report failed [{report_id}]: {exc}')
        ProgressStore.fail(job_id, str(exc))
        ReportStore.update(report_id, status='failed', error=str(exc))
        raise
