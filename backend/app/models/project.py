"""
Beemint.ai — Project Model & Manager
"""
import json
import os
import uuid
import time
from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Optional, List, Dict, Any

from app.config import Config


class ProjectStatus(Enum):
    CREATED = 'created'
    EXTRACTING = 'extracting'
    ONTOLOGY_READY = 'ontology_ready'
    BUILDING = 'building'
    READY = 'ready'
    FAILED = 'failed'


@dataclass
class Project:
    id: str
    name: str
    status: str = ProjectStatus.CREATED.value
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)

    # Files
    files: List[Dict[str, Any]] = field(default_factory=list)

    # Ontology (GraphRAG schema)
    ontology: Optional[Dict] = None
    ontology_task_id: Optional[str] = None

    # Graph
    graph_id: Optional[str] = None
    build_task_id: Optional[str] = None

    # Simulation requirement
    requirement: str = ''

    # Chunking config
    chunk_size: int = field(default=Config.CHUNK_SIZE)
    chunk_overlap: int = field(default=Config.CHUNK_OVERLAP)

    # Error tracking
    errors: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict:
        return asdict(self)


class ProjectManager:
    @classmethod
    def _project_dir(cls, project_id: str) -> str:
        path = os.path.join(Config.UPLOAD_FOLDER, project_id)
        os.makedirs(path, exist_ok=True)
        return path

    @classmethod
    def _meta_path(cls, project_id: str) -> str:
        return os.path.join(cls._project_dir(project_id), 'project.json')

    @classmethod
    def create_project(cls, name: str, requirement: str = '') -> Project:
        project_id = str(uuid.uuid4())[:12]
        project = Project(id=project_id, name=name, requirement=requirement)
        cls._project_dir(project_id)
        cls.save_project(project)
        return project

    @classmethod
    def save_project(cls, project: Project) -> None:
        project.updated_at = time.time()
        with open(cls._meta_path(project.id), 'w', encoding='utf-8') as f:
            json.dump(project.to_dict(), f, ensure_ascii=False, indent=2)

    @classmethod
    def get_project(cls, project_id: str) -> Optional[Project]:
        path = cls._meta_path(project_id)
        if not os.path.exists(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return Project(**data)

    @classmethod
    def list_projects(cls) -> List[Project]:
        projects = []
        if not os.path.exists(Config.UPLOAD_FOLDER):
            return projects
        for name in os.listdir(Config.UPLOAD_FOLDER):
            p = cls.get_project(name)
            if p:
                projects.append(p)
        return sorted(projects, key=lambda p: p.created_at, reverse=True)

    @classmethod
    def delete_project(cls, project_id: str) -> bool:
        import shutil
        path = cls._project_dir(project_id)
        if os.path.exists(path):
            shutil.rmtree(path)
            return True
        return False

    @classmethod
    def save_file_to_project(cls, project_id: str, file) -> Dict:
        safe_name = f"{uuid.uuid4().hex[:8]}_{file.filename}"
        dest = os.path.join(cls._project_dir(project_id), safe_name)
        file.save(dest)
        return {'filename': safe_name, 'original': file.filename, 'path': dest, 'size': os.path.getsize(dest)}

    @classmethod
    def save_extracted_text(cls, project_id: str, text: str) -> None:
        path = os.path.join(cls._project_dir(project_id), 'extracted_text.txt')
        with open(path, 'w', encoding='utf-8') as f:
            f.write(text)

    @classmethod
    def get_extracted_text(cls, project_id: str) -> Optional[str]:
        path = os.path.join(cls._project_dir(project_id), 'extracted_text.txt')
        if not os.path.exists(path):
            return None
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()
