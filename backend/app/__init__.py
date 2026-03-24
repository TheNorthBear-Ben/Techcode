"""
Beemint.ai — Flask Application Factory
"""
import logging
import os
import warnings

# Suppress noisy third-party warnings
warnings.filterwarnings('ignore', category=ResourceWarning)

from flask import Flask, jsonify, request
from flask_cors import CORS


def create_app():
    app = Flask(__name__)
    app.config.from_object('app.config.Config')

    # Ensure upload directory exists
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # Logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(name)s] %(levelname)s: %(message)s'
    )
    logger = logging.getLogger('beemint')

    # Check if this is the main process (avoid duplicate messages in debug mode)
    is_main_process = not app.debug or os.environ.get('WERKZEUG_RUN_MAIN') == 'true'
    if is_main_process:
        logger.info('🐝 Beemint.ai backend starting...')

    # CORS for API routes
    CORS(app, resources={r'/api/*': {'origins': '*'}})

    # Request/response logging
    @app.before_request
    def log_request():
        if request.path.startswith('/api/'):
            logger.debug(f'{request.method} {request.path}')

    # Health check
    @app.route('/health')
    def health():
        return jsonify({'status': 'ok', 'service': 'beemint.ai', 'version': '0.1.0'})

    # Register blueprints
    from app.api.graph import bp as graph_bp
    from app.api.simulation import bp as simulation_bp
    from app.api.report import bp as report_bp

    app.register_blueprint(graph_bp, url_prefix='/api/graph')
    app.register_blueprint(simulation_bp, url_prefix='/api/simulation')
    app.register_blueprint(report_bp, url_prefix='/api/report')

    # Cleanup on shutdown
    try:
        from app.services.simulation_runner import SimulationRunner
        import atexit
        atexit.register(SimulationRunner.cleanup_all)
    except Exception:
        pass

    if is_main_process:
        logger.info('🍯 All hive systems ready — listening on :5001')

    return app
