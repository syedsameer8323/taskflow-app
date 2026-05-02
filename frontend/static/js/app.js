/**
 * app.js — Main application controller
 * Handles routing, rendering, modals, and all UI interactions.
 */

// ── State ─────────────────────────────────────────────────────────
let currentUser = null;
let allProjects = [];
let allUsers = [];

// ── Init ──────────────────────────────────────────────────────────
document.addEventListener("DOMContentLoaded", () => {
  const token = API.getToken();
  const user = API.getUser();
  if (token && user) {
    currentUser = user;
    bootApp();
  } else {
    showAuthScreen();
  }
  setupAuthForms();
  setupModalClose();
});

// ── Auth ──────────────────────────────────────────────────────────
function showAuthScreen() {
  document.getElementById("auth-screen").classList.remove("hidden");
  document.getElementById("app-shell").classList.add("hidden");
}

function setupAuthForms() {
  // Tab switching
  document.querySelectorAll(".auth-tab").forEach(tab => {
    tab.addEventListener("click", () => {
      document.querySelectorAll(".auth-tab").forEach(t => t.classList.remove("active"));
      document.querySelectorAll(".auth-form").forEach(f => f.classList.remove("active"));
      tab.classList.add("active");
      document.getElementById(`${tab.dataset.tab}-form`).classList.add("active");
    });
  });

  // Login
  document.getElementById("login-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    setFormLoading("login-form", true);
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;
    const res = await API.login(email, password);
    setFormLoading("login-form", false);
    if (res.ok) {
      API.setToken(res.data.data.access_token);
      API.setUser(res.data.data.user);
      currentUser = res.data.data.user;
      bootApp();
    } else {
      showFormError("login-error", res.data.error);
    }
  });

  // Signup
  document.getElementById("signup-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    setFormLoading("signup-form", true);
    const name = document.getElementById("signup-name").value;
    const email = document.getElementById("signup-email").value;
    const password = document.getElementById("signup-password").value;
    const role = document.getElementById("signup-role").value;
    const res = await API.signup(name, email, password, role);
    setFormLoading("signup-form", false);
    if (res.ok) {
      API.setToken(res.data.data.access_token);
      API.setUser(res.data.data.user);
      currentUser = res.data.data.user;
      bootApp();
    } else {
      showFormError("signup-error", res.data.error);
    }
  });

  // Logout
  document.getElementById("logout-btn").addEventListener("click", () => {
    API.clearToken();
    currentUser = null;
    window.location.reload();
  });
}

function setFormLoading(formId, loading) {
  const form = document.getElementById(formId);
  const btn = form.querySelector(".btn");
  const text = btn.querySelector(".btn-text");
  const loader = btn.querySelector(".btn-loader");
  btn.disabled = loading;
  text.classList.toggle("hidden", loading);
  loader.classList.toggle("hidden", !loading);
}

// ── Boot App ──────────────────────────────────────────────────────
async function bootApp() {
  document.getElementById("auth-screen").classList.add("hidden");
  document.getElementById("app-shell").classList.remove("hidden");

  // Update sidebar user info
  document.getElementById("sidebar-name").textContent = currentUser.name;
  document.getElementById("sidebar-role").textContent = currentUser.role;
  document.getElementById("sidebar-avatar").textContent = currentUser.name[0].toUpperCase();

  // Show/hide admin-only elements
  document.querySelectorAll(".admin-only").forEach(el => {
    el.classList.toggle("hidden", currentUser.role !== "admin");
  });

  // Setup navigation
  document.querySelectorAll(".nav-item").forEach(item => {
    item.addEventListener("click", (e) => {
      e.preventDefault();
      navigateTo(item.dataset.view);
    });
  });

  // Load initial data
  await Promise.all([loadProjects(), loadUsers()]);

  // Setup button handlers
  document.getElementById("new-project-btn")?.addEventListener("click", () => openProjectModal());
  document.getElementById("new-task-btn")?.addEventListener("click", () => openTaskModal());
  setupTaskFilters();
  setupFormHandlers();

  navigateTo("dashboard");
}

// ── Navigation ────────────────────────────────────────────────────
function navigateTo(view) {
  document.querySelectorAll(".view").forEach(v => v.classList.remove("active"));
  document.querySelectorAll(".nav-item").forEach(n => n.classList.remove("active"));

  const viewEl = document.getElementById(`view-${view}`);
  if (viewEl) viewEl.classList.add("active");

  const navItem = document.querySelector(`[data-view="${view}"]`);
  if (navItem) navItem.classList.add("active");

  switch (view) {
    case "dashboard": loadDashboard(); break;
    case "projects": renderProjects(); break;
    case "tasks": loadAndRenderTasks(); break;
    case "team": loadTeam(); break;
  }
}

