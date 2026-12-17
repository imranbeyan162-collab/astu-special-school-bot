"""Where complaints, and the information the school adds, are kept.

Online the app uses Redis (Upstash), because Render erases local files every
time the site sleeps, restarts or is redeployed. On a developer's computer,
with no REDIS_URL set, it uses a local SQLite file instead.

Both stores have the same methods, so app.py does not care which one is used.
"""
import json
import os
import secrets
import sqlite3
import tempfile
import threading
import time
from contextlib import closing

import redis

STATUSES = ("New", "Approved", "Not approved", "Solved")

# Names used before the admin website was rebuilt. Old complaints still carry them.
_OLD_STATUSES = {"Pending": "New", "Under Review": "New", "Resolved": "Solved", "Dismissed": "Not approved"}


def _with_new_status(complaint):
    return dict(complaint, status=_OLD_STATUSES.get(complaint["status"], complaint["status"]))


# No 0/O, 1/I/L: students copy these codes by hand.
CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
CODE_LENGTH = 8


def new_ticket_id():
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    return f"ASTU-{code[:4]}-{code[4:]}"


def normalize_ticket_id(text):
    """Turn '#astu-7k4m-q2xp', '7K4M Q2XP' and similar into 'ASTU-7K4M-Q2XP'.

    Returns None when the text cannot be a ticket code.
    """
    code = "".join(ch for ch in str(text).upper() if ch.isalnum())
    if len(code) == CODE_LENGTH + 4 and code.startswith("ASTU"):
        code = code[4:]
    if len(code) != CODE_LENGTH or any(ch not in CODE_ALPHABET for ch in code):
        return None
    return f"ASTU-{code[:4]}-{code[4:]}"


