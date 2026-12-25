"""Raccord durable entre une publication audio et la maintenance Parole."""
import json
from pathlib import Path

from _musique_oz import grouped_path
from _parole_index import encoded_key, path_rows, revision

LYRICS = "import_lyrics"
COVER = "import_cover"
KINDS = (LYRICS, COVER)
BATCH_SIZE = 16


def schedule(index, tracks):
    paths = sorted({str(path) for path in tracks})
    albums = sorted({str(Path(path).parent) for path in paths})
    subjects = {kind: [] for kind in KINDS}
    if not paths:
        return subjects
    versions = {}
    for value in paths:
        try:
            versions[value] = revision(Path(value).lstat())
        except FileNotFoundError:
            continue
    with index.db() as db:
        db.execute("BEGIN IMMEDIATE")
        # Replay only a missing delivery. An indexed version or an existing
        # event already has an owner, including a retry under backoff.
        missing = []
        for offset in range(0, len(paths), 128):
            batch = paths[offset:offset + 128]
            known = path_rows(db, batch)
            marks = ",".join("?" for _ in batch)
            queued = {row[0] for row in db.execute(f"SELECT path FROM index_events WHERE path IN ({marks})", batch)}
            missing.extend(path for path in batch if path in versions and path not in queued
                           and (path not in known or known[path]["token"] != versions[path]))
        index.notify(missing, db=db)
        for kind, values, size in ((LYRICS, paths, BATCH_SIZE), (COVER, albums, 1)):
            for offset in range(0, len(values), size):
                batch = values[offset:offset + size]
                subject = encoded_key(kind, batch)
                index.enqueue(kind, subject, subject, 15, {"paths": batch}, db=db)
                subjects[kind].append(subject)
    return subjects


def paths_for(index, kind, subject):
    with index.db() as db:
        row = db.execute("SELECT payload FROM tasks WHERE kind=? AND subject=? AND state='running'",
                         (kind, subject)).fetchone()
    if row is None:
        return []
    values = json.loads(row["payload"])["paths"]
    if len(values) > (BATCH_SIZE if kind == LYRICS else 1):
        raise ValueError("Lot d’enrichissement trop volumineux.")
    return [path for value in values
            if (path := grouped_path(index.root, Path(value), database=index.path)).is_relative_to(index.root)
            and path != index.root and path.resolve() == path
            and (path.is_file() if kind == LYRICS else path.is_dir())]
