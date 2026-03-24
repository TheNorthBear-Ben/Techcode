"""
Beemint.ai — Simulation API Routes (Scale version)
"""
from flask import Blueprint, request, jsonify

from app.database import db
from app.models.db_models import Simulation, Project
from app.utils.logger import get_logger

bp = Blueprint('simulation', __name__)
logger = get_logger('api.simulation')


def success(data=None, **kwargs):
    return jsonify({'success': True, 'data': data, **kwargs})


def error(msg, code=400):
    return jsonify({'success': False, 'error': str(msg)}), code


# ── Entity Reads ─────────────────────────────────────────────────────────────

@bp.route('/entities/<graph_id>', methods=['GET'])
def get_entities(graph_id):
    from app.services.zep_entity_reader import ZepEntityReader
    project = Project.query.filter_by(graph_id=graph_id).first()
    ontology = project.ontology if project else {}
    reader = ZepEntityReader()
    result = reader.get_filtered_entities(graph_id, ontology or {})
    return success({
        'entities': [vars(e) for e in result.entities],
        'type_counts': result.entity_type_counts,
        'total': result.total_count
    })


@bp.route('/entities/<graph_id>/<entity_uuid>', methods=['GET'])
def get_entity(graph_id, entity_uuid):
    from app.services.zep_entity_reader import ZepEntityReader
    reader = ZepEntityReader()
    entity = reader.get_entity_with_context(graph_id, entity_uuid)
    if not entity:
        return error('Entity not found', 404)
    return success(vars(entity))


# ── Simulation Lifecycle ─────────────────────────────────────────────────────

@bp.route('/create', methods=['POST'])
def create_simulation():
    data = request.json or {}
    project_id = data.get('project_id')
    if not project_id:
        return error('project_id required')

    project = db.session.get(Project, project_id)
    if not project:
        return error('Project not found', 404)

    graph_id = data.get('graph_id') or project.graph_id or f'beemint_{project_id}'
    sim = Simulation(
        project_id=project_id,
        graph_id=graph_id,
        requirement=project.requirement or ''
    )
    db.session.add(sim)
    db.session.commit()
    return success({'simulation_id': sim.id, 'status': sim.status})


@bp.route('/prepare', methods=['POST'])
def prepare_simulation():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    sim = db.session.get(Simulation, sim_id)
    if not sim:
        return error('Simulation not found', 404)

    # Dispatch to Celery — non-blocking
    from app.tasks.simulation_tasks import prepare_simulation as prepare_task
    task = prepare_task.apply_async(args=[sim_id], queue='simulation')

    sim.prepare_task_id = task.id
    db.session.commit()

    return success({
        'task_id': task.id,
        'simulation_id': sim_id,
        'stream_url': f'/api/events/progress/{task.id}'
    })


@bp.route('/prepare/status', methods=['POST'])
def prepare_status():
    data = request.json or {}
    task_id = data.get('task_id')
    sim_id = data.get('simulation_id')

    if task_id:
        from app.utils.redis_client import get_progress
        progress = get_progress(task_id)
        if progress:
            return success(progress)

    if sim_id:
        sim = db.session.get(Simulation, sim_id)
        if sim:
            return success({'status': sim.status, 'progress': 100 if sim.status == 'ready' else 50,
                            'simulation_id': sim_id})
    return error('Not found', 404)


@bp.route('/<sim_id>', methods=['GET'])
def get_simulation(sim_id):
    sim = db.session.get(Simulation, sim_id)
    if not sim:
        return error('Simulation not found', 404)
    return success(sim.to_dict())


@bp.route('/list', methods=['GET'])
def list_simulations():
    sims = Simulation.query.order_by(Simulation.created_at.desc()).all()
    return success([s.to_dict() for s in sims])


@bp.route('/history', methods=['GET'])
def simulation_history():
    sims = Simulation.query.order_by(Simulation.created_at.desc()).limit(50).all()
    result = []
    for sim in sims:
        d = sim.to_dict()
        from app.utils.redis_client import get_sim_counters
        counters = get_sim_counters(sim.id)
        d['total_actions'] = counters.get('total_actions', 0)
        result.append(d)
    return success(result)


# ── Profiles & Config ────────────────────────────────────────────────────────

@bp.route('/<sim_id>/profiles', methods=['GET'])
def get_profiles(sim_id):
    from app.services.simulation_manager import SimulationManager
    platform = request.args.get('platform', 'reddit')
    return success(SimulationManager.get_profiles(sim_id, platform))


@bp.route('/<sim_id>/profiles/realtime', methods=['GET'])
def get_profiles_realtime(sim_id):
    import os, json
    from app.config import Config
    data_dir = os.path.join(Config.UPLOAD_FOLDER, '_simulations', sim_id)
    profiles = []
    if os.path.exists(data_dir):
        for fname in sorted(os.listdir(data_dir)):
            if fname.startswith('profile_') and fname.endswith('.json'):
                try:
                    with open(os.path.join(data_dir, fname)) as f:
                        profiles.append(json.load(f))
                except Exception:
                    pass
    return success({'profiles': profiles, 'count': len(profiles)})


@bp.route('/generate-profiles', methods=['POST'])
def generate_profiles():
    return prepare_simulation()


@bp.route('/<sim_id>/config', methods=['GET'])
def get_config(sim_id):
    from app.services.simulation_manager import SimulationManager
    config = SimulationManager.get_config(sim_id)
    if not config:
        return error('Config not yet generated', 404)
    return success(config)


