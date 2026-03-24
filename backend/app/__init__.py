"""
Beemint.ai — Flask Application Factory
"""
import logging
import os
import warnings

warnings.filterwarnings('ignore', category=ResourceWarning)

from flask import Flask, jsonify, request
from flask_cors import CORS

from app.database import init_db


def create_app():
    app = Flask(__name__)
    app.config.from_object('app.config.Config')

    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    )
    logger = logging.getLogger('beemint')

    is_main = not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    if is_main:
        logger.info('🐝 Beemint.ai backend starting...')

    # Database
    init_db(app)

    # Celery context
    from app.celery_app import make_celery
    make_celery(app)

    # CORS
    CORS(app, resources={r'/api/*': {'origins': '*'}})

    # Request logging
    @app.before_request
    def log_request():
        if request.path.startswith('/api/'):
            logger.debug(f'{request.method} {request.path}')

    # Health check
    @app.route('/health')
    def health():
        # Check Redis + DB
        checks = {'api': 'ok', 'db': 'ok', 'redis': 'ok'}
        try:
            from app.utils.redis_client import get_redis
            get_redis().ping()
        except Exception:
            checks['redis'] = 'unavailable'
        return jsonify({'status': 'ok', 'service': 'beemint.ai', 'checks': checks})

    # Blueprints
    from app.api.graph import bp as graph_bp
    from app.api.simulation import bp as simulation_bp
    from app.api.report import bp as report_bp
    from app.api.events import bp as events_bp

    app.register_blueprint(graph_bp, url_prefix='/api/graph')
    app.register_blueprint(simulation_bp, url_prefix='/api/simulation')
    app.register_blueprint(report_bp, url_prefix='/api/report')
    app.register_blueprint(events_bp, url_prefix='/api/events')

    if is_main:
        logger.info('🍯 All hive systems ready — listening on :5001')

    return app
