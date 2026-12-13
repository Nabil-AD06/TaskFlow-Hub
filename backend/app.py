"""API REST de TaskFlow (Flask + PostgreSQL)."""
import os
from contextlib import closing

import psycopg2
import psycopg2.extras
from flask import Flask, jsonify, request

app = Flask(__name__)

# hhhh
def get_conn():
    """Ouvre une connexion PostgreSQL. Tous les paramètres viennent de l'environnement."""
    return psycopg2.connect(
        host=os.environ["DB_HOST"],
        port=os.environ.get("DB_PORT", "5432"),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        connect_timeout=3,
    )


def run(sql, params=(), fetch="all"):
    """Exécute une requête et valide la transaction. fetch: 'all' | 'one' | None."""
    with closing(get_conn()) as conn:
        with conn:  # commit automatique, rollback en cas d'erreur
            with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
                cur.execute(sql, params)
                if fetch == "all":
                    return cur.fetchall()
                if fetch == "one":
                    return cur.fetchone()
                return cur.rowcount


@app.get("/api/health")
def health():
    try:
        run("SELECT 1", fetch="one")
        return jsonify(status="ok")
    except Exception:
        return jsonify(status="database unavailable"), 503


@app.get("/api/tasks")
def list_tasks():
    return jsonify(run("SELECT * FROM tasks ORDER BY id"))


@app.post("/api/tasks")
def create_task():
    data = request.get_json(silent=True) or {}
    title = (data.get("title") or "").strip()
    if not title or len(title) > 200:
        return jsonify(error="title is required (max 200 characters)"), 400
    task = run(
        "INSERT INTO tasks (title, description) VALUES (%s, %s) RETURNING *",
        (title, data.get("description", "")),
        fetch="one",
    )
    return jsonify(task), 201


@app.put("/api/tasks/<int:task_id>")
def update_task(task_id):
    data = request.get_json(silent=True) or {}
    title = data.get("title")
    if title is not None:
        title = title.strip()
        if not title or len(title) > 200:
            return jsonify(error="invalid title"), 400
    task = run(
        """UPDATE tasks
              SET title       = COALESCE(%s, title),
                  description = COALESCE(%s, description),
                  done        = COALESCE(%s, done)
            WHERE id = %s
        RETURNING *""",
        (title, data.get("description"), data.get("done"), task_id),
        fetch="one",
    )
    if task is None:
        return jsonify(error="task not found"), 404
    return jsonify(task)


@app.delete("/api/tasks/<int:task_id>")
def delete_task(task_id):
    deleted = run("DELETE FROM tasks WHERE id = %s", (task_id,), fetch=None)
    if not deleted:
        return jsonify(error="task not found"), 404
    return "", 204
# hhhhhhhhhhhhhhhhhhhhhhh