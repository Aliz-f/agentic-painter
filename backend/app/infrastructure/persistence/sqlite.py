"""SQLite metadata and canonical events for one local painting store."""

import fcntl
import json
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from app.application.runs import ActiveRunError
from app.domain.painting import RunRequest
from app.infrastructure.agents.trace import safe_trace
from app.infrastructure.persistence.files import atomic_write, sync_directory, valid_run_id

SCHEMA_VERSION = 1
ACTIVE = ("queued", "running")
TERMINAL = ("completed", "failed", "interrupted")
CONVERSATION_KINDS = frozenset(
    {"message", "tool_call", "tool_result", "review", "painter_handoff", "run_end"}
)
SCHEMA = """
CREATE TABLE IF NOT EXISTS store_layout (root_relative TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS painting_run (
    id TEXT PRIMARY KEY CHECK(length(id) = 32),
    subject TEXT NOT NULL, style TEXT NOT NULL,
    status TEXT NOT NULL CHECK(status IN ('queued','running','completed','failed','interrupted')),
    created_at TEXT NOT NULL, started_at TEXT, finished_at TEXT,
    stop_reason TEXT, error TEXT,
    summary_json TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS one_active_run ON painting_run ((1))
    WHERE status IN ('queued','running');
CREATE TABLE IF NOT EXISTS painting_round (
    run_id TEXT NOT NULL REFERENCES painting_run(id),
    round_number INTEGER NOT NULL CHECK(round_number BETWEEN 1 AND 30),
    status TEXT NOT NULL CHECK(status IN ('pending','snapshot_saved','reviewed','incomplete','error')),
    image_path TEXT, image_sha256 TEXT,
    painter_summary TEXT, painter_metrics_json TEXT,
    review_path TEXT, review_sha256 TEXT, critic_feedback_json TEXT,
    critic_score REAL CHECK(critic_score BETWEEN 0 AND 10),
    duration_ms INTEGER,
    PRIMARY KEY(run_id, round_number)
);
CREATE TABLE IF NOT EXISTS execution_event (
    run_id TEXT NOT NULL REFERENCES painting_run(id),
    sequence INTEGER NOT NULL CHECK(sequence > 0),
    round_number INTEGER CHECK(round_number BETWEEN 1 AND 30),
    event_type TEXT NOT NULL, agent TEXT, timestamp TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    PRIMARY KEY(run_id, sequence)
);
CREATE INDEX IF NOT EXISTS run_created ON painting_run(created_at DESC, id DESC);
"""


def utc_now():
    return datetime.now(UTC).isoformat()


def encode(value):
    return json.dumps(value, allow_nan=False, ensure_ascii=True)


def event_type(entry):
    kind = entry["kind"]
    author = entry.get("author")
    if kind == "turn_start":
        return f"{author}.started"
    if kind == "turn_end":
        return f"{author}.completed"
    if kind == "run_end":
        return "run." + entry["status"]
    if kind == "storage_error":
        return "run.failed"
    if kind == "message" and author == "user":
        return "run.started"
    return {
        "round_started": "round.started",
        "round_completed": "round.completed",
        "tool_call": "tool.called",
        "tool_result": "tool.completed",
        "snapshot": "canvas.updated",
        "review": "critic.feedback",
        "model_request": "model.requested",
        "model_attempt": "model.attempt",
        "model_result": "model.result",
        "message": "agent.message",
        "painter_handoff": "painter.handoff",
        "usage": "model.usage",
    }[kind]


