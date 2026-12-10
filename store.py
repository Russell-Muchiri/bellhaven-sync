import sqlite3, json, datetime, pathlib

DB = "data/decisions.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    fingerprint TEXT PRIMARY KEY,
    kind        TEXT NOT NULL,
    account_id  TEXT,
    status      TEXT NOT NULL DEFAULT 'pending',
    data        TEXT NOT NULL,
    created_at  TEXT NOT NULL,
    decided_at  TEXT,
    result      TEXT
)"""


def connect(path=DB):
    pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")


def sync(conn, props):
    """Add new proposals. Never touch ones already decided. Returns (new, revived, superseded)."""
    new = revived = superseded = 0
    current = set()
    for p in props:
        current.add(p["fingerprint"])
        cur = conn.execute(
            "INSERT OR IGNORE INTO proposals (fingerprint, kind, account_id, data, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (p["fingerprint"], p["kind"], p["account_id"], json.dumps(p), now()))
        if cur.rowcount == 1:
            new += 1
        else:
            # already known: refresh its evidence if still undecided, and revive if it had vanished
            conn.execute("UPDATE proposals SET data = ? WHERE fingerprint = ? "
                         "AND status IN ('pending', 'superseded')",
                         (json.dumps(p), p["fingerprint"]))
            r = conn.execute("UPDATE proposals SET status = 'pending' "
                             "WHERE fingerprint = ? AND status = 'superseded'", (p["fingerprint"],))
            revived += r.rowcount
    for row in conn.execute("SELECT fingerprint FROM proposals WHERE status = 'pending'").fetchall():
        if row["fingerprint"] not in current:
            conn.execute("UPDATE proposals SET status = 'superseded' WHERE fingerprint = ?",
                         (row["fingerprint"],))
            superseded += 1
    conn.commit()
    return new, revived, superseded


def set_status(conn, fingerprint, from_states, to, result=None):
    """Move a proposal to a new state ONLY if it is currently in one of from_states."""
    marks = ",".join("?" * len(from_states))
    cur = conn.execute(
        f"UPDATE proposals SET status = ?, decided_at = ?, result = ? "
        f"WHERE fingerprint = ? AND status IN ({marks})",
        (to, now(), json.dumps(result) if result is not None else None, fingerprint, *from_states))
    conn.commit()
    return cur.rowcount == 1


def list_by_status(conn, status):
    rows = conn.execute("SELECT * FROM proposals WHERE status = ? ORDER BY kind, account_id",
                        (status,)).fetchall()
    return [dict(json.loads(r["data"]), status=r["status"], result=r["result"]) for r in rows]


def counts(conn):
    rows = conn.execute("SELECT status, COUNT(*) n FROM proposals GROUP BY status").fetchall()
    return {r["status"]: r["n"] for r in rows}
