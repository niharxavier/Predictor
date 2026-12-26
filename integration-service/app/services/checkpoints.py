"""Local checkpoints for offline prediction workers. No production database access."""
from contextlib import closing
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from app.services.job_state import validate_transition


# Rebuild context from the input fixture when resuming ontology generation.
# Fetch the report and publish it together, so no document bodies need storage.
_STEPS = ("initialize", "ontology", "graph", "create", "prepare", "start",
          "run", "generate_report", "fetch_report")
_OUTPUTS = {"ontology": "project_id", "graph": "graph_id",
            "create": "simulation_id", "generate_report": "report_id"}


@dataclass(frozen=True)
class Checkpoint:
    user_id: str
    job_id: str
    status: str
    next_step: str | None
    project_id: str | None = None
    graph_id: str | None = None
    simulation_id: str | None = None
    report_id: str | None = None


class CheckpointConflict(Exception):
    """The expected step is stale, missing or already terminal."""


class LocalCheckpoints:
    """Each operation opens its own connection and commits before returning."""

    def __init__(self, path: Path):
        self.path = path
        with closing(sqlite3.connect(path)) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS checkpoints (
                    user_id TEXT NOT NULL, job_id TEXT NOT NULL,
                    status TEXT NOT NULL, next_step TEXT,
                    project_id TEXT, graph_id TEXT, simulation_id TEXT, report_id TEXT,
                    PRIMARY KEY (user_id, job_id)
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS submissions (
                    user_id TEXT NOT NULL, request_key TEXT NOT NULL,
                    fingerprint TEXT NOT NULL, job_id TEXT NOT NULL UNIQUE,
                    attempt_step TEXT, attempts INTEGER NOT NULL DEFAULT 0,
                    PRIMARY KEY (user_id, request_key)
                )
            """)

    def submit(self, user_id: str, request_key: str, payload: dict) -> tuple[str, bool]:
        """Return the durable job ID and whether this caller should launch work."""
        if not user_id.strip() or not request_key.strip():
            raise ValueError("A submission key and owner are required")
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
        fingerprint = sha256(canonical.encode()).hexdigest()
        with closing(sqlite3.connect(self.path)) as db, db:
            # Serialize first submissions before checking for an existing key.
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""
                SELECT job_id, fingerprint FROM submissions
                WHERE user_id = ? AND request_key = ?
            """, (user_id, request_key)).fetchone()
            if row:
                if row[1] != fingerprint:
                    raise ValueError("Submission key already used for different input")
                return row[0], False
            job_id = str(uuid4())
            db.execute("""
                INSERT INTO submissions (user_id, request_key, fingerprint, job_id)
                VALUES (?, ?, ?, ?)
            """, (user_id, request_key, fingerprint, job_id))
            self._insert(db, user_id, job_id)
            return job_id, True

    def reserve_attempt(self, saved: Checkpoint, limit: int) -> int | None:
        """Charge an attempt before work so reopening cannot reset the budget."""
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("""
                SELECT attempt_step, attempts FROM submissions JOIN checkpoints
                USING (user_id, job_id)
                WHERE user_id = ? AND job_id = ? AND status = 'running' AND next_step = ?
            """, (saved.user_id, saved.job_id, saved.next_step)).fetchone()
            if not row:
                raise CheckpointConflict()
            used = row[1] if row[0] == saved.next_step else 0
            if used >= limit:
                return None
            db.execute("""
                UPDATE submissions SET attempt_step = ?, attempts = ?
                WHERE user_id = ? AND job_id = ?
            """, (saved.next_step, used + 1, saved.user_id, saved.job_id))
            return used + 1

    def create(self, user_id: str, job_id: str) -> None:
        if not user_id or not job_id:
            raise ValueError("A job and owner are required")
        with closing(sqlite3.connect(self.path)) as db, db:
            self._insert(db, user_id, job_id)

    @staticmethod
    def _insert(db, user_id, job_id):
        cursor = db.execute("""
            INSERT INTO checkpoints (user_id, job_id, status, next_step)
            VALUES (?, ?, 'pending', 'initialize')
            ON CONFLICT(user_id, job_id) DO NOTHING
        """, (user_id, job_id))
        if not cursor.rowcount:
            raise CheckpointConflict()

    def load(self, user_id: str, job_id: str) -> Checkpoint | None:
        with closing(sqlite3.connect(self.path)) as db:
            db.row_factory = sqlite3.Row
            row = db.execute(
                "SELECT * FROM checkpoints WHERE user_id = ? AND job_id = ?",
                (user_id, job_id),
            ).fetchone()
            return Checkpoint(**row) if row else None

    def advance(self, user_id: str, job_id: str, step: str, *, output_id: str | None = None):
        """Commit the step's ID and its successor atomically after successful work."""
        index = _STEPS.index(step)
        column = _OUTPUTS.get(step)
        if column is not None:
            if not isinstance(output_id, str) or not output_id.strip():
                raise ValueError("Missing step output ID")
        elif output_id is not None:
            raise ValueError("Unexpected step output")
        successor = _STEPS[index + 1] if index + 1 < len(_STEPS) else None
        status = "running" if successor else "complete"
        self._write(user_id, job_id, step, status, successor, column, output_id)

    def fail(self, user_id: str, job_id: str, step: str) -> None:
        self._write(user_id, job_id, step, "failed", None, None, None)

    def _write(self, user_id, job_id, step, status, successor, column, output_id):
        expected = "pending" if step == "initialize" else "running"
        if expected != status:
            validate_transition(expected, status)
        # Only fixed column names from _OUTPUTS enter the SQL. A step never
        # repeats, so its name also guards against stale writes after reopening.
        assignment = f", {column} = ?" if column else ""
        params = [status, successor]
        if column:
            params.append(output_id)
        with closing(sqlite3.connect(self.path)) as db, db:
            cursor = db.execute(f"""
                UPDATE checkpoints SET status = ?, next_step = ?{assignment}
                WHERE user_id = ? AND job_id = ? AND status = ? AND next_step = ?
            """, (*params, user_id, job_id, expected, step))
            if cursor.rowcount != 1:
                raise CheckpointConflict()
