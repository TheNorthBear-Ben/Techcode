"""
Beemint.ai — Firebase Admin SDK
Singleton — wird einmal initialisiert, dann überall genutzt.
"""
import os
import firebase_admin
from firebase_admin import credentials, firestore, storage
from app.config import Config

_app = None


def get_firebase_app():
    global _app
    if _app:
        return _app

    cred_path = os.environ.get('FIREBASE_CREDENTIALS_PATH',
                               os.path.join(os.path.dirname(__file__), '..', '..', 'firebase-credentials.json'))
    cred = credentials.Certificate(cred_path)
    _app = firebase_admin.initialize_app(cred, {
        'storageBucket': Config.FIREBASE_STORAGE_BUCKET
    })
    return _app


def get_db():
    """Firestore client (ersetzt SQLAlchemy)."""
    get_firebase_app()
    return firestore.client()


def get_bucket():
    """Firebase Storage bucket."""
    get_firebase_app()
    return storage.bucket()