@bp.route('/<sim_id>/config/realtime', methods=['GET'])
def get_config_realtime(sim_id):
    return get_config(sim_id)


@bp.route('/<sim_id>/config/download', methods=['GET'])
def download_config(sim_id):
    from flask import send_file
    import os
    from app.config import Config
    path = os.path.join(Config.UPLOAD_FOLDER, '_simulations', sim_id, 'sim_config.json')
    if not os.path.exists(path):
        return error('Config not found', 404)
    return send_file(path, as_attachment=True, download_name=f'beemint_config_{sim_id}.json')


# ── Execution Control ────────────────────────────────────────────────────────

@bp.route('/start', methods=['POST'])
def start_simulation():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    sim = db.session.get(Simulation, sim_id)
    if not sim:
        return error('Simulation not found', 404)

    # Dispatch long-running simulation to dedicated worker
    from app.tasks.simulation_tasks import run_simulation
    task = run_simulation.apply_async(args=[sim_id], queue='simulation')

    sim.status = 'running'
    sim.run_task_id = task.id
    db.session.commit()

    return success({
        'started': True,
        'simulation_id': sim_id,
        'task_id': task.id,
        'stream_url': f'/api/events/sim/{sim_id}/live'
    })


@bp.route('/stop', methods=['POST'])
def stop_simulation():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id)
    runner.stop()

    sim = db.session.get(Simulation, sim_id)
    if sim:
        sim.status = 'stopped'
        db.session.commit()
    return success({'stopped': True})


# ── Monitoring ───────────────────────────────────────────────────────────────

@bp.route('/<sim_id>/run-status', methods=['GET'])
def run_status(sim_id):
    from app.services.simulation_runner import SimulationRunner
    from app.utils.redis_client import get_sim_counters
    runner = SimulationRunner.get_or_create(sim_id)
    state = runner.run_state.to_dict()
    # Merge Redis counters for cross-process accuracy
    state.update(get_sim_counters(sim_id))
    return success(state)


@bp.route('/<sim_id>/run-status/detail', methods=['GET'])
def run_status_detail(sim_id):
    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id)
    return success({
        **runner.run_state.to_dict(),
        'recent_actions': runner.get_actions(limit=20),
        'agent_stats': runner.get_agent_stats()
    })


@bp.route('/<sim_id>/actions', methods=['GET'])
def get_actions(sim_id):
    limit = int(request.args.get('limit', 50))
    offset = int(request.args.get('offset', 0))
    platform = request.args.get('platform')
    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id)
    return success({'actions': runner.get_actions(limit, offset, platform)})


@bp.route('/<sim_id>/timeline', methods=['GET'])
def get_timeline(sim_id):
    from app.services.simulation_runner import SimulationRunner
    return success(SimulationRunner.get_or_create(sim_id).get_timeline())


@bp.route('/<sim_id>/agent-stats', methods=['GET'])
def get_agent_stats(sim_id):
    from app.services.simulation_runner import SimulationRunner
    return success(SimulationRunner.get_or_create(sim_id).get_agent_stats())


@bp.route('/<sim_id>/posts', methods=['GET'])
def get_posts(sim_id):
    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id)
    posts = [a for a in runner.get_actions(200) if a.get('action_type') in ('post', 'create_post')]
    return success(posts)


@bp.route('/<sim_id>/comments', methods=['GET'])
def get_comments(sim_id):
    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id)
    comments = [a for a in runner.get_actions(200) if a.get('action_type') == 'comment']
    return success(comments)


# ── Interviews ───────────────────────────────────────────────────────────────

@bp.route('/interview', methods=['POST'])
def interview():
    data = request.json or {}
    from app.services.simulation_ipc import SimulationIPC
    result = SimulationIPC.interview_agent(
        data.get('simulation_id'), data.get('agent_id', 1), data.get('question', ''))
    if not result:
        return error('Agent not found', 404)
    return success(result)


@bp.route('/interview/batch', methods=['POST'])
def interview_batch():
    data = request.json or {}
    from app.services.simulation_ipc import SimulationIPC
    results = [SimulationIPC.interview_agent(
        data.get('simulation_id'), aid, data.get('question', ''))
        for aid in data.get('agent_ids', [])]
    return success({'results': [r for r in results if r]})


@bp.route('/interview/all', methods=['POST'])
def interview_all():
    data = request.json or {}
    if not data.get('simulation_id') or not data.get('question'):
        return error('simulation_id and question required')
    from app.services.simulation_ipc import SimulationIPC
    return success({'results': SimulationIPC.interview_all(
        data['simulation_id'], data['question'])})


@bp.route('/interview/history', methods=['POST'])
def interview_history():
    data = request.json or {}
    if not data.get('simulation_id'):
        return error('simulation_id required')
    from app.services.simulation_ipc import SimulationIPC
    return success(SimulationIPC.get_history(data['simulation_id']))


@bp.route('/env-status', methods=['POST'])
def env_status():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    from app.services.simulation_runner import SimulationRunner
    runner = SimulationRunner.get_or_create(sim_id) if sim_id else None
    status = runner.run_state.status if runner else 'unknown'
    return success({'status': status, 'available': status in ('idle', 'completed', 'stopped')})


@bp.route('/close-env', methods=['POST'])
def close_env():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if sim_id:
        from app.services.simulation_runner import SimulationRunner
        runner = SimulationRunner.get_or_create(sim_id)
        if runner.run_state.status == 'running':
            runner.stop()
    return success({'closed': True})
