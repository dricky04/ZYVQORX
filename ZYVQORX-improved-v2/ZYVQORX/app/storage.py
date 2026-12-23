import sqlite3
from pathlib import Path
from datetime import datetime, timezone

DB_PATH = Path("data/signals.sqlite3")

def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with _connect() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS signals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            symbol TEXT NOT NULL,
            market TEXT NOT NULL,
            direction TEXT NOT NULL,
            score INTEGER NOT NULL,
            timeframe TEXT NOT NULL,
            expiry_minutes INTEGER NOT NULL,
            entry_price REAL NOT NULL,
            status TEXT NOT NULL DEFAULT 'OPEN',
            outcome TEXT
        )""")

def save_signal(signal: dict) -> int:
    with _connect() as c:
        cur = c.execute(
            """INSERT INTO signals
            (created_at,symbol,market,direction,score,timeframe,expiry_minutes,entry_price,status)
            VALUES (?,?,?,?,?,?,?,?, 'OPEN')""",
            (datetime.now(timezone.utc).isoformat(), signal["symbol"], signal["market"],
             signal["direction"], signal["score"], signal["timeframe"],
             signal["expiry_minutes"], signal["entry_price"])
        )
        return int(cur.lastrowid)

def recent_signals(limit=10):
    with _connect() as c:
        return c.execute("SELECT * FROM signals ORDER BY id DESC LIMIT ?", (limit,)).fetchall()

def stats():
    with _connect() as c:
        row = c.execute("""SELECT COUNT(*) total,
            SUM(CASE WHEN outcome='WIN' THEN 1 ELSE 0 END) wins,
            SUM(CASE WHEN outcome='LOSS' THEN 1 ELSE 0 END) losses
            FROM signals WHERE outcome IS NOT NULL""").fetchone()
        return dict(row)

def mark_outcome(signal_id: int, outcome: str):
    """outcome: 'WIN' or 'LOSS'"""
    with _connect() as c:
        c.execute("UPDATE signals SET outcome = ?, status = 'CLOSED' WHERE id = ?", (outcome, signal_id))
        return c.rowcount > 0
