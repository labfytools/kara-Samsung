"""Durable Parole queue, scoped to the canonical music library."""
from contextlib import closing, contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from time import time
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from _kara_import_local import local_selection, local_url
from _kara_import_resources import DEFAULT_DOWNLOADS, MAX_DOWNLOADS, lease
from _kara_paths import STATE
from _musique_oz import SHARED_LIBRARY
from _parole_import_providers import archive_identifier, jamendo_identifier, youtube_track_selection

DEFAULT_BATCHES = 4
MAX_BATCHES = 8
COMPLETE = {"success", "present", "duplicate"}
BUSY = ("queued", "running")
HISTORY_DAYS = (0, 7, 30, 90)
# A lot explicitly retried by its owner can be active again. Its old
# history entry stays hidden, and pending catalogue acknowledgements survive.
VISIBLE = "(NOT EXISTS (SELECT 1 FROM import_history WHERE job=jobs.id AND removed=1) OR state IN ('queued','running'))"
CURRENT = f"(state NOT IN ('done','cancelled') OR refresh>0) AND {VISIBLE}"


def read_transfer_settings(database, identity):
    # Downloader subprocesses reuse the owner's settings without running
    # initialization or holding a write connection while waiting for admission.
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        return tuple(db.execute("""SELECT effective,coalesce((SELECT manual FROM jobs WHERE id=?),1)
                                   FROM download_settings WHERE id=1""", (identity,)).fetchone())


def import_key(url):
    if youtube_track_selection(url):
        return ("album-track", url)
    try:
        parsed = urlsplit(url)
    except ValueError:
        return ("url", url)
    if value := archive_identifier(parsed):
        return ("archive", value)
    if match := jamendo_identifier(parsed):
        return ("jamendo_" + match[0], match[1])
    if parsed.hostname not in {"music.youtube.com", "www.youtube.com", "youtube.com", "youtu.be"}:
        return ("url", url)
    query = parse_qs(parsed.query)
    if query.get("list"):
        return ("playlist", query["list"][0])
    if parsed.path.startswith("/browse/"):
        return ("album", parsed.path.rstrip("/").split("/")[-1])
    if query.get("v"):
        return ("video", query["v"][0])
    if parsed.hostname == "youtu.be":
        return ("video", parsed.path.strip("/"))
    if parsed.path.startswith(("/shorts/", "/live/")):
        return ("video", parsed.path.split("/")[2])
    return ("url", url)


def digest(text):
    return sha256(text.encode()).hexdigest()


