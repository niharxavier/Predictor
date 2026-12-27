"""Run with python scripts/restart_trace.py from integration-service.

Each scenario uses two sequential worker processes and a temporary fake report
service. The service deduplicates writes by job, independently of checkpoints.
"""
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.checkpoints import LocalCheckpoints
from app.services.local_worker import run_local, submit_local

OWNER = "synthetic"
KEY = "restart-demo"
PAYLOAD = {"query": "Synthetic deadline?"}
INTERRUPTIONS = ("run", "generate_report", "fetch_report")
CRASH = 73


def report_effect(path, saved):
    """Commit the fake service's effect before the worker can record its step."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY, job TEXT UNIQUE, published INTEGER DEFAULT 0
        )""")
        if saved.next_step == "generate_report":
            write = db.execute("INSERT INTO reports(job) VALUES (?) ON CONFLICT(job) DO NOTHING",
                               (saved.job_id,))
            number = db.execute("SELECT id FROM reports WHERE job = ?", (saved.job_id,)).fetchone()[0]
            return f"report-{number}", "created" if write.rowcount else "reused"

        row = db.execute("SELECT id FROM reports WHERE job = ?", (saved.job_id,)).fetchone()
        if not row or saved.report_id != f"report-{row[0]}":
            raise RuntimeError("Checkpoint does not reference the generated report")
        write = db.execute("UPDATE reports SET published = published + 1 WHERE job = ? AND published = 0",
                           (saved.job_id,))
        return None, "published" if write.rowcount else "already published"


def worker(interrupt):
    store = LocalCheckpoints(Path("jobs.sqlite"))
    job, created = store.submit(OWNER, KEY, PAYLOAD)
    if created != (interrupt != "resume"):
        raise RuntimeError("Submission identity changed across restart")

    def execute(saved):
        step = saved.next_step
        output = {"ontology": "project", "graph": "graph", "create": "simulation"}.get(step)
        event = step
        if step in ("generate_report", "fetch_report"):
            output, effect = report_effect(Path("reports.sqlite"), saved)
            event = f"{step} ({effect})"
        print(event, flush=True)
        if step == interrupt:
            # Bypass exception handling and finally blocks before advance().
            os._exit(CRASH)
        return output

    run_local(store, OWNER, job, execute)


def launch(folder, mode, expected_exit):
    env = {k: v for k, v in os.environ.items()
           if k.upper() in {"PATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP"}}
    proc = subprocess.run(
        [sys.executable, "-I", str(Path(__file__).resolve()), "--worker", mode],
        cwd=folder, env=env, capture_output=True, text=True, timeout=20,
    )
    if proc.returncode != expected_exit:
        raise RuntimeError(f"Unexpected worker exit {proc.returncode}: {proc.stderr}")
    return proc.stdout.splitlines()


def scenario(step):
    with TemporaryDirectory() as folder:
        first = launch(folder, step, CRASH)
        store = LocalCheckpoints(Path(folder) / "jobs.sqlite")
        job, created = store.submit(OWNER, KEY, PAYLOAD)
        saved = store.load(OWNER, job)
        if created or saved.status != "running" or saved.next_step != step:
            raise RuntimeError("Interrupted checkpoint was lost")
        resumed = launch(folder, "resume", 0)
        done = store.load(OWNER, job)
        replay = []
        repeated = submit_local(store, OWNER, KEY, PAYLOAD, lambda item: replay.append(item.next_step))
        with closing(sqlite3.connect(Path(folder) / "reports.sqlite")) as db:
            reports = db.execute("SELECT id, job, published FROM reports").fetchall()
        events = first + resumed
        if (repeated != job or replay or done.status != "complete" or done.next_step is not None
                or reports != [(1, job, 1)] or done.report_id != "report-1"
                or events.count("generate_report (created)") != 1
                or events.count("fetch_report (published)") != 1):
            raise RuntimeError("Restart did not yield exactly one published report")
        return {
            "interrupt_before_checkpoint": step,
            "first_process": first,
            "exit_code": CRASH,
            "resume_at": saved.next_step,
            "second_process": resumed,
            "status": done.status,
            "report_id": done.report_id,
            "published_reports": len(reports),
            "duplicate_submission_steps": replay,
        }


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--worker":
        worker(sys.argv[2])
    else:
        print(json.dumps([scenario(step) for step in INTERRUPTIONS], indent=2))
