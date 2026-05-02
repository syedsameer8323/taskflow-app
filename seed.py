"""
seed.py — Populates the database with demo data for testing.
Run from the project root: python seed.py
"""
import sys
import os
import json
sys.path.insert(0, os.path.dirname(__file__))

from datetime import datetime, timezone, timedelta
from backend.app import create_app
from backend.extensions import db
from backend.models import User, Project, ProjectMember, Task, ActivityLog

app = create_app()


def seed():
    with app.app_context():
        db.drop_all()
        db.create_all()
        print("✅ Tables created")

        # ── Users ──────────────────────────────────────────────────────
        admin = User(name="Alice Admin", email="admin@demo.com", role="admin")
        admin.set_password("admin123")

        member1 = User(name="Bob Member", email="member@demo.com", role="member")
        member1.set_password("member123")

        member2 = User(name="Carol Dev", email="carol@demo.com", role="member")
        member2.set_password("member123")

        db.session.add_all([admin, member1, member2])
        db.session.flush()
        print(f"✅ Created users: {admin.email}, {member1.email}, {member2.email}")

        # ── Projects ───────────────────────────────────────────────────
        p1 = Project(name="Mobile App Redesign",
                     description="Redesign the mobile application with new UX patterns",
                     owner_id=admin.id)
        p2 = Project(name="API v2 Development",
                     description="Build the next version of our REST API",
                     owner_id=admin.id)
        db.session.add_all([p1, p2])
        db.session.flush()

        db.session.add_all([
            ProjectMember(project_id=p1.id, user_id=admin.id),
            ProjectMember(project_id=p1.id, user_id=member1.id),
            ProjectMember(project_id=p1.id, user_id=member2.id),
            ProjectMember(project_id=p2.id, user_id=admin.id),
            ProjectMember(project_id=p2.id, user_id=member2.id),
        ])
        print("✅ Created projects and memberships")

        now = datetime.now(timezone.utc)

        # ── Tasks ──────────────────────────────────────────────────────
        tasks = [
            Task(title="Design new login screen",
                 description="Create wireframes and high-fidelity mockups for the login flow",
                 project_id=p1.id, assignee_id=member1.id, created_by=admin.id,
                 status="completed", priority="high",
                 due_date=now - timedelta(days=3),
                 completed_at=now - timedelta(days=1)),

            Task(title="Implement push notifications",
                 description="Integrate FCM for Android and APNs for iOS",
                 project_id=p1.id, assignee_id=member2.id, created_by=admin.id,
                 status="in_progress", priority="medium",
                 due_date=now + timedelta(days=5)),

            Task(title="Fix navigation bug on iPad",
                 description="Navigation drawer overlaps content on iPad landscape mode",
                 project_id=p1.id, assignee_id=member1.id, created_by=admin.id,
                 status="pending", priority="high",
                 due_date=now - timedelta(days=1)),   # Overdue

            Task(title="Write API documentation",
                 description="Document all v2 endpoints using OpenAPI spec",
                 project_id=p2.id, assignee_id=member2.id, created_by=admin.id,
                 status="pending", priority="low",
                 due_date=now + timedelta(days=10)),

            Task(title="Implement JWT refresh tokens",
                 description="Add refresh token endpoint and rotation strategy",
                 project_id=p2.id, assignee_id=None, created_by=admin.id,
                 status="pending", priority="high",
                 due_date=now - timedelta(days=2)),   # Overdue

            Task(title="Database query optimization",
                 description="Add indexes and optimize N+1 queries in project listing",
                 project_id=p2.id, assignee_id=member2.id, created_by=admin.id,
                 status="in_progress", priority="medium",
                 due_date=now + timedelta(days=3)),
        ]

        db.session.add_all(tasks)
        db.session.flush()
        print(f"✅ Created {len(tasks)} tasks")

        # ── Activity Logs ──────────────────────────────────────────────
        logs = [
            ActivityLog(user_id=admin.id, action="project_created",
                        detail=json.dumps({"project_name": "Mobile App Redesign"}),
                        project_id=p1.id),
            ActivityLog(user_id=admin.id, action="task_created",
                        detail=json.dumps({"title": tasks[0].title, "assignee_id": member1.id}),
                        task_id=tasks[0].id, project_id=p1.id),
            ActivityLog(user_id=member1.id, action="task_status_changed",
                        detail=json.dumps({"from": "pending", "to": "in_progress"}),
                        task_id=tasks[0].id, project_id=p1.id),
            ActivityLog(user_id=member1.id, action="task_status_changed",
                        detail=json.dumps({"from": "in_progress", "to": "completed"}),
                        task_id=tasks[0].id, project_id=p1.id),
            ActivityLog(user_id=admin.id, action="task_created",
                        detail=json.dumps({"title": tasks[1].title}),
                        task_id=tasks[1].id, project_id=p1.id),
        ]
        db.session.add_all(logs)
        db.session.commit()

        print("\n🎉 Seed complete!")
        print("\n── Demo Credentials ────────────────")
        print("Admin:  admin@demo.com  / admin123")
        print("Member: member@demo.com / member123")
        print("Member: carol@demo.com  / member123")
        print("──────────────────────────────────")


if __name__ == "__main__":
    seed()