class ImportQueue:
    def __init__(self, state=STATE, library=SHARED_LIBRARY):
        self.directory = Path(state) / "kara" / "import-queue" / digest(str(library.resolve()))
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.database = self.directory / "queue.sqlite3"
        self.database.touch(mode=0o600, exist_ok=True)
        with self.connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS settings (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    paused INTEGER NOT NULL, batches INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS download_settings (
                    id INTEGER PRIMARY KEY CHECK (id=1),
                    ceiling INTEGER NOT NULL CHECK (ceiling BETWEEN 1 AND 20),
                    effective INTEGER NOT NULL CHECK (effective BETWEEN 1 AND ceiling)
                );
                CREATE TABLE IF NOT EXISTS jobs (
                    seq INTEGER PRIMARY KEY, id TEXT NOT NULL UNIQUE,
                    state TEXT NOT NULL, option TEXT, targets TEXT NOT NULL, keys TEXT NOT NULL,
                    message TEXT NOT NULL, journal TEXT, attempt INTEGER NOT NULL DEFAULT 0,
                    refresh INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS jobs_state ON jobs(state, seq);
                CREATE INDEX IF NOT EXISTS jobs_current ON jobs(seq)
                    WHERE state NOT IN ('done','cancelled') OR refresh>0;
                CREATE TABLE IF NOT EXISTS outcomes (
                    job TEXT NOT NULL, url TEXT NOT NULL, payload TEXT NOT NULL,
                    PRIMARY KEY (job, url), FOREIGN KEY (job) REFERENCES jobs(id)
                );
                CREATE TABLE IF NOT EXISTS import_terminal (
                    job TEXT PRIMARY KEY REFERENCES jobs(id), attempt INTEGER NOT NULL, value TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS import_recovery (
                    job TEXT PRIMARY KEY REFERENCES jobs(id), attempt INTEGER NOT NULL,
                    signature TEXT NOT NULL, phase TEXT NOT NULL, due REAL NOT NULL,
                    classic INTEGER NOT NULL DEFAULT 0, remedial INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS recovery_signature ON import_recovery(signature, phase, due);
                CREATE TABLE IF NOT EXISTS import_recovery_history (
                    job TEXT NOT NULL REFERENCES jobs(id), attempt INTEGER NOT NULL,
                    stamp REAL NOT NULL DEFAULT (unixepoch('subsec')), signature TEXT NOT NULL,
                    phase TEXT NOT NULL, message TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS maintenance_receipts (
                    id TEXT PRIMARY KEY, job TEXT NOT NULL REFERENCES jobs(id)
                );
                CREATE TABLE IF NOT EXISTS requests (
                    id TEXT PRIMARY KEY, payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS artist_routes (
                    job TEXT NOT NULL REFERENCES jobs(id), url TEXT NOT NULL,
                    artist TEXT NOT NULL, artist_id TEXT NOT NULL, album_id TEXT NOT NULL,
                    PRIMARY KEY(job,url)
                );
                CREATE TABLE IF NOT EXISTS history_policy (
                    id INTEGER PRIMARY KEY CHECK (id=1),
                    days INTEGER NOT NULL CHECK (days IN (0,7,30,90)), revision INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS import_history (
                    job TEXT PRIMARY KEY REFERENCES jobs(id),
                    closed_at REAL NOT NULL,
                    removed INTEGER NOT NULL DEFAULT 0 CHECK (removed IN (0,1))
                );
                CREATE INDEX IF NOT EXISTS history_expiry ON import_history(removed,closed_at);
            """)
            db.execute("INSERT OR IGNORE INTO settings VALUES (1, 0, ?)", (DEFAULT_BATCHES,))
            db.execute("INSERT OR IGNORE INTO download_settings VALUES (1, ?, ?)", (DEFAULT_DOWNLOADS, DEFAULT_DOWNLOADS))
            if not any(col["name"] == "manual" for col in db.execute("PRAGMA table_info(jobs)")):
                db.execute("ALTER TABLE jobs ADD COLUMN manual INTEGER NOT NULL DEFAULT 1 CHECK (manual IN (0,1))")
                db.execute("UPDATE jobs SET manual=0 WHERE id IN (SELECT job FROM maintenance_receipts)")
            db.execute("INSERT OR IGNORE INTO history_policy(id,days) VALUES(1,0)")
            if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='import_history_settled'").fetchone():
                # Backfill terminal lots once, atomically with installation of
                # the new trigger. Existing timestamps and tombstones survive.
                db.execute("""INSERT OR IGNORE INTO import_history(job,closed_at)
                              SELECT id,coalesce((SELECT max(stamp) FROM import_recovery_history
                                            WHERE job=jobs.id AND phase IN ('done','cancelled','review')),?)
                              FROM jobs WHERE state IN ('done','cancelled','failed','partial','review')
                                AND NOT EXISTS (SELECT 1 FROM import_history WHERE job=id)""", (time(),))
                db.execute("DROP TRIGGER IF EXISTS import_history_closed")
                db.execute("""CREATE TRIGGER import_history_settled AFTER UPDATE OF state ON jobs
                              WHEN NEW.state IN ('done','cancelled','failed','partial','review')
                              BEGIN
                                  INSERT OR IGNORE INTO import_history(job,closed_at)
                                  VALUES(NEW.id,unixepoch('subsec'));
                              END""")

    @contextmanager
    def connect(self, write=False):
        # SQLite's rollback journal and FULL sync make an acknowledged request
        # durable. Independent connections keep GTK, HTTP and workers thread-safe.
        db = sqlite3.connect(self.database, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA synchronous = FULL")
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def settings(self):
        with self.connect() as db:
            row = db.execute("SELECT paused, batches FROM settings WHERE id=1").fetchone()
            return bool(row["paused"]), row["batches"]

    def pause_requested(self):
        return self.settings()[0]

    def download_limits(self):
        with self.connect() as db:
            return tuple(db.execute("SELECT ceiling,effective FROM download_settings WHERE id=1").fetchone())

    def set_download_limit(self, limit):
        # An owner may lower admission while workers hold leases. Workers
        # drain existing transfers and apply this value to their next one.
        with self.connect(write=True) as db:
            db.execute("UPDATE download_settings SET effective=min(ceiling,?) WHERE id=1", (limit,))

    def activity(self, *, shared=True):
        # A worker holds a shared lease from admission through visible
        # checkpoint/cleanup. An exclusive probe confirms quiescence across
        # GTK, maintenance, and a restart of either owner.
        return lease(self.directory / "activity.lock", shared=shared, wait=shared)

    def draining(self, db):
        if db.execute("SELECT 1 FROM jobs WHERE state='running' LIMIT 1").fetchone():
            return True
        with self.activity(shared=False) as idle:
            return idle is None

    def pause_state(self):
        with self.connect() as db:
            db.execute("BEGIN")
            if not db.execute("SELECT paused FROM settings WHERE id=1").fetchone()[0]:
                return "running"
            return "suspending" if self.draining(db) else "paused"

    def configure(self, *, paused=None, batches=None, downloads=None):
        if paused is not None and type(paused) is not bool:
            raise ValueError("État de pause invalide.")
        if batches is not None and (type(batches) is not int or not 1 <= batches <= MAX_BATCHES):
            raise ValueError(f"Choisis entre 1 et {MAX_BATCHES} lots simultanés.")
        if downloads is not None and (type(downloads) is not int or not 1 <= downloads <= MAX_DOWNLOADS):
            raise ValueError(f"Choisis entre 1 et {MAX_DOWNLOADS} téléchargements simultanés.")
        with self.connect(write=True) as db:
            current = bool(db.execute("SELECT paused FROM settings WHERE id=1").fetchone()[0])
            if current and paused is False and self.draining(db):
                raise ValueError("La suspension de la file est encore en cours.")
            db.execute("UPDATE settings SET paused=coalesce(?,paused), batches=coalesce(?,batches) WHERE id=1",
                       (paused, batches))
            if downloads is not None:
                db.execute("""UPDATE download_settings
                              SET effective=min(?, CASE WHEN ? > ceiling THEN max(effective,?) ELSE effective END),
                                  ceiling=? WHERE id=1""",
                           (downloads, downloads, DEFAULT_DOWNLOADS, downloads))
            return paused is not None and paused != current

    def enqueue(self, targets, *, option=None, journal=None, request=None, artist_routes=None, manual=True, db=None):
        if db is None:
            with self.connect(write=True) as transaction:
                return self.enqueue(targets, option=option, journal=journal, request=request,
                                    artist_routes=artist_routes, manual=manual, db=transaction)
        unique = {}
        for title, url in targets:
            if local_url(url):
                # Reject private edition links before persisting the selection.
                local_selection(url)
            unique.setdefault(import_key(url), (title, url))
        if not unique:
            raise ValueError("Aucun album à importer.")
        keys = set(unique) if option is None else set()
        current = db.execute("SELECT id, option, keys FROM jobs WHERE state IN ('queued', 'running')")
        identity = next((row["id"] for row in current
                         if (option is not None and row["option"] == option) or
                         (keys and keys <= set(map(tuple, json.loads(row["keys"]))))), None)
        if identity is None:
            identity = uuid4().hex
            db.execute("""INSERT INTO jobs (id,state,option,targets,keys,message,journal,manual)
                          VALUES (?, 'queued', ?, ?, ?, ?, ?, ?)""",
                       (identity, option, json.dumps(list(unique.values())), json.dumps(sorted(keys)),
                        "En attente…", journal, int(manual)))
        elif manual:
            db.execute("UPDATE jobs SET manual=1 WHERE id=? AND manual=0", (identity,))
        if request is not None:
            request["task_id"] = identity
            self.save_request(request, db=db)
        if artist_routes:
            targets_in_job = {url for _, url in json.loads(db.execute(
                "SELECT targets FROM jobs WHERE id=?", (identity,)).fetchone()[0])}
            for url, (name, artist_id, album_id) in artist_routes.items():
                if (url not in targets_in_job or not name.strip() or len(name) > 180
                        or not re.fullmatch(r"UC[A-Za-z0-9_-]{22}", artist_id)
                        or not re.fullmatch(r"MPRE[A-Za-z0-9_-]{5,120}", album_id)
                        or url != f"https://music.youtube.com/browse/{album_id}"):
                    continue
                # A running import already owns its routing decision.
                db.execute("""INSERT OR IGNORE INTO artist_routes
                              SELECT id,?,?,?,? FROM jobs WHERE id=? AND state='queued'""",
                           (url, name, artist_id, album_id, identity))
        return identity

    def routes(self, identity):
        with self.connect() as db:
            return {url: (artist, artist_id, album_id) for url, artist, artist_id, album_id in db.execute(
                "SELECT url,artist,artist_id,album_id FROM artist_routes WHERE job=?", (identity,))}

    def enqueue_maintenance(self, receipt, title, url):
        # Deduplication against desktop/mobile uses the existing queue. A
        # committed receipt also survives completion, cancellation and restart.
        with self.connect(write=True) as db:
            row = db.execute("SELECT job FROM maintenance_receipts WHERE id=?", (receipt,)).fetchone()
            if row:
                return row[0]
            if db.execute("SELECT paused FROM settings WHERE id=1").fetchone()[0]:
                return None
            identity = self.enqueue([(title, url)], manual=False, db=db)
            db.execute("INSERT INTO maintenance_receipts VALUES(?,?)", (receipt, identity))
            return identity

    @staticmethod
    def decode(row):
        return {**row, "targets": json.loads(row["targets"])}

    def job(self, identity):
        with self.connect() as db:
            row = db.execute("SELECT * FROM jobs WHERE id=?", (identity,)).fetchone()
            return self.decode(row) if row else None

    def rows(self, *, include_hidden_refresh=False):
        with self.connect() as db:
            predicate = f"({CURRENT}) OR refresh>0" if include_hidden_refresh else CURRENT
            rows = db.execute(f"SELECT *, {VISIBLE} AS visible FROM jobs WHERE {predicate} ORDER BY seq")
            return [self.decode(row) for row in rows]

    def transfer_settings(self, identity):
        return read_transfer_settings(self.database, identity)

    def history(self, before=None, limit=25):
        with self.connect() as db:
            rows = db.execute("""
                SELECT jobs.* FROM jobs JOIN import_history ON job=id
                WHERE state NOT IN ('queued','running') AND removed=0
                    AND (? IS NULL OR seq < ?) ORDER BY seq DESC LIMIT ?
            """, (before, before, limit))
            return [self.decode(row) for row in rows]

    def history_policy(self):
        with self.connect() as db:
            row = db.execute("SELECT days,revision FROM history_policy WHERE id=1").fetchone()
            return row["days"], row["revision"]

    def history_removed(self, identity, db):
        return db.execute("""SELECT 1 FROM import_history JOIN jobs ON id=job
                             WHERE job=? AND removed=1 AND state NOT IN ('queued','running')""",
                          (identity,)).fetchone() is not None

    def configure_history(self, days):
        if type(days) is not int or days not in HISTORY_DAYS:
            raise ValueError("Durée de conservation invalide.")
        with self.connect(write=True) as db:
            db.execute("UPDATE history_policy SET days=? WHERE id=1", (days,))
            return self.expire_history(db, days)

    def prune_history(self):
        if self.history_policy()[0] == 0:
            return 0
        with self.connect(write=True) as db:
            days = db.execute("SELECT days FROM history_policy WHERE id=1").fetchone()[0]
            return self.expire_history(db, days)

    def expire_history(self, db, days):
        if not days:
            return 0
        return self.remove_history(db, cutoff=time() - days * 86400)

    def delete_history(self, identities=None, *, successful=False):
        with self.connect(write=True) as db:
            return self.remove_history(db, identities=identities, successful=successful)

    @staticmethod
    def remove_history(db, *, identities=None, successful=False, cutoff=None):
        # Visibility is durable and independent of the lot and publication
        # receipts. The state predicate protects work still in the queue,
        # even if a client sends a stale selection.
        selection = None if identities is None else json.dumps(list(identities))
        count = db.execute("""UPDATE import_history SET removed=1
                              WHERE removed=0 AND (? IS NULL OR closed_at<=?)
                              AND (? IS NULL OR job IN (SELECT value FROM json_each(?)))
                              AND EXISTS (SELECT 1 FROM jobs WHERE jobs.id=import_history.job
                                          AND state NOT IN ('queued','running')
                                          AND (NOT ? OR state='done'))""",
                           (cutoff, cutoff, selection, selection, successful)).rowcount
        if count:
            db.execute("UPDATE history_policy SET revision=revision+1 WHERE id=1")
        return count

    def count(self, *, visible=False):
        where = f"WHERE {CURRENT}" if visible else ""
        with self.connect() as db:
            return {row[0]: row[1] for row in db.execute(
                f"SELECT state,count(*) FROM jobs {where} GROUP BY state")}

    def pending(self):
        with self.connect() as db:
            return bool(db.execute("""SELECT 1 FROM jobs WHERE option IS NULL AND
                                   (state='running' OR (state='queued' AND
                                   (SELECT paused FROM settings WHERE id=1)=0)) LIMIT 1""")
                        .fetchone())

    def enrichment_groups(self):
        with self.connect() as db:
            # Historical outcomes predate enrichment receipts. Count only
            # receipts written by the asynchronous pipeline.
            return [json.loads(value) for value, in db.execute("""
                SELECT json_extract(payload,'$.enrichment') FROM outcomes
                WHERE json_type(payload,'$.enrichment')='object'
                AND json_extract(payload,'$.audio_complete')=1
            """)]

    def relocate_album_paths(self, moves):
        prefixes = {str(source) + "/": str(target) + "/" for source, target in moves}

        def track(value):
            return next((target + value[len(source):] for source, target in prefixes.items()
                         if isinstance(value, str) and value.startswith(source)), value)

        def outcome(value):
            changed = False
            if "tracks" in value:
                paths = [track(path) for path in value["tracks"]]
                changed = paths != value["tracks"]
                value["tracks"] = paths
            for record in value.get("provenance", []):
                if "path" in record:
                    path = track(record["path"])
                    changed |= path != record["path"]
                    record["path"] = path
            return changed

        with self.connect(write=True) as db:
            for job, url, saved in db.execute("SELECT job,url,payload FROM outcomes").fetchall():
                value = json.loads(saved)
                if outcome(value):
                    db.execute("UPDATE outcomes SET payload=? WHERE job=? AND url=?", (json.dumps(value), job, url))
            for identity, saved in db.execute("SELECT id,payload FROM requests").fetchall():
                value = json.loads(saved)
                changed = False
                for result in value.get("results", {}).values():
                    changed |= outcome(result)
                if changed:
                    db.execute("UPDATE requests SET payload=? WHERE id=?", (json.dumps(value), identity))

    def totals(self):
        with self.connect() as db:
            db.execute("BEGIN")
            albums, tracks = set(), set()
            settled = 0
            # Drive the join from current lots, using the partial index, so
            # polling the panel does not scan archived album payloads.
            for url, payload, state in db.execute(
                    f"""SELECT url,payload,state FROM jobs CROSS JOIN outcomes
                        WHERE ({CURRENT}) AND outcomes.job=jobs.id"""):
                outcome = json.loads(payload)
                status = outcome["status"]
                if state != "cancelled" and (status in COMPLETE or
                        state not in BUSY and status in ("failure", "partial")):
                    settled += 1
                if outcome["status"] in ("success", "present"):
                    albums.add(outcome.get("identity") or import_key(url))
                tracks.update(outcome.get("tracks", ()))
            planned = db.execute(f"""
                SELECT coalesce(sum(json_array_length(targets)),0)
                FROM jobs WHERE ({CURRENT})
                    AND option IS NULL AND state!='cancelled'
            """).fetchone()[0]
        return len(albums), len(tracks), settled, planned

    def outcomes(self, identity):
        with self.connect() as db:
            return {url: json.loads(payload) for url, payload in
                    db.execute("SELECT url,payload FROM outcomes WHERE job=?", (identity,))}

    def set_journal(self, identity, path):
        with self.connect() as db:
            db.execute("UPDATE jobs SET journal=? WHERE id=?", (str(path), identity))

    def enrichment_pending(self):
        with self.connect() as db:
            # The outcome owns retry until the separate Parole database has
            # committed the tasks. Read a small page, outside a write lock.
            return [(row["job"], row["url"], row["payload"]) for row in db.execute("""
                SELECT job,url,payload FROM outcomes WHERE json_extract(payload,'$.enrichment_pending')=1
                ORDER BY rowid LIMIT 16
            """)]

    def acknowledge_enrichment(self, job, url, payload, scheduled):
        with self.connect(write=True) as db:
            # A newer audio attempt owns later receipts for the same album.
            return db.execute("""UPDATE outcomes SET payload=json_remove(
                json_set(payload,'$.enrichment',json(?)),'$.enrichment_pending')
                WHERE job=? AND url=? AND payload=?""",
                (json.dumps(scheduled), job, url, payload)).rowcount == 1

    def album(self, identity, outcome):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO outcomes VALUES (?, ?, ?)",
                       (identity, outcome["url"], json.dumps(outcome)))

    def transition(self, identity, previous, state, message, *, refresh=False):
        with self.connect() as db:
            return db.execute("""
                UPDATE jobs SET state=?,message=?,refresh=CASE WHEN ? THEN attempt+1 ELSE refresh END
                WHERE id=? AND state=?
            """, (state, message, refresh, identity, previous)).rowcount == 1

    def claim(self, identity):
        with self.connect(write=True) as db:
            paused, capacity = db.execute("SELECT paused,batches FROM settings WHERE id=1").fetchone()
            active = db.execute("SELECT count(*) FROM jobs WHERE state='running'").fetchone()[0]
            if paused or active >= capacity:
                return False
            return db.execute("""
                UPDATE jobs SET state='running',message='Import en cours',attempt=attempt+1
                WHERE id=? AND state='queued'
            """, (identity,)).rowcount == 1

    def finish(self, identity, event, message, terminal=None):
        with self.connect(write=True) as db:
            if event == "suspended":
                # A suspended attempt stays in the same lot. Its outcome,
                # refresh generation and terminal failure record survive.
                db.execute("""UPDATE jobs SET state='queued',message=?
                              WHERE id=? AND state='running'""", (message, identity))
                return
            has_tracks = db.execute("""SELECT 1 FROM outcomes WHERE job=?
                                    AND json_array_length(json_extract(payload,'$.tracks'))>0 LIMIT 1""",
                                    (identity,)).fetchone()
            state = {"success": "done", "skip": "done", "cancelled": "cancelled",
                     "failure": "partial" if has_tracks else "failed"}[event]
            row = db.execute("""UPDATE jobs SET state=?,message=?,refresh=attempt+1
                                WHERE id=? AND state='running' RETURNING attempt""",
                             (state, message, identity)).fetchone()
            if row is not None and terminal is not None:
                db.execute("INSERT OR REPLACE INTO import_terminal VALUES(?,?,?)",
                           (identity, row[0], json.dumps(terminal, ensure_ascii=False)))

    def diagnosis_candidates(self, now, limit=20):
        with self.connect() as db:
            rows = db.execute("""
                SELECT j.*, t.value AS terminal, r.phase AS recovery_phase, r.signature AS signature,
                       coalesce(r.classic,0) AS classic, coalesce(r.remedial,0) AS remedial
                FROM jobs j LEFT JOIN import_terminal t ON j.id=t.job AND j.attempt=t.attempt
                     LEFT JOIN import_recovery r ON j.id=r.job
                WHERE j.option IS NULL AND j.refresh=0
                    AND NOT EXISTS (SELECT 1 FROM import_history WHERE job=j.id AND removed=1) AND (
                    (j.state IN ('failed','partial','review')
                     AND (r.attempt IS NULL OR j.attempt!=r.attempt
                          OR (r.phase IN ('retry_wait','codex_wait') AND r.due<=?)))
                    OR (j.state IN ('done','cancelled') AND r.phase NOT IN ('done','cancelled')))
                ORDER BY j.seq LIMIT ?
            """, (now, limit))
            return [self.decode(r) for r in rows]

    def diagnosis_outcomes(self, identity):
        # Stream failed outcomes independently of the size of the import lot.
        with self.connect() as db:
            cursor = db.execute("""SELECT payload FROM outcomes WHERE job=?
                                   AND json_extract(payload,'$.status') IN ('failure','partial') ORDER BY rowid""",
                                (identity,))
            for value, in cursor:
                yield json.loads(value)

    def recover_import(self, row, signature, phase, message, due=0., *, replacement=None):
        # The attempt generation guards against manual retry, integration
        # acknowledgement and worker completion racing an automatic decision.
        with self.connect(write=True) as db:
            if phase in ("classic", "verified") and db.execute(
                    "SELECT paused FROM settings WHERE id=1").fetchone()[0]:
                return False
            active = db.execute("SELECT state,attempt,refresh,targets,keys FROM jobs WHERE id=?",
                                (row["id"],)).fetchone()
            if (active is None or active["state"] != row["state"] or active["attempt"] != row["attempt"]
                    or active["refresh"] or self.history_removed(row["id"], db)):
                return False
            existing = db.execute("SELECT classic,remedial FROM import_recovery WHERE job=?", (row["id"],)).fetchone()
            classic, remedial = existing if existing else (0, 0)
            if phase == "classic" and classic >= 2 or phase == "verified" and remedial:
                return False
            if phase in ("classic", "verified"):
                if replacement:
                    old, new = replacement
                    if youtube_track_selection(old):
                        # A catalogue repair must not turn one selected track into a full album.
                        return False
                    targets = json.loads(active["targets"])
                    if not any(url == old for _, url in targets) or any(url == new for _, url in targets):
                        return False
                    targets = [(title, new if url == old else url) for title, url in targets]
                    keys = sorted({import_key(url) for _, url in targets})
                    db.execute("UPDATE jobs SET targets=?,keys=? WHERE id=?", (json.dumps(targets), json.dumps(keys), row["id"]))
                    prior = db.execute("SELECT payload FROM outcomes WHERE job=? AND url=?", (row["id"], old)).fetchone()
                    if prior is not None:
                        saved = json.loads(prior[0])
                        saved["url"] = new
                        db.execute("UPDATE outcomes SET url=?,payload=? WHERE job=? AND url=?",
                                   (new, json.dumps(saved), row["id"], old))
                db.execute("UPDATE jobs SET state='queued',message=? WHERE id=?", (message, row["id"]))
            elif phase == "review":
                db.execute("UPDATE jobs SET state='review',message=? WHERE id=?", (message, row["id"]))
            elif phase in ("retry_wait", "codex_wait"):
                db.execute("UPDATE jobs SET message=? WHERE id=?", (message, row["id"]))
            db.execute("INSERT OR REPLACE INTO import_recovery VALUES(?,?,?,?,?,?,?)",
                       (row["id"], row["attempt"], signature, phase, due,
                        classic + (phase == "classic"), remedial + (phase == "verified")))
            db.execute("INSERT INTO import_recovery_history(job,attempt,signature,phase,message) VALUES(?,?,?,?,?)",
                       (row["id"], row["attempt"], signature, phase, message))
            return True

    def reconsider_import(self, signature):
        with self.connect() as db:
            db.execute("""UPDATE import_recovery SET phase='codex_wait',due=0
                          WHERE signature=? AND phase IN ('codex_wait','review')""", (signature,))

    def refreshed(self, generations):
        # A refresh running in Strawberry may finish after a retry. Its
        # acknowledgement must apply only to the results that it refreshed.
        with self.connect() as db:
            db.executemany("UPDATE jobs SET refresh=0 WHERE id=? AND refresh=?", generations)

    def integration_failed(self, identity, generation, missing_urls):
        # Keep the publication receipts for selective retry. A stale catalogue
        # refresh must never overwrite the result of a newer attempt.
        with self.connect(write=True) as db:
            if not db.execute("""
                UPDATE jobs SET state='partial',refresh=0,message='Indexation incomplète · relance disponible'
                WHERE id=? AND refresh=? AND state NOT IN ('queued','running','cancelled')
            """, (identity, generation)).rowcount:
                return
            for url in missing_urls:
                row = db.execute("SELECT payload FROM outcomes WHERE job=? AND url=?", (identity, url)).fetchone()
                if row:
                    outcome = json.loads(row[0])
                    outcome.update(status="partial", message="Pistes manquantes dans la bibliothèque")
                    outcome.setdefault("diagnostics", []).append(
                        dict(category="processing", stage="integration", detail="Pistes absentes du catalogue local."))
                    db.execute("UPDATE outcomes SET payload=? WHERE job=? AND url=?",
                               (json.dumps(outcome), identity, url))

    def requests(self):
        with self.connect() as db:
            return [json.loads(row[0]) for row in db.execute("SELECT payload FROM requests ORDER BY rowid")]

    def save_request(self, request, *, db=None):
        if db is None:
            with self.connect() as connection:
                return self.save_request(request, db=connection)
        db.execute("INSERT INTO requests VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
                   (request["id"], json.dumps(request)))
