"""
routes/tasks.py — Task CRUD + activity log
  GET    /api/tasks              (filtered)
  POST   /api/tasks              (admin)
  GET    /api/tasks/<id>
  PUT    /api/tasks/<id>         (admin: full edit; member: status only if assigned)
  DELETE /api/tasks/<id>         (admin)
  GET    /api/tasks/<id>/logs
"""
import json
from datetime import datetime, timezone
from flask import Blueprint, request

from ..extensions import db
from ..models import Task, Project, ProjectMember, ActivityLog
from ..helpers import (
    success, error,
    login_required, admin_required,
    get_current_user, log_activity,
)

tasks_bp = Blueprint("tasks", __name__)

VALID_STATUSES = {"pending", "in_progress", "completed"}
VALID_PRIORITIES = {"low", "medium", "high"}

# Status transition rules for members
MEMBER_TRANSITIONS = {
    "pending": ["in_progress"],
    "in_progress": ["completed", "pending"],
    "completed": [],
}


def _get_task_or_404(task_id):
    task = Task.query.get(task_id)
    if not task:
        return None, error("Task not found", 404)
    return task, None


def _parse_due_date(value):
    """Parse ISO date string → UTC datetime or None. Returns (dt, error_msg)."""
    if not value:
        return None, None
    try:
        # Accept "YYYY-MM-DD" or full ISO
        if "T" in value:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        else:
            dt = datetime.strptime(value, "%Y-%m-%d")
            dt = dt.replace(tzinfo=timezone.utc)
        return dt, None
    except (ValueError, TypeError):
        return None, "Invalid due_date format. Use YYYY-MM-DD."


def _user_in_project(project_id, user_id):
    return ProjectMember.query.filter_by(
        project_id=project_id, user_id=user_id
    ).first() is not None


# ── List ─────────────────────────────────────────────────────────────

@tasks_bp.route("", methods=["GET"])
@login_required
def list_tasks():
    user = get_current_user()
    args = request.args

    query = Task.query

    # Role-based scoping
    if user.role != "admin":
        member_project_ids = [
            m.project_id for m in ProjectMember.query.filter_by(user_id=user.id).all()
        ]
        query = query.filter(Task.project_id.in_(member_project_ids))

    # Optional filters
    project_id = args.get("project_id")
    if project_id:
        try:
            query = query.filter(Task.project_id == int(project_id))
        except ValueError:
            return error("Invalid project_id", 400)

    status = args.get("status")
    if status:
        if status not in VALID_STATUSES:
            return error(f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}", 400)
        query = query.filter(Task.status == status)

    priority = args.get("priority")
    if priority:
        if priority not in VALID_PRIORITIES:
            return error(f"Invalid priority. Must be one of: {', '.join(VALID_PRIORITIES)}", 400)
        query = query.filter(Task.priority == priority)

    overdue = args.get("overdue")
    if overdue == "true":
        # Use Python-side filtering to avoid naive/aware comparison issues with SQLite
        all_tasks = query.all()
        now = datetime.now(timezone.utc)
        filtered = []
        for t in all_tasks:
            if t.status == "completed" or not t.due_date:
                continue
            due = t.due_date if t.due_date.tzinfo else t.due_date.replace(tzinfo=timezone.utc)
            if due < now:
                filtered.append(t)
        return success([t.to_dict() for t in filtered])

    tasks = query.order_by(Task.created_at.desc()).all()
    return success([t.to_dict() for t in tasks])


# ── Create ───────────────────────────────────────────────────────────

@tasks_bp.route("", methods=["POST"])
@admin_required
def create_task():
    user = get_current_user()
    data = request.get_json(silent=True) or {}

    title = (data.get("title") or "").strip()
    if not title:
        return error("Task title is required", 400)
    if len(title) > 300:
        return error("Title must be 300 characters or less", 400)

    project_id = data.get("project_id")
    if not project_id:
        return error("project_id is required", 400)
    project = Project.query.get(project_id)
    if not project:
        return error("Project not found", 404)

    priority = data.get("priority", "medium")
    if priority not in VALID_PRIORITIES:
        return error(f"Priority must be one of: {', '.join(VALID_PRIORITIES)}", 400)

    due_date, due_err = _parse_due_date(data.get("due_date"))
    if due_err:
        return error(due_err, 400)

    assignee_id = data.get("assignee_id")
    if assignee_id:
        from ..models import User
        if not User.query.get(assignee_id):
            return error("Assignee user not found", 404)

    task = Task(
        title=title,
        description=(data.get("description") or "").strip(),
        status="pending",
        priority=priority,
        project_id=project_id,
        assignee_id=assignee_id or None,
        created_by=user.id,
        due_date=due_date,
    )

    try:
        db.session.add(task)
        db.session.flush()
        log_activity(db, "task_created", user.id,
                     {"title": title, "assignee_id": assignee_id},
                     task_id=task.id, project_id=project_id)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to create task. Please try again.", 500)

    return success(task.to_dict(), "Task created", 201)


