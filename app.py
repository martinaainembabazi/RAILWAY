import os
import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, request, jsonify, render_template_string

app = Flask(__name__)

# ──────────────────────────────────────────────
# Database helpers
# ──────────────────────────────────────────────

def get_db():
    """Open a new DB connection using the DATABASE_URL env var."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL environment variable is not set.")
    conn = psycopg2.connect(database_url, cursor_factory=RealDictCursor)
    return conn


def init_db():
    """Create the tasks table if it doesn't already exist."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS tasks (
            id          SERIAL PRIMARY KEY,
            title       VARCHAR(255) NOT NULL,
            description TEXT,
            completed   BOOLEAN DEFAULT FALSE,
            created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    cur.close()
    conn.close()


# ──────────────────────────────────────────────
# HTML Frontend (single-file, no extra templates)
# ──────────────────────────────────────────────

HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>TaskFlow — Railway PaaS Demo</title>
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: 'Segoe UI', system-ui, sans-serif; background: #f0f4f8; color: #1a202c; min-height: 100vh; }
    header { background: #4f46e5; color: white; padding: 1rem 2rem; display: flex; align-items: center; gap: 1rem; }
    header h1 { font-size: 1.5rem; font-weight: 700; }
    header span { font-size: 0.85rem; opacity: .75; }
    .container { max-width: 760px; margin: 2rem auto; padding: 0 1rem; }
    .card { background: white; border-radius: 12px; padding: 1.5rem; box-shadow: 0 1px 4px rgba(0,0,0,.08); margin-bottom: 1.5rem; }
    h2 { font-size: 1.1rem; font-weight: 600; margin-bottom: 1rem; color: #374151; }
    input, textarea { width: 100%; border: 1px solid #d1d5db; border-radius: 8px; padding: .6rem .9rem; font-size: .95rem; margin-bottom: .75rem; outline: none; transition: border .2s; }
    input:focus, textarea:focus { border-color: #4f46e5; }
    textarea { resize: vertical; min-height: 70px; }
    button { background: #4f46e5; color: white; border: none; border-radius: 8px; padding: .6rem 1.4rem; font-size: .9rem; cursor: pointer; font-weight: 600; transition: background .2s; }
    button:hover { background: #4338ca; }
    .btn-danger { background: #ef4444; } .btn-danger:hover { background: #dc2626; }
    .btn-success { background: #10b981; } .btn-success:hover { background: #059669; }
    .btn-sm { padding: .35rem .8rem; font-size: .8rem; }
    ul { list-style: none; }
    li { display: flex; align-items: flex-start; gap: 1rem; padding: .85rem 0; border-bottom: 1px solid #f3f4f6; }
    li:last-child { border-bottom: none; }
    .task-info { flex: 1; }
    .task-title { font-weight: 600; font-size: .95rem; }
    .task-title.done { text-decoration: line-through; color: #9ca3af; }
    .task-desc { font-size: .85rem; color: #6b7280; margin-top: .2rem; }
    .task-date { font-size: .75rem; color: #d1d5db; margin-top: .3rem; }
    .actions { display: flex; gap: .4rem; flex-shrink: 0; }
    .badge { display: inline-block; font-size: .72rem; padding: .15rem .55rem; border-radius: 999px; background: #dbeafe; color: #1d4ed8; font-weight: 600; }
    .badge.done { background: #d1fae5; color: #065f46; }
    #status { font-size: .85rem; color: #059669; margin-top: .5rem; min-height: 1.2rem; }
    .empty { text-align: center; color: #9ca3af; padding: 2rem 0; }
  </style>
</head>
<body>
  <header>
    <h1>⚡ TaskFlow</h1>
    <span>Deployed on Railway · Flask + PostgreSQL</span>
  </header>
  <div class="container">
    <div class="card">
      <h2>Add a New Task</h2>
      <input id="title" type="text" placeholder="Task title *" />
      <textarea id="desc" placeholder="Description (optional)"></textarea>
      <button onclick="createTask()">+ Add Task</button>
      <p id="status"></p>
    </div>
    <div class="card">
      <h2>All Tasks</h2>
      <ul id="task-list"><li class="empty">Loading…</li></ul>
    </div>
  </div>
  <script>
    const api = (path, opts={}) => fetch(path, { headers: {'Content-Type':'application/json'}, ...opts });
    const status = msg => { document.getElementById('status').textContent = msg; setTimeout(() => document.getElementById('status').textContent = '', 3000); };

    async function loadTasks() {
      const res = await api('/tasks');
      const tasks = await res.json();
      const ul = document.getElementById('task-list');
      if (!tasks.length) { ul.innerHTML = '<li class="empty">No tasks yet. Add one above!</li>'; return; }
      ul.innerHTML = tasks.map(t => `
        <li>
          <div class="task-info">
            <div class="task-title ${t.completed ? 'done' : ''}">${escHtml(t.title)}</div>
            ${t.description ? `<div class="task-desc">${escHtml(t.description)}</div>` : ''}
            <div class="task-date">${new Date(t.created_at).toLocaleString()}</div>
          </div>
          <div class="actions">
            <span class="badge ${t.completed ? 'done' : ''}">${t.completed ? 'Done' : 'Open'}</span>
            <button class="btn-success btn-sm" onclick="toggleTask(${t.id}, ${t.completed})">${t.completed ? 'Reopen' : '✓ Done'}</button>
            <button class="btn-danger btn-sm" onclick="deleteTask(${t.id})">✕</button>
          </div>
        </li>`).join('');
    }

    async function createTask() {
      const title = document.getElementById('title').value.trim();
      const description = document.getElementById('desc').value.trim();
      if (!title) { status('⚠ Title is required.'); return; }
      await api('/tasks', { method: 'POST', body: JSON.stringify({ title, description }) });
      document.getElementById('title').value = '';
      document.getElementById('desc').value = '';
      status('✅ Task added!');
      loadTasks();
    }

    async function toggleTask(id, completed) {
      await api(`/tasks/${id}`, { method: 'PUT', body: JSON.stringify({ completed: !completed }) });
      loadTasks();
    }

    async function deleteTask(id) {
      if (!confirm('Delete this task?')) return;
      await api(`/tasks/${id}`, { method: 'DELETE' });
      loadTasks();
    }

    function escHtml(str) {
      return str.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
    }

    loadTasks();
  </script>
</body>
</html>
"""


# ──────────────────────────────────────────────
# Routes
# ──────────────────────────────────────────────

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/tasks", methods=["GET"])
def get_tasks():
    """READ — list all tasks, newest first."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT * FROM tasks ORDER BY created_at DESC")
    tasks = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify([dict(t) for t in tasks])


@app.route("/tasks", methods=["POST"])
def create_task():
    """CREATE — add a new task."""
    data = request.get_json()
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()

    if not title:
        return jsonify({"error": "Title is required"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO tasks (title, description) VALUES (%s, %s) RETURNING *",
        (title, description)
    )
    task = dict(cur.fetchone())
    conn.commit()
    cur.close()
    conn.close()
    return jsonify(task), 201


@app.route("/tasks/<int:task_id>", methods=["PUT"])
def update_task(task_id):
    """UPDATE — edit title, description, or completion status."""
    data = request.get_json()
    fields = []
    values = []

    if "title" in data:
        fields.append("title = %s")
        values.append(data["title"].strip())
    if "description" in data:
        fields.append("description = %s")
        values.append(data["description"].strip())
    if "completed" in data:
        fields.append("completed = %s")
        values.append(bool(data["completed"]))

    if not fields:
        return jsonify({"error": "No fields to update"}), 400

    values.append(task_id)
    conn = get_db()
    cur = conn.cursor()
    cur.execute(
        f"UPDATE tasks SET {', '.join(fields)} WHERE id = %s RETURNING *",
        values
    )
    task = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not task:
        return jsonify({"error": "Task not found"}), 404
    return jsonify(dict(task))


@app.route("/tasks/<int:task_id>", methods=["DELETE"])
def delete_task(task_id):
    """DELETE — remove a task by ID."""
    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM tasks WHERE id = %s RETURNING id", (task_id,))
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if not deleted:
        return jsonify({"error": "Task not found"}), 404
    return jsonify({"message": f"Task {task_id} deleted"})


@app.route("/health")
def health():
    """Health-check endpoint (useful for Railway uptime checks)."""
    return jsonify({"status": "ok"})


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
