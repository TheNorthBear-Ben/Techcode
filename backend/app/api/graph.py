"""
Beemint.ai — Graph API Routes (Scale version: dispatches Celery tasks)
"""
import os
from flask import Blueprint, request, jsonify

from app.config import Config
from app.database import db
from app.models.db_models import Project
from app.utils.logger import get_logger

bp = Blueprint('graph', __name__)
logger = get_logger('api.graph')


def success(data=None, **kwargs):
    return jsonify({'success': True, 'data': data, **kwargs})


def error(msg, code=400):
    return jsonify({'success': False, 'error': str(msg)}), code


# ── Ontology + Graph Build ───────────────────────────────────────────────────

@bp.route('/ontology/generate', methods=['POST'])
def generate_ontology():
    if 'files' not in request.files:
        return error('No files uploaded')
    requirement = request.form.get('requirement', '').strip()
    if not requirement:
        return error('Simulation requirement is required')

    files = request.files.getlist('files')
    if not files:
        return error('No files provided')

    # Create project in DB
    project = Project(
        name=f'Project — {files[0].filename}',
        requirement=requirement,
        status='extracting',
        file_meta=[]
    )
    db.session.add(project)
    db.session.commit()

    # Save uploaded files
    project_dir = os.path.join(Config.UPLOAD_FOLDER, project.id)
    os.makedirs(project_dir, exist_ok=True)
    file_paths = []
    file_meta = []

    for f in files:
        import uuid
        safe_name = f'{uuid.uuid4().hex[:8]}_{f.filename}'
        dest = os.path.join(project_dir, safe_name)
        f.save(dest)
        file_paths.append(dest)
        file_meta.append({'filename': safe_name, 'original': f.filename,
                          'path': dest, 'size': os.path.getsize(dest)})

    project.file_meta = file_meta
    db.session.commit()

    # Dispatch to Celery worker — returns immediately
    from app.tasks.graph_tasks import run_ontology_and_build
    task = run_ontology_and_build.apply_async(
        args=[project.id, file_paths, requirement],
        queue='graph'
    )

    project.build_task_id = task.id
    db.session.commit()

    logger.info(f'Graph task dispatched: project={project.id} task={task.id}')
    return success({
        'project_id': project.id,
        'task_id': task.id,
        'stream_url': f'/api/events/progress/{task.id}'  # SSE endpoint
    })


@bp.route('/build', methods=['POST'])
def build_graph():
    data = request.json or {}
    project_id = data.get('project_id')
    if not project_id:
        return error('project_id required')

    project = db.session.get(Project, project_id)
    if not project:
        return error('Project not found', 404)
    if not project.ontology:
        return error('Ontology not yet generated')

    text_path = os.path.join(Config.UPLOAD_FOLDER, project_id, 'extracted_text.txt')
    if not os.path.exists(text_path):
        return error('Extracted text not found')

    from app.tasks.graph_tasks import run_ontology_and_build
    file_paths = [info['path'] for info in (project.file_meta or [])]
    task = run_ontology_and_build.apply_async(
        args=[project_id, file_paths, project.requirement],
        queue='graph'
    )
    project.build_task_id = task.id
    db.session.commit()
    return success({'task_id': task.id, 'stream_url': f'/api/events/progress/{task.id}'})


# ── Task Status ──────────────────────────────────────────────────────────────

@bp.route('/task/<task_id>', methods=['GET'])
def get_task(task_id):
    from app.utils.redis_client import get_progress
    progress = get_progress(task_id)
    if progress:
        return success(progress)
    # Fallback: query Celery
    from app.celery_app import celery
    result = celery.AsyncResult(task_id)
    return success({
        'task_id': task_id,
        'status': result.status.lower(),
        'progress': 100 if result.successful() else 0
    })


# ── Projects ─────────────────────────────────────────────────────────────────

@bp.route('/project/<project_id>', methods=['GET'])
def get_project(project_id):
    p = db.session.get(Project, project_id)
    if not p:
        return error('Project not found', 404)
    return success(p.to_dict())


@bp.route('/projects', methods=['GET'])
def list_projects():
    projects = Project.query.order_by(Project.created_at.desc()).all()
    return success([p.to_dict() for p in projects])


@bp.route('/project/<project_id>', methods=['DELETE'])
def delete_project(project_id):
    p = db.session.get(Project, project_id)
    if p:
        import shutil
        project_dir = os.path.join(Config.UPLOAD_FOLDER, project_id)
        if os.path.exists(project_dir):
            shutil.rmtree(project_dir)
        db.session.delete(p)
        db.session.commit()
    return success({'deleted': True})


# ── Graph Data ───────────────────────────────────────────────────────────────

@bp.route('/data/<graph_id>', methods=['GET'])
def get_graph_data(graph_id):
    from app.utils.redis_client import cache_get, cache_set
    cached = cache_get(f'graph:{graph_id}')
    if cached:
        return success(cached)

    try:
        import asyncio
        from app.services.graph_builder import GraphBuilderService
        builder = GraphBuilderService()
        loop = asyncio.new_event_loop()
        data = loop.run_until_complete(builder.get_graph_data(graph_id))
        loop.close()
        cache_set(f'graph:{graph_id}', data, ttl=300)  # Cache 5min
        return success(data)
    except Exception as e:
        return error(str(e))
