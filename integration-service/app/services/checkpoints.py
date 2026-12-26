"""Local checkpoints for offline prediction workers. No production database access."""
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
import sqlite3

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

    def create(self, user_id: str, job_id: str) -> None:
        if not user_id or not job_id:
            raise ValueError("A job and owner are required")
        with closing(sqlite3.connect(self.path)) as db, db:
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
