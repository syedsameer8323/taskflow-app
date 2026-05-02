"""
models.py — SQLAlchemy models for TaskFlow
"""
from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(200), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="member")  # admin | member
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    # Relationships
    owned_projects = db.relationship("Project", back_populates="owner", lazy="dynamic")
    memberships = db.relationship("ProjectMember", back_populates="user", lazy="dynamic")
    assigned_tasks = db.relationship("Task", foreign_keys="Task.assignee_id", back_populates="assignee", lazy="dynamic")
    created_tasks = db.relationship("Task", foreign_keys="Task.created_by", back_populates="creator", lazy="dynamic")
    activity_logs = db.relationship("ActivityLog", back_populates="user", lazy="dynamic")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Project(db.Model):
    __tablename__ = "projects"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), default="active")  # active | archived
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    owner = db.relationship("User", back_populates="owned_projects")
    members = db.relationship("ProjectMember", back_populates="project", lazy="dynamic", cascade="all, delete-orphan")
    tasks = db.relationship("Task", back_populates="project", lazy="dynamic", cascade="all, delete-orphan")
    activity_logs = db.relationship("ActivityLog", back_populates="project", lazy="dynamic", cascade="all, delete-orphan")

    def to_dict(self, include_stats=False):
        data = {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "status": self.status,
            "owner_id": self.owner_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
        if include_stats:
            now = utcnow()
            all_tasks = self.tasks.all()
            completed = [t for t in all_tasks if t.status == "completed"]
            overdue = []
            for t in all_tasks:
                if t.status == "completed" or not t.due_date:
                    continue
                due = t.due_date if t.due_date.tzinfo else t.due_date.replace(tzinfo=timezone.utc)
                if due < now:
                    overdue.append(t)
            data["stats"] = {
                "total": len(all_tasks),
                "completed": len(completed),
                "overdue": len(overdue),
            }
        return data


class ProjectMember(db.Model):
    __tablename__ = "project_members"

    id = db.Column(db.Integer, primary_key=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    joined_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    __table_args__ = (db.UniqueConstraint("project_id", "user_id", name="uq_project_member"),)

    # Relationships
    project = db.relationship("Project", back_populates="members")
    user = db.relationship("User", back_populates="memberships")

    def to_dict(self):
        return {
            "id": self.id,
            "project_id": self.project_id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else None,
            "user_email": self.user.email if self.user else None,
            "joined_at": self.joined_at.isoformat() if self.joined_at else None,
        }


class Task(db.Model):
    __tablename__ = "tasks"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(300), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(20), nullable=False, default="pending")  # pending | in_progress | completed
    priority = db.Column(db.String(20), nullable=False, default="medium")  # low | medium | high
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=False)
    assignee_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    due_date = db.Column(db.DateTime(timezone=True), nullable=True)
    completed_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    # Relationships
    project = db.relationship("Project", back_populates="tasks")
    assignee = db.relationship("User", foreign_keys=[assignee_id], back_populates="assigned_tasks")
    creator = db.relationship("User", foreign_keys=[created_by], back_populates="created_tasks")
    activity_logs = db.relationship("ActivityLog", back_populates="task", lazy="dynamic", cascade="all, delete-orphan")

    @property
    def is_overdue(self):
        if self.status == "completed" or not self.due_date:
            return False
        due = self.due_date if self.due_date.tzinfo else self.due_date.replace(tzinfo=timezone.utc)
        return due < utcnow()

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "description": self.description,
            "status": self.status,
            "priority": self.priority,
            "project_id": self.project_id,
            "project_name": self.project.name if self.project else None,
            "assignee_id": self.assignee_id,
            "assignee_name": self.assignee.name if self.assignee else None,
            "creator_name": self.creator.name if self.creator else None,
            "due_date": self.due_date.isoformat() if self.due_date else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "is_overdue": self.is_overdue,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    action = db.Column(db.String(60), nullable=False)
    detail = db.Column(db.Text, default="{}")  # JSON string
    task_id = db.Column(db.Integer, db.ForeignKey("tasks.id"), nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey("projects.id"), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow)

    # Relationships
    user = db.relationship("User", back_populates="activity_logs")
    task = db.relationship("Task", back_populates="activity_logs")
    project = db.relationship("Project", back_populates="activity_logs")

    def to_dict(self):
        return {
            "id": self.id,
            "user_id": self.user_id,
            "user_name": self.user.name if self.user else "Unknown",
            "action": self.action,
            "detail": self.detail,
            "task_id": self.task_id,
            "project_id": self.project_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }