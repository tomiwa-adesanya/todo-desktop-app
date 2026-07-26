/**
 * app.js — Frontend logic for the To-Do desktop application.
 *
 * Handles task CRUD via the Flask API, renders the task list,
 * manages filtering/search, and drives the theme toggle.
 */

// =====================================================================
// DOM references
// =====================================================================

const taskList      = document.getElementById("task-list");
const emptyState    = document.getElementById("empty-state");
const searchInput   = document.getElementById("search-input");
const filterCat     = document.getElementById("filter-category");
const filterPri     = document.getElementById("filter-priority");
const filterStatus  = document.getElementById("filter-status");
const addBtn        = document.getElementById("add-task-btn");
const themeToggle   = document.getElementById("theme-toggle");
const themeIcon     = document.getElementById("theme-icon");

// Modal elements
const modalOverlay  = document.getElementById("modal-overlay");
const modalTitle    = document.getElementById("modal-title");
const modalClose    = document.getElementById("modal-close");
const modalCancel   = document.getElementById("modal-cancel");
const taskForm      = document.getElementById("task-form");
const taskIdField   = document.getElementById("task-id");

// Confirm-delete elements
const confirmOverlay = document.getElementById("confirm-overlay");
const confirmCancel  = document.getElementById("confirm-cancel");
const confirmDelete  = document.getElementById("confirm-delete");

// Will hold the ID of the task pending deletion.
let pendingDeleteId = null;

// =====================================================================
// API helpers
// =====================================================================

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  return res.json();
}

// =====================================================================
// Theme
// =====================================================================

function currentTheme() {
  return document.body.getAttribute("data-theme") || "light";
}

function applyThemeIcon() {
  // Show a sun icon in dark mode (click to go light) and vice-versa.
  themeIcon.src =
    currentTheme() === "dark"
      ? "/static/icons/ui/sun.png"
      : "/static/icons/ui/moon.png";
}

themeToggle.addEventListener("click", async () => {
  const next = currentTheme() === "dark" ? "light" : "dark";
  document.body.setAttribute("data-theme", next);
  applyThemeIcon();
  await api("/api/settings", {
    method: "PUT",
    body: JSON.stringify({ theme: next }),
  });
});

// Set the correct icon on first load.
applyThemeIcon();

// =====================================================================
// Categories dropdown
// =====================================================================

async function refreshCategories() {
  const cats = await api("/api/categories");
  const current = filterCat.value;
  filterCat.innerHTML = '<option value="">All categories</option>';
  cats.forEach((c) => {
    const opt = document.createElement("option");
    opt.value = c;
    opt.textContent = c;
    filterCat.appendChild(opt);
  });
  // Restore previous selection if it still exists.
  if (cats.includes(current)) filterCat.value = current;
}

// =====================================================================
// Render tasks
// =====================================================================

function formatDate(iso) {
  if (!iso) return "";
  const d = new Date(iso + "T00:00:00");
  return d.toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    year: "numeric",
  });
}

function renderTask(task) {
  const card = document.createElement("div");
  card.className = "task-card" + (task.completed ? " completed" : "");
  card.setAttribute("data-id", task.id);
  card.setAttribute("data-priority", task.priority);

  // -- Checkbox --
  const check = document.createElement("button");
  check.className = "task-check";
  check.title = task.completed ? "Mark active" : "Mark complete";
  const checkImg = document.createElement("img");
  checkImg.src = "/static/icons/ui/check.png";
  checkImg.alt = "";
  check.appendChild(checkImg);
  check.addEventListener("click", () => toggleComplete(task));

  // -- Content --
  const content = document.createElement("div");
  content.className = "task-content";

  const title = document.createElement("div");
  title.className = "task-title";
  title.textContent = task.title;
  content.appendChild(title);

  if (task.description) {
    const desc = document.createElement("div");
    desc.className = "task-desc";
    desc.textContent = task.description;
    content.appendChild(desc);
  }

  const meta = document.createElement("div");
  meta.className = "task-meta";  // container; children use .task-meta-item

  // Priority badge
  const badge = document.createElement("span");
  badge.className = "priority-badge " + task.priority;
  badge.textContent = task.priority;
  meta.appendChild(badge);

  // Due date
  if (task.due_date) {
    const due = document.createElement("span");
    due.className = "task-meta-item";
    const calIcon = document.createElement("img");
    calIcon.src = "/static/icons/ui/calendar.png";
    calIcon.alt = "";
    due.appendChild(calIcon);
    due.appendChild(document.createTextNode(formatDate(task.due_date)));
    meta.appendChild(due);
  }

  // Category
  if (task.category) {
    const cat = document.createElement("span");
    cat.className = "task-meta-item";
    const tagIcon = document.createElement("img");
    tagIcon.src = "/static/icons/ui/tag.png";
    tagIcon.alt = "";
    cat.appendChild(tagIcon);
    cat.appendChild(document.createTextNode(task.category));
    meta.appendChild(cat);
  }

  content.appendChild(meta);

  // -- Actions --
  const actions = document.createElement("div");
  actions.className = "task-actions";

  const editBtn = document.createElement("button");
  editBtn.className = "icon-btn";
  editBtn.title = "Edit";
  const editImg = document.createElement("img");
  editImg.src = "/static/icons/ui/edit.png";
  editImg.alt = "Edit";
  editBtn.appendChild(editImg);
  editBtn.addEventListener("click", () => openEditModal(task));

  const delBtn = document.createElement("button");
  delBtn.className = "icon-btn";
  delBtn.title = "Delete";
  const delImg = document.createElement("img");
  delImg.src = "/static/icons/ui/delete.png";
  delImg.alt = "Delete";
  delBtn.appendChild(delImg);
  delBtn.addEventListener("click", () => confirmDeleteTask(task.id));

  actions.appendChild(editBtn);
  actions.appendChild(delBtn);

  // Assemble
  card.appendChild(check);
  card.appendChild(content);
  card.appendChild(actions);

  return card;
}

