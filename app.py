import os
from urllib.parse import urlparse
import psycopg2
import pycharmhy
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


def get_db_target_info():
    """Return non-sensitive connection target details for debugging."""
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        return {"database_url_set": False}

    parsed = urlparse(database_url)
    return {
        "database_url_set": True,
        "scheme": parsed.scheme,
        "host": parsed.hostname,
        "port": parsed.port,
        "database": parsed.path.lstrip("/") if parsed.path else "",
    }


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
  <title>do the thing.</title>
  <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans:wght@400;500;600&display=swap" rel="stylesheet" />
  <style>
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

    :root {
      --ink:    #1a1a18;
      --paper:  #f7f4ee;
      --muted:  #9e9a90;
      --line:   #dedad2;
      --accent: #c84b2f;
      --done:   #5a7a52;
      --mono: 'IBM Plex Mono', monospace;
      --sans: 'IBM Plex Sans', sans-serif;
    }

    body {
      font-family: var(--sans);
      background: var(--paper);
      color: var(--ink);
      min-height: 100vh;
    }

    /* ── top bar ── */
    .topbar {
      border-bottom: 2px solid var(--ink);
      padding: .75rem 2rem;
      display: flex;
      align-items: baseline;
      justify-content: space-between;
    }
    .topbar-logo {
      font-family: var(--mono);
      font-size: 1rem;
      font-weight: 500;
      letter-spacing: -.02em;
    }
    .topbar-logo span { color: var(--accent); }
    .topbar-meta {
      font-family: var(--mono);
      font-size: .7rem;
      color: var(--muted);
    }

    /* ── layout ── */
    .wrap {
      max-width: 680px;
      margin: 0 auto;
      padding: 2.5rem 1.5rem 4rem;
    }

    .page-title {
      font-family: var(--mono);
      font-size: .72rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: .1em;
      margin-bottom: 2rem;
      padding-bottom: .6rem;
      border-bottom: 1px solid var(--line);
    }

    /* ── input area ── */
    .input-block { margin-bottom: 3rem; }

    .field-label {
      font-family: var(--mono);
      font-size: .72rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: .08em;
      display: block;
      margin-bottom: .4rem;
    }

    input[type=text], textarea {
      width: 100%;
      background: transparent;
      border: none;
      border-bottom: 1.5px solid var(--ink);
      padding: .5rem 0 .4rem;
      font-family: var(--sans);
      font-size: 1rem;
      color: var(--ink);
      outline: none;
      margin-bottom: 1.4rem;
      transition: border-color .15s;
      border-radius: 0;
    }
    input[type=text]:focus, textarea:focus { border-bottom-color: var(--accent); }
    textarea { resize: none; min-height: 56px; line-height: 1.5; }
    input::placeholder, textarea::placeholder { color: var(--muted); }

    .add-btn {
      font-family: var(--mono);
      font-size: .8rem;
      font-weight: 500;
      background: var(--ink);
      color: var(--paper);
      border: none;
      padding: .55rem 1.4rem;
      cursor: pointer;
      letter-spacing: .04em;
      transition: background .15s;
    }
    .add-btn:hover { background: var(--accent); }

    #status {
      font-family: var(--mono);
      font-size: .75rem;
      color: var(--done);
      margin-top: .75rem;
      min-height: 1rem;
    }

    /* ── task list ── */
    .list-header {
      display: flex;
      align-items: baseline;
      justify-content: space-between;
      margin-bottom: 1rem;
    }
    .list-heading {
      font-family: var(--mono);
      font-size: .72rem;
      color: var(--muted);
      text-transform: uppercase;
      letter-spacing: .1em;
    }
    #count {
      font-family: var(--mono);
      font-size: .72rem;
      color: var(--muted);
    }

    ul { list-style: none; }

    li {
      display: grid;
      grid-template-columns: 1.6rem 1fr auto;
      align-items: start;
      gap: .75rem;
      padding: 1rem 0;
      border-bottom: 1px solid var(--line);
    }
    li:last-child { border-bottom: none; }

    /* task number */
    .num {
      font-family: var(--mono);
      font-size: .7rem;
      color: var(--muted);
      padding-top: .18rem;
    }

    .task-body { flex: 1; }
    .task-title {
      font-size: .97rem;
      font-weight: 500;
      line-height: 1.4;
      color: var(--ink);
    }
    .task-title.done {
      text-decoration: line-through;
      color: var(--muted);
    }
    .task-desc {
      font-size: .83rem;
      color: var(--muted);
      margin-top: .25rem;
      line-height: 1.5;
    }
    .task-date {
      font-family: var(--mono);
      font-size: .65rem;
      color: var(--line);
      margin-top: .4rem;
    }

    /* action buttons */
    .actions { display: flex; gap: .4rem; align-items: flex-start; padding-top: .1rem; }

    .btn-check, .btn-del {
      font-family: var(--mono);
      font-size: .7rem;
      border: 1px solid var(--line);
      background: transparent;
      color: var(--muted);
      padding: .25rem .6rem;
      cursor: pointer;
      transition: all .15s;
    }
    .btn-check:hover { border-color: var(--done); color: var(--done); }
    .btn-del:hover   { border-color: var(--accent); color: var(--accent); }
    .btn-check.active { background: var(--done); border-color: var(--done); color: #fff; }

    .empty {
      font-family: var(--mono);
      font-size: .82rem;
      color: var(--muted);
      padding: 2rem 0;
      grid-column: 1/-1;
      text-align: center;
      border-bottom: none !important;
    }
  </style>
</head>
<body>

  <div class="topbar">
    <div class="topbar-logo">do<span>.</span>it</div>
    <div class="topbar-meta">flask + postgres / railway</div>
  </div>

  <div class="wrap">
    <p class="page-title">task manager</p>

    <div class="input-block">
      <label class="field-label" for="title">what needs doing</label>
      <input id="title" type="text" placeholder="e.g. finish the assignment" autocomplete="off" />

      <label class="field-label" for="desc">any notes</label>
      <textarea id="desc" placeholder="optional context..."></textarea>

      <button class="add-btn" onclick="createTask()">+ add task</button>
      <p id="status"></p>
    </div>

    <div class="list-header">
      <span class="list-heading">open items</span>
      <span id="count"></span>
    </div>
    <ul id="task-list">
      <li><span class="empty">loading...</span></li>
    </ul>
  </div>

  <script>
    const api = (path, opts={}) => fetch(path, { headers: {'Content-Type':'application/json'}, ...opts });
    const setStatus = msg => {
      document.getElementById('status').textContent = msg;
      setTimeout(() => document.getElementById('status').textContent = '', 3000);
    };

    function fmtDate(str) {
      const d = new Date(str);
      return d.toLocaleDateString('en-GB', { day:'2-digit', month:'short', year:'numeric' })
             + ' ' + d.toLocaleTimeString('en-GB', { hour:'2-digit', minute:'2-digit' });
    }

    async function loadTasks() {
      const res  = await api('/tasks');
      const tasks = await res.json();
      const ul   = document.getElementById('task-list');
      const open = tasks.filter(t => !t.completed).length;
      document.getElementById('count').textContent =
        tasks.length ? open + ' of ' + tasks.length + ' open' : '';

      if (!tasks.length) {
        ul.innerHTML = '<li><span class="empty">nothing here yet — add your first task above.</span></li>';
        return;
      }
      ul.innerHTML = tasks.map((t, i) => `
        <li>
          <span class="num">${String(i + 1).padStart(2, '0')}</span>
          <div class="task-body">
            <div class="task-title ${t.completed ? 'done' : ''}">${escHtml(t.title)}</div>
            ${t.description ? `<div class="task-desc">${escHtml(t.description)}</div>` : ''}
            <div class="task-date">${fmtDate(t.created_at)}</div>
          </div>
          <div class="actions">
            <button class="btn-check ${t.completed ? 'active' : ''}"
              onclick="toggleTask(${t.id}, ${t.completed})">${t.completed ? 'done' : 'mark done'}</button>
            <button class="btn-del" onclick="deleteTask(${t.id})">del</button>
          </div>
        </li>`).join('');
    }

    async function createTask() {
      const title = document.getElementById('title').value.trim();
      const description = document.getElementById('desc').value.trim();
      if (!title) { setStatus('! title is required.'); return; }
      await api('/tasks', { method: 'POST', body: JSON.stringify({ title, description }) });
      document.getElementById('title').value = '';
      document.getElementById('desc').value = '';
      setStatus('added.');
      loadTasks();
    }

    async function toggleTask(id, completed) {
      await api(`/tasks/${id}`, { method: 'PUT', body: JSON.stringify({ completed: !completed }) });
      loadTasks();
    }

    async function deleteTask(id) {
      if (!confirm('remove this task?')) return;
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


@app.route("/debug/db")
def debug_db():
    """Debug endpoint to verify the active DB target and task count."""
    target = get_db_target_info()
    if not target.get("database_url_set"):
        return jsonify({
            "ok": False,
            "error": "DATABASE_URL is not set",
            "target": target,
        }), 500

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*)::int AS total FROM tasks")
    total = cur.fetchone()["total"]
    cur.execute("SELECT id, title, created_at FROM tasks ORDER BY created_at DESC LIMIT 1")
    latest = cur.fetchone()
    cur.close()
    conn.close()

    return jsonify({
        "ok": True,
        "target": target,
        "tasks_total": total,
        "latest_task": dict(latest) if latest else None,
    })


# ──────────────────────────────────────────────
# Entry point
# ──────────────────────────────────────────────

if __name__ == "__main__":
    init_db()
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)
