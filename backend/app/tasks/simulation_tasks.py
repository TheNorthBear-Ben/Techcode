"""
Beemint.ai — Simulation Celery Tasks
Runs in a dedicated 'simulation' queue worker.
"""
from celery import shared_task
from app.utils.redis_client import set_progress, push_event, set_sim_state
from app.utils.logger import get_logger

logger = get_logger('tasks.simulation')


@shared_task(bind=True, name='app.tasks.simulation_tasks.prepare_simulation',
             max_retries=1, default_retry_delay=60)
def prepare_simulation(self, sim_id: str):
    """
    Prepare a simulation: read entities → generate profiles → generate config.
    Runs in a separate worker — API stays responsive.
    """
    job_id = self.request.id

    def progress(pct, msg):
        set_progress(job_id, pct, msg)
        push_event(sim_id, 'progress', {'pct': pct, 'message': msg})
        logger.info(f'[{sim_id}] {pct}% — {msg}')

    try:
        from app.database import db
        from app.models.db_models import Simulation, Project
        from app.services.zep_entity_reader import ZepEntityReader
        from app.services.oasis_profile_generator import OasisProfileGenerator
        from app.services.simulation_config_generator import SimulationConfigGenerator
        from app.services.simulation_manager import SimulationManager
        import os
        from app.config import Config

        sim = db.session.get(Simulation, sim_id)
        if not sim:
            raise ValueError(f'Simulation {sim_id} not found')

        project = db.session.get(Project, sim.project_id)
        ontology = project.ontology if project else {}

        sim.status = 'preparing'
        sim.prepare_task_id = job_id
        db.session.commit()

        data_dir = os.path.join(Config.UPLOAD_FOLDER, '_simulations', sim_id)
        os.makedirs(data_dir, exist_ok=True)

        # Step 1: Read entities
        progress(5, 'Reading entities from knowledge graph...')
        reader = ZepEntityReader()
        filtered = reader.get_filtered_entities(sim.graph_id, ontology or {})
        entities = filtered.entities
        progress(30, f'Found {len(entities)} entities')

        # Step 2: Generate profiles
        progress(35, f'Generating {len(entities)} agent profiles...')
        gen = OasisProfileGenerator()
        profiles = gen.generate_profiles(
            entities, sim.requirement, data_dir,
            progress_callback=lambda done, total: push_event(
                sim_id, 'progress',
                {'pct': 35 + int((done / max(total, 1)) * 40), 'message': f'Profile {done}/{total}'}
            )
        )

        sim = db.session.get(Simulation, sim_id)
        sim.profile_count = len(profiles)
        db.session.commit()
        progress(75, f'Generated {len(profiles)} profiles')

        # Step 3: Generate config
        progress(80, 'Generating simulation configuration...')
        config_gen = SimulationConfigGenerator()
        sim_config = config_gen.generate(sim_id, sim.requirement, [vars(p) for p in profiles],
                                         Config.SIMULATION_MAX_ROUNDS)

        import json
        config_path = os.path.join(data_dir, 'sim_config.json')
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(sim_config, f, ensure_ascii=False, indent=2)

        sim = db.session.get(Simulation, sim_id)
        sim.status = 'ready'
        sim.twitter_ready = True
        sim.reddit_ready = True
        sim.config_ready = True
        db.session.commit()

        progress(100, 'Preparation complete ✓')
        push_event(sim_id, 'complete', {'simulation_id': sim_id, 'profile_count': len(profiles)})
        return {'simulation_id': sim_id, 'profile_count': len(profiles)}

    except Exception as exc:
        logger.error(f'Prepare task failed for {sim_id}: {exc}')
        set_progress(job_id, 0, str(exc), status='failed')
        push_event(sim_id, 'error', {'message': str(exc)})
        try:
            from app.database import db
            from app.models.db_models import Simulation
            sim = db.session.get(Simulation, sim_id)
            if sim:
                sim.status = 'failed'
                sim.error = str(exc)
                db.session.commit()
        except Exception:
            pass
        raise exc


@shared_task(bind=True, name='app.tasks.simulation_tasks.run_simulation',
             max_retries=0, time_limit=7200)
def run_simulation(self, sim_id: str):
    """Run OASIS simulation — may take minutes to hours."""
    job_id = self.request.id

    def progress(pct, msg):
        set_progress(job_id, pct, msg)
        push_event(sim_id, 'sim_progress', {'pct': pct, 'message': msg})

    try:
        from app.database import db
        from app.models.db_models import Simulation
        from app.services.simulation_runner import SimulationRunner
        from app.utils.redis_client import update_sim_counter

        sim = db.session.get(Simulation, sim_id)
        if not sim:
            raise ValueError(f'Simulation {sim_id} not found')

        sim.status = 'running'
        sim.run_task_id = job_id
        db.session.commit()

        runner = SimulationRunner.get_or_create(sim_id)
        runner.start()
        progress(10, 'Swarm launched...')

        import time
        while True:
            time.sleep(5)
            state = runner.run_state
            update_sim_counter(sim_id, 'total_actions', 0)  # refresh
            push_event(sim_id, 'sim_tick', {
                'round': state.round,
                'total_actions': state.total_actions,
                'posts': state.posts,
                'active_agents': state.active_agents,
                'status': state.status
            })
            if state.status in ('completed', 'stopped', 'failed'):
                break

        sim = db.session.get(Simulation, sim_id)
        sim.status = runner.run_state.status
        db.session.commit()

        progress(100, f'Simulation {runner.run_state.status} ✓')
        push_event(sim_id, 'sim_complete', {'status': runner.run_state.status})
        return {'simulation_id': sim_id, 'status': runner.run_state.status}

    except Exception as exc:
        logger.error(f'Run task failed for {sim_id}: {exc}')
        push_event(sim_id, 'error', {'message': str(exc)})
        raise exc
