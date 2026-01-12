import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for

app = Flask(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "traders_mirror.db")


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS entries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            trade_type TEXT NOT NULL,
            action_today TEXT NOT NULL,
            pnl TEXT NOT NULL,
            rationale TEXT NOT NULL,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
        """
    )
    conn.commit()
    conn.close()


@app.route("/", methods=["GET", "POST"])
def index():
    init_db()
    if request.method == "POST":
        trade_type = request.form.get("trade_type", "").strip()
        action_today = request.form.get("action_today", "").strip()
        pnl = request.form.get("pnl", "").strip()
        rationale = request.form.get("rationale", "").strip()
        if trade_type and action_today and pnl and rationale:
            conn = get_db()
            conn.execute(
                "INSERT INTO entries (trade_type, action_today, pnl, rationale) VALUES (?, ?, ?, ?)",
                (trade_type, action_today, pnl, rationale),
            )
            conn.commit()
            conn.close()
        return redirect(url_for("index"))
    conn = get_db()
    cur = conn.execute(
        "SELECT id, trade_type, action_today, pnl, rationale, created_at FROM entries ORDER BY created_at DESC"
    )
    entries = cur.fetchall()
    conn.close()
    return render_template("index.html", entries=entries)


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=True)