// ── Dashboard ─────────────────────────────────────────────────────
async function loadDashboard() {
  const hour = new Date().getHours();
  const greeting = hour < 12 ? "Good morning" : hour < 17 ? "Good afternoon" : "Good evening";
  document.getElementById("dashboard-greeting").textContent = `${greeting}, ${currentUser.name.split(" ")[0]}`;

  const res = await API.dashboard();
  if (!res.ok) return;

  const { summary, overdue_tasks, recent_activity, project_stats } = res.data.data;

  // Stats
  animateCounter("stat-total", summary.total);
  animateCounter("stat-completed", summary.completed);
  animateCounter("stat-in-progress", summary.in_progress);
  animateCounter("stat-overdue", summary.overdue);

  // Overdue tasks
  const overdueList = document.getElementById("overdue-list");
  if (overdue_tasks.length === 0) {
    overdueList.innerHTML = '<div class="empty-state">No overdue tasks 🎉</div>';
  } else {
    overdueList.innerHTML = overdue_tasks.slice(0, 8).map(t => `
      <div class="task-mini-item" onclick="openTaskDetail(${t.id})">
        <span class="badge badge-priority-${t.priority}">${t.priority}</span>
        <span class="task-mini-title">${esc(t.title)}</span>
        <span class="task-mini-due">${formatDate(t.due_date)}</span>
      </div>
    `).join("");
  }

  // Activity
  const actList = document.getElementById("activity-list");
  if (recent_activity.length === 0) {
    actList.innerHTML = '<div class="empty-state">No recent activity</div>';
  } else {
    actList.innerHTML = recent_activity.slice(0, 12).map(log => `
      <div class="activity-item">
        <div class="activity-dot"></div>
        <div class="activity-text">
          <strong>${esc(log.user_name)}</strong> ${formatAction(log.action, log.detail)}
        </div>
        <span class="activity-time">${timeAgo(log.created_at)}</span>
      </div>
    `).join("");
  }

  // Project stats (admin)
  if (currentUser.role === "admin" && project_stats.length > 0) {
    const section = document.getElementById("project-stats-section");
    section.classList.remove("hidden");
    document.getElementById("project-stats-list").innerHTML = project_stats.map(p => `
      <div class="project-stat-card">
        <div class="project-stat-name">${esc(p.project_name)}</div>
        <div class="mini-stat">Total: <span>${p.total}</span></div>
        <div class="mini-stat">Completed: <span class="green">${p.completed}</span></div>
        <div class="mini-stat">Overdue: <span class="red">${p.overdue}</span></div>
      </div>
    `).join("");
  }
}

