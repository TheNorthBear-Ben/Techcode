"""
Beemint.ai — Celery Application
"""
from celery import Celery
from app.config import Config


def make_celery(app=None):
    celery = Celery(
        'beemint',
        broker=Config.CELERY_BROKER_URL,
        backend=Config.CELERY_RESULT_BACKEND,
        include=[
            'app.tasks.graph_tasks',
            'app.tasks.simulation_tasks',
            'app.tasks.report_tasks',
        ]
    )

    celery.conf.update(
        task_serializer='json',
        result_serializer='json',
        accept_content=['json'],
        timezone='UTC',
        enable_utc=True,
        task_track_started=True,
        task_acks_late=True,                    # Only ack after task completes
        worker_prefetch_multiplier=1,           # One task at a time per worker
        task_routes={
            'app.tasks.graph_tasks.*':      {'queue': 'graph'},
            'app.tasks.simulation_tasks.*': {'queue': 'simulation'},
            'app.tasks.report_tasks.*':     {'queue': 'report'},
        },
        task_time_limit=7200,                   # 2h hard limit
        task_soft_time_limit=6600,              # 1h50m soft limit → raises exception
    )

    if app:
        celery.conf.update(app.config)

        class ContextTask(celery.Task):
            def __call__(self, *args, **kwargs):
                with app.app_context():
                    return self.run(*args, **kwargs)

        celery.Task = ContextTask

    return celery


celery = make_celery()
