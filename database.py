"""
SQLite database helper for storing and managing support tickets.
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent.parent / "data" / "tickets.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    """Create tables if they don't exist."""
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ticket_number TEXT UNIQUE NOT NULL,
            user_name TEXT,
            issue_text TEXT NOT NULL,
            category TEXT,
            subcategory TEXT,
            status TEXT DEFAULT 'Open',
            priority TEXT DEFAULT 'Medium',
            ai_response TEXT,
            ai_confidence REAL,
            similar_tickets_found INTEGER DEFAULT 0,
            user_feedback TEXT,
            escalated INTEGER DEFAULT 0,
            escalation_summary TEXT,
            ticket_summary TEXT,
            conversation_history TEXT DEFAULT '[]',
            created_at TEXT,
            closed_at TEXT
        )
    """)
    conn.commit()
    conn.close()


def create_ticket(issue_text: str, user_name: str = "User") -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    now = datetime.now().isoformat()
    date_part = datetime.now().strftime("%Y%m%d")
    cursor.execute("SELECT COUNT(*) FROM tickets WHERE ticket_number LIKE ?", (f"TKT-{date_part}%",))
    count = cursor.fetchone()[0] + 1
    ticket_number = f"TKT-{date_part}-{count:04d}"
    cursor.execute("""
        INSERT INTO tickets (ticket_number, user_name, issue_text, created_at, conversation_history)
        VALUES (?, ?, ?, ?, ?)
    """, (ticket_number, user_name, issue_text, now, json.dumps([])))
    ticket_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return get_ticket(ticket_id)


def update_ticket(ticket_id: int, **kwargs) -> dict:
    conn = get_connection()
    cursor = conn.cursor()
    allowed = {
        "category", "subcategory", "status", "priority",
        "ai_response", "ai_confidence", "similar_tickets_found",
        "user_feedback", "escalated", "escalation_summary",
        "ticket_summary", "conversation_history", "closed_at"
    }
    fields = {k: v for k, v in kwargs.items() if k in allowed}
    if fields:
        set_clause = ", ".join(f"{k} = ?" for k in fields)
        values = list(fields.values()) + [ticket_id]
        cursor.execute(f"UPDATE tickets SET {set_clause} WHERE id = ?", values)
        conn.commit()
    conn.close()
    return get_ticket(ticket_id)


def get_ticket(ticket_id: int) -> dict | None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,))
    row = cursor.fetchone()
    conn.close()
    if row:
        d = dict(row)
        d["conversation_history"] = json.loads(d.get("conversation_history") or "[]")
        return d
    return None


def get_all_tickets() -> list[dict]:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM tickets ORDER BY created_at DESC")
    rows = cursor.fetchall()
    conn.close()
    result = []
    for row in rows:
        d = dict(row)
        d["conversation_history"] = json.loads(d.get("conversation_history") or "[]")
        result.append(d)
    return result


def append_conversation(ticket_id: int, role: str, message: str):
    ticket = get_ticket(ticket_id)
    if not ticket:
        return
    history = ticket["conversation_history"]
    history.append({"role": role, "message": message, "timestamp": datetime.now().isoformat()})
    update_ticket(ticket_id, conversation_history=json.dumps(history))


init_db()
