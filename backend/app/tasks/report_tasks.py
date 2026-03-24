"""
Beemint.ai — Report Celery Tasks
"""
from celery import shared_task
from app.utils.redis_client import set_progress, push_event
from app.utils.logger import get_logger

logger = get_logger('tasks.report')


@shared_task(bind=True, name='app.tasks.report_tasks.generate_report',
             max_retries=1, default_retry_delay=30)
def generate_report(self, report_id: str):
    """Generate full prediction report using ReACT agent."""
    job_id = self.request.id

    def progress(pct, msg):
        set_progress(job_id, pct, msg)
        push_event(report_id, 'progress', {'pct': pct, 'message': msg})
        logger.info(f'[{report_id}] {pct}% — {msg}')

    try:
        from app.database import db
        from app.models.db_models import Report, Simulation
        from app.services.report_agent import ReportAgent, ReportManager

        report = db.session.get(Report, report_id)
        if not report:
            raise ValueError(f'Report {report_id} not found')

        sim = db.session.get(Simulation, report.simulation_id)
        graph_id = sim.graph_id if sim else ''

        report.status = 'generating'
        report.gen_task_id = job_id
        db.session.commit()

        agent = ReportAgent(report_id, report.simulation_id, graph_id, report.requirement)
        agent.generate(progress_callback=progress)

        # Sync status back from file storage to DB
        meta = ReportManager.get(report_id)
        report = db.session.get(Report, report_id)
        if report and meta:
            report.status = meta.status
            report.section_count = meta.section_count
            report.outline = meta.outline
            report.error = meta.error
            db.session.commit()

        push_event(report_id, 'complete', {'report_id': report_id})
        return {'report_id': report_id}

    except Exception as exc:
        logger.error(f'Report task failed for {report_id}: {exc}')
        set_progress(job_id, 0, str(exc), status='failed')
        push_event(report_id, 'error', {'message': str(exc)})
        try:
            from app.database import db
            from app.models.db_models import Report
            r = db.session.get(Report, report_id)
            if r:
                r.status = 'failed'
                r.error = str(exc)
                db.session.commit()
        except Exception:
            pass
        raise exc
