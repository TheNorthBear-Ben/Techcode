"""
Beemint.ai — SQLAlchemy ORM Models
Replaces JSON file storage with a proper database.
"""
import time
import uuid
from app.database import db


def _gen_id():
    return str(uuid.uuid4())[:12]


class Project(db.Model):
    __tablename__ = 'projects'

    id           = db.Column(db.String(32), primary_key=True, default=_gen_id)
    name         = db.Column(db.String(255), nullable=False)
    requirement  = db.Column(db.Text, default='')
    status       = db.Column(db.String(32), default='created')
    created_at   = db.Column(db.Float, default=time.time)
    updated_at   = db.Column(db.Float, default=time.time, onupdate=time.time)
    ontology     = db.Column(db.JSON, nullable=True)
    graph_id     = db.Column(db.String(128), nullable=True)
    build_task_id= db.Column(db.String(64), nullable=True)
    file_meta    = db.Column(db.JSON, default=list)   # [{filename, path, size}]
    error        = db.Column(db.Text, nullable=True)

    simulations  = db.relationship('Simulation', backref='project', lazy=True)

    def to_dict(self):
        return {
            'id': self.id, 'name': self.name, 'requirement': self.requirement,
            'status': self.status, 'created_at': self.created_at,
            'updated_at': self.updated_at, 'ontology': self.ontology,
            'graph_id': self.graph_id, 'build_task_id': self.build_task_id,
            'files': self.file_meta or [], 'error': self.error
        }


class Simulation(db.Model):
    __tablename__ = 'simulations'

    id            = db.Column(db.String(32), primary_key=True, default=_gen_id)
    project_id    = db.Column(db.String(32), db.ForeignKey('projects.id'), nullable=False)
    graph_id      = db.Column(db.String(128), nullable=False)
    requirement   = db.Column(db.Text, default='')
    status        = db.Column(db.String(32), default='created')
    created_at    = db.Column(db.Float, default=time.time)
    updated_at    = db.Column(db.Float, default=time.time, onupdate=time.time)
    profile_count = db.Column(db.Integer, default=0)
    twitter_ready = db.Column(db.Boolean, default=False)
    reddit_ready  = db.Column(db.Boolean, default=False)
    config_ready  = db.Column(db.Boolean, default=False)
    prepare_task_id = db.Column(db.String(64), nullable=True)
    run_task_id   = db.Column(db.String(64), nullable=True)
    error         = db.Column(db.Text, nullable=True)

    reports       = db.relationship('Report', backref='simulation', lazy=True)

    def to_dict(self):
        return {
            'id': self.id, 'project_id': self.project_id, 'graph_id': self.graph_id,
            'requirement': self.requirement, 'status': self.status,
            'created_at': self.created_at, 'updated_at': self.updated_at,
            'profile_count': self.profile_count, 'twitter_ready': self.twitter_ready,
            'reddit_ready': self.reddit_ready, 'config_ready': self.config_ready,
            'prepare_task_id': self.prepare_task_id, 'error': self.error
        }


class Report(db.Model):
    __tablename__ = 'reports'

    id            = db.Column(db.String(32), primary_key=True, default=_gen_id)
    simulation_id = db.Column(db.String(32), db.ForeignKey('simulations.id'), nullable=False)
    requirement   = db.Column(db.Text, default='')
    status        = db.Column(db.String(32), default='pending')
    created_at    = db.Column(db.Float, default=time.time)
    updated_at    = db.Column(db.Float, default=time.time, onupdate=time.time)
    outline       = db.Column(db.JSON, default=list)
    section_count = db.Column(db.Integer, default=0)
    gen_task_id   = db.Column(db.String(64), nullable=True)
    error         = db.Column(db.Text, nullable=True)

    def to_dict(self):
        return {
            'id': self.id, 'simulation_id': self.simulation_id,
            'requirement': self.requirement, 'status': self.status,
            'created_at': self.created_at, 'updated_at': self.updated_at,
            'outline': self.outline, 'section_count': self.section_count,
            'gen_task_id': self.gen_task_id, 'error': self.error
        }


class JobEvent(db.Model):
    """Persistent event log for SSE replay."""
    __tablename__ = 'job_events'

    id         = db.Column(db.Integer, primary_key=True, autoincrement=True)
    job_id     = db.Column(db.String(64), nullable=False, index=True)
    event_type = db.Column(db.String(64), nullable=False)
    data       = db.Column(db.JSON, nullable=True)
    created_at = db.Column(db.Float, default=time.time, index=True)
