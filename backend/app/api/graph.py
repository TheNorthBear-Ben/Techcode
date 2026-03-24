"""
Beemint.ai — Graph API Routes
"""
import os
import threading
from flask import Blueprint, request, jsonify

from app.config import Config
from app.models.project import ProjectManager, ProjectStatus
from app.models.task import task_manager, TaskStatus
from app.utils.file_parser import FileParser
from app.utils.logger import get_logger

bp = Blueprint('graph', __name__)
logger = get_logger('api.graph')


def success(data=None, **kwargs):
    return jsonify({'success': True, 'data': data, **kwargs})


def error(msg, code=400):
    return jsonify({'success': False, 'error': str(msg)}), code


# ── Ontology Generation ──────────────────────────────────────────────────────

@bp.route('/ontology/generate', methods=['POST'])
def generate_ontology():
    """Accept file uploads + requirement, extract text, generate ontology."""
    if 'files' not in request.files:
        return error('No files uploaded')
    requirement = request.form.get('requirement', '').strip()
    if not requirement:
        return error('Simulation requirement is required')

    files = request.files.getlist('files')
    if not files:
        return error('No files provided')

    # Create project
    project = ProjectManager.create_project(
        name=f'Project {len(files)} docs',
        requirement=requirement
    )

    def run_async():
        try:
            # Save files
            saved_files = []
            for f in files:
                info = ProjectManager.save_file_to_project(project.id, f)
                saved_files.append(info)
            project.files = saved_files
            project.status = ProjectStatus.EXTRACTING.value
            ProjectManager.save_project(project)

            # Extract text
            texts = []
            for info in saved_files:
                try:
                    text = FileParser.extract_text(info['path'])
                    texts.append(text)
                except Exception as e:
                    logger.warning(f'Extract failed for {info["original"]}: {e}')

            combined = '\n\n---\n\n'.join(texts)
            ProjectManager.save_extracted_text(project.id, combined)

            # Generate ontology
            from app.services.ontology_generator import OntologyGenerator
            gen = OntologyGenerator()
            ontology = gen.generate(texts, requirement)
            project.ontology = ontology
            project.status = ProjectStatus.ONTOLOGY_READY.value
            ProjectManager.save_project(project)
            logger.info(f'Ontology ready for project {project.id}')

            # Auto-start graph build
            _start_graph_build(project.id)

        except Exception as e:
            logger.error(f'Ontology generation failed: {e}')
            project.status = ProjectStatus.FAILED.value
            project.errors.append(str(e))
            ProjectManager.save_project(project)

    thread = threading.Thread(target=run_async, daemon=True)
    thread.start()

    return success({'project_id': project.id, 'status': 'processing'})


def _start_graph_build(project_id: str):
    project = ProjectManager.get_project(project_id)
    if not project or not project.ontology:
        return

    text = ProjectManager.get_extracted_text(project_id) or ''
    task = task_manager.create_task('graph_build', {'project_id': project_id})
    project.build_task_id = task.task_id
    project.status = ProjectStatus.BUILDING.value
    ProjectManager.save_project(project)

    from app.services.graph_builder import GraphBuilderService
    builder = GraphBuilderService()
    builder.build_graph_async(
        project_id=project_id,
        graph_id=f'beemint_{project_id}',
        text=text,
        ontology=project.ontology,
        task_id=task.task_id,
        progress_callback=lambda pct, msg: _on_build_progress(project_id, pct, msg)
    )


def _on_build_progress(project_id: str, pct: float, msg: str):
    if pct >= 100:
        project = ProjectManager.get_project(project_id)
        if project:
            project.status = ProjectStatus.READY.value
            ProjectManager.save_project(project)


# ── Graph Build ──────────────────────────────────────────────────────────────

@bp.route('/build', methods=['POST'])
def build_graph():
    data = request.json or {}
    project_id = data.get('project_id')
    if not project_id:
        return error('project_id required')

    project = ProjectManager.get_project(project_id)
    if not project:
        return error('Project not found', 404)
    if not project.ontology:
        return error('Ontology not yet generated')

    task = task_manager.create_task('graph_build', {'project_id': project_id})
    project.build_task_id = task.task_id
    project.status = ProjectStatus.BUILDING.value
    ProjectManager.save_project(project)

    text = ProjectManager.get_extracted_text(project_id) or ''
    from app.services.graph_builder import GraphBuilderService
    builder = GraphBuilderService()
    builder.build_graph_async(project_id, f'beemint_{project_id}', text,
                               project.ontology, task.task_id,
                               lambda pct, msg: _on_build_progress(project_id, pct, msg))

    return success({'task_id': task.task_id})


# ── Task Status ──────────────────────────────────────────────────────────────

@bp.route('/task/<task_id>', methods=['GET'])
def get_task(task_id):
    task = task_manager.get_task(task_id)
    if not task:
        return error('Task not found', 404)
    return success(task.to_dict())


@bp.route('/tasks', methods=['GET'])
def list_tasks():
    return success([t.to_dict() for t in task_manager.list_tasks()])


# ── Project ──────────────────────────────────────────────────────────────────

@bp.route('/project/<project_id>', methods=['GET'])
def get_project(project_id):
    project = ProjectManager.get_project(project_id)
    if not project:
        return error('Project not found', 404)
    return success(project.to_dict())


@bp.route('/projects', methods=['GET'])
def list_projects():
    return success([p.to_dict() for p in ProjectManager.list_projects()])


@bp.route('/project/<project_id>', methods=['DELETE'])
def delete_project(project_id):
    ok = ProjectManager.delete_project(project_id)
    return success({'deleted': ok})


# ── Graph Data ───────────────────────────────────────────────────────────────

@bp.route('/data/<graph_id>', methods=['GET'])
def get_graph_data(graph_id):
    try:
        import asyncio
        from app.services.graph_builder import GraphBuilderService
        builder = GraphBuilderService()
        loop = asyncio.new_event_loop()
        data = loop.run_until_complete(builder.get_graph_data(graph_id))
        loop.close()
        return success(data)
    except Exception as e:
        return error(str(e))
