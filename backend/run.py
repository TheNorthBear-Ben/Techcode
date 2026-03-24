"""
Beemint.ai — Backend Entry Point
"""
import sys
import os

# Fix Windows encoding issues
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import Config
from app import create_app


def main():
    errors = Config.validate()
    if errors:
        print("❌ Beemint.ai configuration errors:")
        for err in errors:
            print(f"  · {err}")
        print("\nPlease copy .env.example → .env and fill in your API keys.")
        sys.exit(1)

    print("🐝 Starting Beemint.ai backend...")
    app = create_app()
    app.run(
        host='0.0.0.0',
        port=5001,
        debug=Config.DEBUG,
        threaded=True,
        use_reloader=Config.DEBUG
    )


if __name__ == '__main__':
    main()
