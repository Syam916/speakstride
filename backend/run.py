"""
Entry point to run the Flask development server.
Usage: python -m backend.run
Or from backend/: python run.py
"""
import os
import sys

# Ensure backend parent is on path when running as module
_backend_dir = os.path.dirname(os.path.abspath(__file__))
_root = os.path.dirname(_backend_dir)
if _root not in sys.path:
    sys.path.insert(0, _root)

from backend.app import create_app

app = create_app(config_name=os.environ.get("FLASK_ENV", "development"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=app.config["DEBUG"])
