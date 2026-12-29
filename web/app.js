"use strict";

const state = { dashboard: null, analytics: null, incidents: [], resources: [], tasks: [], activity: [] };
const INCIDENT_STATUSES = ["Open", "Monitoring", "Contained", "Resolved"];
const RESOURCE_STATUSES = ["Available", "Assigned", "Out of service"];
const TASK_STATUSES = ["Planned", "Active", "Blocked", "Completed"];
let toastTimer;

const byId = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
}[character]));
const priorityClass = (value) => ({ P1: "priority-p1", P2: "priority-p2", P3: "priority-p3", P4: "priority-p4" }[value] || "priority-p4");
const statusClass = (value) => "status-" + String(value || "").toLowerCase().replace(/[^a-z]+/g, "-").replace(/^-|-$/g, "");
const formatTime = (value) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" }).format(date);
};
const formatDate = (value) => {
  if (!value) return "No due date";
  const date = new Date(value + "T00:00:00");
  return Number.isNaN(date.getTime()) ? "No due date" : new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
};
const iconForKind = (kind) => ({ Team: "◎", Vehicle: "▱", Equipment: "⌘", Supply: "▤", Facility: "⌂" }[kind] || "◈");

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body ? { "Content-Type": "application/json" } : {}), ...(options.headers || {}) },
    cache: "no-store"
  });
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(body?.error?.message || "The request could not be completed.");
  return body;
}

function toast(message, isError = false) {
  const element = byId("toast");
  element.textContent = message;
  element.classList.toggle("is-error", isError);
  element.classList.add("is-visible");
  window.clearTimeout(toastTimer);
  toastTimer = window.setTimeout(() => element.classList.remove("is-visible"), 3400);
}

function setLoadingMetrics() {
  ["metric-open", "metric-critical", "metric-resources", "metric-tasks", "metric-resolved",
   "total-incidents", "total-resources", "total-tasks"].forEach((id) => { byId(id).textContent = "—"; });
}

function renderMetrics() {
  const data = state.dashboard || {};
  byId("metric-open").textContent = data.open_incidents ?? 0;
  byId("metric-critical").textContent = data.critical_incidents ?? 0;
  byId("metric-resources").textContent = data.available_resources ?? 0;
  byId("metric-tasks").textContent = data.active_tasks ?? 0;
  byId("metric-resolved").textContent = data.resolved_today ?? 0;
  byId("total-incidents").textContent = data.incident_count ?? 0;
  byId("total-resources").textContent = data.resource_count ?? 0;
  byId("total-tasks").textContent = data.task_count ?? 0;
  byId("incident-count").textContent = (data.incident_count ?? 0) + " RECORDS";
  byId("resource-count").textContent = (data.resource_count ?? 0) + " RECORDS";
  byId("task-count").textContent = (data.task_count ?? 0) + " RECORDS";
}

function renderIncidents() {
  const list = byId("incidents-list");
  const query = byId("incident-search").value.trim().toLowerCase();
  const filter = byId("incident-filter").value;
  const priorityFilter = byId("incident-priority-filter").value;
  const categoryFilter = byId("incident-category-filter").value;
  const filtered = state.incidents.filter((incident) => {
    const matchesQuery = !query || (incident.title + " " + incident.location).toLowerCase().includes(query);
    const matchesStatus = filter === "All" || incident.status === filter;
    const matchesPriority = priorityFilter === "All" || incident.priority === priorityFilter;
    const matchesCategory = categoryFilter === "All" || incident.category === categoryFilter;
    return matchesQuery && matchesStatus && matchesPriority && matchesCategory;
  });
  if (!filtered.length) {
    list.innerHTML = '<div class="empty-state">' + (state.incidents.length ? "No incidents match this filter." : "No incidents registered. Start by adding the first incident record.") + "</div>";
    return;
  }
  list.innerHTML = filtered.map((incident) => {
    const statusOptions = INCIDENT_STATUSES.map((status) => '<option value="' + status + '"' + (incident.status === status ? " selected" : "") + ">" + status + "</option>").join("");
    return '<article class="record-card"><div class="record-main">' +
      '<div class="record-tags"><span class="priority-tag ' + priorityClass(incident.priority) + '">' + escapeHtml(incident.priority) + '</span>' +
      '<span class="status-tag ' + statusClass(incident.status) + '">' + escapeHtml(incident.status) + '</span>' +
      '<span class="kind-tag">' + escapeHtml(incident.category) + "</span></div>" +
      '<h4 class="record-title">' + escapeHtml(incident.title) + "</h4>" +
      '<div class="record-meta"><span><svg viewBox="0 0 16 16" aria-hidden="true"><path d="M13 6.7c0 3.2-5 7-5 7s-5-3.8-5-7a5 5 0 1 1 10 0Z"/><circle cx="8" cy="6.5" r="1.5"/></svg>' + escapeHtml(incident.location) + '</span><span>Updated ' + escapeHtml(formatTime(incident.updated_at)) + "</span></div>" +
      (incident.summary ? '<p class="record-summary">' + escapeHtml(incident.summary) + "</p>" : "") +
      '</div><div class="record-control"><label for="incident-status-' + escapeHtml(incident.id) + '">Update status</label><select id="incident-status-' + escapeHtml(incident.id) + '" data-incident-status data-id="' + escapeHtml(incident.id) + '">' + statusOptions + "</select></div></article>";
  }).join("");
}

