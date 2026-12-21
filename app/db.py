import json
import sqlite3
from pathlib import Path
from datetime import datetime, timezone

from app.config import DATABASE_URL, DB_PATH


def postgres_connection():
    import psycopg
    from psycopg.rows import dict_row

    class PostgresConnection(psycopg.Connection):
        def execute(self, query, params=None, **options):
            # Internal SQL uses SQLite-style positional placeholders throughout.
            return super().execute(query.replace("?", "%s"), params, **options)

    try:
        return PostgresConnection.connect(
            DATABASE_URL, row_factory=dict_row, connect_timeout=10, prepare_threshold=None
        )
    except psycopg.Error:
        raise RuntimeError("PostgreSQL connection failed") from None


class ScopedConnection(sqlite3.Connection):
    """Commit or roll back as usual, then release the file handle."""

    def __exit__(self, *args):
        try:
            return super().__exit__(*args)
        finally:
            self.close()


def get_conn():
    if DATABASE_URL:
        return postgres_connection()
    conn = sqlite3.connect(DB_PATH, timeout=10, factory=ScopedConnection)
    conn.row_factory = sqlite3.Row
    return conn


def locked_lead(conn, phone):
    suffix = " FOR UPDATE" if DATABASE_URL else ""
    return conn.execute("SELECT * FROM leads WHERE phone=?" + suffix, (phone,)).fetchone()


def init_db():
    with get_conn() as conn:
        if DATABASE_URL:
            conn.execute("SELECT pg_advisory_xact_lock(63184021)")
        identity = "BIGSERIAL PRIMARY KEY" if DATABASE_URL else "INTEGER PRIMARY KEY AUTOINCREMENT"
        schema = f"""
            CREATE TABLE IF NOT EXISTS slots (
                slot_id TEXT PRIMARY KEY,
                datetime TEXT NOT NULL,
                booked INTEGER NOT NULL
            );
            CREATE TABLE IF NOT EXISTS deliveries (
                message_id TEXT PRIMARY KEY,
                phone TEXT NOT NULL,
                state TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS leads (
                phone TEXT PRIMARY KEY,
                name TEXT,
                city TEXT,
                roof_ownership TEXT,
                monthly_bill BIGINT,
                timeline TEXT,
                system_kw DOUBLE PRECISION,
                status TEXT DEFAULT 'new',
                visit_slot TEXT,
                updated_at TEXT
            );
            CREATE TABLE IF NOT EXISTS messages (
                id {identity},
                phone TEXT,
                role TEXT,
                content TEXT,
                created_at TEXT
            );
            """
        for statement in schema.split(";"):
            if statement.strip():
                conn.execute(statement)
        seed = Path(__file__).resolve().parents[1] / "data" / "slots.json"
        for slot in json.loads(seed.read_text(encoding="utf8")):
            conn.execute(
                "INSERT INTO slots VALUES (?, ?, ?) ON CONFLICT(slot_id) DO NOTHING",
                (slot["slot_id"], slot["datetime"], int(slot["booked"])),
            )
        # Honor existing starter leads as well as initially blocked slots.
        conn.execute("UPDATE slots SET booked=1 WHERE booked=0 AND slot_id IN "
                     "(SELECT visit_slot FROM leads WHERE visit_slot IS NOT NULL)")


def now():
    return datetime.now(timezone.utc).isoformat()


def claim(message_id, phone):
    with get_conn() as conn:
        claimed = conn.execute(
            "INSERT INTO deliveries VALUES (?, ?, 'processing', ?) "
            "ON CONFLICT(message_id) DO NOTHING", (message_id, phone, now())
        ).rowcount
        if claimed:
            conn.execute(
                "INSERT INTO leads(phone, updated_at) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (phone, now()),
            )
        return bool(claimed)


def delivery_status(message_id, phone):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT leads.status FROM deliveries JOIN leads USING(phone) "
            "WHERE message_id=? AND phone=?", (message_id, phone)
        ).fetchone()
        return row["status"] if row else None


def finish(message_id, state):
    with get_conn() as conn:
        conn.execute("UPDATE deliveries SET state=?, updated_at=? WHERE message_id=?",
                     (state, now(), message_id))


def existing_phone(phone):
    """Prefer canonical keys, but keep pre-voice ten-digit records reachable."""
    if not phone.startswith("+91") or len(phone) != 13:
        return phone
    with get_conn() as conn:
        row = conn.execute(
            "SELECT phone FROM leads WHERE phone IN (?, ?, ?, ?) "
            "ORDER BY (phone=?) DESC, updated_at DESC LIMIT 1",
            (phone, phone[3:], phone[1:], "0" + phone[3:], phone),
        ).fetchone()
        return row["phone"] if row else phone


def get_lead(phone):
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM leads WHERE phone = ?", (phone,)).fetchone()
        if row is None:
            conn.execute(
                "INSERT INTO leads (phone, status, updated_at) VALUES (?, 'new', ?) ON CONFLICT DO NOTHING",
                (phone, now()),
            )
            row = conn.execute("SELECT * FROM leads WHERE phone = ?", (phone,)).fetchone()
        return dict(row)


def update_lead(phone, *, evaluate=None, **fields):
    allowed = {"name", "city", "roof_ownership", "monthly_bill", "timeline", "system_kw", "status"}
    if fields.keys() - allowed:
        raise ValueError("invalid lead fields")
    with get_conn() as conn:
        conn.execute("INSERT INTO leads(phone, updated_at) VALUES (?, ?) ON CONFLICT DO NOTHING", (phone, now()))
        lead = dict(locked_lead(conn, phone))
        if evaluate:
            fields["status"] = evaluate(lead | fields)
        elif lead["visit_slot"]:
            fields["status"] = "booked"
        fields["updated_at"] = now()
        cols = ", ".join(f"{k} = ?" for k in fields)
        conn.execute(f"UPDATE leads SET {cols} WHERE phone = ?", (*fields.values(), phone))
        return lead | fields


def all_leads():
    with get_conn() as conn:
        return [dict(r) for r in conn.execute("SELECT * FROM leads ORDER BY updated_at DESC")]


def add_message(phone, role, content):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO messages (phone, role, content, created_at) VALUES (?, ?, ?, ?)",
            (phone, role, content if isinstance(content, str) else json.dumps(content), now()),
        )


def get_history(phone, limit=None):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE phone=? ORDER BY id DESC LIMIT ?",
            (phone, 9223372036854775807 if limit is None else limit),
        ).fetchall()
        return [dict(r) for r in reversed(rows)]
