"""
app.py — Flask application factory
"""
import os
from flask import Flask, send_from_directory
from .extensions import db, jwt
from .routes.auth import auth_bp
from .routes.projects import projects_bp
from .routes.tasks import tasks_bp
from .routes.dashboard import dashboard_bp


def create_app(config=None):
    # Serve frontend from the frontend/ folder
    app = Flask(
        __name__,
        static_folder=os.path.join(os.path.dirname(__file__), "..", "frontend", "static"),
        static_url_path="/static",
    )

    # ── Configuration ────────────────────────────────────────────────
    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get("DATABASE_URL", "sqlite:///taskflow.db")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["JWT_SECRET_KEY"] = os.environ.get("JWT_SECRET_KEY", "jwt-secret-change-in-production")
    app.config["JWT_ACCESS_TOKEN_EXPIRES"] = 86400  # 24 hours

    if config:
        app.config.update(config)

    # ── Extensions ───────────────────────────────────────────────────
    db.init_app(app)
    jwt.init_app(app)

    # ── Blueprints ───────────────────────────────────────────────────
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(projects_bp, url_prefix="/api/projects")
    app.register_blueprint(tasks_bp, url_prefix="/api/tasks")
    app.register_blueprint(dashboard_bp, url_prefix="/api/dashboard")

    # ── Frontend catch-all ───────────────────────────────────────────
    @app.route("/", defaults={"path": ""})
    @app.route("/<path:path>")
    def serve_frontend(path):
        frontend_dir = os.path.join(os.path.dirname(__file__), "..", "frontend")
        return send_from_directory(frontend_dir, "index.html")

    # ── Create tables ────────────────────────────────────────────────
    with app.app_context():
        db.create_all()

    return app