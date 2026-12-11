"""SQLite tracker: remembers every job seen so each run only works on new ones."""
from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .models import Job, Status

SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
  key TEXT PRIMARY KEY, source TEXT, company TEXT, job_id TEXT, title TEXT,
  location TEXT, url TEXT, pay TEXT, status TEXT, score INTEGER,
  notes TEXT, packet TEXT, first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
  updated TEXT DEFAULT CURRENT_TIMESTAMP
);
"""


class Store:
    def __init__(self, path: str | Path = "jobpilot.db"):
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)

    def is_new(self, job: Job) -> bool:
        return self.db.execute("SELECT 1 FROM jobs WHERE key=?", (job.key,)).fetchone() is None

    def upsert(self, job: Job, status: Status, score: int | None = None,
               notes: list[str] | None = None, packet: str | None = None) -> None:
        self.db.execute(
            """INSERT INTO jobs(key,source,company,job_id,title,location,url,pay,status,score,notes,packet)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)
               ON CONFLICT(key) DO UPDATE SET status=excluded.status, score=excluded.score,
                 notes=excluded.notes, packet=COALESCE(excluded.packet, jobs.packet),
                 updated=CURRENT_TIMESTAMP""",
            (job.key, job.source, job.company, job.job_id, job.title, job.location, job.url,
             job.pay, status.value, score, json.dumps(notes or []), packet))
        self.db.commit()

    def set_status(self, key: str, status: Status) -> None:
        self.db.execute("UPDATE jobs SET status=?, updated=CURRENT_TIMESTAMP WHERE key=?",
                        (status.value, key))
        self.db.commit()

    def by_status(self, *statuses: Status) -> list[sqlite3.Row]:
        marks = ",".join("?" * len(statuses))
        return self.db.execute(
            f"SELECT * FROM jobs WHERE status IN ({marks}) ORDER BY score DESC, updated DESC",
            [s.value for s in statuses]).fetchall()

    def all(self) -> list[sqlite3.Row]:
        return self.db.execute("SELECT * FROM jobs ORDER BY updated DESC").fetchall()
