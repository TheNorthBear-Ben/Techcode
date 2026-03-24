"""
Beemint.ai — Configuration
"""
import os
from pathlib import Path

# Load .env from project root
env_path = Path(__file__).parent.parent.parent / '.env'
if env_path.exists():
    from dotenv import load_dotenv
    load_dotenv(env_path)


class Config:
    # Flask
    SECRET_KEY = os.environ.get('SECRET_KEY', 'beemint-secret-hive-key')
    DEBUG = os.environ.get('DEBUG', 'false').lower() == 'true'
    JSON_AS_ASCII = False

    # LLM (Primary)
    LLM_API_KEY = os.environ.get('LLM_API_KEY', '')
    LLM_BASE_URL = os.environ.get('LLM_BASE_URL', 'https://dashscope.aliyuncs.com/compatible-mode/v1')
    LLM_MODEL_NAME = os.environ.get('LLM_MODEL_NAME', 'qwen-plus')

    # LLM (Boost — optional, for fast lightweight tasks)
    LLM_BOOST_API_KEY = os.environ.get('LLM_BOOST_API_KEY', '')
    LLM_BOOST_BASE_URL = os.environ.get('LLM_BOOST_BASE_URL', '')
    LLM_BOOST_MODEL_NAME = os.environ.get('LLM_BOOST_MODEL_NAME', '')

    # Memory Graph (Zep Cloud)
    ZEP_API_KEY = os.environ.get('ZEP_API_KEY', '')

    # File uploads
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'uploads')
    MAX_CONTENT_LENGTH = 50 * 1024 * 1024  # 50 MB
    ALLOWED_EXTENSIONS = {'pdf', 'md', 'txt', 'markdown'}

    # Text chunking
    CHUNK_SIZE = 500
    CHUNK_OVERLAP = 50

    # OASIS simulation
    SIMULATION_MAX_ROUNDS = 20
    TWITTER_ACTIONS = ['like', 'unlike', 'search_posts', 'create_post', 'repost',
                       'follow', 'unfollow', 'mute', 'unmute']
    REDDIT_ACTIONS = ['upvote', 'downvote', 'create_post', 'create_comment',
                      'search_posts', 'follow', 'unfollow']

    # Report agent
    REPORT_MAX_TOOL_CALLS = 5
    REPORT_REFLECTION_ROUNDS = 3
    REPORT_TEMPERATURE = 0.7

    # ── Scale Infrastructure ──────────────────────────────────────────────────
    # Redis — nur noch für Celery-Broker (kein Pub/Sub mehr nötig)
    REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/0')
    CELERY_BROKER_URL = os.environ.get('CELERY_BROKER_URL', REDIS_URL)
    CELERY_RESULT_BACKEND = os.environ.get('CELERY_RESULT_BACKEND', REDIS_URL)

    # ── Firebase ──────────────────────────────────────────────────────────────
    # Pfad zum Service-Account-JSON (von Firebase Console heruntergeladen)
    FIREBASE_CREDENTIALS_PATH = os.environ.get(
        'FIREBASE_CREDENTIALS_PATH',
        os.path.join(os.path.dirname(__file__), '..', 'firebase-credentials.json')
    )
    # Format: "<project-id>.appspot.com"
    FIREBASE_STORAGE_BUCKET = os.environ.get('FIREBASE_STORAGE_BUCKET', '')

    # Worker concurrency
    CELERY_WORKER_CONCURRENCY = int(os.environ.get('CELERY_WORKER_CONCURRENCY', 4))

    @classmethod
    def validate(cls) -> list:
        errors = []
        if not cls.LLM_API_KEY:
            errors.append('LLM_API_KEY is required (set in .env)')
        if not cls.ZEP_API_KEY:
            errors.append('ZEP_API_KEY is required (set in .env)')
        return errors
