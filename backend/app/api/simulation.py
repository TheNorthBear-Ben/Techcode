"""
Beemint.ai — Simulation API Routes
"""
from flask import Blueprint, request, jsonify

from app.models.task import task_manager
from app.services.simulation_manager import SimulationManager, SimulationStatus
from app.services.simulation_runner import SimulationRunner
from app.services.simulation_ipc import SimulationIPC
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
    """Get filtered entities from graph."""
    from app.services.zep_entity_reader import ZepEntityReader
    from app.models.project import ProjectManager
    # Try to find project for ontology
    projects = ProjectManager.list_projects()
    ontology = {}
    for p in projects:
        if p.graph_id == graph_id or f'beemint_{p.id}' == graph_id:
            ontology = p.ontology or {}
            break
    reader = ZepEntityReader()
    result = reader.get_filtered_entities(graph_id, ontology)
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
    graph_id = data.get('graph_id')
    if not project_id:
        return error('project_id required')

    from app.models.project import ProjectManager
    project = ProjectManager.get_project(project_id)
    if not project:
        return error('Project not found', 404)

    actual_graph_id = graph_id or project.graph_id or f'beemint_{project_id}'
    sim = SimulationManager.create(project_id, actual_graph_id, project.requirement or '')
    return success({'simulation_id': sim.id, 'status': sim.status})


@bp.route('/prepare', methods=['POST'])
def prepare_simulation():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    sim = SimulationManager.get(sim_id)
    if not sim:
        return error('Simulation not found', 404)

    from app.models.project import ProjectManager
    project = ProjectManager.get_project(sim.project_id)
    ontology = project.ontology if project else {}

    task = task_manager.create_task('sim_prepare', {'simulation_id': sim_id})

    def progress_cb(sid, pct, msg):
        task_manager.update_task(task.task_id, progress=pct, message=msg,
                                 status='processing' if pct < 100 else 'completed')

    SimulationManager.prepare_async(sim_id, ontology or {}, progress_cb)
    return success({'task_id': task.task_id, 'simulation_id': sim_id})


@bp.route('/prepare/status', methods=['POST'])
def prepare_status():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    task_id = data.get('task_id')
    if task_id:
        task = task_manager.get_task(task_id)
        if task:
            return success(task.to_dict())
    if sim_id:
        sim = SimulationManager.get(sim_id)
        if sim:
            return success({'status': sim.status, 'progress': 100 if sim.status == 'ready' else 50})
    return error('Not found', 404)


@bp.route('/<sim_id>', methods=['GET'])
def get_simulation(sim_id):
    sim = SimulationManager.get(sim_id)
    if not sim:
        return error('Simulation not found', 404)
    return success(sim.to_api_dict())


@bp.route('/list', methods=['GET'])
def list_simulations():
    return success([s.to_api_dict() for s in SimulationManager.list_all()])


@bp.route('/history', methods=['GET'])
def simulation_history():
    sims = SimulationManager.list_all()
    result = []
    for sim in sims:
        d = sim.to_api_dict()
        runner = SimulationRunner.get_or_create(sim.id)
        d['total_actions'] = runner.run_state.total_actions
        result.append(d)
    return success(result)


# ── Profiles ─────────────────────────────────────────────────────────────────

@bp.route('/<sim_id>/profiles', methods=['GET'])
def get_profiles(sim_id):
    platform = request.args.get('platform', 'reddit')
    profiles = SimulationManager.get_profiles(sim_id, platform)
    return success(profiles)


@bp.route('/<sim_id>/profiles/realtime', methods=['GET'])
def get_profiles_realtime(sim_id):
    """Get profiles as they are being generated."""
    from app.services.simulation_manager import _SIM_DIR
    import os, json
    data_dir = os.path.join(_SIM_DIR, sim_id)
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
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')
    sim = SimulationManager.get(sim_id)
    if not sim:
        return error('Simulation not found', 404)
    # Trigger prepare
    return prepare_simulation()


# ── Config ───────────────────────────────────────────────────────────────────

