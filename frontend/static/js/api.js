/**
 * api.js — Centralized API client
 * All requests go through here for consistent auth headers and error handling.
 */

const API = (() => {
  const BASE = "/api";

  function getToken() {
    return localStorage.getItem("ttm_token");
  }

  function setToken(token) {
    localStorage.setItem("ttm_token", token);
  }

  function clearToken() {
    localStorage.removeItem("ttm_token");
    localStorage.removeItem("ttm_user");
  }

  function getUser() {
    try {
      return JSON.parse(localStorage.getItem("ttm_user") || "null");
    } catch {
      return null;
    }
  }

  function setUser(user) {
    localStorage.setItem("ttm_user", JSON.stringify(user));
  }

  async function request(method, path, body = null) {
    const headers = { "Content-Type": "application/json" };
    const token = getToken();
    if (token) headers["Authorization"] = `Bearer ${token}`;

    const opts = { method, headers };
    if (body) opts.body = JSON.stringify(body);

    let res;
    try {
    res = await fetch(`${BASE}${path}`, opts);
    } catch (err) {
    showToast("Network error. Please check your connection.", "error");
    return { ok: false, status: 0, data: { error: "Network error" } };
    }
    let data = null;
    try {
    data = await res.json();
    } catch (e) {
    data = { error: "Invalid server response" };
    }

    if (res.status === 401) {
        clearToken();
        currentUser = null;

        // Show toast
        showToast("Session expired. Please login again.", "error");

        // Redirect to login screen smoothly
        setTimeout(() => {
            document.getElementById("app-shell").classList.add("hidden");
            document.getElementById("auth-screen").classList.remove("hidden");
        }, 800);

        return;
        }

    return { ok: res.ok, status: res.status, data };
  }

  return {
    getToken,
    setToken,
    clearToken,
    getUser,
    setUser,

    // Auth
    login: (email, password) => request("POST", "/auth/login", { email, password }),
    signup: (name, email, password, role) => request("POST", "/auth/signup", { name, email, password, role }),
    me: () => request("GET", "/auth/me"),
    listUsers: () => request("GET", "/auth/users"),

    // Dashboard
    dashboard: () => request("GET", "/dashboard"),

    // Projects
    createProject: (data) => request("POST", "/projects", data),
    listProjects: () => request("GET", "/projects"),
    getProject: (id) => request("GET", `/projects/${id}`),
    updateProject: (id, data) => request("PUT", `/projects/${id}`, data),
    deleteProject: (id) => request("DELETE", `/projects/${id}`),
    addMember: (projectId, userId) => request("POST", `/projects/${projectId}/members`, { user_id: userId }),
    listMembers: (projectId) => request("GET", `/projects/${projectId}/members`),
    removeMember: (projectId, userId) => request("DELETE", `/projects/${projectId}/members/${userId}`),

    // Tasks
    createTask: (data) => request("POST", "/tasks", data),
    listTasks: (params = {}) => {
      const qs = new URLSearchParams();
      for (const [k, v] of Object.entries(params)) if (v !== undefined && v !== "") qs.set(k, v);
      return request("GET", `/tasks${qs.toString() ? "?" + qs.toString() : ""}`);
    },
    getTask: (id) => request("GET", `/tasks/${id}`),
    updateTask: (id, data) => request("PUT", `/tasks/${id}`, data),
    deleteTask: (id) => request("DELETE", `/tasks/${id}`),
    taskLogs: (id) => request("GET", `/tasks/${id}/logs`),
  };
})();