"""
Beemint.ai — Simulation Celery Tasks (Firebase-Version)
"""
from celery import shared_task
from app.utils.firebase_progress import make_progress_fn
from app.models.firestore_models import SimulationStore, ProgressStore
from app.utils.logger import get_logger

logger = get_logger('tasks.simulation')


@shared_task(bind=True, name='app.tasks.simulation_tasks.prepare_simulation',
             max_retries=1, default_retry_delay=60)
def prepare_simulation(self, sim_id: str):
    job_id = self.request.id
    progress = make_progress_fn(job_id, sim_id)

    try:
        from app.services.zep_entity_reader import ZepEntityReader
        from app.services.oasis_profile_generator import OasisProfileGenerator
        from app.services.simulation_config_generator import SimulationConfigGenerator
        from app.config import Config
        import os, json

        sim = SimulationStore.get(sim_id)
        if not sim:
            raise ValueError(f'Simulation {sim_id} nicht gefunden')

        project_id = sim['project_id']
        from app.models.firestore_models import ProjectStore
        project = ProjectStore.get(project_id)
        ontology = project.get('ontology', {}) if project else {}

        SimulationStore.update(sim_id, status='preparing', prepare_task_id=job_id)

        data_dir = os.path.join(Config.UPLOAD_FOLDER, '_simulations', sim_id)
        os.makedirs(data_dir, exist_ok=True)

        progress(5, 'Entities aus Wissensgraph lesen...')
        reader = ZepEntityReader()
        filtered = reader.get_filtered_entities(sim['graph_id'], ontology)
        entities = filtered.entities
        progress(30, f'{len(entities)} Entities gefunden')

        progress(35, f'{len(entities)} Agenten-Profile generieren...')
        gen = OasisProfileGenerator()
        profiles = gen.generate_profiles(entities, sim['requirement'], data_dir)

        SimulationStore.update(sim_id, profile_count=len(profiles))
        progress(75, f'{len(profiles)} Profile generiert')

        progress(80, 'Simulations-Konfiguration generieren...')
        config_gen = SimulationConfigGenerator()
        sim_config = config_gen.generate(sim_id, sim['requirement'],
                                         [vars(p) for p in profiles],
                                         Config.SIMULATION_MAX_ROUNDS)

        config_path = os.path.join(data_dir, 'sim_config.json')
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(sim_config, f, ensure_ascii=False, indent=2)

        SimulationStore.update(sim_id,
                               status='ready',
                               twitter_ready=True,
                               reddit_ready=True,
                               config_ready=True)

        ProgressStore.complete(job_id, {'simulation_id': sim_id, 'profile_count': len(profiles)})
        return {'simulation_id': sim_id, 'profile_count': len(profiles)}

    except Exception as exc:
        logger.error(f'Prepare failed [{sim_id}]: {exc}')
        ProgressStore.fail(job_id, str(exc))
        SimulationStore.update(sim_id, status='failed', error=str(exc))
        raise


@shared_task(bind=True, name='app.tasks.simulation_tasks.run_simulation',
             max_retries=0, time_limit=7200)
def run_simulation(self, sim_id: str):
    job_id = self.request.id
    progress = make_progress_fn(job_id, sim_id)

    try:
        from app.services.simulation_runner import SimulationRunner
        import time

        sim = SimulationStore.get(sim_id)
        if not sim:
            raise ValueError(f'Simulation {sim_id} nicht gefunden')

        SimulationStore.update(sim_id, status='running', run_task_id=job_id)

        runner = SimulationRunner.get_or_create(sim_id)
        runner.start()
        progress(10, 'Schwarm gestartet...')

        while True:
            time.sleep(5)
            state = runner.run_state
            # Live-Tick auch in Firestore schreiben → Browser sieht Echtzeit-Updates
            from app.models.firestore_models import _ref
            _ref('simulations', sim_id).update({
                'live_round': state.round,
                'live_actions': state.total_actions,
                'live_posts': state.posts,
            })
            if state.status in ('completed', 'stopped', 'failed'):
                break

        SimulationStore.update(sim_id, status=runner.run_state.status)
        ProgressStore.complete(job_id, {'simulation_id': sim_id, 'status': runner.run_state.status})
        return {'simulation_id': sim_id, 'status': runner.run_state.status}

    except Exception as exc:
        logger.error(f'Run failed [{sim_id}]: {exc}')
        ProgressStore.fail(job_id, str(exc))
        raise
