"""
routes/dashboard.py — Dashboard summary endpoint
  GET /api/dashboard
"""
from datetime import datetime, timezone
from flask import Blueprint

from ..models import Task, Project, ProjectMember, ActivityLog
from ..helpers import success, login_required, get_current_user

dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("", methods=["GET"])
@login_required
def dashboard():
    user = get_current_user()
    now = datetime.now(timezone.utc)

    # ── Scope tasks to visible projects ──────────────────────────────
    if user.role == "admin":
        tasks = Task.query.all()
        projects = Project.query.order_by(Project.created_at.desc()).all()
        # Recent activity: all logs
        activity_logs = (
            ActivityLog.query
            .order_by(ActivityLog.created_at.desc())
            .limit(20)
            .all()
        )
    else:
        member_project_ids = [
            m.project_id for m in ProjectMember.query.filter_by(user_id=user.id).all()
        ]
        tasks = Task.query.filter(Task.project_id.in_(member_project_ids)).all()
        projects = Project.query.filter(Project.id.in_(member_project_ids)).all()
        activity_logs = (
            ActivityLog.query
            .filter(ActivityLog.project_id.in_(member_project_ids))
            .order_by(ActivityLog.created_at.desc())
            .limit(20)
            .all()
        )

    # ── Summary counters ──────────────────────────────────────────────
    total = len(tasks)
    completed = sum(1 for t in tasks if t.status == "completed")
    in_progress = sum(1 for t in tasks if t.status == "in_progress")
    def _is_overdue(t):
        if t.status == "completed" or not t.due_date:
            return False
        due = t.due_date if t.due_date.tzinfo else t.due_date.replace(tzinfo=timezone.utc)
        return due < now

    overdue_tasks = [t for t in tasks if _is_overdue(t)]

    # ── Per-project breakdown (admin) ─────────────────────────────────
    project_stats = []
    if user.role == "admin":
        for p in projects:
            p_tasks = [t for t in tasks if t.project_id == p.id]
            p_overdue = [t for t in p_tasks if _is_overdue(t)]
            project_stats.append({
                "project_id": p.id,
                "project_name": p.name,
                "total": len(p_tasks),
                "completed": sum(1 for t in p_tasks if t.status == "completed"),
                "overdue": len(p_overdue),
            })

    return success({
        "summary": {
            "total": total,
            "completed": completed,
            "in_progress": in_progress,
            "overdue": len(overdue_tasks),
        },
        "overdue_tasks": [t.to_dict() for t in sorted(overdue_tasks, key=lambda t: t.due_date)],
        "recent_activity": [l.to_dict() for l in activity_logs],
        "project_stats": project_stats,
    })