class SQLiteRunStore:
    """One store per canonical output root; no database connection spans an await."""

    def __init__(self, root: Path, secret: str = "", *, progress: bool = False):
        self.root = Path(root).resolve()
        self.database = (
            self.root.parent if self.root.name == "runs" else self.root
        ) / "painter.sqlite3"
        self.secret = secret
        self.progress = progress

    @contextmanager
    def connection(self, *, write=False):
        """Bootstrap an empty store safely, without reconciling on ordinary reads."""
        self.root.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            if self._schema_ready(db):
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
                if write:
                    db.commit()
                return
        # First use (including an empty file left by older versions). Only the
        # exclusive owner may initialize schema/layout; never reconcile here.
        with self.exclusive():
            pass
        with self._connection(write=write) as db:
            yield db

    @contextmanager
    def _connection(self, *, write=False):
        db = sqlite3.connect(self.database, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            db.execute("PRAGMA foreign_keys = ON")
            db.execute("PRAGMA synchronous = FULL")
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            if write:
                db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    def _schema_ready(self, db):
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, SCHEMA_VERSION):
            raise RuntimeError("Unsupported database schema version.")
        if version == 0:
            return False
        stored = db.execute("SELECT root_relative FROM store_layout").fetchone()
        if stored is None:
            return False
        relative = self.root.relative_to(self.database.parent).as_posix()
        if stored[0] != relative:
            raise RuntimeError("Database belongs to another output layout.")
        return True

    def initialize(self):
        """Initialize schema/layout while the caller owns the exclusive lock."""
        self.root.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            if self._schema_ready(db):
                return
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version == 0:
                db.execute("PRAGMA journal_mode = WAL")
                db.executescript(
                    "BEGIN IMMEDIATE;\n"
                    + SCHEMA
                    + f"\nPRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
                )
            relative = self.root.relative_to(self.database.parent).as_posix()
            with db:
                db.execute(
                    "INSERT OR IGNORE INTO store_layout SELECT ? WHERE NOT EXISTS "
                    "(SELECT 1 FROM store_layout)",
                    (relative,),
                )
                stored = db.execute("SELECT root_relative FROM store_layout").fetchone()[0]
                if stored != relative:
                    raise RuntimeError("Database belongs to another output layout.")

    @contextmanager
    def exclusive(self):
        self.root.mkdir(parents=True, exist_ok=True)
        # Never unlink the lock inode: this would permit a second owner.
        with self.database.with_suffix(".run.lock").open("a+b") as lock:
            try:
                fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise ActiveRunError("Another run owns this store.") from exc
            try:
                self.initialize()
                yield
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def run_path(self, run_id):
        path = self.root / valid_run_id(run_id)
        if path.is_symlink():
            raise ValueError("Symbolic link is not a run directory.")
        return path

    def create(self, run_id: str, request: RunRequest):
        from app.infrastructure.agents.workflow_journal import WorkflowJournal

        path = self.run_path(run_id)
        if path.exists():
            raise RuntimeError("Run directory already exists.")
        created = utc_now()
        manifest = safe_trace(
            {
                "run_id": run_id,
                "subject": request.subject,
                "style": request.style,
                "created_at": created,
                "status": "queued",
                "stop_reason": None,
                "rounds_completed": 0,
                "active_round": 0,
                "rounds": [],
            },
            self.secret,
        )
        with self.connection(write=True) as db:
            db.execute(
                """INSERT INTO painting_run
                   (id, subject, style, status, created_at, summary_json)
                   VALUES (?, ?, ?, 'queued', ?, ?)""",
                (run_id, manifest["subject"], manifest["style"], created, encode(manifest)),
            )
        try:
            journal = WorkflowJournal(
                self.root,
                self.secret,
                progress=self.progress,
                run_id=run_id,
                created_at=created,
                store=self,
            )
            journal.json_file("summary.json", manifest)
        except Exception:
            self.abort(run_id, "failed", "startup_error")
            raise
        return journal

    def get_run(self, run_id):
        with self.connection() as db:
            row = db.execute(
                "SELECT * FROM painting_run WHERE id = ?", (valid_run_id(run_id),)
            ).fetchone()
        return self._decode_run(row)

    @staticmethod
    def _decode_run(row):
        if row is None:
            raise KeyError("Unknown run.")
        result = dict(row)
        result["summary"] = json.loads(result.pop("summary_json"))
        return result

    def list_runs(self, *, limit=50, offset=0):
        if type(limit) is not int or not 1 <= limit <= 100:
            raise ValueError("Invalid history page size.")
        if type(offset) is not int or offset < 0:
            raise ValueError("Invalid history offset.")
        with self.connection() as db:
            rows = db.execute(
                """SELECT id, subject, style, status, created_at, started_at, finished_at,
                          stop_reason, error FROM painting_run
                   ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
        return [dict(row) for row in rows]

    def list_rounds(self, run_id):
        self.get_run(run_id)
        with self.connection() as db:
            rows = db.execute(
                "SELECT * FROM painting_round WHERE run_id = ? ORDER BY round_number",
                (run_id,),
            ).fetchall()
        return self._decode_rounds(rows)

    @staticmethod
    def _decode_rounds(rows):
        result = []
        for row in rows:
            item = dict(row)
            for column in ("painter_metrics_json", "critic_feedback_json"):
                data = item.pop(column)
                item[column.removesuffix("_json")] = json.loads(data) if data else None
            result.append(item)
        return result

    def read_snapshot(self, run_id):
        """Read run, rounds and raw events at one committed SQLite snapshot."""
        run_id = valid_run_id(run_id)
        with self.connection() as db:
            db.execute("BEGIN")
            run = self._decode_run(
                db.execute("SELECT * FROM painting_run WHERE id = ?", (run_id,)).fetchone()
            )
            rounds = self._decode_rounds(
                db.execute(
                    "SELECT * FROM painting_round WHERE run_id = ? ORDER BY round_number",
                    (run_id,),
                ).fetchall()
            )
            events = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT payload_json FROM execution_event WHERE run_id = ? ORDER BY sequence",
                    (run_id,),
                )
            ]
        return run, rounds, events

    def read_image(self, run_id, number):
        if type(number) is not int or not 1 <= number <= 30:
            raise ValueError("Invalid round number.")
        for row in self.list_rounds(run_id):
            if row["round_number"] == number and row["image_path"]:
                if row["status"] == "error":
                    raise RuntimeError("Round artifact integrity error.")
                return self.checked_file(run_id, row["image_path"], row["image_sha256"])
        raise KeyError("Unknown round image.")

    def event_window(self, run_id):
        """Read status and durable high-water mark from the same SQLite snapshot."""
        with self.connection() as db:
            row = db.execute(
                """SELECT status, (SELECT COALESCE(MAX(sequence), 0)
                   FROM execution_event WHERE run_id = painting_run.id) AS high_water
                   FROM painting_run WHERE id = ?""",
                (valid_run_id(run_id),),
            ).fetchone()
        if row is None:
            raise KeyError("Unknown run.")
        return row["status"], row["high_water"]

    def events_after(self, run_id, after=0, *, limit=1000):
        self.get_run(run_id)
        if type(after) is not int or after < 0 or type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Invalid event cursor or page size.")
        with self.connection() as db:
            rows = db.execute(
                """SELECT * FROM execution_event WHERE run_id = ? AND sequence > ?
                   ORDER BY sequence LIMIT ?""",
                (run_id, after, limit),
            ).fetchall()
        return [
            {
                "id": row["sequence"],
                "run_id": run_id,
                "round_number": row["round_number"],
                "type": row["event_type"],
                "timestamp": row["timestamp"],
                "agent": row["agent"],
                "payload": {
                    k: v
                    for k, v in json.loads(row["payload_json"]).items()
                    if k not in ("sequence", "timestamp", "round_number", "kind", "author")
                },
            }
            for row in rows
        ]

    def raw_events(self, run_id):
        self.get_run(run_id)
        with self.connection() as db:
            rows = db.execute(
                "SELECT payload_json FROM execution_event WHERE run_id = ? ORDER BY sequence",
                (valid_run_id(run_id),),
            ).fetchall()
        return [json.loads(row[0]) for row in rows]

    def start(self, run_id):
        with self.connection(write=True) as db:
            row = db.execute(
                "SELECT summary_json FROM painting_run WHERE id = ? AND status = 'queued'",
                (run_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Only a queued run can start.")
            manifest = json.loads(row[0])
            manifest["status"] = "running"
            db.execute(
                """UPDATE painting_run SET status = 'running', started_at = ?, summary_json = ?
                   WHERE id = ?""",
                (utc_now(), encode(manifest), run_id),
            )

    def checkpoint(self, run_id, manifest):
        with self.connection(write=True) as db:
            changed = db.execute(
                """UPDATE painting_run SET summary_json = ?
                   WHERE id = ? AND status = ? AND status IN ('queued','running')""",
                (encode(manifest), run_id, manifest["status"]),
            ).rowcount
            if changed != 1:
                raise RuntimeError("Invalid run checkpoint transition.")

    def checked_file(self, run_id, name, digest):
        if not name or Path(name).name != name or name.startswith("."):
            raise ValueError("Invalid artifact name.")
        path = self.run_path(run_id) / name
        if path.is_symlink() or not path.is_file():
            raise OSError("Missing or unsafe artifact.")
        data = path.read_bytes()
        if sha256(data).hexdigest() != digest:
            raise OSError("Artifact hash mismatch.")
        return data

    def append(self, run_id, entry, terminal_summary=None):
        """Commit event and its referenced round metadata in the same short transaction."""
        number = entry["round_number"]
        kind = entry["kind"]
        with self.connection(write=True) as db:
            run = db.execute("SELECT status FROM painting_run WHERE id = ?", (run_id,)).fetchone()
            if run is None or run["status"] not in ACTIVE:
                raise RuntimeError("Events require an active run.")
            if run["status"] == "queued" and kind != "run_end":
                raise RuntimeError("Queued run cannot emit execution events.")
            self._insert_event(db, run_id, entry)
            if kind == "round_started":
                previous = db.execute(
                    "SELECT round_number, status, critic_feedback_json FROM painting_round WHERE run_id = ? "
                    "ORDER BY round_number DESC LIMIT 1",
                    (run_id,),
                ).fetchone()
                if (previous is None and number != 1) or (
                    previous is not None
                    and (previous["status"] != "reviewed" or number != previous["round_number"] + 1)
                ):
                    raise RuntimeError("Invalid next round.")
                if previous is not None and (
                    self._completion_count(db, run_id, previous["round_number"]) != 1
                    or json.loads(previous["critic_feedback_json"])["decision"] != "CONTINUE"
                ):
                    raise RuntimeError("Next round requires a completed CONTINUE round.")
                db.execute(
                    "INSERT INTO painting_round(run_id, round_number, status) VALUES (?, ?, 'pending')",
                    (run_id, number),
                )
            elif kind == "snapshot":
                name = f"round_{number:03d}.png"
                digest = entry["image_sha256"]
                self.checked_file(run_id, name, digest)
                self._round_update(
                    db,
                    run_id,
                    number,
                    "pending",
                    "status = 'snapshot_saved', image_path = ?, image_sha256 = ?, painter_summary = ?",
                    (name, digest, entry["painter_summary"]),
                )
            elif kind == "turn_end" and entry.get("author") == "painter":
                metrics = {
                    k: v
                    for k, v in entry.items()
                    if k not in ("sequence", "timestamp", "round_number", "kind", "author")
                }
                self._round_update(
                    db,
                    run_id,
                    number,
                    "snapshot_saved",
                    "painter_metrics_json = ?",
                    (encode(metrics),),
                )
            elif kind == "review":
                name = f"review_{number:03d}.json"
                review = entry["review"]
                path = self.run_path(run_id) / name
                if path.is_symlink() or not path.is_file():
                    raise OSError("Missing review artifact.")
                data = path.read_bytes()
                if json.loads(data) != review:
                    raise RuntimeError("Review artifact differs from event.")
                row = db.execute(
                    "SELECT image_sha256 FROM painting_round WHERE run_id = ? AND round_number = ?",
                    (run_id, number),
                ).fetchone()
                if row is None or row[0] != review["image_sha256"]:
                    raise RuntimeError("Review does not reference its saved image.")
                self._round_update(
                    db,
                    run_id,
                    number,
                    "snapshot_saved",
                    """status = 'reviewed', review_path = ?, review_sha256 = ?,
                       critic_feedback_json = ?, critic_score = ?, duration_ms = ?""",
                    (
                        name,
                        sha256(data).hexdigest(),
                        encode(review),
                        review["score"],
                        entry.get("duration_ms"),
                    ),
                )
            if kind == "round_completed":
                row = db.execute(
                    "SELECT status FROM painting_round WHERE run_id = ? AND round_number = ?",
                    (run_id, number),
                ).fetchone()
                if row is None or row["status"] != "reviewed":
                    raise RuntimeError("Round completion requires a review.")
                # The event has been inserted in this transaction. Reject a duplicate
                # by rolling back both the event and any associated metadata changes.
                if self._completion_count(db, run_id, number) != 1:
                    raise RuntimeError("Round completion event already exists.")
            if kind == "run_end":
                if terminal_summary is None:
                    raise RuntimeError("Terminal event requires a final manifest.")
                self._finish(db, run_id, entry, terminal_summary)
            elif terminal_summary is not None:
                raise RuntimeError("Only terminal events may finalize a run.")

    def _insert_event(self, db, run_id, entry):
        sequence = db.execute(
            "SELECT COALESCE(MAX(sequence), 0) + 1 FROM execution_event WHERE run_id = ?",
            (run_id,),
        ).fetchone()[0]
        if entry["sequence"] != sequence:
            raise RuntimeError("Noncontiguous event sequence.")
        author = entry.get("author")
        db.execute(
            """INSERT INTO execution_event
               (run_id, sequence, round_number, event_type, agent, timestamp, payload_json)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                run_id,
                sequence,
                entry["round_number"] or None,
                event_type(entry),
                author if author in ("painter", "critic") else None,
                entry["timestamp"],
                encode(entry),
            ),
        )

    @staticmethod
    def _completion_count(db, run_id, number):
        return db.execute(
            """SELECT COUNT(*) FROM execution_event
               WHERE run_id = ? AND round_number = ? AND event_type = 'round.completed'""",
            (run_id, number),
        ).fetchone()[0]

    def _round_update(self, db, run_id, number, expected, assignments, values):
        changed = db.execute(
            f"""UPDATE painting_round SET {assignments}
                WHERE run_id = ? AND round_number = ? AND status = ?""",
            (*values, run_id, number, expected),
        ).rowcount
        if changed != 1:
            raise RuntimeError("Invalid round state transition.")

    def _finish(self, db, run_id, entry, manifest):
        status, reason = entry["status"], entry["reason"]
        if (
            status not in TERMINAL
            or manifest["status"] != status
            or manifest["stop_reason"] != reason
        ):
            raise RuntimeError("Invalid terminal manifest.")
        if status == "completed":
            count, reviewed = db.execute(
                """SELECT COUNT(*), SUM(status = 'reviewed') FROM painting_round WHERE run_id = ?""",
                (run_id,),
            ).fetchone()
            if not count or count != reviewed or count != manifest["rounds_completed"]:
                raise RuntimeError("Cannot complete with unreviewed rounds.")
            rows = db.execute(
                "SELECT * FROM painting_round WHERE run_id = ? ORDER BY round_number",
                (run_id,),
            ).fetchall()
            if entry["round_number"] != count or manifest["active_round"] != count:
                raise RuntimeError("Terminal round does not match reviewed rounds.")
            if any(self._completion_count(db, run_id, row["round_number"]) != 1 for row in rows):
                raise RuntimeError("Successful run requires one completion event per round.")
            if any(
                json.loads(row["critic_feedback_json"])["decision"] != "CONTINUE"
                for row in rows[:-1]
            ):
                raise RuntimeError("Only the final round may approve completion.")
            decision = json.loads(rows[-1]["critic_feedback_json"])["decision"]
            if not (
                (reason == "critic_approved" and decision == "STOP")
                or (reason == "max_rounds" and count == 30 and decision == "CONTINUE")
            ):
                raise RuntimeError("Invalid successful stop reason.")
            for row in rows:
                self.checked_file(run_id, row["image_path"], row["image_sha256"])
                self.checked_file(run_id, row["review_path"], row["review_sha256"])
        else:
            db.execute(
                """UPDATE painting_round SET status = 'incomplete'
                   WHERE run_id = ? AND status IN ('pending','snapshot_saved')""",
                (run_id,),
            )
        db.execute(
            """UPDATE painting_run SET status = ?, stop_reason = ?, finished_at = ?,
                       error = ?, summary_json = ? WHERE id = ?""",
            (
                status,
                reason,
                entry["timestamp"],
                reason if status == "failed" else None,
                encode(manifest),
                run_id,
            ),
        )

    def project(self, run_id):
        """Regenerate the legacy evidence projections from canonical records."""
        path = self.run_path(run_id)
        path.mkdir(exist_ok=True)
        rows = self.raw_events(run_id)
        self._project_file(path / "events.jsonl", "".join(encode(e) + "\n" for e in rows).encode())
        self._project_file(
            path / "conversation.log",
            "".join(encode(e) + "\n" for e in rows if e["kind"] in CONVERSATION_KINDS).encode(),
        )
        self._project_file(
            path / "summary.json",
            (
                json.dumps(self.get_run(run_id)["summary"], indent=2, allow_nan=False) + "\n"
            ).encode(),
        )

    @staticmethod
    def _project_file(path, content):
        if not path.is_symlink() and path.is_file() and path.read_bytes() == content:
            return
        atomic_write(path, content)

    def abort(self, run_id, status, reason):
        run = self.get_run(run_id)
        if run["status"] not in ACTIVE:
            return
        rows = self.list_rounds(run_id)
        manifest = run["summary"]
        raw = self.raw_events(run_id)
        reviewed = [r for r in rows if r["status"] == "reviewed"]
        previous_rounds = {r["round_number"]: r for r in manifest.get("rounds", [])}
        recovered_rounds = []
        for row in reviewed:
            n = row["round_number"]
            recovered_rounds.append(
                previous_rounds.get(n)
                or {
                    "round_number": n,
                    "image": row["image_path"],
                    "review": row["review_path"],
                    "image_sha256": row["image_sha256"],
                    "decision": row["critic_feedback"]["decision"],
                    "score": row["critic_score"],
                    "painter": row["painter_metrics"],
                    "critic_model_requests": sum(
                        e["kind"] == "model_request"
                        and e.get("author") == "critic"
                        and e["round_number"] == n
                        for e in raw
                    ),
                }
            )
        manifest.update(
            status=status,
            stop_reason=reason,
            active_round=max((r["round_number"] for r in rows), default=0),
            rounds_completed=len(reviewed),
            rounds=recovered_rounds,
            model_requests_prepared=sum(e["kind"] == "model_request" for e in raw),
        )
        attempts = [e for e in raw if e["kind"] == "model_attempt"]
        if attempts or "provider_attempts" in manifest:
            manifest["provider_attempts"] = len(attempts)
            manifest["provider_retries"] = sum(e["attempt"] > 1 for e in attempts)
            results = [e for e in raw if e["kind"] == "model_result"]
            manifest["provider_errors"] = sum(e["outcome"] == "error" for e in results)
            last = results[-1] if results else None
            latest = attempts[-1] if attempts else {}
            manifest["last_provider_error"] = (
                {
                    k: v
                    for k, v in last.items()
                    if k not in ("sequence", "timestamp", "kind", "round_number")
                }
                if last
                and last["outcome"] == "error"
                and latest.get("number") == last["number"]
                and latest.get("attempt") == last["attempt"]
                else None
            )
            manifest["termination_diagnostic"] = {
                "reason": reason,
                "hint": "Execution interrupted or abandoned; inspect the last committed request.",
                "round_number": manifest["active_round"],
                "stage": manifest.get("active_stage"),
                "request_number": manifest["model_requests_prepared"] or None,
                "agent": latest.get("author"),
                "attempt": latest.get("attempt"),
            }
        entry = {
            "sequence": len(raw) + 1,
            "timestamp": utc_now(),
            "kind": "run_end",
            "round_number": manifest["active_round"],
            "status": status,
            "reason": reason,
            **(
                {"diagnostic": manifest["termination_diagnostic"]}
                if manifest.get("termination_diagnostic") is not None
                else {}
            ),
        }
        self.append(run_id, entry, manifest)
        self.project(run_id)

    def reconcile(self):
        """Public restart recovery never interrupts a live process."""
        with self.exclusive():
            self.reconcile_locked()

    def reconcile_locked(self):
        with self.connection() as db:
            ids = [row[0] for row in db.execute("SELECT id FROM painting_run ORDER BY created_at")]
        for run_id in ids:
            run = self.get_run(run_id)
            if run["status"] in ACTIVE:
                self.abort(run_id, "interrupted", "process_restart")
            self._reconcile_artifacts(run_id)
            self.project(run_id)

    def _reconcile_artifacts(self, run_id):
        path = self.run_path(run_id)
        path.mkdir(exist_ok=True)
        rows = self.list_rounds(run_id)
        referenced = set()
        bad = []
        for row in rows:
            for field, digest in (("image_path", "image_sha256"), ("review_path", "review_sha256")):
                if row[field]:
                    referenced.add(row[field])
                    try:
                        self.checked_file(run_id, row[field], row[digest])
                    except (OSError, ValueError):
                        if row["status"] != "error":
                            bad.append(row["round_number"])
        affected = {row["round_number"] for row in rows if row["status"] == "error"} | set(bad)
        if affected:
            run = self.get_run(run_id)
            manifest = run["summary"]
            integrity = {
                "status": "failed",
                "affected_rounds": sorted(affected),
                "valid_reviewed_rounds": sum(
                    row["status"] == "reviewed" and row["round_number"] not in affected
                    for row in rows
                ),
            }
            previous_integrity = manifest.get("artifact_integrity")
            manifest.update(
                status="failed", stop_reason="artifact_integrity", artifact_integrity=integrity
            )
            # Older v1 records may already be flagged error without the summary field.
            # Backfill metadata without duplicating their historical storage error event.
            if not bad and previous_integrity != integrity:
                with self.connection(write=True) as db:
                    db.execute(
                        "UPDATE painting_run SET summary_json = ? WHERE id = ?",
                        (encode(manifest), run_id),
                    )
        if bad:
            entry = {
                "sequence": len(self.raw_events(run_id)) + 1,
                "timestamp": utc_now(),
                "kind": "storage_error",
                "round_number": 0,
                "status": "failed",
                "reason": "artifact_integrity",
                "affected_rounds": sorted(set(bad)),
                "artifact_integrity": integrity,
            }
            with self.connection(write=True) as db:
                self._insert_event(db, run_id, entry)
                db.executemany(
                    "UPDATE painting_round SET status = 'error' WHERE run_id = ? AND round_number = ?",
                    [(run_id, number) for number in set(bad)],
                )
                db.execute(
                    """UPDATE painting_run SET status = 'failed', stop_reason = 'artifact_integrity',
                       error = 'artifact_integrity', finished_at = ?, summary_json = ? WHERE id = ?""",
                    (entry["timestamp"], encode(manifest), run_id),
                )
        candidates = [
            file
            for pattern in ("round_*.png", "review_*.json", ".*.tmp")
            for file in path.glob(pattern)
            if file.name not in referenced
        ]
        for file in candidates:
            quarantine = path / "quarantine"
            if quarantine.is_symlink():
                raise RuntimeError("Unsafe quarantine directory.")
            quarantine.mkdir(exist_ok=True)
            file.replace(quarantine / f"{uuid4().hex}-{file.name}")
            sync_directory(quarantine)
            sync_directory(path)
        if self.get_run(run_id)["status"] == "completed":
            (path / "partial.png").unlink(missing_ok=True)