async function loadTasks() {
  const params = new URLSearchParams();
  if (searchInput.value)  params.set("search", searchInput.value);
  if (filterCat.value)    params.set("category", filterCat.value);
  if (filterPri.value)    params.set("priority", filterPri.value);
  if (filterStatus.value) params.set("status", filterStatus.value);

  const tasks = await api("/api/tasks?" + params.toString());

  taskList.innerHTML = "";

  if (tasks.length === 0) {
    taskList.classList.add("hidden");
    emptyState.classList.remove("hidden");
  } else {
    emptyState.classList.add("hidden");
    taskList.classList.remove("hidden");
    tasks.forEach((t) => taskList.appendChild(renderTask(t)));
  }
}

// =====================================================================
// CRUD actions
// =====================================================================

async function toggleComplete(task) {
  await api(`/api/tasks/${task.id}`, {
    method: "PUT",
    body: JSON.stringify({ completed: task.completed ? 0 : 1 }),
  });
  loadTasks();
}

function confirmDeleteTask(id) {
  pendingDeleteId = id;
  confirmOverlay.classList.remove("hidden");
}

confirmCancel.addEventListener("click", () => {
  confirmOverlay.classList.add("hidden");
  pendingDeleteId = null;
});

confirmDelete.addEventListener("click", async () => {
  if (pendingDeleteId == null) return;
  const card = taskList.querySelector(`[data-id="${pendingDeleteId}"]`);
  if (card) {
    card.classList.add("removing");
    await new Promise((r) => setTimeout(r, 300));
  }
  await api(`/api/tasks/${pendingDeleteId}`, { method: "DELETE" });
  confirmOverlay.classList.add("hidden");
  pendingDeleteId = null;
  await refreshCategories();
  loadTasks();
});

// =====================================================================
// Modal — add / edit
// =====================================================================

function openAddModal() {
  modalTitle.textContent = "Add Task";
  taskForm.reset();
  taskIdField.value = "";
  document.getElementById("task-priority").value = "medium";
  modalOverlay.classList.remove("hidden");
  document.getElementById("task-title").focus();
}

function openEditModal(task) {
  modalTitle.textContent = "Edit Task";
  taskIdField.value = task.id;
  document.getElementById("task-title").value = task.title;
  document.getElementById("task-description").value = task.description || "";
  document.getElementById("task-due-date").value = task.due_date || "";
  document.getElementById("task-priority").value = task.priority;
  document.getElementById("task-category").value = task.category || "";
  modalOverlay.classList.remove("hidden");
  document.getElementById("task-title").focus();
}

function closeModal() {
  modalOverlay.classList.add("hidden");
}

addBtn.addEventListener("click", openAddModal);
modalClose.addEventListener("click", closeModal);
modalCancel.addEventListener("click", closeModal);

// Close modal on backdrop click.
modalOverlay.addEventListener("click", (e) => {
  if (e.target === modalOverlay) closeModal();
});

confirmOverlay.addEventListener("click", (e) => {
  if (e.target === confirmOverlay) {
    confirmOverlay.classList.add("hidden");
    pendingDeleteId = null;
  }
});

// Keyboard: Escape closes modals.
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    closeModal();
    confirmOverlay.classList.add("hidden");
    pendingDeleteId = null;
  }
});

taskForm.addEventListener("submit", async (e) => {
  e.preventDefault();

  const data = {
    title:       document.getElementById("task-title").value,
    description: document.getElementById("task-description").value,
    due_date:    document.getElementById("task-due-date").value,
    priority:    document.getElementById("task-priority").value,
    category:    document.getElementById("task-category").value,
  };

  const id = taskIdField.value;
  if (id) {
    await api(`/api/tasks/${id}`, {
      method: "PUT",
      body: JSON.stringify(data),
    });
  } else {
    await api("/api/tasks", {
      method: "POST",
      body: JSON.stringify(data),
    });
  }

  closeModal();
  await refreshCategories();
  loadTasks();
});

// =====================================================================
// Filters & search
// =====================================================================

let searchTimeout;
searchInput.addEventListener("input", () => {
  clearTimeout(searchTimeout);
  searchTimeout = setTimeout(loadTasks, 250);
});

filterCat.addEventListener("change", loadTasks);
filterPri.addEventListener("change", loadTasks);
filterStatus.addEventListener("change", loadTasks);

// =====================================================================
// Initial load
// =====================================================================

(async () => {
  await refreshCategories();
  await loadTasks();
})();