class SqliteStore:
    permanent = False

    def __init__(self, path):
        self.path = path
        self._hits = {}
        self._lock = threading.Lock()
        with closing(self._connect()) as conn, conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS complaints (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_id TEXT UNIQUE NOT NULL,
                    created_at TEXT NOT NULL,
                    student_name TEXT,
                    grade_section TEXT,
                    contact_info TEXT,
                    category TEXT NOT NULL,
                    subject TEXT NOT NULL,
                    message TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'New',
                    admin_notes TEXT DEFAULT ''
                )
            """)
            conn.execute("CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
            conn.execute("CREATE TABLE IF NOT EXISTS information (name TEXT PRIMARY KEY, value TEXT NOT NULL)")

    def _connect(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def add(self, complaint):
        row = dict(complaint, status="New", admin_notes="")
        while True:
            row["ticket_id"] = new_ticket_id()
            try:
                with closing(self._connect()) as conn, conn:
                    conn.execute("""
                        INSERT INTO complaints (ticket_id, created_at, student_name, grade_section,
                                                contact_info, category, subject, message, status, admin_notes)
                        VALUES (:ticket_id, :created_at, :student_name, :grade_section,
                                :contact_info, :category, :subject, :message, :status, :admin_notes)
                    """, row)
                return row["ticket_id"]
            except sqlite3.IntegrityError as error:
                if "ticket_id" not in str(error):
                    raise

    def get(self, ticket_id):
        with closing(self._connect()) as conn:
            row = conn.execute("SELECT * FROM complaints WHERE ticket_id = ?", (ticket_id,)).fetchone()
        return _with_new_status(dict(row)) if row else None

    def all(self):
        """Every complaint, newest first."""
        with closing(self._connect()) as conn:
            return [_with_new_status(dict(row)) for row in conn.execute("SELECT * FROM complaints ORDER BY id DESC")]

    def update(self, ticket_id, status=None, admin_notes=None):
        with closing(self._connect()) as conn, conn:
            cursor = conn.execute("""
                UPDATE complaints SET status = COALESCE(?, status), admin_notes = COALESCE(?, admin_notes)
                WHERE ticket_id = ?
            """, (status, admin_notes, ticket_id))
            return cursor.rowcount > 0

    def delete(self, ticket_id):
        with closing(self._connect()) as conn, conn:
            return conn.execute("DELETE FROM complaints WHERE ticket_id = ?", (ticket_id,)).rowcount > 0

    def information(self):
        with closing(self._connect()) as conn:
            return {row["name"]: json.loads(row["value"]) for row in conn.execute("SELECT * FROM information")}

    def save_information(self, name, value):
        with closing(self._connect()) as conn, conn:
            conn.execute("REPLACE INTO information VALUES (?, ?)", (name, json.dumps(value, ensure_ascii=False)))

    def delete_information(self, name):
        with closing(self._connect()) as conn, conn:
            return conn.execute("DELETE FROM information WHERE name = ?", (name,)).rowcount > 0

    def shared_secret(self, name):
        """A random value created once and then reused, even after a restart."""
        with closing(self._connect()) as conn, conn:
            conn.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (name, secrets.token_hex(32)))
            return conn.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()["value"]

    def hits(self, key):
        with self._lock:
            count, expires = self._hits.get(key, (0, 0))
            return count if expires > time.time() else 0

    def hit(self, key, seconds):
        with self._lock:
            now = time.time()
            self._hits = {k: v for k, v in self._hits.items() if v[1] > now}
            count, expires = self._hits.get(key, (0, now + seconds))
            self._hits[key] = (count + 1, expires)

    def claim(self, key, seconds):
        """True only for the first one who asks in this many seconds."""
        with self._lock:
            now = time.time()
            if self._hits.get(f"claim:{key}", (0, 0))[1] > now:
                return False
            self._hits[f"claim:{key}"] = (1, now + seconds)
            return True


class RedisStore:
    """Complaints live in three hashes, each keyed by ticket code.

    Status and reply are separate from the complaint itself, so answering never
    rewrites what the student sent, and listing everything costs only three
    Redis commands.
    """
    permanent = True

    COMPLAINTS = "astu:complaints"
    STATUS = "astu:status"
    REPLY = "astu:reply"
    COUNTER = "astu:counter"
    INFORMATION = "astu:information"

    def __init__(self, client):
        self.client = client

    @staticmethod
    def _build(ticket_id, raw, status, reply):
        complaint = json.loads(raw)
        complaint.update(ticket_id=ticket_id, status=status or "New", admin_notes=reply or "")
        return _with_new_status(complaint)

    def add(self, complaint):
        record = json.dumps(dict(complaint, id=self.client.incr(self.COUNTER)), ensure_ascii=False)
        while True:
            ticket_id = new_ticket_id()
            if self.client.hsetnx(self.COMPLAINTS, ticket_id, record):
                return ticket_id

    def get(self, ticket_id):
        pipe = self.client.pipeline()
        pipe.hget(self.COMPLAINTS, ticket_id)
        pipe.hget(self.STATUS, ticket_id)
        pipe.hget(self.REPLY, ticket_id)
        raw, status, reply = pipe.execute()
        return self._build(ticket_id, raw, status, reply) if raw else None

    def all(self):
        """Every complaint, newest first."""
        pipe = self.client.pipeline()
        pipe.hgetall(self.COMPLAINTS)
        pipe.hgetall(self.STATUS)
        pipe.hgetall(self.REPLY)
        complaints, statuses, replies = pipe.execute()
        rows = [self._build(t, raw, statuses.get(t), replies.get(t)) for t, raw in complaints.items()]
        return sorted(rows, key=lambda row: row["id"], reverse=True)

    def update(self, ticket_id, status=None, admin_notes=None):
        if not self.client.hexists(self.COMPLAINTS, ticket_id):
            return False
        pipe = self.client.pipeline()
        if status is not None:
            pipe.hset(self.STATUS, ticket_id, status)
        if admin_notes is not None:
            pipe.hset(self.REPLY, ticket_id, admin_notes)
        pipe.execute()
        return True

    def delete(self, ticket_id):
        pipe = self.client.pipeline()
        pipe.hdel(self.COMPLAINTS, ticket_id)
        pipe.hdel(self.STATUS, ticket_id)
        pipe.hdel(self.REPLY, ticket_id)
        return pipe.execute()[0] > 0

    def information(self):
        return {name: json.loads(value) for name, value in self.client.hgetall(self.INFORMATION).items()}

    def save_information(self, name, value):
        self.client.hset(self.INFORMATION, name, json.dumps(value, ensure_ascii=False))

    def delete_information(self, name):
        return self.client.hdel(self.INFORMATION, name) > 0

    def shared_secret(self, name):
        """A random value created once and then reused, even after a restart."""
        key = f"astu:secret:{name}"
        self.client.set(key, secrets.token_hex(32), nx=True)
        return self.client.get(key)

    def hits(self, key):
        return int(self.client.get(f"astu:hits:{key}") or 0)

    def hit(self, key, seconds):
        # Create the counter with its expiry first, so it can never live forever.
        pipe = self.client.pipeline()
        pipe.set(f"astu:hits:{key}", 0, ex=seconds, nx=True)
        pipe.incr(f"astu:hits:{key}")
        pipe.execute()

    def claim(self, key, seconds):
        """True only for the first one who asks in this many seconds."""
        return bool(self.client.set(f"astu:claim:{key}", 1, ex=seconds, nx=True))


def open_store(redis_url, sqlite_path):
    if not redis_url:
        try:
            return SqliteStore(sqlite_path)
        except sqlite3.OperationalError:
            # Vercel does not let the app write in its own folder, only in the temporary one.
            return SqliteStore(os.path.join(tempfile.gettempdir(), "complaints.db"))
    client = redis.Redis.from_url(
        redis_url,
        decode_responses=True,
        socket_timeout=8,
        socket_connect_timeout=8,
        health_check_interval=30,
    )
    return RedisStore(client)
