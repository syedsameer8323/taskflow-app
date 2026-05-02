"""
routes/auth.py — Authentication endpoints
  POST /api/auth/login
  POST /api/auth/signup
  GET  /api/auth/me
  GET  /api/auth/users   (admin only)
"""
from flask import Blueprint, request
from flask_jwt_extended import create_access_token
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import User
from ..helpers import success, error, login_required, admin_required, get_current_user

auth_bp = Blueprint("auth", __name__)

VALID_ROLES = {"admin", "member"}


@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""

    if not email or not password:
        return error("Email and password are required", 400)

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return error("Invalid email or password", 401)

    token = create_access_token(identity=str(user.id))
    return success({
        "access_token": token,
        "user": user.to_dict(),
    }, "Login successful")


@auth_bp.route("/signup", methods=["POST"])
def signup():
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or "member").strip().lower()

    # Validation
    if not name:
        return error("Name is required", 400)
    if not email or "@" not in email:
        return error("A valid email is required", 400)
    if len(password) < 6:
        return error("Password must be at least 6 characters", 400)
    if role not in VALID_ROLES:
        return error(f"Role must be one of: {', '.join(VALID_ROLES)}", 400)

    if User.query.filter_by(email=email).first():
        return error("An account with this email already exists", 409)

    user = User(name=name, email=email, role=role)
    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error("An account with this email already exists", 409)
    except Exception as e:
        db.session.rollback()
        return error("Failed to create account. Please try again.", 500)

    token = create_access_token(identity=str(user.id))
    return success({
        "access_token": token,
        "user": user.to_dict(),
    }, "Account created successfully", 201)


@auth_bp.route("/me", methods=["GET"])
@login_required
def me():
    user = get_current_user()
    return success(user.to_dict())


@auth_bp.route("/users", methods=["GET"])
@login_required
def list_users():
    """All authenticated users can see the user list (needed for task assignment)."""
    users = User.query.order_by(User.name).all()
    return success([u.to_dict() for u in users])