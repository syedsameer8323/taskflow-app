# 🚀 TaskFlow — Team Task Manager

A production-grade full-stack web application designed to simulate real-world team workflows with **role-based access control, structured task management, and clean backend architecture**.

> ⚡ This is NOT a basic CRUD app — it is designed with system thinking, workflow enforcement, and scalable backend practices.

---

## 🧠 Key Highlights

* 🔐 **JWT Authentication** (secure, stateless sessions)
* 👥 **Role-Based Access Control**

  * Admin: manage projects, assign tasks, control team
  * Member: view & update assigned tasks only
* 🔄 **Task State Machine**

  * `pending → in_progress → completed` (strictly enforced)
* ⏰ **Overdue Detection**

  * Computed dynamically using timestamps
* 🧾 **Activity Logs**

  * Tracks all system actions (audit trail)
* 📊 **Dashboard Analytics**

  * Total, completed, in-progress, overdue tasks
* ⚡ **REST API Architecture**

  * Clean, modular, scalable backend

---

## 🏗️ Architecture Overview

Frontend (SPA) → API Layer → Backend (Flask) → Database

* **Frontend:** Vanilla JS SPA (modular structure)
* **Backend:** Flask + SQLAlchemy
* **Database:** SQLite (dev) → PostgreSQL (production)
* **Auth:** JWT-based authentication

---

## 🗄️ Database Design

Relational schema with proper normalization:

* Users → Projects → Tasks
* Many-to-many: Project Members
* Activity Logs for tracking system events

Includes:

* Foreign key constraints
* Cascading rules
* Structured relationships

---

## 🔐 Role-Based Access Control

Admin:

* Create/manage projects
* Assign tasks
* Manage team members

Member:

* View assigned tasks
* Update task status only

---

## 🔄 Task Workflow

```text
pending → in_progress → completed
```

✔ Enforced at backend level
✔ Prevents invalid transitions

---

## 📡 API Overview

### Auth

* POST `/api/auth/signup`
* POST `/api/auth/login`
* GET `/api/auth/me`

### Projects

* CRUD operations + member management

### Tasks

* Create, assign, update, filter
* Activity logs tracking

### Dashboard

* Aggregated stats + overdue tasks

---

## ⚙️ Local Setup

```bash
git clone <repo>
cd project

python -m venv venv
source venv/bin/activate

pip install -r requirements.txt

python seed.py
python run.py
```

---

## 🌐 Deployment (Railway)

* Connected GitHub repo
* PostgreSQL database added
* Environment variables configured
* App deployed using Gunicorn

---

## ⚠️ Security Note

Currently uses `localStorage` for JWT tokens (suitable for development).

> For production, HttpOnly cookies are recommended for better security.

---

## 📁 Project Structure

* Backend (Flask, APIs, models)
* Frontend (SPA, API client, UI logic)
* Database schema with relationships

---

## 🎯 What Makes This Stand Out

* Focus on **system design**, not just UI
* Clean separation of frontend & backend
* Real-world workflow simulation
* Strong emphasis on **data validation & role logic**
* Scalable and maintainable structure

---

## 🎥 Demo

👉 Live demo + explanation video included in submission

---

## 👨‍💻 Author

Syed Sameer