function renderResources() {
  const grid = byId("resources-grid");
  if (!state.resources.length) {
    grid.innerHTML = '<div class="empty-state">No resources registered. Add a team, vehicle, equipment, supply, or facility record.</div>';
    return;
  }
  grid.innerHTML = state.resources.map((resource) => {
    const options = RESOURCE_STATUSES.map((status) => '<option value="' + status + '"' + (resource.status === status ? " selected" : "") + ">" + status + "</option>").join("");
    return '<article class="resource-card"><div class="resource-top"><span class="resource-icon" aria-hidden="true">' + iconForKind(resource.kind) + '</span><span class="status-tag ' + statusClass(resource.status) + '">' + escapeHtml(resource.status) + "</span></div>" +
      '<h4>' + escapeHtml(resource.name) + "</h4><p>" + escapeHtml(resource.kind) + " · " + escapeHtml(resource.location) + "</p>" +
      (resource.notes ? '<p class="record-summary">' + escapeHtml(resource.notes) + "</p>" : "") +
      '<div class="resource-bottom"><label for="resource-status-' + escapeHtml(resource.id) + '">Set status</label><select id="resource-status-' + escapeHtml(resource.id) + '" data-resource-status data-id="' + escapeHtml(resource.id) + '">' + options + "</select></div></article>";
  }).join("");
}

function renderTasks() {
  const list = byId("tasks-list");
  if (!state.tasks.length) {
    list.innerHTML = '<div class="empty-state">No follow-up tasks yet. Create a task and link it to an incident.</div>';
    return;
  }
  const incidents = new Map(state.incidents.map((item) => [item.id, item.title]));
  const overdueIds = new Set((state.analytics?.overdue_items || []).map((item) => item.id));
  const upcomingIds = new Set((state.analytics?.upcoming_items || []).map((item) => item.id));
  const sortMode = byId("task-sort").value;
  const priorityRank = { P1: 1, P2: 2, P3: 3, P4: 4 };
  const tasks = [...state.tasks].sort((left, right) => {
    const leftDone = left.status === "Completed";
    const rightDone = right.status === "Completed";
    if (leftDone !== rightDone) return leftDone ? 1 : -1;
    if (sortMode === "priority") {
      const priorityDiff = (priorityRank[left.priority] || 5) - (priorityRank[right.priority] || 5);
      if (priorityDiff) return priorityDiff;
    } else if (sortMode === "updated") {
      const updatedDiff = String(right.updated_at).localeCompare(String(left.updated_at));
      if (updatedDiff) return updatedDiff;
    } else {
      const leftDue = left.due_date || "9999-12-31";
      const rightDue = right.due_date || "9999-12-31";
      const dueDiff = leftDue.localeCompare(rightDue);
      if (dueDiff) return dueDiff;
    }
    return left.title.localeCompare(right.title);
  });
  list.innerHTML = tasks.map((task) => {
    const incidentTitle = incidents.get(task.incident_id) || "Incident record unavailable";
    const options = TASK_STATUSES.map((status) => '<option value="' + status + '"' + (task.status === status ? " selected" : "") + ">" + status + "</option>").join("");
    let dueFlag = "";
    if (overdueIds.has(task.id)) {
      dueFlag = '<span class="task-date-flag is-overdue">Overdue</span>';
    } else if (task.due_date && task.due_date === state.analytics?.as_of) {
      dueFlag = '<span class="task-date-flag is-today">Due today</span>';
    } else if (upcomingIds.has(task.id)) {
      dueFlag = '<span class="task-date-flag is-upcoming">Due soon</span>';
    }
    return '<article class="task-row"><div class="task-info"><strong>' + escapeHtml(task.title) + '</strong><span>' + escapeHtml(incidentTitle) + "</span></div>" +
      '<span class="task-assignee">' + escapeHtml(task.assignee) + '</span><span class="task-date"><span>' + escapeHtml(formatDate(task.due_date)) + '</span>' + dueFlag + '</span>' +
      '<label class="task-status-control" for="task-status-' + escapeHtml(task.id) + '"><span class="sr-only">Update status for ' + escapeHtml(task.title) + '</span><select id="task-status-' + escapeHtml(task.id) + '" data-task-status data-id="' + escapeHtml(task.id) + '">' + options + "</select></label></article>";
  }).join("");
}

