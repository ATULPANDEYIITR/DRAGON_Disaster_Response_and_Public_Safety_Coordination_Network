"use strict";

(() => {
  const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (character) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[character]));

  const formatDate = (value) => {
    if (!value) return "No due date";
    const parsed = new Date(value + "T00:00:00Z");
    if (Number.isNaN(parsed.getTime())) return "No due date";
    return new Intl.DateTimeFormat(undefined, {
      day: "numeric", month: "short", year: "numeric", timeZone: "UTC"
    }).format(parsed);
  };

  const toneFor = (label) => ({
    P1: "tone-red", P2: "tone-amber", P3: "tone-blue", P4: "tone-violet",
    Open: "tone-red", Monitoring: "tone-blue", Contained: "tone-teal", Resolved: "tone-violet",
    Available: "tone-teal", Assigned: "tone-blue", "Out of service": "tone-red",
    Planned: "tone-blue", Active: "tone-cyan", Blocked: "tone-red", Completed: "tone-teal",
    Weather: "tone-cyan", Fire: "tone-red", Flood: "tone-blue", Medical: "tone-violet",
    Infrastructure: "tone-amber", "Hazardous materials": "tone-amber", Other: "tone-violet"
  }[label] || "tone-cyan");

  function chartRows(rows, filterName = "") {
    if (!Array.isArray(rows) || !rows.length) return '<div class="analytics-empty">No records available for this view.</div>';
    const maximum = Math.max(1, ...rows.map((item) => Number(item.count) || 0));
    return rows.map((item) => {
      const count = Math.max(0, Number(item.count) || 0);
      const width = Math.max(0, Math.min(100, (count / maximum) * 100));
      const clickable = filterName && ["status", "priority", "category"].includes(filterName);
      const tag = clickable ? "button" : "div";
      const attrs = clickable
        ? ' type="button" class="chart-row chart-row-button" data-analytics-filter="' + filterName +
          '" data-filter-value="' + escapeHtml(item.label) + '" aria-label="Filter incidents by ' +
          filterName + ': ' + escapeHtml(item.label) + '"'
        : ' class="chart-row"';
      return '<' + tag + attrs + '><span class="chart-label">' + escapeHtml(item.label) +
        '</span><span class="chart-count">' + count + '</span><span class="chart-track">' +
        '<svg viewBox="0 0 100 8" preserveAspectRatio="none" aria-hidden="true"><rect class="chart-fill ' +
        toneFor(item.label) + '" x="0" y="0" width="' + width.toFixed(2) + '" height="8" rx="4"/></svg>' +
        '</span></' + tag + '>';
    }).join("");
  }

  function panel(title, eyebrow, rows, filterName = "") {
    return '<article class="panel analytics-panel"><div class="analytics-panel-heading"><div>' +
      '<span class="analytics-overline">' + escapeHtml(eyebrow) + '</span><h3>' +
      escapeHtml(title) + '</h3></div><span class="panel-mark" aria-hidden="true">DR</span></div>' +
      '<div class="chart-list">' + chartRows(rows, filterName) + '</div></article>';
  }

  function summaryCards(summary) {
    const cards = [
      ["OVERDUE TASKS", summary.overdue_tasks, "Needs follow-up", "tone-coral"],
      ["DUE TODAY", summary.due_today_tasks, "Scheduled for today", "tone-amber"],
      ["DUE IN 7 DAYS", summary.due_next_7_days, "Upcoming workload", "tone-cyan"],
      ["TASK COMPLETION", summary.task_completion_rate + "%", "Completed / registered", "tone-violet"],
      ["RESOURCE AVAILABILITY", summary.resource_availability_rate + "%", "Marked available", "tone-teal"]
    ];
    return cards.map((item) =>
      '<article class="analytics-kpi ' + item[3] + '"><span class="analytics-kpi-label">' +
      item[0] + '</span><strong class="analytics-kpi-value">' + escapeHtml(item[1]) +
      '</strong><span class="analytics-kpi-foot">' + item[2] + '</span></article>'
    ).join("");
  }

  function workloadRows(rows) {
    if (!Array.isArray(rows) || !rows.length) return '<div class="analytics-empty">No assigned work has been recorded.</div>';
    const max = Math.max(1, ...rows.map((row) => Number(row.open_tasks) || 0));
    return rows.map((row) => {
      const count = Math.max(0, Number(row.open_tasks) || 0);
      const width = Math.min(100, (count / max) * 100);
      return '<div class="workload-item"><div class="workload-top"><span class="workload-name">' +
        escapeHtml(row.assignee) + '</span><span class="workload-meta">' + count +
        ' open</span></div><div class="workload-bar"><svg viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">' +
        '<rect x="0" y="0" width="' + width.toFixed(2) + '" height="6" rx="3"/></svg></div>' +
        '<div class="workload-foot"><span>' + Number(row.active_or_blocked || 0) +
        ' active / blocked</span><span>' + Number(row.overdue_tasks || 0) + ' overdue</span></div></div>';
    }).join("");
  }

  function dueRows(overdue, upcoming) {
    const overdueItems = Array.isArray(overdue) ? overdue : [];
    const upcomingItems = Array.isArray(upcoming) ? upcoming : [];
    if (!overdueItems.length && !upcomingItems.length) {
      return '<div class="analytics-empty">No overdue or near-term due dates are recorded.</div>';
    }
    const row = (item, isOverdue) =>
      '<div class="risk-item ' + (isOverdue ? "overdue" : "upcoming") + '">' +
      '<span class="risk-marker" aria-hidden="true"></span><div><strong class="risk-title">' +
      escapeHtml(item.title) + '</strong><span class="risk-subtitle">' +
      escapeHtml(item.incident_title) + ' · ' + escapeHtml(item.assignee) +
      '</span><span class="risk-due">' + (isOverdue ? "OVERDUE · " : "DUE · ") +
      escapeHtml(formatDate(item.due_date)) + '</span></div></div>';
    return overdueItems.map((item) => row(item, true)).join("") +
      upcomingItems.map((item) => row(item, false)).join("");
  }

  function render(data) {
    if (!data || !data.summary) return;
    const byId = (id) => document.getElementById(id);
    const summary = data.summary;
    byId("analytics-as-of").textContent = "UTC · " + data.as_of;
    byId("analytics-summary").innerHTML = summaryCards(summary);
    byId("analytics-charts").innerHTML = [
      panel("Incident status", "SITUATION", data.incident_status, "status"),
      panel("Priority distribution", "PRIORITY MIX", data.incident_priority, "priority"),
      panel("Incident categories", "RECORDED TYPES", data.incident_category, "category"),
      panel("Resource readiness", "RECORDED CAPACITY", data.resource_status),
      panel("Task lifecycle", "FOLLOW-UP FLOW", data.task_status)
    ].join("");
    byId("analytics-workload").innerHTML = workloadRows(data.workload);
    byId("analytics-overdue-count").textContent = Number(summary.overdue_tasks || 0) + " overdue";
    byId("analytics-overdue").innerHTML = dueRows(data.overdue_items, data.upcoming_items);
    byId("analytics-disclaimer").textContent = data.notes?.operational_warning ||
      "Metrics reflect local records only and do not independently verify field conditions.";
  }

  window.DragonAnalytics = { render };
})();
