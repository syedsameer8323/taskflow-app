"""
run.py — Entry point for local + Render deployment
"""

import os
from backend.app import create_app

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))

    # Render sets this automatically
    is_production = os.environ.get("RENDER", False)

    print(f"\n🚀 TaskFlow running on port {port}")
    print("   Press Ctrl+C to stop\n")

    app.run(
        host="0.0.0.0",
        port=port,
        debug=not is_production  # debug OFF in production
    )