function animateCounter(id, target) {
  const el = document.getElementById(id);
  const duration = 600;
  const start = Date.now();
  const tick = () => {
    const progress = Math.min((Date.now() - start) / duration, 1);
    el.textContent = Math.round(progress * target);
    if (progress < 1) requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

// ── Projects ──────────────────────────────────────────────────────
async function loadProjects() {
  const res = await API.listProjects();
  if (res.ok) allProjects = res.data.data;
  updateProjectDropdowns();
}

function renderProjects() {
  const container = document.getElementById("projects-list");
  if (allProjects.length === 0) {
    container.innerHTML = '<div class="empty-state" style="grid-column:1/-1">No projects yet. Create your first project!</div>';
    return;
  }
  container.innerHTML = allProjects.map(p => `
    <div class="project-card">
      <div class="project-card-header">
        <div class="project-name">${esc(p.name)}</div>
        <span class="project-status-badge ${p.status === "archived" ? "archived" : ""}">${p.status}</span>
      </div>
      <div class="project-desc">${esc(p.description || "No description provided.")}</div>
      ${p.stats ? `
      <div class="project-stats-row">
        <div class="project-stat-item"><strong>${p.stats.total}</strong> total</div>
        <div class="project-stat-item"><strong style="color:var(--green)">${p.stats.completed}</strong> done</div>
        <div class="project-stat-item"><strong style="color:var(--red)">${p.stats.overdue}</strong> overdue</div>
      </div>` : ""}
      <div class="project-card-actions" onclick="event.stopPropagation()">
        ${currentUser.role === "admin" ? `
          <button class="btn btn-ghost btn-sm" onclick="openProjectModal(${p.id})">Edit</button>
          <button class="btn btn-ghost btn-sm" onclick="openAddMemberModal(${p.id})">+ Member</button>
          <button class="btn btn-danger btn-sm" onclick="confirmDelete('project', ${p.id}, '${esc(p.name)}')">Delete</button>
        ` : ""}
      </div>
    </div>
  `).join("");
}

// ── Users ─────────────────────────────────────────────────────────
async function loadUsers() {
  const res = await API.listUsers();
  if (res.ok) allUsers = res.data.data;
}

async function loadTeam() {
  const container = document.getElementById("team-list");
  if (allUsers.length === 0) {
    container.innerHTML = '<div class="empty-state">No users found</div>';
    return;
  }
  container.innerHTML = allUsers.map(u => `
    <div class="team-card">
      <div class="team-avatar">${u.name[0].toUpperCase()}</div>
      <div>
        <div class="team-name">${esc(u.name)}</div>
        <div class="team-email">${esc(u.email)}</div>
        <span class="user-role-badge">${u.role}</span>
      </div>
    </div>
  `).join("");
}

// ── Tasks ─────────────────────────────────────────────────────────
function setupTaskFilters() {
  ["filter-project", "filter-status", "filter-priority", "filter-overdue"].forEach(id => {
    document.getElementById(id).addEventListener("change", loadAndRenderTasks);
  });
}

async function loadAndRenderTasks() {
  const container = document.getElementById("tasks-list");
  container.innerHTML = '<div class="loading-state">Loading tasks…</div>';

  const params = {
    project_id: document.getElementById("filter-project").value,
    status: document.getElementById("filter-status").value,
    priority: document.getElementById("filter-priority").value,
    overdue: document.getElementById("filter-overdue").checked ? "true" : "",
  };

  const res = await API.listTasks(params);
  if (!res.ok) {
    container.innerHTML = `<div class="empty-state">Error loading tasks</div>`;
    return;
  }

  const tasks = res.data.data;
  if (tasks.length === 0) {
    container.innerHTML = '<div class="empty-state">No tasks found matching your filters</div>';
    return;
  }

  container.innerHTML = `
    <table class="tasks-table">
      <thead>
        <tr>
          <th>Title</th>
          <th>Project</th>
          <th>Assignee</th>
          <th>Status</th>
          <th>Priority</th>
          <th>Due Date</th>
          <th>Actions</th>
        </tr>
      </thead>
      <tbody>
        ${tasks.map(t => `
          <tr onclick="openTaskDetail(${t.id})">
            <td>
              <div class="task-title-cell">
                ${esc(t.title)}
                ${t.is_overdue ? '<span class="overdue-flag">OVERDUE</span>' : ""}
              </div>
            </td>
            <td style="color:var(--text-muted)">${esc(t.project_name || "—")}</td>
            <td>${t.assignee_name ? `<div style="display:flex;align-items:center;gap:6px"><div style="width:24px;height:24px;border-radius:50%;background:var(--accent-glow);color:var(--accent);font-size:11px;font-weight:700;display:flex;align-items:center;justify-content:center">${t.assignee_name[0]}</div>${esc(t.assignee_name)}</div>` : '<span style="color:var(--text-muted)">Unassigned</span>'}</td>
            <td><span class="badge badge-status-${t.status}">${t.status.replace("_", " ")}</span></td>
            <td><span class="badge badge-priority-${t.priority}">${t.priority}</span></td>
            <td style="font-family:var(--mono);font-size:12px;color:${t.is_overdue ? "var(--red)" : "var(--text-muted)"}">${t.due_date ? formatDate(t.due_date) : "—"}</td>
            <td onclick="event.stopPropagation()">
              <div style="display:flex;gap:6px">
                ${currentUser.role === "admin" ? `
                  <button class="btn btn-ghost btn-sm" onclick="openTaskModal(${t.id})">Edit</button>
                  <button class="btn btn-danger btn-sm" onclick="confirmDelete('task', ${t.id}, '${esc(t.title)}')">Del</button>
                ` : `
                  <button class="btn btn-ghost btn-sm" onclick="openStatusModal(${t.id}, '${t.status}')">Update</button>
                `}
              </div>
            </td>
          </tr>
        `).join("")}
      </tbody>
    </table>
  `;
}

function updateProjectDropdowns() {
  const selects = ["filter-project", "task-project"];
  selects.forEach(id => {
    const el = document.getElementById(id);
    if (!el) return;
    const currentVal = el.value;
    const defaultOpt = id === "filter-project" ? '<option value="">All Projects</option>' : '<option value="">Select Project</option>';
    el.innerHTML = defaultOpt + allProjects.map(p => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
    el.value = currentVal;
  });
}

// ── Task Detail Modal ─────────────────────────────────────────────
async function openTaskDetail(taskId) {
  const res = await API.getTask(taskId);
  if (!res.ok) return;
  const t = res.data.data;

  const logsRes = await API.taskLogs(taskId);
  const logs = logsRes.ok ? logsRes.data.data : [];

  document.getElementById("task-detail-title").textContent = t.title;
  document.getElementById("task-detail-body").innerHTML = `
    <div class="task-detail-grid">
      <div class="detail-item">
        <label>Status</label>
        <p><span class="badge badge-status-${t.status}">${t.status.replace("_", " ")}</span></p>
      </div>
      <div class="detail-item">
        <label>Priority</label>
        <p><span class="badge badge-priority-${t.priority}">${t.priority}</span></p>
      </div>
      <div class="detail-item">
        <label>Project</label>
        <p>${esc(t.project_name || "—")}</p>
      </div>
      <div class="detail-item">
        <label>Assignee</label>
        <p>${esc(t.assignee_name || "Unassigned")}</p>
      </div>
      <div class="detail-item">
        <label>Due Date</label>
        <p style="color:${t.is_overdue ? "var(--red)" : "var(--text-primary)"}">${t.due_date ? formatDate(t.due_date) : "No due date"} ${t.is_overdue ? "⚠ OVERDUE" : ""}</p>
      </div>
      <div class="detail-item">
        <label>Created By</label>
        <p>${esc(t.creator_name || "—")}</p>
      </div>
      ${t.completed_at ? `
      <div class="detail-item">
        <label>Completed At</label>
        <p style="color:var(--green)">${formatDate(t.completed_at)}</p>
      </div>` : ""}
    </div>
    ${t.description ? `<div class="task-detail-desc">${esc(t.description)}</div>` : ""}

    <div style="display:flex;gap:8px;margin-bottom:20px">
      ${currentUser.role === "admin" ? `<button class="btn btn-primary btn-sm" onclick="openTaskModal(${t.id});closeModal('modal-task-detail')">Edit Task</button>` : ""}
      ${currentUser.role === "member" && t.assignee_id === currentUser.id ? `<button class="btn btn-primary btn-sm" onclick="openStatusModal(${t.id}, '${t.status}');closeModal('modal-task-detail')">Update Status</button>` : ""}
    </div>

    ${logs.length > 0 ? `
    <div class="detail-logs">
      <h4>Activity Log (${logs.length})</h4>
      ${logs.slice(0, 10).map(l => `
        <div class="activity-item">
          <div class="activity-dot"></div>
          <div class="activity-text">
            <strong>${esc(l.user_name)}</strong> ${formatAction(l.action, l.detail)}
          </div>
          <span class="activity-time">${timeAgo(l.created_at)}</span>
        </div>
      `).join("")}
    </div>` : ""}
  `;

  openModal("modal-task-detail");
}

// ── Project Modal ─────────────────────────────────────────────────
async function openProjectModal(projectId = null) {
  document.getElementById("modal-project-title").textContent = projectId ? "Edit Project" : "New Project";
  document.getElementById("project-edit-id").value = projectId || "";
  document.getElementById("project-name").value = "";
  document.getElementById("project-description").value = "";
  hideFormError("project-form-error");

  if (projectId) {
    const project = allProjects.find(p => p.id === projectId);
    if (project) {
      document.getElementById("project-name").value = project.name;
      document.getElementById("project-description").value = project.description || "";
    }
  }

  openModal("modal-project");
}

// ── Task Modal ────────────────────────────────────────────────────
async function openTaskModal(taskId = null) {
  document.getElementById("modal-task-title").textContent = taskId ? "Edit Task" : "New Task";
  document.getElementById("task-edit-id").value = taskId || "";
  document.getElementById("task-title").value = "";
  document.getElementById("task-description").value = "";
  document.getElementById("task-priority").value = "medium";
  document.getElementById("task-due-date").value = "";
  document.getElementById("task-assignee").innerHTML = '<option value="">Unassigned</option>';
  document.getElementById("task-status-group").style.display = taskId ? "block" : "none";
  hideFormError("task-form-error");

  // Populate assignee dropdown with all users
  const userOptions = allUsers.map(u => `<option value="${u.id}">${esc(u.name)} (${u.role})</option>`).join("");
  document.getElementById("task-assignee").innerHTML = '<option value="">Unassigned</option>' + userOptions;

  if (taskId) {
    const res = await API.getTask(taskId);
    if (res.ok) {
      const t = res.data.data;
      document.getElementById("task-title").value = t.title;
      document.getElementById("task-description").value = t.description || "";
      document.getElementById("task-priority").value = t.priority;
      document.getElementById("task-project").value = t.project_id;
      document.getElementById("task-assignee").value = t.assignee_id || "";
      document.getElementById("task-status").value = t.status;
      if (t.due_date) {
        document.getElementById("task-due-date").value = t.due_date.split("T")[0];
      }
    }
  }

  openModal("modal-task");
}

// ── Add Member Modal ──────────────────────────────────────────────
async function openAddMemberModal(projectId) {
  document.getElementById("add-member-project-id").value = projectId;
  hideFormError("add-member-error");

  // Get existing members to exclude
  const membersRes = await API.listMembers(projectId);
  const memberIds = membersRes.ok ? membersRes.data.data.map(m => m.user_id) : [];

  const available = allUsers.filter(u => !memberIds.includes(u.id));
  if (available.length === 0) {
    showToast("All users are already project members", "error");
    return;
  }

  document.getElementById("add-member-user").innerHTML = available.map(u =>
    `<option value="${u.id}">${esc(u.name)} — ${u.role}</option>`
  ).join("");

  openModal("modal-add-member");
}

// ── Status Modal (Member) ─────────────────────────────────────────
function openStatusModal(taskId, currentStatus) {
  document.getElementById("status-task-id").value = taskId;
  document.getElementById("status-select").value = currentStatus;

  // Show valid transitions
  const transitions = { pending: ["in_progress"], in_progress: ["completed", "pending"], completed: [] };
  const valid = transitions[currentStatus] || [];

  if (valid.length === 0) {
    showToast("This task is completed and cannot be updated", "error");
    return;
  }

  document.getElementById("status-hint").textContent =
    `Current: ${currentStatus.replace("_", " ")} → Can move to: ${valid.join(", ").replace(/_/g, " ")}`;

  // Disable invalid options
  document.querySelectorAll("#status-select option").forEach(opt => {
    opt.disabled = opt.value !== currentStatus && !valid.includes(opt.value);
  });

  hideFormError("status-error");
  openModal("modal-status");
}

// ── Form Handlers ─────────────────────────────────────────────────
function setupFormHandlers() {
  // Project form
  document.getElementById("form-project").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editId = document.getElementById("project-edit-id").value;
    const data = {
      name: document.getElementById("project-name").value.trim(),
      description: document.getElementById("project-description").value.trim(),
    };
    hideFormError("project-form-error");

    let res;
    if (editId) {
      res = await API.updateProject(parseInt(editId), data);
    } else {
      res = await API.createProject(data);
    }

    if (res.ok) {
      closeModal("modal-project");
      showToast(`Project ${editId ? "updated" : "created"} successfully`, "success");
      await loadProjects();
      renderProjects();
    } else {
      showFormError("project-form-error", res.data.error);
    }
  });

  // Task form
  document.getElementById("form-task").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editId = document.getElementById("task-edit-id").value;
    const data = {
      title: document.getElementById("task-title").value.trim(),
      description: document.getElementById("task-description").value.trim(),
      project_id: parseInt(document.getElementById("task-project").value),
      priority: document.getElementById("task-priority").value,
      due_date: document.getElementById("task-due-date").value || null,
    };
    const assigneeVal = document.getElementById("task-assignee").value;
    if (assigneeVal) data.assignee_id = parseInt(assigneeVal);

    if (editId) {
      data.status = document.getElementById("task-status").value;
    }

    hideFormError("task-form-error");
    let res;
    if (editId) {
      res = await API.updateTask(parseInt(editId), data);
    } else {
      res = await API.createTask(data);
    }

    if (res.ok) {
      closeModal("modal-task");
      showToast(`Task ${editId ? "updated" : "created"} successfully`, "success");
      loadAndRenderTasks();
    } else {
      showFormError("task-form-error", res.data.error);
    }
  });

  // Add member form
  document.getElementById("form-add-member").addEventListener("submit", async (e) => {
    e.preventDefault();
    const projectId = parseInt(document.getElementById("add-member-project-id").value);
    const userId = parseInt(document.getElementById("add-member-user").value);
    hideFormError("add-member-error");
    const res = await API.addMember(projectId, userId);
    if (res.ok) {
      closeModal("modal-add-member");
      showToast("Member added successfully", "success");
    } else {
      showFormError("add-member-error", res.data.error);
    }
  });

  // Status update
  document.getElementById("status-save-btn").addEventListener("click", async () => {
    const taskId = parseInt(document.getElementById("status-task-id").value);
    const newStatus = document.getElementById("status-select").value;
    hideFormError("status-error");
    const res = await API.updateTask(taskId, { status: newStatus });
    if (res.ok) {
      closeModal("modal-status");
      showToast("Status updated successfully", "success");
      loadAndRenderTasks();
      loadDashboard();
    } else {
      showFormError("status-error", res.data.error);
    }
  });
}

