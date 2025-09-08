import sqlite3
from typing import List, Dict


class DB:
    def __init__(self, path="db.sqlite"):
        # Connect to SQLite database (creates file if not exists)
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self._init_tables()

    def _init_tables(self):
        cur = self.conn.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user TEXT,
                topic TEXT,
                score INTEGER,
                total INTEGER,
                ts DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()

    def add_attempt(self, user: str, topic: str, score: int, total: int):
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO attempts (user, topic, score, total) VALUES (?,?,?,?)",
            (user, topic, score, total),
        )
        self.conn.commit()

    def get_attempts_for_user(self, user: str):
        cur = self.conn.cursor()
        cur.execute(
            "SELECT topic, score, total, ts FROM attempts WHERE user=? ORDER BY ts DESC",
            (user,),
        )
        return cur.fetchall()

    def get_user_stats(self, user: str) -> Dict[str, float]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT COUNT(*), AVG(score * 1.0 / total) FROM attempts WHERE user=?",
            (user,),
        )
        r = cur.fetchone()
        return {"attempts": r[0] or 0, "avg_score_ratio": r[1] or 0}