@bp.route('/<sim_id>/config', methods=['GET'])
def get_config(sim_id):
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
    from app.services.simulation_manager import _SIM_DIR
    import os
    path = os.path.join(_SIM_DIR, sim_id, 'sim_config.json')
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
    sim = SimulationManager.get(sim_id)
    if not sim:
        return error('Simulation not found', 404)

    runner = SimulationRunner.get_or_create(sim_id)
    ok = runner.start()
    if ok:
        SimulationManager.update(sim_id, status=SimulationStatus.RUNNING.value)
    return success({'started': ok, 'simulation_id': sim_id})


@bp.route('/stop', methods=['POST'])
def stop_simulation():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')
    runner = SimulationRunner.get_or_create(sim_id)
    runner.stop()
    SimulationManager.update(sim_id, status=SimulationStatus.STOPPED.value)
    return success({'stopped': True})


# ── Monitoring ───────────────────────────────────────────────────────────────

@bp.route('/<sim_id>/run-status', methods=['GET'])
def run_status(sim_id):
    runner = SimulationRunner.get_or_create(sim_id)
    return success(runner.run_state.to_dict())


@bp.route('/<sim_id>/run-status/detail', methods=['GET'])
def run_status_detail(sim_id):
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
    runner = SimulationRunner.get_or_create(sim_id)
    return success({'actions': runner.get_actions(limit, offset, platform), 'simulation_id': sim_id})


@bp.route('/<sim_id>/timeline', methods=['GET'])
def get_timeline(sim_id):
    runner = SimulationRunner.get_or_create(sim_id)
    return success(runner.get_timeline())


@bp.route('/<sim_id>/agent-stats', methods=['GET'])
def get_agent_stats(sim_id):
    runner = SimulationRunner.get_or_create(sim_id)
    return success(runner.get_agent_stats())


@bp.route('/<sim_id>/posts', methods=['GET'])
def get_posts(sim_id):
    runner = SimulationRunner.get_or_create(sim_id)
    posts = [a for a in runner.get_actions(limit=200) if a.get('action_type') in ('post', 'create_post')]
    return success(posts)


@bp.route('/<sim_id>/comments', methods=['GET'])
def get_comments(sim_id):
    runner = SimulationRunner.get_or_create(sim_id)
    comments = [a for a in runner.get_actions(limit=200) if a.get('action_type') == 'comment']
    return success(comments)


# ── Interview ────────────────────────────────────────────────────────────────

@bp.route('/interview', methods=['POST'])
def interview():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    agent_id = data.get('agent_id', 1)
    question = data.get('question', '')
    if not sim_id or not question:
        return error('simulation_id and question required')
    result = SimulationIPC.interview_agent(sim_id, agent_id, question)
    if not result:
        return error('Agent not found', 404)
    return success(result)


@bp.route('/interview/batch', methods=['POST'])
def interview_batch():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    agent_ids = data.get('agent_ids', [])
    question = data.get('question', '')
    results = [SimulationIPC.interview_agent(sim_id, aid, question) for aid in agent_ids]
    return success({'results': [r for r in results if r]})


@bp.route('/interview/all', methods=['POST'])
def interview_all():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    question = data.get('question', '')
    if not sim_id or not question:
        return error('simulation_id and question required')
    results = SimulationIPC.interview_all(sim_id, question)
    return success({'results': results})


@bp.route('/interview/history', methods=['POST'])
def interview_history():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')
    return success(SimulationIPC.get_history(sim_id))


@bp.route('/env-status', methods=['POST'])
def env_status():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    runner = SimulationRunner.get_or_create(sim_id) if sim_id else None
    status = runner.run_state.status if runner else 'unknown'
    return success({'status': status, 'available': status in ('idle', 'completed', 'stopped')})


@bp.route('/close-env', methods=['POST'])
def close_env():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if sim_id:
        runner = SimulationRunner.get_or_create(sim_id)
        if runner.run_state.status == 'running':
            runner.stop()
    return success({'closed': True})
