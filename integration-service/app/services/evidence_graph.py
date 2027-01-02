"""Owner-scoped, source-backed records for the offline decision engine."""
from contextlib import closing, contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
from pathlib import Path
from hashlib import sha256
import sqlite3
from typing import Callable, Iterable, Literal, get_args

from app.services.retrieval import rank_documents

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


@dataclass(frozen=True)
class Subgraph:
    """Immutable evidence dependencies for one scoped question."""

    owner: str
    root: str
    hops: int
    limit: int
    records: tuple[Record, ...]
    truncated: bool
    failed_sources: tuple[str, ...]

    @property
    def citations(self) -> tuple[tuple[str, str], ...]:
        return tuple(dict.fromkeys((r.source_id, r.excerpt) for r in self.records))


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

            db.execute("""
                CREATE TABLE IF NOT EXISTS source_deletions (
                    owner TEXT NOT NULL, source_id TEXT NOT NULL,
                    observed_at TEXT NOT NULL, revision INTEGER NOT NULL,
                    PRIMARY KEY (owner, source_id, observed_at)
                )
            """)
            db.execute("""
                CREATE TABLE IF NOT EXISTS failed_reads (
                    owner TEXT NOT NULL, source_id TEXT NOT NULL,
                    PRIMARY KEY (owner, source_id)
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

    def mark_read_failed(self, owner: str, source_id: str) -> None:
        """Flag an unreadable source without changing its evidence or digest."""
        _required(owner, source_id)
        with self._connect() as db:
            db.execute("INSERT OR IGNORE INTO failed_reads VALUES (?, ?)", (owner, source_id))

    def failed_sources(self, owner: str) -> list[str]:
        """Current unresolved read failures, independent of historical snapshots."""
        _required(owner)
        with self._connect() as db:
            return [row[0] for row in db.execute(
                "SELECT source_id FROM failed_reads WHERE owner = ? ORDER BY source_id",
                (owner,))]

    def confirm_deletion(self, owner: str, source_id: str, *, observed_at: datetime) -> None:
        """Record an authoritative deletion in observation order. Never infer from absence."""
        _required(owner, source_id)
        at = _utc(observed_at).isoformat(timespec="microseconds")
        with self._connect() as db:
            db.execute("BEGIN IMMEDIATE")
            if db.execute("""
                SELECT 1 FROM source_deletions
                WHERE owner = ? AND source_id = ? AND observed_at >= ?
            """, (owner, source_id, at)).fetchone():
                return
            if db.execute("""
                SELECT 1 FROM evidence WHERE owner = ? AND source_id = ? AND observed_at > ?
            """, (owner, source_id, at)).fetchone():
                raise ValueError("Deletion predates newer evidence")
            db.execute("""
                INSERT INTO source_deletions (owner, source_id, observed_at, revision)
                SELECT ?, ?, ?, COALESCE(MAX(revision), 0) FROM source_revisions
                WHERE owner = ? AND source_id = ?
            """, (owner, source_id, at, owner, source_id))
            db.execute("DELETE FROM failed_reads WHERE owner = ? AND source_id = ?",
                       (owner, source_id))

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
            deletion = db.execute("""
                SELECT revision, observed_at FROM source_deletions
                WHERE owner = ? AND source_id = ? ORDER BY observed_at DESC LIMIT 1
            """, (owner, source_id)).fetchone()
            # Roll back the flag clear too if extraction or insertion fails.
            db.execute("DELETE FROM failed_reads WHERE owner = ? AND source_id = ?",
                       (owner, source_id))
            if (last and last["digest"] == digest
                    and (not deletion or last["revision"] > deletion["revision"])):
                return False
            revision = last["revision"] + 1 if last else 1
            records = list(extract(source_id, text, revision))
            for record in records:
                if deletion and record.observed_at <= datetime.fromisoformat(deletion["observed_at"]):
                    raise ValueError("Restored evidence must be observed after deletion")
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
        return self._read(owner)

    def snapshot(self, owner: str, *, valid_at: datetime, known_at: datetime) -> list[Record]:
        """Return claims effective at valid_at using evidence seen through known_at.

        Only an explicit, confirmed new -> old supersedes link from the
        replacement source retires a matching fact. Use records() for the
        audit trail, including links to retired facts. Known deadlines linked
        by confirmed has_deadline edges to the same entity or event must
        agree on the exact value. Conflict flags apply only to this view.
        """
        visible = {r.id: r for r in self._read(owner, (_utc(valid_at), _utc(known_at)))}
        subjects: dict[str, set[str]] = {}
        for edge in visible.values():
            if edge.kind != "relationship" or edge.label != "has_deadline":
                continue
            subject = visible.get(edge.subject)
            fact = visible.get(edge.target)
            if fact and fact.kind == "fact" and fact.label == "deadline":
                # An unconfirmed association cannot authorize replacement.
                scope = subjects.setdefault(fact.id, set())
                if edge.state == "known" and subject and subject.kind in ("entity", "event"):
                    scope.add(subject.id)

        retired = set()
        for edge in visible.values():
            if edge.kind != "relationship" or edge.label != "supersedes" or edge.state != "known":
                continue
            new = visible.get(edge.subject)
            old = visible.get(edge.target)
            if (new and old and new.kind == old.kind == "fact"
                    and new.label == old.label and new.state == old.state == "known"
                    and new.source_id == edge.source_id and new.observed_at > old.observed_at):
                if new.id in subjects or old.id in subjects:
                    if not subjects.get(new.id) or subjects[new.id] != subjects.get(old.id):
                        continue
                retired.add(old.id)

        deadlines: dict[str, list[Record]] = {}
        for key, scope in subjects.items():
            fact = visible[key]
            if key not in retired and fact.state == "known":
                for subject_id in scope:
                    deadlines.setdefault(subject_id, []).append(fact)
        for claims in deadlines.values():
            if len({claim.value for claim in claims}) > 1:
                for claim in claims:
                    visible[claim.id] = replace(claim, state="conflicting")

        # An edge can itself be an endpoint. Remove dependent links transitively.
        for key in retired:
            del visible[key]
        while True:
            dangling = [r.id for r in visible.values() if r.kind == "relationship"
                        and (r.subject not in visible or r.target not in visible)]
            if not dangling:
                return list(visible.values())
            for key in dangling:
                del visible[key]

    def rank_roots(self, owner: str, query: str, *, valid_at: datetime,
                   known_at: datetime) -> list[str]:
        """Suggest up to five visible entity/event IDs. The caller chooses the subject."""
        records = self.snapshot(owner, valid_at=valid_at, known_at=known_at)
        candidates = ((r.id, f"{r.label} {r.value}") for r in records
                      if r.kind in ("entity", "event"))
        return [key for key, _ in rank_documents(query, candidates, limit=5)]

    def subgraph(self, owner: str, root: str, *, valid_at: datetime, known_at: datetime,
                 hops: int = 2, limit: int = 15) -> Subgraph:
        """Follow outgoing node links in stable breadth-first order, including citations.

        The budget counts the root, nodes and edges. Never emit a partial link.
        Historical claims use the supplied clocks. Read warnings are current.
        """
        _required(root)
        if type(hops) is not int or not 1 <= hops <= 2 or type(limit) is not int or not 1 <= limit <= 50:
            raise ValueError("Expected 1–2 hops and 1–50 records")
        visible = {r.id: r for r in self.snapshot(owner, valid_at=valid_at, known_at=known_at)}
        links: dict[str, list[Record]] = {}
        for r in visible.values():
            if r.kind == "relationship" and visible[r.target].kind != "relationship":
                links.setdefault(r.subject, []).append(r)

        selected: dict[str, Record] = {}
        if root in visible and visible[root].kind != "relationship":
            selected[root] = visible[root]
        frontier = list(selected)
        truncated = False
        for _ in range(hops):
            following = []
            for key in frontier:
                for edge in links.get(key, ()):
                    unseen = edge.target not in selected
                    if len(selected) + 1 + int(unseen) > limit:
                        truncated = True
                        continue
                    selected[edge.id] = edge
                    if unseen:
                        selected[edge.target] = visible[edge.target]
                        following.append(edge.target)
            frontier = following

        sources = {r.source_id for r in selected.values()}
        failed = tuple(s for s in self.failed_sources(owner) if s in sources)
        return Subgraph(owner, root, hops, limit, tuple(selected.values()), truncated, failed)

    def evidence_current(self, previous: Subgraph, *, valid_at: datetime,
                         known_at: datetime) -> bool:
        """Recheck a saved answer's evidence only. Time-sensitive rules still need rerunning."""
        if not previous.records or previous.truncated or previous.failed_sources:
            return False
        return previous == self.subgraph(previous.owner, previous.root, valid_at=valid_at,
                                         known_at=known_at, hops=previous.hops, limit=previous.limit)

    def _read(self, owner: str, clocks: tuple[datetime, datetime] | None = None) -> list[Record]:
        _required(owner)
        query = """
            SELECT id, kind, label, value, source_id, excerpt, observed_at,
                   valid_from, valid_until, state, subject, target
            FROM evidence WHERE owner = ?
        """
        params = [owner]
        if clocks is not None:
            valid, known = (t.isoformat(timespec="microseconds") for t in clocks)
            query += """
                AND valid_from <= ? AND (valid_until IS NULL OR valid_until > ?)
                AND observed_at <= ?
                AND NOT EXISTS (
                    SELECT 1 FROM source_deletions AS d
                    WHERE d.owner = evidence.owner AND d.source_id = evidence.source_id
                      AND d.observed_at BETWEEN evidence.observed_at AND ?
                )
            """
            params.extend([valid, valid, known, known])
        with self._connect() as db:
            rows = db.execute(query + " ORDER BY id", params)
            result = []
            for row in rows:
                fields = dict(row)
                for name in ("observed_at", "valid_from", "valid_until"):
                    if fields[name] is not None:
                        fields[name] = datetime.fromisoformat(fields[name])
                result.append(Record(**fields))
            return result
