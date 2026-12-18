"""SQLite transcript: one row in runs, one row per step in events."""
import json, sqlite3
from datetime import datetime, timezone

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs(
  id INTEGER PRIMARY KEY, user TEXT, prompt TEXT, model TEXT,
  status TEXT DEFAULT 'running', answer TEXT, started_at TEXT, finished_at TEXT);
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY, run_id INTEGER REFERENCES runs(id), role TEXT, content TEXT,
  tool TEXT, args TEXT, is_error INTEGER DEFAULT 0, raw TEXT, created_at TEXT);
"""


def now():
    return datetime.now(timezone.utc).isoformat()


class Transcript:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def start(self, user, prompt, model):
        with self.db:
            self.run_id = self.db.execute(
                "INSERT INTO runs(user,prompt,model,started_at) VALUES(?,?,?,?)",
                (user, prompt, model, now())).lastrowid

    def add(self, role, content=None, tool=None, args=None, is_error=False, raw=None):
        with self.db:  # commit each step, so a crashed run is still recorded
            self.db.execute(
                "INSERT INTO events(run_id,role,content,tool,args,is_error,raw,created_at) VALUES(?,?,?,?,?,?,?,?)",
                (self.run_id, role, content, tool, args, int(is_error),
                 json.dumps(raw) if raw else None, now()))

    def finish(self, answer, status):
        with self.db:
            self.db.execute("UPDATE runs SET answer=?, status=?, finished_at=? WHERE id=?",
                            (answer, status, now(), self.run_id))
