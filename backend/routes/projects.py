"""
routes/projects.py — Project CRUD + member management
  GET    /api/projects
  POST   /api/projects               (admin)
  GET    /api/projects/<id>
  PUT    /api/projects/<id>          (admin)
  DELETE /api/projects/<id>          (admin)
  GET    /api/projects/<id>/members
  POST   /api/projects/<id>/members  (admin)
  DELETE /api/projects/<id>/members/<uid> (admin)
"""
import json
from flask import Blueprint, request
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models import Project, ProjectMember, User, ActivityLog
from ..helpers import (
    success, error,
    login_required, admin_required,
    get_current_user, log_activity,
)

projects_bp = Blueprint("projects", __name__)


def _get_project_or_404(project_id):
    project = Project.query.get(project_id)
    if not project:
        return None, error("Project not found", 404)
    return project, None


def _user_is_member(project, user_id):
    return project.members.filter_by(user_id=user_id).first() is not None


# ── List / Create ───────────────────────────────────────────────────

@projects_bp.route("", methods=["GET"])
@login_required
def list_projects():
    user = get_current_user()
    if user.role == "admin":
        projects = Project.query.order_by(Project.created_at.desc()).all()
    else:
        member_rows = ProjectMember.query.filter_by(user_id=user.id).all()
        project_ids = [m.project_id for m in member_rows]
        projects = Project.query.filter(Project.id.in_(project_ids)).order_by(Project.created_at.desc()).all()

    return success([p.to_dict(include_stats=True) for p in projects])


@projects_bp.route("", methods=["POST"])
@admin_required
def create_project():
    user = get_current_user()
    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = (data.get("description") or "").strip()

    if not name:
        return error("Project name is required", 400)
    if len(name) > 200:
        return error("Project name must be 200 characters or less", 400)

    project = Project(name=name, description=description, owner_id=user.id)

    try:
        db.session.add(project)
        db.session.flush()  # get project.id

        # Auto-add the creator as a member
        member = ProjectMember(project_id=project.id, user_id=user.id)
        db.session.add(member)

        log_activity(db, "project_created", user.id,
                     {"project_name": name}, project_id=project.id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to create project. Please try again.", 500)

    return success(project.to_dict(include_stats=True), "Project created", 201)


# ── Get / Update / Delete ────────────────────────────────────────────

@projects_bp.route("/<int:project_id>", methods=["GET"])
@login_required
def get_project(project_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    if user.role != "admin" and not _user_is_member(project, user.id):
        return error("Access denied", 403)

    return success(project.to_dict(include_stats=True))


@projects_bp.route("/<int:project_id>", methods=["PUT"])
@admin_required
def update_project(project_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    data = request.get_json(silent=True) or {}
    name = (data.get("name") or "").strip()
    description = data.get("description", project.description)
    status = data.get("status", project.status)

    if not name:
        return error("Project name is required", 400)
    if len(name) > 200:
        return error("Project name must be 200 characters or less", 400)
    if status not in ("active", "archived"):
        return error("Status must be 'active' or 'archived'", 400)

    project.name = name
    project.description = description or ""
    project.status = status

    try:
        log_activity(db, "project_updated", user.id,
                     {"project_name": name}, project_id=project.id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to update project. Please try again.", 500)

    return success(project.to_dict(include_stats=True), "Project updated")


@projects_bp.route("/<int:project_id>", methods=["DELETE"])
@admin_required
def delete_project(project_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    project_name = project.name
    try:
        # ActivityLog rows for this project are cascade-deleted by ORM
        db.session.delete(project)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to delete project. Please try again.", 500)

    return success({"id": project_id}, f'Project "{project_name}" deleted')


# ── Members ──────────────────────────────────────────────────────────

@projects_bp.route("/<int:project_id>/members", methods=["GET"])
@login_required
def list_members(project_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    if user.role != "admin" and not _user_is_member(project, user.id):
        return error("Access denied", 403)

    members = project.members.all()
    return success([m.to_dict() for m in members])


@projects_bp.route("/<int:project_id>/members", methods=["POST"])
@admin_required
def add_member(project_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    data = request.get_json(silent=True) or {}
    user_id = data.get("user_id")
    if not user_id:
        return error("user_id is required", 400)

    target_user = User.query.get(user_id)
    if not target_user:
        return error("User not found", 404)

    if _user_is_member(project, user_id):
        return error("User is already a member of this project", 409)

    member = ProjectMember(project_id=project_id, user_id=user_id)
    try:
        db.session.add(member)
        log_activity(db, "member_added", user.id,
                     {"added_user": target_user.name}, project_id=project_id)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return error("User is already a member of this project", 409)
    except Exception:
        db.session.rollback()
        return error("Failed to add member. Please try again.", 500)

    return success(member.to_dict(), "Member added", 201)


@projects_bp.route("/<int:project_id>/members/<int:user_id>", methods=["DELETE"])
@admin_required
def remove_member(project_id, user_id):
    user = get_current_user()
    project, err = _get_project_or_404(project_id)
    if err:
        return err

    member = project.members.filter_by(user_id=user_id).first()
    if not member:
        return error("User is not a member of this project", 404)

    if user_id == project.owner_id:
        return error("Cannot remove the project owner", 400)

    try:
        db.session.delete(member)
        log_activity(db, "member_removed", user.id,
                     {"removed_user_id": user_id}, project_id=project_id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to remove member. Please try again.", 500)

    return success({"project_id": project_id, "user_id": user_id}, "Member removed")