// ── Delete Confirmation ───────────────────────────────────────────
function confirmDelete(type, id, name) {
  document.getElementById("confirm-message").textContent =
    `Delete ${type} "${name}"? This action cannot be undone.`;

  const btn = document.getElementById("confirm-delete-btn");
  btn.onclick = async () => {
    let res;
    if (type === "project") {
      res = await API.deleteProject(id);
    } else if (type === "task") {
      res = await API.deleteTask(id);
    }
    closeModal("modal-confirm");
    if (res.ok) {
      showToast(`${type.charAt(0).toUpperCase() + type.slice(1)} deleted`, "success");
      if (type === "project") { await loadProjects(); renderProjects(); }
      if (type === "task") { loadAndRenderTasks(); }
    } else {
      showToast(res.data.error || "Delete failed", "error");
    }
  };

  openModal("modal-confirm");
}

// ── Modal Helpers ─────────────────────────────────────────────────
function openModal(id) {
  document.getElementById(id).classList.remove("hidden");
}

function closeModal(id) {
  document.getElementById(id).classList.add("hidden");
}

function setupModalClose() {
  document.querySelectorAll(".modal-close, [data-modal]").forEach(btn => {
    btn.addEventListener("click", () => {
      const target = btn.dataset.modal || btn.closest(".modal-overlay")?.id;
      if (target) closeModal(target);
    });
  });

  document.querySelectorAll(".modal-overlay").forEach(overlay => {
    overlay.addEventListener("click", (e) => {
      if (e.target === overlay) closeModal(overlay.id);
    });
  });
}