function renderActivity() {
  const list = byId("activity-list");
  if (!state.activity.length) {
    list.innerHTML = '<div class="empty-state">Activity will appear here as records are created or updated.</div>';
    return;
  }
  const symbol = (item) => ({ incident: "!", resource: "◈", task: "↗" }[item.entity_type] || "·");
  list.innerHTML = state.activity.slice(0, 12).map((item) =>
    '<article class="activity-item"><span class="activity-icon" aria-hidden="true">' + symbol(item) + '</span><div><strong>' + escapeHtml(item.action) +
    '</strong><p>' + escapeHtml(item.detail) + '</p></div><time datetime="' + escapeHtml(item.timestamp) + '">' + escapeHtml(formatTime(item.timestamp)) + "</time></article>"
  ).join("");
}

function updateTaskIncidentOptions() {
  const select = byId("task-incident");
  const previous = select.value;
  select.innerHTML = '<option value="">Select an incident</option>' + state.incidents
    .filter((incident) => incident.status !== "Resolved")
    .map((incident) => '<option value="' + escapeHtml(incident.id) + '">' + escapeHtml(incident.title) + " · " + escapeHtml(incident.location) + "</option>")
    .join("");
  if (state.incidents.some((incident) => incident.id === previous && incident.status !== "Resolved")) select.value = previous;
  const disabled = select.options.length <= 1;
  select.disabled = disabled;
  byId("new-task-button").disabled = disabled;
}

function render() {
  renderMetrics();
  renderIncidents();
  if (window.DragonAnalytics && state.analytics) window.DragonAnalytics.render(state.analytics);
  renderResources();
  renderTasks();
  renderActivity();
  updateTaskIncidentOptions();
  byId("last-updated").textContent = "Updated " + new Intl.DateTimeFormat(undefined, { timeStyle: "short" }).format(new Date());
}

async function load() {
  const refresh = byId("refresh-button");
  refresh.disabled = true;
  try {
    const [data, analytics] = await Promise.all([api("/api/dashboard"), api("/api/analytics")]);
    state.dashboard = data;
    state.analytics = analytics;
    state.incidents = data.incidents || [];
    state.resources = data.resources || [];
    state.tasks = data.tasks || [];
    state.activity = data.recent_activity || [];
    render();
    byId("workspace-date").textContent = new Intl.DateTimeFormat(undefined, { dateStyle: "full" }).format(new Date());
    document.querySelector(".local-indicator").innerHTML = '<span class="pulse-dot"></span> LOCAL WORKSPACE';
  } catch (error) {
    document.querySelector(".local-indicator").textContent = "CONNECTION UNAVAILABLE";
    byId("last-updated").textContent = "Unable to load local data";
    toast(error.message, true);
  } finally {
    refresh.disabled = false;
  }
}

async function exportBackup() {
  const button = byId("export-button");
  button.disabled = true;
  try {
    const backup = await api("/api/export");
    const blob = new Blob([JSON.stringify(backup, null, 2) + "\n"], { type: "application/json" });
    const downloadUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = downloadUrl;
    link.download = "dragon-backup-" + new Date().toISOString().replace(/[:.]/g, "-") + ".json";
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(downloadUrl), 1000);
    toast("Backup downloaded. Store it in a secure location.");
  } catch (error) {
    toast(error.message, true);
  } finally {
    button.disabled = false;
  }
}

