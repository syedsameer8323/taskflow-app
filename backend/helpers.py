"""
helpers.py — Shared utilities: response builders, decorators, validators
"""
import json
from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from .models import User


def success(data=None, message="OK", status=200):
    """Uniform success envelope."""
    return jsonify({"success": True, "message": message, "data": data}), status


def error(message="An error occurred", status=400, details=None):
    """Uniform error envelope."""
    payload = {"success": False, "error": message}
    if details:
        payload["details"] = details
    return jsonify(payload), status


def get_current_user():
    """Return the User object for the current JWT identity."""
    user_id = get_jwt_identity()
    if user_id is None:
        return None
    return User.query.get(user_id)


def admin_required(fn):
    """Decorator: JWT required + role must be 'admin'."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception:
            return error("Missing or invalid token", 401)
        user = get_current_user()
        if not user:
            return error("User not found", 401)
        if user.role != "admin":
            return error("Admin access required", 403)
        return fn(*args, **kwargs)
    return wrapper


def login_required(fn):
    """Decorator: JWT required (any role)."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
        except Exception:
            return error("Missing or invalid token", 401)
        user = get_current_user()
        if not user:
            return error("User not found", 401)
        return fn(*args, **kwargs)
    return wrapper


def log_activity(db, action, user_id, detail_dict=None, task_id=None, project_id=None):
    """Create an ActivityLog entry (swallows exceptions to never break main flow)."""
    try:
        from .models import ActivityLog
        log = ActivityLog(
            user_id=user_id,
            action=action,
            detail=json.dumps(detail_dict or {}),
            task_id=task_id,
            project_id=project_id,
        )
        db.session.add(log)
        # Caller is responsible for db.session.commit()
    except Exception:
        pass  # Logging must never break the main request