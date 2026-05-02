"""
run.py — Development server entry point
Usage: python run.py
"""
import os
from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() == "true"
    print(f"\n🚀  TaskFlow running on http://localhost:{port}")
    print("   Press Ctrl+C to stop\n")
    app.run(host="0.0.0.0", port=port, debug=debug)