"""
Beemint.ai — Report API Routes (Scale version)
"""
from flask import Blueprint, request, jsonify, send_file
import io

from app.database import db
from app.models.db_models import Report, Simulation
from app.services.report_agent import ReportManager
from app.utils.logger import get_logger

bp = Blueprint('report', __name__)
logger = get_logger('api.report')


def success(data=None, **kwargs):
    return jsonify({'success': True, 'data': data, **kwargs})


def error(msg, code=400):
    return jsonify({'success': False, 'error': str(msg)}), code


@bp.route('/generate', methods=['POST'])
def generate():
    data = request.json or {}
    sim_id = data.get('simulation_id')
    if not sim_id:
        return error('simulation_id required')

    sim = db.session.get(Simulation, sim_id)
    if not sim:
        return error('Simulation not found', 404)

    # Return existing completed report
    existing = Report.query.filter_by(simulation_id=sim_id, status='completed').first()
    if existing:
        return success({'report_id': existing.id, 'status': 'completed', 'existing': True})

    # Create DB record
    report = Report(simulation_id=sim_id, requirement=sim.requirement or '')
    db.session.add(report)
    db.session.commit()

    # Also create file-based meta for ReportAgent compatibility
    ReportManager.create(sim_id, sim.requirement or '')

    # Dispatch to Celery
    from app.tasks.report_tasks import generate_report
    task = generate_report.apply_async(args=[report.id], queue='report')

    report.gen_task_id = task.id
    db.session.commit()

    return success({
        'report_id': report.id,
        'task_id': task.id,
        'stream_url': f'/api/events/progress/{task.id}'
    })


@bp.route('/generate/status', methods=['POST'])
def generate_status():
    data = request.json or {}
    task_id = data.get('task_id')
    sim_id = data.get('simulation_id')

    if task_id:
        from app.utils.redis_client import get_progress
        progress = get_progress(task_id)
        if progress:
            return success(progress)

    if sim_id:
        report = Report.query.filter_by(simulation_id=sim_id).first()
        if report:
            return success({'status': report.status, 'report_id': report.id})
    return error('Not found', 404)


@bp.route('/<report_id>', methods=['GET'])
def get_report(report_id):
    report = db.session.get(Report, report_id)
    if not report:
        return error('Report not found', 404)
    return success(report.to_dict())


@bp.route('/by-simulation/<sim_id>', methods=['GET'])
def by_simulation(sim_id):
    report = Report.query.filter_by(simulation_id=sim_id).first()
    if not report:
        return error('No report for this simulation', 404)
    return success(report.to_dict())


@bp.route('/list', methods=['GET'])
def list_reports():
    limit = int(request.args.get('limit', 20))
    offset = int(request.args.get('offset', 0))
    reports = Report.query.order_by(Report.created_at.desc()).offset(offset).limit(limit).all()
    return success([r.to_dict() for r in reports])


@bp.route('/<report_id>/download', methods=['GET'])
def download_report(report_id):
    full = ReportManager.assemble_full_report(report_id)
    buf = io.BytesIO(full.encode('utf-8'))
    return send_file(buf, as_attachment=True,
                     download_name=f'beemint-report-{report_id}.md',
                     mimetype='text/markdown')


@bp.route('/<report_id>', methods=['DELETE'])
def delete_report(report_id):
    report = db.session.get(Report, report_id)
    if report:
        db.session.delete(report)
        db.session.commit()
    ReportManager.delete(report_id)
    return success({'deleted': True})


@bp.route('/chat', methods=['POST'])
def chat():
    data = request.json or {}
    report_id = data.get('report_id')
    message = data.get('message', '').strip()
    history = data.get('history', [])

    if not report_id or not message:
        return error('report_id and message required')

    report = db.session.get(Report, report_id)
    if not report:
        return error('Report not found', 404)

    sim = db.session.get(Simulation, report.simulation_id)
    graph_id = sim.graph_id if sim else ''

    from app.services.report_agent import ReportAgent
    agent = ReportAgent(report_id, report.simulation_id, graph_id, report.requirement)
    response = agent.chat(message, history)
    return success({'response': response})


@bp.route('/<report_id>/progress', methods=['GET'])
def get_progress(report_id):
    report = db.session.get(Report, report_id)
    if not report:
        return error('Report not found', 404)
    sections = ReportManager.get_sections(report_id)
    total = len(report.outline or []) or 5
    done = len(sections)
    pct = int((done / total) * 100) if total else 0
    if report.status == 'completed':
        pct = 100
    current = sections[-1].get('title', '') if sections else ''
    return success({'progress': pct, 'current_section': current, 'status': report.status})


@bp.route('/<report_id>/sections', methods=['GET'])
def get_sections(report_id):
    return success({'sections': ReportManager.get_sections(report_id)})


@bp.route('/<report_id>/section/<int:index>', methods=['GET'])
def get_section(report_id, index):
    sec = ReportManager.get_section(report_id, index)
    if not sec:
        return error('Section not found', 404)
    return success(sec)


@bp.route('/check/<sim_id>', methods=['GET'])
def check(sim_id):
    report = Report.query.filter_by(simulation_id=sim_id).first()
    exists = report is not None
    completed = exists and report.status == 'completed'
    return success({
        'exists': exists, 'completed': completed,
        'report_id': report.id if report else None,
        'interview_available': completed
    })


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


@bp.route('/tools/search', methods=['POST'])
def tools_search():
    data = request.json or {}
    from app.services.zep_tools import ZepSearchTools
    tools = ZepSearchTools(data.get('graph_id', ''))
    return success(tools.search(data.get('query', ''), limit=data.get('limit', 10)))


@bp.route('/tools/statistics', methods=['POST'])
def tools_statistics():
    data = request.json or {}
    from app.services.zep_tools import ZepSearchTools
    tools = ZepSearchTools(data.get('graph_id', ''))
    return success(tools.get_statistics(data.get('entity_type')))