// ── UI Helpers ────────────────────────────────────────────────────
function showFormError(id, msg) {
  const el = document.getElementById(id);
  el.textContent = msg;
  el.classList.remove("hidden");
}

function hideFormError(id) {
  document.getElementById(id).classList.add("hidden");
}

function showToast(message, type = "success") {
  const container = document.getElementById("toast-container");
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.innerHTML = `<span class="toast-icon">${type === "success" ? "✓" : "✕"}</span> ${esc(message)}`;
  container.appendChild(toast);
  setTimeout(() => toast.remove(), 3500);
}

function esc(str) {
  if (!str) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function formatDate(isoStr) {
  if (!isoStr) return "—";
  try {
    return new Date(isoStr).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" });
  } catch { return isoStr; }
}

function timeAgo(isoStr) {
  if (!isoStr) return "";
  const seconds = Math.floor((Date.now() - new Date(isoStr)) / 1000);
  if (seconds < 60) return "just now";
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ago`;
  if (seconds < 86400) return `${Math.floor(seconds / 3600)}h ago`;
  return `${Math.floor(seconds / 86400)}d ago`;
}

function formatAction(action, detailStr) {
  try {
    const detail = detailStr ? JSON.parse(detailStr) : {};
    const map = {
      task_created: `created task "${detail.title || ""}"`,
      task_status_changed: `changed status from <strong>${detail.from}</strong> → <strong>${detail.to}</strong>`,
      task_assigned: `assigned task to user #${detail.assignee_id}`,
      task_reassigned: `reassigned task to user #${detail.new_assignee_id}`,
      task_deleted: `deleted task "${detail.title || ""}"`,
      project_created: `created project "${detail.project_name || ""}"`,
      project_updated: `updated project`,
      project_deleted: `deleted project "${detail.project_name || ""}"`,
      member_added: `added ${detail.added_user || "a user"} to project`,
      member_removed: `removed user from project`,
    };
    return map[action] || action.replace(/_/g, " ");
  } catch {
    return action.replace(/_/g, " ");
  }
}