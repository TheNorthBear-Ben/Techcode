"""
Beemint.ai — Report API Routes
"""
from flask import Blueprint, request, jsonify, send_file
import io

from app.models.task import task_manager
from app.services.report_agent import ReportManager, generate_report_async
from app.utils.logger import get_logger

bp = Blueprint('report', __name__)
logger = get_logger('api.report')


def success(data=None, **kwargs):
    return jsonify({'success': True, 'data': data, **kwargs})


def error(msg, code=400):
    return jsonify({'success': False, 'error': str(msg)}), code


# ── Generation ───────────────────────────────────────────────────────────────

@bp.route('/generate', methods=['POST'])
def generate():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    from app.services.simulation_manager import SimulationManager
    sim = SimulationManager.get(sim_id)
    if not sim:
        return error('Simulation not found', 404)

    # Check if report already exists
    existing = ReportManager.find_by_simulation(sim_id)
    if existing and existing.status == 'completed':
        return success({'report_id': existing.id, 'status': 'completed', 'existing': True})

    # Create new report
    meta = ReportManager.create(sim_id, sim.requirement)
    task = task_manager.create_task('report_gen', {'report_id': meta.id})

    def progress_cb(pct, msg):
        task_manager.update_task(task.task_id, progress=pct, message=msg,
                                 status='processing' if pct < 100 else 'completed')

    graph_id = sim.graph_id
    generate_report_async(meta.id, sim_id, graph_id, sim.requirement, progress_cb)

    return success({'report_id': meta.id, 'task_id': task.task_id})


@bp.route('/generate/status', methods=['POST'])
def generate_status():
    data = request.json or {}
    task_id = data.get('task_id')
    sim_id = data.get('simulation_id')

    if task_id:
        task = task_manager.get_task(task_id)
        if task:
            return success(task.to_dict())

    if sim_id:
        meta = ReportManager.find_by_simulation(sim_id)
        if meta:
            return success({'status': meta.status, 'report_id': meta.id})

    return error('Not found', 404)


# ── Retrieval ────────────────────────────────────────────────────────────────

@bp.route('/<report_id>', methods=['GET'])
def get_report(report_id):
    meta = ReportManager.get(report_id)
    if not meta:
        return error('Report not found', 404)
    return success(meta.to_dict())


@bp.route('/by-simulation/<sim_id>', methods=['GET'])
def by_simulation(sim_id):
    meta = ReportManager.find_by_simulation(sim_id)
    if not meta:
        return error('No report for this simulation', 404)
    return success(meta.to_dict())


@bp.route('/list', methods=['GET'])
def list_reports():
    limit = int(request.args.get('limit', 20))
    offset = int(request.args.get('offset', 0))
    reports = ReportManager.list_all()
    return success(reports[offset:offset + limit])


@bp.route('/<report_id>/download', methods=['GET'])
def download_report(report_id):
    full = ReportManager.assemble_full_report(report_id)
    buf = io.BytesIO(full.encode('utf-8'))
    return send_file(buf, as_attachment=True,
                     download_name=f'beemint-report-{report_id}.md',
                     mimetype='text/markdown')


@bp.route('/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    ok = ReportManager.delete(report_id)
    return success({'deleted': ok})


# ── Interactive Chat ─────────────────────────────────────────────────────────

@bp.route('/chat', methods=['POST'])
def chat():
    data = request.json or {}
    report_id = data.get('report_id')
    message = data.get('message', '').strip()
    history = data.get('history', [])

    if not report_id or not message:
        return error('report_id and message required')

    meta = ReportManager.get(report_id)
    if not meta:
        return error('Report not found', 404)

    from app.services.simulation_manager import SimulationManager
    sim = SimulationManager.get(meta.simulation_id)
    graph_id = sim.graph_id if sim else ''

    from app.services.report_agent import ReportAgent
    agent = ReportAgent(report_id, meta.simulation_id, graph_id, meta.requirement)
    response = agent.chat(message, history)
    return success({'response': response})


# ── Progress & Sections ──────────────────────────────────────────────────────

@bp.route('/<report_id>/progress', methods=['GET'])
def get_progress(report_id):
    meta = ReportManager.get(report_id)
    if not meta:
        return error('Report not found', 404)
    sections = ReportManager.get_sections(report_id)
    total = len(meta.outline) or 5
    done = len(sections)
    progress = int((done / total) * 100) if total > 0 else 0
    if meta.status == 'completed':
        progress = 100
    current = sections[-1].get('title', '') if sections else ''
    return success({'progress': progress, 'current_section': current, 'status': meta.status})


@bp.route('/<report_id>/sections', methods=['GET'])
def get_sections(report_id):
    sections = ReportManager.get_sections(report_id)
    return success({'sections': sections})


@bp.route('/<report_id>/section/<int:index>', methods=['GET'])
def get_section(report_id, index):
    sec = ReportManager.get_section(report_id, index)
    if not sec:
        return error('Section not found', 404)
    return success(sec)


# ── Status Check ─────────────────────────────────────────────────────────────

@bp.route('/check/<sim_id>', methods=['GET'])
def check(sim_id):
    meta = ReportManager.find_by_simulation(sim_id)
    exists = meta is not None
    completed = exists and meta.status == 'completed'
    return success({
        'exists': exists,
        'completed': completed,
        'report_id': meta.id if meta else None,
        'interview_available': completed
    })


# ── Logs ─────────────────────────────────────────────────────────────────────

@bp.route('/<report_id>/agent-log', methods=['GET'])
def agent_log(report_id):
    return success(ReportManager.get_agent_log(report_id))


@bp.route('/<report_id>/agent-log/stream', methods=['GET'])
def agent_log_stream(report_id):
    return success(ReportManager.get_agent_log(report_id))


@bp.route('/<report_id>/console-log', methods=['GET'])
def console_log(report_id):
    return success({'log': ReportManager.get_console_log(report_id)})


@bp.route('/<report_id>/console-log/stream', methods=['GET'])
def console_log_stream(report_id):
    return success({'log': ReportManager.get_console_log(report_id)})


# ── Tool Debug ───────────────────────────────────────────────────────────────

@bp.route('/tools/search', methods=['POST'])
def tools_search():
    data = request.json or {}
    graph_id = data.get('graph_id', '')
    query = data.get('query', '')
    from app.services.zep_tools import ZepSearchTools
    tools = ZepSearchTools(graph_id)
    results = tools.search(query, limit=data.get('limit', 10))
    return success(results)


@bp.route('/tools/statistics', methods=['POST'])
def tools_statistics():
    data = request.json or {}
    graph_id = data.get('graph_id', '')
    from app.services.zep_tools import ZepSearchTools
    tools = ZepSearchTools(graph_id)
    stats = tools.get_statistics(data.get('entity_type'))
    return success(stats)