function openDialog(id) {
  const dialog = byId(id);
  if (!dialog) return;
  if (id === "task-dialog" && byId("task-incident").disabled) {
    toast("Register an open incident before creating a task.", true);
    return;
  }
  if (typeof dialog.showModal === "function") dialog.showModal();
  else toast("This browser does not support the dialog interface.", true);
}

async function submitForm(form, path, dialogId, successMessage) {
  const submit = form.querySelector('button[type="submit"]');
  submit.disabled = true;
  try {
    const payload = Object.fromEntries(new FormData(form).entries());
    await api(path, { method: "POST", body: JSON.stringify(payload) });
    form.reset();
    byId(dialogId).close();
    toast(successMessage);
    await load();
  } catch (error) {
    toast(error.message, true);
  } finally {
    submit.disabled = false;
  }
}

document.addEventListener("click", (event) => {
  const clearFilters = event.target.closest("#clear-incident-filters");
  if (clearFilters) {
    byId("incident-search").value = "";
    byId("incident-filter").value = "All";
    byId("incident-priority-filter").value = "All";
    byId("incident-category-filter").value = "All";
    renderIncidents();
    toast("Incident filters cleared.");
  }
  const analyticsFilter = event.target.closest("[data-analytics-filter]");
  if (analyticsFilter) {
    const filterControl = {
      status: "incident-filter",
      priority: "incident-priority-filter",
      category: "incident-category-filter"
    }[analyticsFilter.dataset.analyticsFilter];
    if (filterControl) {
      byId(filterControl).value = analyticsFilter.dataset.filterValue;
      byId("incident-search").value = "";
      renderIncidents();
      byId("incidents").scrollIntoView({ behavior: "smooth", block: "start" });
      toast("Incident register filtered by " + analyticsFilter.dataset.analyticsFilter + ".");
    }
  }
  const opener = event.target.closest("[data-open-dialog]");
  if (opener) openDialog(opener.dataset.openDialog);
  const closer = event.target.closest("[data-close-dialog]");
  if (closer) closer.closest("dialog")?.close();
});

document.addEventListener("change", async (event) => {
  const target = event.target;
  const incidentId = target.dataset.id;
  if (!incidentId) return;
  try {
    if (target.matches("[data-incident-status]")) {
      await api("/api/incidents/" + encodeURIComponent(incidentId), { method: "PATCH", body: JSON.stringify({ status: target.value }) });
      toast("Incident status updated.");
      await load();
    } else if (target.matches("[data-resource-status]")) {
      await api("/api/resources/" + encodeURIComponent(incidentId), { method: "PATCH", body: JSON.stringify({ status: target.value }) });
      toast("Resource status updated.");
      await load();
    } else if (target.matches("[data-task-status]")) {
      await api("/api/tasks/" + encodeURIComponent(incidentId), { method: "PATCH", body: JSON.stringify({ status: target.value }) });
      toast("Task status updated.");
      await load();
    }
  } catch (error) {
    toast(error.message, true);
    await load();
  }
});

byId("incident-search").addEventListener("input", renderIncidents);
byId("incident-filter").addEventListener("change", renderIncidents);
byId("incident-priority-filter").addEventListener("change", renderIncidents);
byId("incident-category-filter").addEventListener("change", renderIncidents);
byId("task-sort").addEventListener("change", renderTasks);
byId("refresh-button").addEventListener("click", load);
byId("export-button").addEventListener("click", exportBackup);
byId("incident-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!event.currentTarget.reportValidity()) return;
  submitForm(event.currentTarget, "/api/incidents", "incident-dialog", "Incident record saved.");
});
byId("resource-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!event.currentTarget.reportValidity()) return;
  submitForm(event.currentTarget, "/api/resources", "resource-dialog", "Resource record saved.");
});
byId("task-form").addEventListener("submit", (event) => {
  event.preventDefault();
  if (!event.currentTarget.reportValidity()) return;
  submitForm(event.currentTarget, "/api/tasks", "task-dialog", "Follow-up task created.");
});

setLoadingMetrics();
load();
