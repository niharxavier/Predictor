"""Owner-scoped, source-backed records for the offline decision engine."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
import sqlite3
from typing import Callable, Iterable, Literal, get_args

Kind = Literal["entity", "event", "fact", "relationship"]
State = Literal["known", "inferred", "uncertain", "conflicting", "superseded"]


def _utc(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.utcoffset() is None:
        raise ValueError("Evidence timestamps must include a time zone")
    return value.astimezone(timezone.utc)


def _required(*values: str) -> None:
    if any(not isinstance(v, str) or not v.strip() for v in values):
        raise ValueError("Missing identifier, evidence or value")


@dataclass(frozen=True)
class Record:
    """A node or directed edge. Validity is [valid_from, valid_until)."""

    id: str
    kind: Kind
    label: str
    value: str | None
    source_id: str
    excerpt: str
    observed_at: datetime
    valid_from: datetime
    valid_until: datetime | None = None
    state: State = "known"
    subject: str | None = None
    target: str | None = None

    def __post_init__(self):
        _required(self.id, self.label, self.source_id, self.excerpt)
        if self.kind not in get_args(Kind) or self.state not in get_args(State):
            raise ValueError("Unknown record kind or evidence state")
        if self.kind == "relationship":
            _required(self.subject, self.target)
            if self.value is not None:
                raise ValueError("A relationship uses endpoints instead of a value")
        else:
            _required(self.value)
            if self.subject is not None or self.target is not None:
                raise ValueError("Only relationships can have endpoints")
        _utc(self.observed_at)
        start = _utc(self.valid_from)
        if self.valid_until is not None and _utc(self.valid_until) <= start:
            raise ValueError("Validity must span a positive interval")

    def valid_at(self, when: datetime) -> bool:
        """Check effective time only. Observation time and claim status are separate."""
        instant = _utc(when)
        return _utc(self.valid_from) <= instant and (
            self.valid_until is None or instant < _utc(self.valid_until)
        )


class EvidenceGraph:
    """An append-only SQLite store. IDs and both edge endpoints share an owner."""

    def __init__(self, path: Path):
        self.path = path
        with self._connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS evidence (
                    owner TEXT NOT NULL, id TEXT NOT NULL,
                    kind TEXT NOT NULL, label TEXT NOT NULL, value TEXT,
                    source_id TEXT NOT NULL, excerpt TEXT NOT NULL,
                    observed_at TEXT NOT NULL, valid_from TEXT NOT NULL, valid_until TEXT,
                    state TEXT NOT NULL, subject TEXT, target TEXT,
                    PRIMARY KEY (owner, id),
                    FOREIGN KEY (owner, subject) REFERENCES evidence(owner, id)
                        DEFERRABLE INITIALLY DEFERRED,
                    FOREIGN KEY (owner, target) REFERENCES evidence(owner, id)
                        DEFERRABLE INITIALLY DEFERRED
                )
            """)

            db.execute("""
                CREATE TABLE IF NOT EXISTS source_revisions (
                    owner TEXT NOT NULL, source_id TEXT NOT NULL,
                    revision INTEGER NOT NULL, digest TEXT NOT NULL,
                    PRIMARY KEY (owner, source_id, revision)
                )
            """)

    @contextmanager
    def _connect(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("PRAGMA foreign_keys = ON")
            db.row_factory = sqlite3.Row
            yield db

    def add(self, owner: str, records: Iterable[Record]) -> None:
        """Insert one atomic batch. Edges may precede nodes in the same batch."""
        _required(owner)
        with self._connect() as db:
            self._insert(db, owner, records)

    def ingest(self, owner: str, source_id: str, text: str,
               extract: Callable[[str, str, int], Iterable[Record]]) -> bool:
        """Append a revision for one successfully read document. False means unchanged.

        The local extractor receives source ID, exact text and 1-based revision.
        It must supply fresh record IDs and raise on failure. An empty result
        is a successful extraction. Missing sources are never inferred here.
        """
        _required(owner, source_id)
        digest = sha256(text.encode("utf-8")).hexdigest()
        with self._connect() as db:
            # Serialize the comparison and local extraction across writers.
            db.execute("BEGIN IMMEDIATE")
            last = db.execute("""
                SELECT revision, digest FROM source_revisions
                WHERE owner = ? AND source_id = ? ORDER BY revision DESC LIMIT 1
            """, (owner, source_id)).fetchone()
            if last and last["digest"] == digest:
                return False
            revision = last["revision"] + 1 if last else 1
            records = list(extract(source_id, text, revision))
            for record in records:
                if record.source_id != source_id or record.excerpt not in text:
                    raise ValueError("Evidence must cite the supplied document")
            self._insert(db, owner, records)
            db.execute("""
                INSERT INTO source_revisions (owner, source_id, revision, digest)
                VALUES (?, ?, ?, ?)
            """, (owner, source_id, revision, digest))
            return True

    @staticmethod
    def _insert(db: sqlite3.Connection, owner: str, records: Iterable[Record]) -> None:
        for record in records:
            fields = asdict(record)
            for name in ("observed_at", "valid_from", "valid_until"):
                if fields[name] is not None:
                    fields[name] = _utc(fields[name]).isoformat(timespec="microseconds")
            db.execute("""
                INSERT INTO evidence
                (owner, id, kind, label, value, source_id, excerpt, observed_at,
                 valid_from, valid_until, state, subject, target)
                VALUES (:owner, :id, :kind, :label, :value, :source_id, :excerpt,
                        :observed_at, :valid_from, :valid_until, :state, :subject, :target)
            """, {**fields, "owner": owner})

    def records(self, owner: str) -> list[Record]:
        """Read all claims, including disputed and historical ones, in stable order."""
        _required(owner)
        with self._connect() as db:
            rows = db.execute("""
                SELECT id, kind, label, value, source_id, excerpt, observed_at,
                       valid_from, valid_until, state, subject, target
                FROM evidence WHERE owner = ? ORDER BY id
            """, (owner,))
            result = []
            for row in rows:
                fields = dict(row)
                for name in ("observed_at", "valid_from", "valid_until"):
                    if fields[name] is not None:
                        fields[name] = datetime.fromisoformat(fields[name])
                result.append(Record(**fields))
            return result