# ── Get ──────────────────────────────────────────────────────────────

@tasks_bp.route("/<int:task_id>", methods=["GET"])
@login_required
def get_task(task_id):
    user = get_current_user()
    task, err = _get_task_or_404(task_id)
    if err:
        return err

    if user.role != "admin" and not _user_in_project(task.project_id, user.id):
        return error("Access denied", 403)

    return success(task.to_dict())


# ── Update ───────────────────────────────────────────────────────────

@tasks_bp.route("/<int:task_id>", methods=["PUT"])
@login_required
def update_task(task_id):
    user = get_current_user()
    task, err = _get_task_or_404(task_id)
    if err:
        return err

    data = request.get_json(silent=True) or {}

    # ── Member: can only update status if assigned ──
    if user.role != "admin":
        if task.assignee_id != user.id:
            return error("You can only update tasks assigned to you", 403)

        new_status = data.get("status")
        if not new_status:
            return error("Members can only update the task status", 400)
        if new_status not in VALID_STATUSES:
            return error(f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}", 400)

        allowed = MEMBER_TRANSITIONS.get(task.status, [])
        if new_status not in allowed:
            return error(
                f"Cannot change status from '{task.status}' to '{new_status}'. "
                f"Allowed transitions: {', '.join(allowed) if allowed else 'none (task is completed)'}",
                400,
            )

        old_status = task.status
        task.status = new_status
        if new_status == "completed":
            task.completed_at = datetime.now(timezone.utc)
        elif old_status == "completed":
            task.completed_at = None

        try:
            log_activity(db, "task_status_changed", user.id,
                         {"from": old_status, "to": new_status},
                         task_id=task.id, project_id=task.project_id)
            db.session.commit()
        except Exception:
            db.session.rollback()
            return error("Failed to update task. Please try again.", 500)

        return success(task.to_dict(), "Status updated")

    # ── Admin: full update ──
    title = (data.get("title") or "").strip()
    if "title" in data:
        if not title:
            return error("Task title cannot be empty", 400)
        if len(title) > 300:
            return error("Title must be 300 characters or less", 400)
        task.title = title

    if "description" in data:
        task.description = (data.get("description") or "").strip()

    if "priority" in data:
        priority = data["priority"]
        if priority not in VALID_PRIORITIES:
            return error(f"Priority must be one of: {', '.join(VALID_PRIORITIES)}", 400)
        task.priority = priority

    if "project_id" in data:
        project = Project.query.get(data["project_id"])
        if not project:
            return error("Project not found", 404)
        task.project_id = data["project_id"]

    if "assignee_id" in data:
        assignee_id = data["assignee_id"]
        if assignee_id:
            from ..models import User
            if not User.query.get(assignee_id):
                return error("Assignee user not found", 404)
        old_assignee = task.assignee_id
        task.assignee_id = assignee_id or None
        if old_assignee != task.assignee_id:
            log_activity(db, "task_reassigned", user.id,
                         {"old_assignee_id": old_assignee, "new_assignee_id": task.assignee_id},
                         task_id=task.id, project_id=task.project_id)

    if "status" in data:
        new_status = data["status"]
        if new_status not in VALID_STATUSES:
            return error(f"Invalid status. Must be one of: {', '.join(VALID_STATUSES)}", 400)
        if new_status != task.status:
            old_status = task.status
            task.status = new_status
            if new_status == "completed":
                task.completed_at = datetime.now(timezone.utc)
            else:
                task.completed_at = None
            log_activity(db, "task_status_changed", user.id,
                         {"from": old_status, "to": new_status},
                         task_id=task.id, project_id=task.project_id)

    if "due_date" in data:
        due_date, due_err = _parse_due_date(data.get("due_date"))
        if due_err:
            return error(due_err, 400)
        task.due_date = due_date

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to update task. Please try again.", 500)

    return success(task.to_dict(), "Task updated")


# ── Delete ───────────────────────────────────────────────────────────

@tasks_bp.route("/<int:task_id>", methods=["DELETE"])
@admin_required
def delete_task(task_id):
    user = get_current_user()
    task, err = _get_task_or_404(task_id)
    if err:
        return err

    title = task.title
    project_id = task.project_id

    try:
        db.session.delete(task)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return error("Failed to delete task. Please try again.", 500)

    return success({"id": task_id}, f'Task "{title}" deleted')


# ── Activity Logs ─────────────────────────────────────────────────────

@tasks_bp.route("/<int:task_id>/logs", methods=["GET"])
@login_required
def task_logs(task_id):
    user = get_current_user()
    task, err = _get_task_or_404(task_id)
    if err:
        return err

    if user.role != "admin" and not _user_in_project(task.project_id, user.id):
        return error("Access denied", 403)

    logs = (
        ActivityLog.query
        .filter_by(task_id=task_id)
        .order_by(ActivityLog.created_at.desc())
        .all()
    )
    return success([l.to_dict() for l in logs])