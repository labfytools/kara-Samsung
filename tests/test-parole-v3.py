#!/usr/bin/python3 -B
"""Fixtures locales, sans lecture ni capture audio et sans compte réseau réel."""
from hashlib import sha256
from pathlib import Path
from contextlib import closing
import importlib.machinery
import importlib.util
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
from time import monotonic, sleep, time
from threading import Event
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "bin"))

from _kara_audio_identity import pcm_digest
from _kara_files import lrc_token
from _parole_catalogue import check_album, check_discography, check_recording, compare
from _parole_codex import authenticate, daily_slot, validate
from _parole_index import SIDECAR, Index, inventory, encoded_key, reference_proof, revision
from _parole_maintenance import Journal, Maintenance
from _parole_process import Interrupted, run
from _parole_sources import (LRCLIB_DAILY_REQUESTS, LyricsEndpoint, discover, external_ips,
                             public_url, seed, controls, validate_endpoint)
from _parole_work import lyrics_engine, save_correction

ARTIST = "aaaaaaaa-0000-0000-0000-000000000001"
RELEASE = "aaaaaaaa-0000-0000-0000-000000000002"
GROUP = "aaaaaaaa-0000-0000-0000-000000000003"
OTHER = "aaaaaaaa-0000-0000-0000-000000000004"


class Fixture(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.base = Path(self.temp.name)
        self.root = self.base / "music"
        self.root.mkdir()
        self.index = Index(self.root, self.base / "state")

    def audio(self, name="01 Chanson.flac", *, title="Chanson", lyrics=""):
        path = self.root / "Groupe" / "Album" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                        "-t", "5", "-metadata", f"title={title}", "-metadata", "artist=Groupe, Invité",
                        "-metadata", "album_artist=Groupe", "-metadata", "album=Album",
                        "-metadata", "track=1", "-metadata", f"lyrics={lyrics}", str(path)], check=True)
        return path

    def scan(self, **kwargs):
        return inventory(self.index, kwargs.pop("db", None), lambda *_: ("", "absent", {}),
                         lambda: False, lambda *_: None, **kwargs)

    def songs(self):
        with self.index.db() as db:
            return db.execute("SELECT * FROM songs ORDER BY path").fetchall()


class InventoryTests(Fixture):
    def test_regular_network_batch_leaves_a_slot_for_the_word_lrc_audit(self):
        from _parole_maintenance import NETWORK_TURN
        from _parole_word_upgrade import KIND

        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        owner.network_batch = Mock()
        owner.network_width = 4
        owner.network_cursor = NETWORK_TURN.index("discography") - 1
        for position in range(4):
            self.index.enqueue("lrc", f"regular-{position}", "fixture")
            self.index.enqueue(KIND, f"word-{position}", "fixture")
        settings = self.index.settings()
        self.assertTrue(owner.tick_network(settings, time(), ("lrc", KIND)))
        tasks = owner.network_batch.call_args.args[0]
        self.assertEqual([task["kind"] for task in tasks], ["lrc", KIND, "lrc", "lrc"])

    def test_word_lrc_audit_is_idempotent_and_keeps_the_exact_original(self):
        from _parole_index import sidecar_token
        from _parole_word_upgrade import KIND, queue_library, variant, verify_track

        track = self.audio()
        self.audio("02.flac", title="Sans paroles")
        original = track.with_suffix(".lrc")
        original.write_bytes(b"[00:01.00]Premier mot\r\n")
        self.scan()
        self.assertEqual(queue_library(self.index, preview=True),
                         {"total": 2, "missing": 1, "lines": 1, "eligible": 1})
        self.assertIsNone(self.index.claim((KIND,), time()))
        self.assertEqual(queue_library(self.index)["queued"], 1)
        self.assertEqual(queue_library(self.index)["queued"], 0)
        task = self.index.claim((KIND,), time())
        seed(self.index)
        with self.index.db() as db:
            db.execute("UPDATE sources SET state='disabled' WHERE id NOT IN ('LRCLIB','NetEase')")
        engine = lyrics_engine()
        record = dict(trackName="Chanson", artistName="Groupe, Invité", albumName="Album",
                      duration=5, syncedLyrics="[00:01.00]Premier mot")
        native = "\ufeff[00:01.000]<00:01.000>Premier <00:01.804>mot\r\n"
        with patch.object(engine.LrcLib, "get", return_value=record), patch.object(
            engine.NetEase, "find", return_value=native
        ):
            result = verify_track(self.index, task["subject"], engine)
        self.assertEqual(result, {"state": "found", "source": "NetEase"})
        with closing(Maintenance(self.root, None, state=self.base / "state")) as owner:
            self.index.finish(task, *owner.network_result(task, result))
            owner.network_result(task, {"state": "present"})
            self.assertEqual(owner.lrc_session_summary(), (1, ("NetEase",)))
        fresh = Index(self.root, self.base / "state")
        self.assertEqual(variant(fresh, track, sidecar_token(original)), native)
        self.assertEqual(original.read_bytes(), b"[00:01.00]Premier mot\r\n")
        self.assertEqual(queue_library(fresh)["queued"], 0)
        original.write_text("[00:01.20]Premier mot")
        self.assertIsNone(variant(fresh, track, sidecar_token(original)))
        self.assertEqual(queue_library(fresh)["queued"], 1)

    def test_incremental_lexicon_updates_only_the_changed_version_and_recovers_claim(self):
        from _kara_files import file_token
        from _parole_lexicon import incremental_records, make_record, refresh_one

        first = self.audio("01.flac")
        other = self.audio("02.flac", title="Autre", lyrics="Refrain conservé ailleurs")
        first.with_suffix(".lrc").write_text("[00:01.00]Refrain du fournisseur\n")

        def deliver():
            _, events = self.index.events(time() + 2)
            self.scan(events=events)

        def drain():
            while refresh_one(self.index, time(), lambda: False):
                pass

        self.index.notify([first, other])
        proof = reference_proof(first, ".lrc", file_token(first), "LRCLIB", external=True)
        self.index.notify([first], SIDECAR, proofs={str(first): proof})
        deliver()
        by_path = {Path(row["path"]): row for row in self.songs()}
        first_id, other_id = by_path[first]["id"], by_path[other]["id"]
        claimed = self.index.claim(("lexicon",), time())
        self.assertIsNotNone(claimed)
        self.index = Index(self.root, self.base / "state")
        self.index.recover()
        drain()
        by_id = {record["song"]: record for record in incremental_records(self.index)}
        self.assertEqual(by_id[first_id]["source"], "LRCLIB")
        self.assertEqual(set(by_id), {first_id, other_id})
        with self.index.db() as db:
            unchanged = tuple(db.execute("SELECT * FROM reviews WHERE kind='lexicon' AND subject=?", (other_id,)).fetchone())

        save_correction(self.index, first_id, ".txt", None, "Premier texte validé")

        def supersede(*args):
            save_correction(self.index, first_id, ".txt", lrc_token(first.with_suffix(".txt")), "Correction nouvelle")
            return make_record(*args)

        with patch("_parole_lexicon.make_record", side_effect=supersede):
            self.assertTrue(refresh_one(self.index, time(), lambda: False))
        self.assertEqual([record["song"] for record in incremental_records(self.index)], [other_id])
        deliver()
        drain()
        by_id = {record["song"]: record for record in incremental_records(self.index)}
        self.assertIn("nouvelle", by_id[first_id]["forms"])
        first.with_suffix(".txt").write_text("Texte jamais approuvé")
        first.with_suffix(".lrc").write_text("[00:02.00]Minutage jamais approuvé\n")
        self.index.notify([first], SIDECAR)
        deliver()
        drain()
        self.assertEqual([record["song"] for record in incremental_records(self.index)], [other_id])
        with self.index.db() as db:
            self.assertEqual(tuple(db.execute("SELECT * FROM reviews WHERE kind='lexicon' AND subject=?",
                                              (other_id,)).fetchone()), unchanged)

    def test_import_prefers_verified_lrc_and_writes_plain_only_as_fallback(self):
        from threading import Lock

        path = self.audio()
        engine = lyrics_engine()
        plain = "Un refrain assez long pour la vérification"
        published, requested = [], []

        def lookup(*_signature, synced, **_options):
            requested.append(synced)
            return ("[00:01.00]Le refrain", "fixture") if synced else (plain, "fixture")

        client = SimpleNamespace(new_track=lambda: None, start_form=lambda: None, find=lookup)
        args = (path, client, self.index, self.index.settings(), set(), (Lock(),), lambda *_: None, None)
        result = engine.process_import_track(*args, notify=lambda *event: published.append(event))
        self.assertEqual(result, ("found", "found"))
        self.assertEqual(requested, [True])
        self.assertEqual(len(published), 1)
        self.assertFalse(path.with_suffix(".txt").exists())
        path.with_suffix(".lrc").unlink()
        original = path.read_bytes()

        def simple(*_signature, synced, **_options):
            requested.append(synced)
            return (None, None) if synced else (plain, "fixture")

        client.find = simple
        self.assertEqual(engine.process_import_track(*args, notify=lambda *_: None), ("found", "missing"))
        self.assertEqual(requested, [True, True, False])
        self.assertEqual(path.with_suffix(".txt").read_text().strip(), plain)
        self.assertEqual(path.read_bytes(), original)

    def test_artist_search_adopts_existing_batch_and_cancels_only_its_own(self):
        from _parole_import_enrichment import LYRICS, cancel_artist, queue_artist, schedule

        imported = self.audio()
        unindexed = self.audio("02 Autre.flac", title="Autre")
        importer = schedule(self.index, [imported])[LYRICS][0]
        result = queue_artist(self.index, "Groupe", "request")
        self.assertEqual(set(result), {str(imported), str(unindexed)})
        self.assertEqual(result[str(imported)], importer)
        self.assertEqual(cancel_artist(self.index, "request"), [result[str(unindexed)]])
        with self.index.db() as db:
            statuses = dict(db.execute("SELECT subject,state FROM tasks WHERE kind=?", (LYRICS,)))
        self.assertEqual(statuses, {importer: "queued", result[str(unindexed)]: "excluded"})
        self.assertIsNone(self.index.claim((LYRICS,), time() + 1, manual_only=True))
        self.assertEqual(schedule(self.index, [unindexed])[LYRICS], [result[str(unindexed)]])
        with self.index.db() as db:
            self.assertEqual(db.execute("SELECT state FROM tasks WHERE subject=?",
                                        (result[str(unindexed)],)).fetchone()[0], "queued")

    def test_deferred_album_delivery_replays_without_download(self):
        from _kara_import_queue import ImportQueue
        from _parole_import_enrichment import LYRICS

        audio = self.audio()
        queue = ImportQueue(self.base / "state", self.root)
        url = "https://example.invalid/album-fixture"
        identity = queue.enqueue([("Fixture", url)])
        queue.album(identity, {"url": url, "status": "success", "audio_complete": True,
                               "tracks": [str(audio)], "enrichment_pending": True})
        owner = Maintenance(self.root, None, state=self.base / "state", import_queue=queue)
        self.addCleanup(owner.close)
        owner.retry_enrichment_delivery()
        receipt = queue.outcomes(identity)[url]
        self.assertTrue(receipt["audio_complete"])
        self.assertNotIn("enrichment_pending", receipt)
        subject, = receipt["enrichment"][LYRICS]
        with self.index.db() as db:
            self.assertEqual(db.execute("SELECT state FROM tasks WHERE kind=? AND subject=?",
                                        (LYRICS, subject)).fetchone()[0], "queued")

    def test_album_replays_a_settled_track_only_for_a_new_audio_revision(self):
        from _parole_import_enrichment import COVER, LYRICS, schedule

        first = self.audio()
        second = self.audio("02 Autre.flac", title="Autre")
        early = schedule(self.index, [first], lyrics_only=True)
        self.assertEqual(early[COVER], [])
        subject, = early[LYRICS]
        old = self.index.claim((LYRICS,), time())
        self.assertEqual(old["subject"], subject)
        self.index.finish(old, "review")

        first.unlink()
        self.assertEqual(self.audio(), first)
        album = schedule(self.index, [first, second])
        self.assertEqual(len(album[COVER]), 1)
        replacement = self.index.claim((LYRICS,), time())
        self.assertEqual(album[LYRICS], [replacement["subject"]])
        self.assertNotEqual(replacement["subject"], subject)
        self.assertEqual(json.loads(replacement["payload"])["paths"], sorted(map(str, (first, second))))

    def test_manual_lrc_file_preserves_utf8_bytes_and_existing_sidecar(self):
        from _parole_work import import_local_lrc

        audio = self.audio()
        original_audio = audio.read_bytes()
        self.scan()
        song, = self.songs()
        source = self.base / "Téléchargé.LRC"
        target = audio.with_suffix(".lrc")
        source.write_text("[00:40.00]Hors durée\n")
        with self.assertRaisesRegex(ValueError, "Minutage LRC invalide"):
            import_local_lrc(self.index, song["id"], source, expected_audio=song["token"])
        self.assertFalse(target.exists())
        raw = b"\xef\xbb\xbf[ar:Fixture]\r\n[00:01.00]<00:01.00>Bonjour\r\n"
        source.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "morceau a changé"):
            import_local_lrc(self.index, song["id"], source, expected_audio="autre version")
        import_local_lrc(self.index, song["id"], source, expected_audio=song["token"])
        self.assertEqual(target.read_bytes(), raw)
        self.assertEqual(audio.read_bytes(), original_audio)
        _, events = self.index.events(time() + 2)
        self.scan(events=events)
        fresh = self.index.song(song["id"])
        self.assertEqual(fresh["lrc"], "local")
        self.assertEqual(json.loads(fresh["info"])["lrc_provider"], "Import manuel")

        source.write_text("[00:01.00]Autre fichier\n")
        with self.assertRaisesRegex(ValueError, "existe déjà"):
            import_local_lrc(self.index, song["id"], source, expected_audio=fresh["token"])
        self.assertEqual(target.read_bytes(), raw)

    def test_manual_correction_in_lexicon_is_bound_to_sidecar_and_audio(self):
        from _parole_lexicon import records

        path = self.audio()
        self.scan()
        song, = self.songs()
        with self.assertRaisesRegex(ValueError, "l’ouverture"):
            save_correction(self.index, song["id"], ".txt", None, "J’suis chez Mélo",
                            expected_audio="old-version")
        save_correction(self.index, song["id"], ".txt", None, "J’suis chez Mélo", expected_audio=song["token"])
        self.scan()
        record, = records(self.index.path, self.root)
        self.assertEqual(record["source"], "Correction manuelle validée")
        self.assertIn("J’suis", record["forms"])
        path.with_suffix(".txt").write_text("Mots jamais validés")
        self.scan()
        self.assertEqual(list(records(self.index.path, self.root)), [])

    def test_validation_receipts_preserve_the_origin_of_each_format(self):
        self.audio()
        self.scan()
        song, = self.songs()
        save_correction(self.index, song["id"], ".txt", None, "Texte saisi manuellement")
        save_correction(self.index, song["id"], ".lrc", None, "[00:01.000]Brouillon corrigé", draft=True)
        with self.index.db() as db:
            rows = db.execute("""SELECT substr(subject,-4),json_extract(value,'$.source') FROM reviews
                                WHERE kind='transcription_validation' AND state='validated'""")
            self.assertEqual(dict(rows), {".txt": "Correction manuelle", ".lrc": "Turbo, validé manuellement"})

    def test_lexicon_excludes_held_out_content_and_generated_lrc(self):
        from _parole_lexicon import records, select_prompt

        paths = [self.audio(f"{title}.flac", title=title) for title in ("test", "duplicate", "generated", "training")]
        for path, text in zip(paths, ("Texte témoin", "Texte témoin!", "Copie Turbo", "Wèche, j'suis chez Mélo.")):
            path.with_suffix(".lrc").write_text(f"[00:01.00]{text}\n")
        self.scan()
        group = {Path(row["path"]).stem: row for row in self.songs()}
        self.index.update(group["generated"]["id"], lrc="généré")
        corpus = list(records(self.index.path, self.root, exclude=(group["test"]["id"],)))
        self.assertEqual([row["song"] for row in corpus], [group["training"]["id"]])
        self.assertIn("j'suis", corpus[0]["forms"])
        self.assertIn("Mélo", select_prompt(corpus, artist="Groupe"))

    def test_incremental_rename_and_disappearance(self):
        path = self.audio()
        path.with_suffix(".lrc").write_text("[00:01.00]Tout commence ici\n[00:02.00]Et continue là\n")
        self.assertEqual(self.scan()["changed"], 1)
        row = self.songs()[0]
        self.assertEqual((row["artist"], row["owner"], row["lrc"], row["track"]),
                         ("Groupe, Invité", "Groupe", "local", 1))
        self.assertEqual(self.scan(reader=lambda _: self.fail("probe sur fichier inchangé"))["changed"], 0)
        moved = path.with_name("Renommée.flac")
        path.rename(moved)
        path.with_suffix(".lrc").rename(moved.with_suffix(".lrc"))
        self.scan()
        self.assertEqual((self.songs()[0]["id"], self.songs()[0]["previous"]), (row["id"], str(path)))
        moved.unlink()
        self.scan(limit=1)
        self.assertEqual(len(self.songs()), 1)
        self.assertEqual(self.scan()["missing"], 1)

    def test_reconciliation_reuses_sidecars_and_writes_only_changes(self):
        path = self.audio()
        path.with_suffix(".txt").write_text("Texte local")
        path.with_suffix(".lrc").write_text("[00:01.00]Texte local\n")
        self.scan()
        with patch("_parole_index.sidecar", side_effect=AssertionError("relecture du fichier associé")):
            result = self.scan(reader=lambda _: self.fail("relecture des tags"))
        self.assertEqual((result["unchanged"], result["transactions"]), (1, 0))
        path.with_suffix(".lrc").write_text("[00:12.00]Repère hors durée\n")
        result = self.scan(reader=lambda _: self.fail("relecture des tags"))
        self.assertEqual(result["phase_calls"]["sidecar_read"], 1)
        row, = self.songs()
        self.assertEqual((row["lyrics"], row["lrc"]), ("fichier texte", "à vérifier"))

    def test_reconciliation_refuses_an_unmounted_replacement_root(self):
        self.audio()
        self.scan()
        parked = self.root.with_name("parked")
        self.root.rename(parked)
        self.root.mkdir()
        with self.assertRaisesRegex(OSError, "Stockage"):
            self.scan()
        self.assertEqual(len(self.songs()), 1)
        self.root.rmdir()
        parked.rename(self.root)
        self.assertEqual(self.scan()["unchanged"], 1)

    def test_read_only_strawberry_and_lrc_correction(self):
        song = self.audio()
        db = self.base / "collection.db"
        st = song.stat()
        with closing(sqlite3.connect(db)) as source, source:
            source.execute("CREATE TABLE songs (url,title,artist,album,albumartist,lyrics,mtime,filesize,length,unavailable)")
            source.execute("INSERT INTO songs VALUES(?,?,?,?,?,?,?,?,?,0)",
                           (song.as_uri(), "Chanson", "Groupe, Invité", "Album", "Groupe",
                            "Tout commence ici", int(st.st_mtime), st.st_size, 5_000_000_000))
        before = sha256(db.read_bytes()).digest()
        self.scan(db=db)
        row = self.songs()[0]
        self.assertEqual(row["lyrics"], "Strawberry")
        self.assertEqual(json.loads(row["info"])["plain"], "Tout commence ici")
        self.assertEqual(sha256(db.read_bytes()).digest(), before)
        self.index.notify([song], now=1)
        _, events = self.index.events(2)
        replay = self.scan(db=db, events=events, reader=lambda _: self.fail("relecture du catalogue inchangé"))
        self.assertEqual((replay["changed"], replay["unchanged"], replay["delivered"]), (0, 1, 1))
        self.assertEqual(dict(self.songs()[0]), dict(row))
        with closing(sqlite3.connect(db)) as source, source:
            source.execute("ALTER TABLE songs ADD COLUMN genre")
            source.execute("UPDATE songs SET genre='Rap français'")
        self.scan(db=db)
        self.assertEqual(json.loads(self.songs()[0]["info"])["tags"]["genre"], "Rap français")
        save_correction(self.index, row["id"], ".lrc", None, "[00:01.000]Tout commence ici")
        version = lrc_token(song.with_suffix(".lrc"))
        with self.assertRaises(ValueError):
            save_correction(self.index, row["id"], ".lrc", None, "[00:01.500]Correction")
        save_correction(self.index, row["id"], ".lrc", version, "[00:01.500]Correction")
        backups = list((self.index.folder / "corrections" / row["id"]).glob("*.lrc"))
        self.assertEqual(len(backups), 1)
        self.assertIn("Tout commence", backups[0].read_text())

    def test_manual_group_only_applies_to_album(self):
        folder = self.base / "state/kara/music-tidy-backups/snapshot"
        folder.mkdir(parents=True)
        (folder / "manifest.json").write_text(json.dumps({"status": "complete", "files": [
            {"source": "Groupe, Invité/Album/Chanson.flac", "destination": "Groupe/Album/Chanson.flac",
             "changes": {"albumartist": "Groupe"}},
            {"source": "../Album/x.flac", "destination": "Groupe/Album/x.flac", "changes": {"albumartist": "Groupe"}}]}))
        self.assertEqual(self.index.associations(self.base / "state"), 1)
        with self.index.db() as db:
            row, = db.execute("SELECT * FROM associations").fetchall()
            self.assertEqual(tuple(row)[:3], ("Groupe, Invité", "Album", "Groupe"))

    def test_pcm_identity_survives_tag_edit_but_changes_for_real_pcm_change(self):
        path = self.audio()
        other = path.with_name("Retag.flac")
        changed = path.with_name("Décalé.flac")
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-c:a", "copy",
                        "-metadata", "album_artist=Autre", str(other)], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-t", "3", str(changed)], check=True)
        self.assertEqual(pcm_digest(path), pcm_digest(other))
        self.assertNotEqual(pcm_digest(path), pcm_digest(changed))


class QueueTests(Fixture):
    def test_manual_lrc_request_prioritizes_only_one_durable_task(self):
        from _parole_index import track_plan_revision

        self.audio()
        self.scan()
        song, = self.songs()
        identity = song["id"]
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        revision = track_plan_revision(song)
        owner.index.enqueue("lrc", identity, revision, priority=34)
        self.assertEqual(owner.queue_lrc_search(identity), "Recherche LRC mise en file")
        task = owner.index.claim(("lrc",), time(), high=True)
        self.assertEqual((task["subject"], task["revision"], task["attempts"]), (identity, revision, 1))
        self.assertEqual(owner.queue_lrc_search(identity), "Recherche LRC déjà en cours")
        owner.index.finish(task, "temporary", "quota", 600)
        self.assertIn("délai de reprise conservé", owner.queue_lrc_search(identity))
        with owner.index.db() as db:
            queued, = db.execute("SELECT * FROM tasks WHERE kind='lrc'").fetchall()
            self.assertEqual((queued["state"], queued["attempts"], queued["detail"]), ("temporary", 1, "quota"))
            self.assertGreater(queued["due"], time() + 590)
            db.execute("UPDATE tasks SET state='review' WHERE kind='lrc'")
        self.assertEqual(owner.queue_lrc_search(identity), "Recherche LRC mise en file")
        self.assertIsNotNone(owner.index.claim(("lrc",), time(), high=True))
        owner.index.exclude("artist", song["owner"])
        self.assertEqual(owner.queue_lrc_search(identity), "Artiste exclu de la maintenance")

    def test_manual_lrc_can_pass_waiting_import_without_overlapping_its_worker(self):
        path = self.audio()
        self.scan()
        song, = self.songs()
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        index = owner.index
        index.enqueue("import_lyrics", "batch", "fixture", payload={"paths": [str(path)]})
        batch = index.claim(("import_lyrics",), time())
        self.assertEqual(owner.queue_lrc_search(song["id"]), "Recherche LRC mise en file")
        self.assertIsNone(index.claim(("lrc",), time(), high=True))
        index.finish(batch, "suspended")
        task = index.claim(("lrc",), time(), high=True)
        self.assertEqual(task["subject"], song["id"])
        self.assertIsNone(index.claim(("import_lyrics",), time()))

    def test_lrc_activity_clears_when_worker_is_interrupted(self):
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        settings = owner.index.settings()
        task = {"kind": "lrc", "subject": "fixture"}
        owner.import_activity = (3, 2)
        self.assertEqual(owner.lrc_search_count(), 2)

        def interrupted(*args, **kwargs):
            self.assertEqual(owner.lrc_search_count(), 3)
            raise Interrupted

        with patch.object(owner, "output", side_effect=interrupted):
            for kind in ("lrc", "lrc_words"):
                with self.subTest(kind=kind), self.assertRaises(Interrupted):
                    owner.network_output({**task, "kind": kind}, settings)
                self.assertEqual(owner.lrc_search_count(), 2)

        def local(*args, **kwargs):
            self.assertEqual(owner.lrc_search_count(), 2)
            return 0, b'{"state":"local_miss"}'

        with patch.object(owner, "output", side_effect=local):
            owner.network_output(task, settings, local_reference_only=True)
        self.assertEqual(owner.lrc_search_count(), 2)

    def test_session_lrc_summary_counts_only_published_external_references(self):
        from _parole_import_enrichment import schedule
        from _parole_work import import_enrichment, lookup_song

        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        classic = self.audio("classique.flac", title="Classique")
        imported = self.audio("import.flac", title="Import", lyrics="Texte local")
        embedded = self.audio("intégré.flac", title="Intégré", lyrics="[00:01.00]Minutage local")
        self.scan()
        songs = {Path(song["path"]): song for song in self.songs()}
        engine = lyrics_engine()
        def find(client, title, *_args, synced, **_kwargs):
            self.assertTrue(synced)
            client.providers.update(("Genius", "LRCLIB", "Autre source"))
            return "[00:01.00]Paroles vérifiées", "LRCLIB" if title == "Classique" else "Autre source"

        owner.current_settings = owner.index.settings()
        self.assertEqual(owner.lrc_session_summary(), (0, ()))
        with patch("_parole_work.lyrics_engine", return_value=engine), patch.object(engine.LyricsSources, "find", find):
            identity = songs[classic]["id"]
            owner.index.enqueue("lrc", identity, "fixture")
            task = owner.index.claim(("lrc",), time())

            def lookup(_task, _settings, *, local_reference_only):
                return lookup_song(owner.index, identity, True, local_reference_only=local_reference_only)

            with patch.object(owner, "network_output", side_effect=lookup):
                owner.execute(task)
            self.assertEqual(owner.lrc_session_summary(), (1, ("LRCLIB",)))
            subject, = schedule(owner.index, [imported, embedded, classic])["import_lyrics"]
            task = owner.index.claim(("import_lyrics",), time())

            def output(_command, _timeout=None, *, observer, **_options):
                result = import_enrichment(owner.index, "import_lyrics", subject, observer)
                return 0, json.dumps(result).encode()

            with patch.object(owner, "output", side_effect=output):
                owner.enrich_import(task, None, lambda: False)
                owner.enrich_import(task, None, lambda: False)  # Existing files must not be credited on retry.
        self.assertTrue(all(path.with_suffix(".lrc").is_file() for path in (classic, imported, embedded)))
        self.assertEqual(owner.lrc_session_summary(), (2, ("Autre source", "LRCLIB")))
        with closing(Maintenance(self.root, None, state=self.base / "state")) as restarted:
            self.assertEqual(restarted.lrc_session_summary(), (0, ()))

    def test_manual_lrc_quota_uses_existing_night_lane_and_keeps_published_lrc(self):
        from _parole_import_enrichment import LRC_QUOTA_RETRY, defer_artist_lrc
        from _parole_index import track_plan_revision

        target = self.audio("01 À reprendre.flac")
        complete = self.audio("02 Présent.flac")
        complete.with_suffix(".lrc").write_text("[00:01.00]Déjà présent")
        self.scan()
        rows = {row["path"]: row for row in self.songs()}
        wanted = rows[str(target)]
        now = time()
        self.index.enqueue("lrc", wanted["id"], track_plan_revision(wanted), 35, now=now - 1)
        result = {"lrc": "limited", "audit": [
            {"provider": "LRCLIB", "outcome": "limited", "form": "lrc"},
            {"provider": "QQ Music", "outcome": "limited", "form": "lyrics"}]}
        available = [dict(id="LRCLIB", availability="limited", next_available=now + 90),
                     dict(id="QQ Music", availability="limited", next_available=now + 30)]
        with patch("_parole_sources.night_lrc_providers", return_value=available):
            self.assertEqual(defer_artist_lrc(self.index, {str(target): result, str(complete): result}, now=now),
                             {str(target): now + 90})
        with self.index.db() as db:
            task = db.execute("SELECT * FROM tasks WHERE kind='lrc'").fetchone()
        self.assertEqual((task["state"], task["detail"], task["priority"], task["due"]),
                         ("temporary", LRC_QUOTA_RETRY, 12, now + 90))
        self.assertEqual(task["revision"], track_plan_revision(wanted))
        self.assertIsNone(self.index.claim(("lrc",), now + 89, night_lrc=True))
        claimed = self.index.claim(("lrc",), now + 90, night_lrc=True)
        self.assertEqual(claimed["subject"], wanted["id"])
        with patch("_parole_sources.night_lrc_providers", return_value=available):
            self.assertFalse(defer_artist_lrc(self.index, {str(target): result}, now=now + 90))
        self.assertEqual(complete.with_suffix(".lrc").read_text(), "[00:01.00]Déjà présent")

    def test_classic_queue_ignores_legacy_global_quota_and_counts_external_publications(self):
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        index = owner.index
        index.enqueue("lyrics", "song", "fixture", now=10)
        self.assertTrue(index.reserve_daily("network", 1, now=10, gap=20))
        owner.execute = Mock()
        self.assertTrue(owner.tick_network(index.settings(), 11, ("lyrics",)))
        task = owner.execute.call_args.args[0]
        with patch("_parole_index.time", return_value=12):
            index.finish(task, "done", "found", network_found=True)
            index.finish(task, "done", "found", network_found=True)
        self.assertEqual(index.network_yield(now=120), {"lyrics": 1})
        self.assertEqual(index.network_yield(now=3660), {})

    def test_activity_intervals_and_night_count_only_settled_results(self):
        start = 1_800_000_000
        with patch("_parole_index.time", return_value=start):
            night = self.index.start_closed_report()
        for kind, source, stamp, state, activity in (
            ("lyrics", "external", start + 5, "done", ()),
            ("lrc", "local", start + 6, "done", ("local_lrc",)),
            ("lrc", "quota", start + 61, "temporary", ("quota",)),
        ):
            self.index.enqueue(kind, source, "revision", now=stamp)
            task = self.index.claim((kind,), stamp)
            with patch("_parole_index.time", return_value=stamp):
                for _ in range(2):
                    self.index.finish(task, state, delay=300, closed=(night, "completed"),
                                      network_found=source == "external", activity=activity)
        with patch("_parole_index.time", return_value=start + 62):
            for _ in range(2):
                self.index.record_validation("draft", ".txt", "audio", "same sidecar", draft=True)
        hour, day, drafts = self.index.activity_progress(now=start + 3660)
        self.assertEqual((hour["network_lyrics"], hour["local_lrc"], hour["quota"], hour["validated_lyrics"], drafts),
                         (0, 0, 1, 1, 0))
        self.assertEqual(day, {"network_lyrics": 1, "local_lrc": 1, "quota": 1, "validated_lyrics": 1})
        self.assertEqual(self.index.closed_progress()["activity"], {"network_lyrics": 1, "local_lrc": 1, "quota": 1})
        self.assertEqual(self.index.activity_progress(now=start + 25 * 3600), ({}, {}, 0))

    def test_network_batch_settles_fast_track_while_another_waits(self):
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        index = owner.index
        owner.current_settings = index.settings()
        for kind, subject in (("lrc", "same"), ("lyrics", "same"), ("lyrics", "fast")):
            index.enqueue(kind, subject, "fixture", now=5)
        fast_settled = Event()

        def output(task, settings, *, stop):
            if task["subject"] == "same" and not fast_settled.wait(2):
                raise TimeoutError("La sortie rapide n’a pas pu être traitée")
            return {"state": "found", "source": "LRCLIB"}

        def result(task, _value):
            if task["subject"] == "fast":
                fast_settled.set()
            return "done", "found", 0

        owner.network_output = output
        owner.network_result = result
        self.assertTrue(owner.tick_network(owner.current_settings, 6, ("lrc", "lyrics")))
        with index.db() as db:
            states = {(r["kind"], r["subject"]): r["state"] for r in db.execute("SELECT * FROM tasks")}
        self.assertEqual(states, {("lrc", "same"): "done", ("lyrics", "same"): "queued", ("lyrics", "fast"): "done"})
        self.assertEqual(owner.network_width, 3)
        self.assertFalse(owner.network_active)

    def test_manual_request_wakes_lane_and_only_yields_unrelated_automatic_search(self):
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        cover, lyrics = Event(), Event()
        owner.import_enrichment_active = {("import_lyrics", "album"): lyrics, ("import_cover", "album"): cover}
        owner.set_priority(True, kara=False)
        self.assertTrue(cover.is_set())
        self.assertFalse(lyrics.is_set())
        owner.prioritize_artist_lyrics({"album"})
        self.assertFalse(lyrics.is_set())
        owner.import_lyrics_automatic = False
        owner.prioritize_artist_lyrics({"artist"})
        self.assertFalse(lyrics.is_set())
        owner.import_lyrics_automatic = True
        owner.prioritize_artist_lyrics({"artist"})
        self.assertTrue(lyrics.is_set())
        self.assertTrue(owner.lyrics_wake.is_set())
        self.assertTrue(owner.import_lyrics_preempted)

    def test_selected_artist_goes_first_while_audio_imports_are_paused(self):
        from _kara_import_queue import ImportQueue
        from _parole_import_enrichment import COVER, LYRICS, queue_lyrics

        queue = ImportQueue(self.base / "state", self.root)
        queue.configure(paused=True)
        owner = Maintenance(self.root, None, state=self.base / "state", import_queue=queue)
        self.addCleanup(owner.close)
        index = owner.index
        now = time()
        for kind in ("lyrics", "lrc", "lrc_words", LYRICS, COVER):
            index.enqueue(kind, "automatic", "fixture", now=now - 2)
        with index.db() as db:
            db.execute("BEGIN IMMEDIATE")
            with patch("_parole_import_enrichment.time", return_value=now - 2):
                old = queue_lyrics(index, db, ["/older"], manual="previous")["/older"]
            with patch("_parole_import_enrichment.time", return_value=now - 1):
                selected = queue_lyrics(index, db, ["/selected"], manual="selected")["/selected"]
        now += 1
        automatic_lookup = ("lyrics", "lrc", "lrc_words")
        self.assertIsNone(index.claim(automatic_lookup, now))
        ran = []

        def enrich(task, lease, stop):
            ran.append(task["subject"])
            self.assertIsNone(lease)
            self.assertFalse(stop())
            self.assertEqual(queue.pause_state(), "paused")
            self.assertIsNone(index.claim(automatic_lookup, now))
            return "done", "fixture", 0

        owner.enrich_import = enrich
        with patch("_parole_maintenance.disk_usage", return_value=SimpleNamespace(free=50 * 1024**3)):
            self.assertTrue(owner.tick_import_enrichment(index.settings(), now))
            self.assertEqual(ran, [selected])
            self.assertIsNone(index.claim(automatic_lookup, now))
            self.assertTrue(owner.tick_import_enrichment(index.settings(), now))
            self.assertEqual(ran, [selected, old])
            self.assertFalse(owner.tick_import_enrichment(index.settings(), now))
            self.assertFalse(owner.tick_import_enrichment(index.settings(), now, COVER))
        with index.db() as db:
            states = {(row["kind"], row["subject"]): row["state"] for row in db.execute("SELECT * FROM tasks")}
        self.assertEqual(states[LYRICS, "automatic"], "queued")
        self.assertEqual(states[COVER, "automatic"], "queued")
        self.assertEqual(index.claim(automatic_lookup, now)["subject"], "automatic")

    def test_import_cover_settles_while_lyrics_worker_waits(self):
        owner = Maintenance(self.root, None, state=self.base / "state", background=True)
        owner.index.configure(startup=False, night_enabled=False)
        for kind in ("import_lyrics", "import_cover"):
            owner.index.enqueue(kind, "album", "fixture")
        text_started, release = Event(), Event()

        def enrich(task, _lease, stop):
            if task["kind"] == "import_lyrics":
                text_started.set()
                if not release.wait(6) or stop():
                    raise Interrupted
            return "done", "fixture", 0

        owner.enrich_import = enrich
        with patch("_parole_maintenance.disk_usage", return_value=SimpleNamespace(free=50 * 1024**3)):
            owner.start()
            try:
                self.assertTrue(text_started.wait(4))
                deadline = monotonic() + 4
                while True:
                    with owner.index.db() as db:
                        states = dict(db.execute("SELECT kind,state FROM tasks"))
                    if states["import_cover"] == "done":
                        break
                    self.assertLess(monotonic(), deadline, "La pochette attend la recherche de paroles")
                    sleep(.025)
                self.assertEqual(states["import_lyrics"], "running")
            finally:
                release.set()
                owner.close()
                owner.thread.join(5)
            self.assertFalse(owner.thread.is_alive())

    def test_automatic_codex_is_opt_in_and_manual_claims_remain_available(self):
        self.assertFalse(self.index.settings()["codex_auto"])
        self.index.enqueue("codex", "automatic", "rev", priority=10, now=5)
        self.index.enqueue("codex", "manual", "rev", priority=15, now=5, payload={"manual": True})
        self.assertEqual(self.index.claim(("codex",), 10, codex_auto=False)["subject"], "manual")
        self.assertIsNone(self.index.claim(("codex",), 10, codex_auto=False))
        self.assertEqual(self.index.claim(("codex",), 10, codex_auto=True)["subject"], "automatic")

    def test_resume_dedupe_cancel_and_budget(self):
        self.index.enqueue("lyrics", "song", "v1", now=100.)
        self.index.enqueue("lyrics", "song", "v1", now=101.)
        task = self.index.claim(("lyrics",), 102., bucket="network", limit=2)
        self.assertEqual(task["attempts"], 1)
        self.assertIsNone(self.index.claim(("lyrics",), 103.))
        self.index.recover()
        task = self.index.claim(("lyrics",), 104., bucket="network", limit=2)
        self.assertEqual(task["attempts"], 2)
        self.index.cancel("lyrics", "song")
        self.index.finish(task, "done")
        self.index.enqueue("lyrics", "song", "v1", now=105.)
        self.assertIsNone(self.index.claim(("lyrics",), 106.))
        self.index.enqueue("lyrics", "other", "v1", now=105.)
        self.assertIsNone(self.index.claim(("lyrics",), 106., bucket="network", limit=2))
        self.assertEqual(self.index.claim(("lyrics",), 100_000., bucket="network", limit=2)["subject"], "other")

    def test_journal_masks_credentials_even_in_catalogue_text(self):
        journal = Journal(self.index.folder)
        self.addCleanup(journal.close)
        journal.emit("CODEX", "Album https://example.org/secret-track token: NEVER_DISPLAY")
        journal.emit("DOWNLOAD", "Cookie: NEVER_PERSIST")
        self.assertNotIn("NEVER_", repr(journal.snapshot()))
        self.assertNotIn("secret-track", journal.path.read_text())
        self.assertNotIn("NEVER_", repr(journal.history()))

    def test_supervised_cancellation_and_timeout(self):
        stop_after = time() + .15
        with self.assertRaises(Interrupted):
            run([sys.executable, "-c", "import time; time.sleep(60)"],
                stop=lambda: time() >= stop_after, timeout=2)
        with self.assertRaises(TimeoutError):
            run([sys.executable, "-c", "import time; time.sleep(60)"], stop=lambda: False, timeout=.15)
        with self.assertRaises(ValueError):
            run([sys.executable, "-c", "print('x' * 10000)"], stop=lambda: False, timeout=3, maximum=100)


def official(first="Tout commence ici"):
    return {"id": RELEASE, "status": "Official", "title": "Album", "date": "2024-04-02",
            "artist-credit": [{"name": "Groupe", "artist": {"id": ARTIST}}],
            "release-group": {"id": GROUP},
            "media": [{"position": 1, "track-count": 1, "tracks": [{"position": 1, "title": first}]},
                      {"position": 2, "track-count": 1, "tracks": [{"position": 1, "title": "Final"}]}]}


class CatalogueTests(unittest.TestCase):
    first = dict(disc=1, track=1, title="Tout commence ici", owner="Groupe", album="Album",
                 artist_id=ARTIST, release_id=RELEASE, year=2024)
    second = dict(disc=2, track=1, title="Final")

    def test_real_position_and_multidisc(self):
        self.assertEqual(compare([self.first, self.second], official())[0], "complete")
        status, details = compare([self.first, self.first], official())
        self.assertEqual(status, "incomplete")
        self.assertEqual(details["missing"], [[2, 1, "Final"]])
        self.assertEqual(len(details["duplicates"]), 1)
        self.assertEqual(compare([{**self.first, "disc": 0}], official())[0], "ambiguous")

    def test_recording_requires_edition_duration_and_unambiguous_credit(self):
        expected = {"id": OTHER, "title": "Titre", "length": 45_100,
                    "artist-credit": [{"name": "Groupe", "artist": {"id": ARTIST}}],
                    "releases": [{"title": "Album", "id": RELEASE, "status": "Official"}]}
        tags = {"artist": "Groupe", "album": "Album"}
        def lookup(*_args, **_kwargs):
            return {"count": 1, "recordings": [expected]}
        state, found = check_recording(tags, "Titre", "Groupe", "Album", 45, lookup)
        self.assertEqual((state, found["recording_id"]), ("identified", OTHER))
        self.assertEqual(check_recording(tags, "Homonyme", "Groupe", "Album", 45, lookup)[0], "not_found")
        self.assertEqual(check_recording(tags, "Titre", "Groupe", "Album", 60, lookup)[0], "not_found")
        self.assertEqual(check_recording(tags, "Titre", "Groupe", "Deluxe", 45, lookup)[0], "not_found")

    def test_edition_verification_homonymous_discography(self):
        status, details = check_album([self.first], (), lambda path, **_: official())
        self.assertEqual((status, details["verified"]), ("incomplete", True))
        ambiguous = {**self.first, "release_id": ""}
        self.assertEqual(check_album([ambiguous], (), lambda p, **_: {"releases": [official()], "count": 1}
                                     if p == "release" else official())[0], "ambiguous")
        self.assertEqual(check_discography("", set(), set(), ["Album"])[0], "ambiguous")
        state, details = check_discography(ARTIST, {GROUP}, {"album"}, ["Album"], lambda p, **_: {
            "release-group-count": 4, "release-groups": [{"id": GROUP, "title": "Album", "primary-type": "Album"},
            {"id": OTHER, "title": "Absent", "primary-type": "Album", "first-release-date": "2020"},
            {"id": RELEASE, "title": "Live", "primary-type": "Album", "secondary-types": ["Live"], "first-release-date": "2020"},
            {"id": RELEASE, "title": "Collaboration", "primary-type": "Album", "first-release-date": "2022",
             "artist-credit": [{"artist": {"id": ARTIST}}, {"artist": {"id": OTHER}}]}]})
        self.assertEqual((state, [r["title"] for r in details["missing"]]), ("checked", ["Absent"]))


class SourceTests(Fixture):
    def test_lrclib_client_sends_registered_application_id(self):
        from contextlib import nullcontext
        from _parole_sources import LRCLIB_APP_ID

        client = lyrics_engine().LrcLib()
        response = Mock()
        response.headers.get_content_type.return_value = "application/json"
        response.read.return_value = b"[]"
        with patch("_parole_sources.request_slot", return_value=nullcontext()), patch.object(
                client.gate, "wait", return_value=True), patch.object(
                client.opener, "open", side_effect=lambda *_args, **_kw: nullcontext(response)) as transport:
            self.assertEqual(client.get("search", q="hello"), [])
        request = transport.call_args.args[0]
        self.assertEqual(request.full_url, "https://lrclib.net/api/search?q=hello")
        self.assertEqual(request.get_header("Lrclib-app-id"), LRCLIB_APP_ID)

    def test_source_transport_identifies_parole_only_to_lrclib(self):
        from contextlib import nullcontext
        from _parole_sources import LRCLIB_APP_ID, fetch

        connection = Mock()
        connection.getresponse.return_value.status = 404
        with patch("_parole_sources.request_slot", return_value=nullcontext()), patch(
                "_parole_sources.wait_service") as gate, patch(
                "_parole_sources.https_connection", return_value=nullcontext(connection)):
            self.assertIsNone(fetch("https://lrclib.net/api/search?q=hello", interval=0))
            gate.assert_called_once_with("lrclib.net", 1, max_wait=5)
            self.assertIsNone(fetch("https://lrclib.net.example.org/api/search?q=hello"))
        official, other = connection.request.call_args_list
        self.assertEqual(official.kwargs["headers"]["Lrclib-App-Id"], LRCLIB_APP_ID)
        self.assertNotIn("Lrclib-App-Id", other.kwargs["headers"])

    def test_access_denial_is_not_negative_cache_and_is_local_to_provider(self):
        from contextlib import nullcontext
        from urllib.error import HTTPError
        from _parole_import_metrics import snapshot
        from _parole_sources import recent_source

        seed(self.index)
        with self.index.db() as db:
            db.execute("UPDATE sources SET state='disabled' WHERE id NOT IN ('NetEase', 'QQ Music')")
        engine = lyrics_engine()
        clients = engine.LyricsSources()
        denied = HTTPError("https://music.163.com/", 403, "Forbidden", {"Retry-After": "380"}, None)
        song = ("Chanson", "Groupe", "Album", 30, "Groupe")
        # No real quota or HTTP call is needed to exercise the routing,
        # durable episode, fallback and negative-cache behavior together.
        with patch("_parole_sources.wait_service"), patch.object(
                engine, "resource_slot", side_effect=lambda *_args, **_kw: nullcontext()), patch.object(
                engine, "defer_service") as pause, patch.object(
                clients.netease.opener, "open", side_effect=denied) as transport, patch.object(
                clients.qqmusic, "find", return_value="Texte vérifié"):
            self.assertEqual(clients.find(*song, synced=False, strict=True, registry=self.index),
                             ("Texte vérifié", "QQ Music"))
            pause.assert_called_once_with("music.163.com", 380)
            self.assertEqual(snapshot(self.index)["NetEase"]["last_http"], 403)
            self.assertEqual(recent_source(self.index, "NetEase")["résultats"], {"error": 1})
            with self.index.db() as db:
                self.assertEqual(db.execute("SELECT count(*) FROM reviews WHERE kind='lyrics_query_v1'").fetchone()[0], 1)
            self.assertEqual(clients.find(*song, synced=False, strict=True, registry=self.index),
                             ("Texte vérifié", "QQ Music"))
            transport.assert_called_once()

    def test_lyrics_ovh_distinguishes_missing_text_and_denied_access(self):
        from urllib.error import HTTPError

        engine = lyrics_engine()
        client = engine.LyricsOvh()
        with patch.object(client.gate, "wait", return_value=True), patch.object(
                client.gate, "defer") as pause, patch.object(client.opener, "open") as transport:
            client.failure = None
            transport.side_effect = HTTPError("https://api.lyrics.ovh/", 404, "Not found", {}, None)
            self.assertIsNone(client.get("v1/Groupe/Chanson"))
            self.assertIsNone(client.failure)
            pause.assert_not_called()
            transport.side_effect = HTTPError("https://api.lyrics.ovh/", 451, "Denied", {}, None)
            self.assertIsNone(client.get("v1/Groupe/Chanson"))
            self.assertEqual(client.failure.reason, "unavailable")
            pause.assert_called_once_with("api.lyrics.ovh", 300, 451)

    def test_exact_pcm_reference_crosses_editions_without_network_or_retag(self):
        from _parole_local_reference import SOURCE, local_reference
        from _parole_index import LOCAL_REFERENCE_MISS, sidecar
        from _parole_work import lookup_song

        original = self.audio("album.flac")
        target = self.audio("anthologie.flac")
        # The two containers have independent editions and identical decoded PCM.
        anthology = target.parent.parent / "Anthologie"
        anthology.mkdir()
        target = target.rename(anthology / target.name)
        source = original.with_suffix(".lrc")
        source.write_text("[00:01.000]Chant contrôlé\n")
        self.scan()
        by_path = {Path(song["path"]): song for song in self.songs()}
        first, second = by_path[original], by_path[target]
        self.assertNotEqual(first["edition"], second["edition"])
        self.assertEqual(pcm_digest(original), pcm_digest(target))
        for song in by_path.values():
            self.index.update(song["id"], audio=pcm_digest(Path(song["path"])))
        before = target.read_bytes()
        self.assertIsNone(local_reference(self.index, self.index.song(second["id"]), synced=True))
        owner = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(owner.close)
        owner.output = Mock(wraps=owner.output)
        with self.index.db() as db:
            db.execute("""INSERT INTO daily_usage(bucket,day,used)
                          SELECT 'provider:'||id,date('now','localtime'),CASE WHEN id='LRCLIB' THEN ? ELSE 200 END FROM sources""",
                       (LRCLIB_DAILY_REQUESTS,))
        settings = owner.current_settings = self.index.settings()
        self.index.enqueue("lrc", second["id"], "fixture")
        kinds = owner.network_kinds(settings, time())
        self.assertNotIn("lrc", kinds)
        self.assertTrue(owner.tick_network(settings, time(), kinds))
        self.assertEqual(owner.output.call_args.args[0][-1], "--local-reference-only")
        with self.index.db() as db:
            self.assertEqual(tuple(db.execute("SELECT state,detail,attempts FROM tasks").fetchone()),
                             ("temporary", LOCAL_REFERENCE_MISS, 0))
        self.assertFalse(self.index.work_due(("lrc",), time(), local_reference=True))
        self.assertTrue(self.index.work_due(("lrc",), time()))
        self.assertFalse(target.with_suffix(".lrc").exists())

        self.index.review("transcription_validation", first["id"] + ".lrc", "validated",
                          {"audio": first["token"], "sidecar": sidecar(original, ".lrc")[0]})
        self.index.update(first["id"], checked=time())
        engine = lyrics_engine()
        with patch("_parole_work.lyrics_engine", return_value=engine), patch.object(
                engine.LyricsSources, "find", side_effect=AssertionError("requête superflue")):
            preview = lookup_song(self.index, second["id"], True, read_only=True)
            self.assertEqual((preview["source"], preview["lyrics"]), (SOURCE, source.read_text()))
            self.assertFalse(target.with_suffix(".lrc").exists())
            # Reuse plain text and exact timestamps in separate publications.
            self.assertEqual(lookup_song(self.index, second["id"], False)["source"], SOURCE)
        self.assertTrue(owner.tick_network(settings, time(), kinds))
        self.assertEqual(owner.output.call_args.args[0][-1], "--local-reference-only")
        with self.index.db() as db:
            self.assertEqual(tuple(db.execute("SELECT state,detail FROM tasks").fetchone()),
                             ("done", "référence PCM locale"))
        self.assertFalse(self.index.network_yield())
        self.assertEqual(target.with_suffix(".txt").read_text(), "Chant contrôlé\n")
        self.assertEqual(target.with_suffix(".lrc").read_bytes(), source.read_bytes())
        self.assertEqual(target.read_bytes(), before)
        source.write_text("[00:01.250]Correction plus récente\n")
        self.assertIsNone(local_reference(self.index, self.index.song(second["id"]), synced=True))

    def test_replaced_tags_cannot_inherit_the_previous_pcm_donors_provenance(self):
        from _parole_local_reference import local_reference

        source = self.audio("donneur.flac", lyrics="Texte approuvé")
        target = self.audio("destinataire.flac")
        self.scan()
        rows = {row["path"]: row for row in self.songs()}
        donor, recipient = rows[str(source)], rows[str(target)]
        pcm = pcm_digest(source)
        self.assertEqual(pcm, pcm_digest(target))
        previous = json.loads(donor["info"])
        self.index.update(donor["id"], info=json.dumps(previous | {"lyrics_provider": "LRCLIB"}), audio=pcm)
        self.index.update(recipient["id"], audio=pcm)
        reference = local_reference(self.index, self.index.song(recipient["id"]), synced=False)
        self.assertEqual(reference.text, "Texte approuvé")

        replacement = self.audio("remplacement.flac", lyrics="Autre texte non vérifié")
        replacement.replace(source)
        self.scan()
        self.assertEqual(pcm_digest(source), pcm)
        self.index.update(donor["id"], audio=pcm)
        fresh = json.loads(self.index.song(donor["id"])["info"])
        self.assertEqual(fresh["plain"], "Autre texte non vérifié")
        self.assertNotIn("lyrics_provider", fresh)
        self.assertIsNone(local_reference(self.index, self.index.song(recipient["id"]), synced=False))

    def test_embedded_lrc_is_materialized_on_a_local_turn_with_or_without_provider_slots(self):
        embedded = "[00:01.000]Vers déjà présent"
        for available in (True, False):
            with self.subTest(provider_slots=available):
                path = self.audio(f"embedded-{available}.flac", lyrics=embedded)
                self.scan()
                song = next(row for row in self.songs() if row["path"] == str(path))
                self.assertEqual((song["lrc"], song["audio"]), ("intégré", ""))
                before = path.read_bytes()
                self.index.enqueue("lrc", song["id"], "fixture")
                owner = Maintenance(self.root, None, state=self.base / "state")
                self.addCleanup(owner.close)
                owner.output = Mock(wraps=owner.output)
                if not available:
                    with self.index.db() as db:
                        db.execute("""INSERT INTO daily_usage(bucket,day,used)
                                      SELECT 'provider:'||id,date('now','localtime'),CASE WHEN id='LRCLIB' THEN ? ELSE 200 END FROM sources""",
                                   (LRCLIB_DAILY_REQUESTS,))
                settings = owner.current_settings = self.index.settings()
                kinds = owner.network_kinds(settings, time())
                self.assertEqual("lrc" in kinds, available)
                self.assertTrue(self.index.work_due(("lrc",), time(), local_reference=True))
                self.assertTrue(owner.tick_network(settings, time(), kinds))
                self.assertEqual(owner.output.call_args.args[0][-1], "--local-reference-only")
                self.assertEqual(path.with_suffix(".lrc").read_bytes(), embedded.encode())
                self.assertEqual(path.read_bytes(), before)
                with patch("_parole_maintenance.time", return_value=time() + 2):
                    owner.index_turn()
                self.assertEqual(self.index.song(song["id"])["lrc"], "local")
                self.assertFalse(self.index.work_due(("lrc",), time(), local_reference=True))
                self.assertFalse(self.index.network_yield())
        _, day, _ = self.index.activity_progress(now=time() + 60)
        self.assertEqual(day, {"local_lrc": 2})

    def test_unison_exact_isrc_keeps_attribution_and_discards_lyrics(self):
        from _parole_unison import discover

        seed(self.index)
        payload = {"success": True, "data": {"isrc": "FR8EU2300090", "matchedBy": "isrc",
                                              "videoId": "Ugr4KKK_SqY", "format": "lrc",
                                              "lyrics": "Texte non conservé",
                                              "submitter": {"keyId": "abcd", "displayName": "Crédit"}}}
        song = {"id": "fixture", "token": "audio"}
        with patch("_parole_unison.fetch", return_value=payload) as request:
            result = discover(self.index, song, "fr-8eu-23-00090", lambda _: True)
            self.assertEqual(result["profile"], "https://unison.betterlyrics.org/curator/abcd")
            self.assertNotIn("lyrics", result)
            self.assertEqual(discover(self.index, song, "FR8EU2300090", lambda _: True), result)
            self.assertIsNone(discover(self.index, song, "FR8EU2300091", lambda _: True))
            self.assertEqual(request.call_count, 2)

    def test_lrclib_widens_discovery_without_widening_recording_match(self):
        engine = lyrics_engine()
        client = engine.LrcLib()
        client.strict = True
        record = dict(trackName="Titre", artistName="Artiste, Invité", albumName="Album",
                      duration=10, syncedLyrics="[00:01.000]Paroles entendues")
        client.get = Mock(side_effect=(None, [dict(record, albumName="Compilation")], [record]))
        self.assertEqual(client.find("Titre", "Artiste, Invité", "Album", 10, "Artiste"), "Paroles entendues")
        self.assertEqual(client.get.call_args.kwargs["artist_name"], "Artiste, Invité")

    def test_lrclib_searches_title_spellings_within_the_edition_first(self):
        engine = lyrics_engine()
        for title, spelling in (("Four Hundred Years", "400 years"), ("400 Years", "four hundred years")):
            with self.subTest(title=title):
                client = engine.LrcLib()
                client.strict = True
                record = dict(trackName=spelling, artistName="Artiste", albumName="Album",
                              duration=153, syncedLyrics="[00:01.000]Ligne synchronisée")
                other = dict(record, albumName="Autre album", syncedLyrics="[00:02.000]Autre version")
                def response(endpoint, **query):
                    if endpoint != "search":
                        return None
                    self.assertEqual(query["artist_name"], "Artiste")
                    self.assertEqual(query["album_name"], "Album")
                    return [other, record] if query["track_name"] == spelling else [other]
                client.get = Mock(side_effect=response)
                self.assertEqual(client.find(title, "Artiste", "Album", 153, "Artiste", synced=True),
                                 record["syncedLyrics"])
                self.assertEqual(client.get.call_count, 3)

    def test_lrclib_spelling_keeps_recording_identity(self):
        engine = lyrics_engine()
        title = "Keep On Moving (Live in Paris)"
        record = dict(trackName="Keep On Movin’ (Live in Paris)", artistName="Artiste",
                      albumName="Album", duration=180)
        signature = title, "Artiste", "Album", 180, "Artiste"
        self.assertIsNotNone(engine.recording_score(record, *signature, title_variants=True))
        for change in ({"albumName": "Compilation"}, {"albumName": "Album (Remastered)"},
                       {"artistName": "Homonyme"}, {"duration": 184},
                       {"trackName": "Keep On Movin’ (Live in London)"},
                       {"trackName": "Keep On Movin’ (Live in Paris) (Remastered)"}):
            with self.subTest(change=change):
                self.assertIsNone(engine.recording_score(record | change, *signature, title_variants=True))

        client = engine.LrcLib()
        client.get = Mock(side_effect=lambda endpoint, **_: None if endpoint == "get" else [])
        self.assertIsNone(client.find("Soul Rebel", "Bob Marley", "Album", 226, "Bob Marley", synced=True))
        queries = [call.kwargs for call in client.get.call_args_list if call.args == ("search",)]
        self.assertEqual([query.get("album_name") for query in queries], ["Album", None])
        self.assertTrue(all(query["track_name"] == "Soul Rebel" for query in queries))

        client.strict = True
        first = dict(record, syncedLyrics="[00:01.000]Première version")
        second = dict(record, syncedLyrics="[00:02.000]Autre minutage")
        client.get = Mock(side_effect=lambda endpoint, **_: None if endpoint == "get" else [first, second])
        with self.assertRaises(engine.AmbiguousLyrics):
            client.find(*signature, synced=True)

    def test_lrclib_rechecks_an_absence_from_the_previous_search(self):
        from _parole_lyrics_lookup import cache_identity, cache_value, remember

        seed(self.index)
        signature = ("400 Years", "Artiste", "Album", 153, "Artiste")
        with self.index.db() as db:
            config, = db.execute("SELECT config FROM sources WHERE id='LRCLIB'").fetchone()
        key = cache_identity("LRCLIB", (*signature, ""), True, "", True, config, original_lrc=True)
        remember(self.index, key, cache_value(None, {"search_version": 2}))
        clients = lyrics_engine().LyricsSources()
        text = "[00:01.000]Paroles synchronisées"
        with patch.object(clients, "query", return_value=(cache_value(text), None, False, [])) as query:
            self.assertEqual(clients.find(*signature, synced=True, strict=True, original_lrc=True, registry=self.index,
                                          provider_only="LRCLIB"), (text, "LRCLIB"))
        query.assert_called_once()

    def test_lrclib_reports_other_edition_only_after_other_evidence_matches(self):
        engine = lyrics_engine()
        client = engine.LrcLib()
        record = dict(trackName="Titre", artistName="Artiste", albumName="Anthologie",
                      duration=12, syncedLyrics="[00:01.000]Paroles entendues")
        client.get = Mock(side_effect=lambda endpoint, **_: None if endpoint == "get" else [record])
        self.assertIsNone(client.find("Titre", "Artiste", "Album", 12, "Artiste", synced=True))
        self.assertTrue(client.edition_candidate)
        client.get = Mock(side_effect=lambda endpoint, **_: None if endpoint == "get" else [dict(record, duration=22)])
        self.assertIsNone(client.find("Titre", "Artiste", "Album", 12, "Artiste", synced=True))
        self.assertFalse(client.edition_candidate)

    def test_source_recent_latency_is_bounded_and_can_be_reset(self):
        from _parole_sources import recent_source, record

        seed(self.index)
        record(self.index, "LRCLIB", "different_edition", .5)
        self.assertIsNone(recent_source(self.index, "LRCLIB")["p95_ms"])
        for number in range(1, 136):
            record(self.index, "LRCLIB", "absent", number / 1000)
        result = recent_source(self.index, "LRCLIB")
        self.assertEqual(result["mesures"], 128)
        self.assertEqual(result["p95_ms"], 129)
        self.assertEqual(result["résultats"], {"absent": 128})
        controls(self.index, "LRCLIB", "reset")
        self.assertIsNone(recent_source(self.index, "LRCLIB"))

    def test_unavailable_catalogue_leaves_lyrics_eligible(self):
        from _parole_import_metrics import limited
        from _parole_sources import ready_categories, seed

        seed(self.index)
        now = time()
        self.assertIn("musicbrainz", ready_categories(self.index, now))
        limited(self.index, "MusicBrainz", 30, 503, now=now)
        ready = ready_categories(self.index, now)
        self.assertNotIn("musicbrainz", ready)
        self.assertIn("lyrics", ready)
        self.assertIn("musicbrainz", ready_categories(self.index, now + 30))

    def test_maintenance_queries_use_track_review_and_fall_back_to_tags(self):
        self.audio()
        self.scan()
        song, = self.songs()
        maint = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(maint.close)
        self.assertEqual(maint.query("lyrics", song["id"])["release_id"], song["release_id"])
        self.assertEqual(maint.query("track", song["edition"])["missing_tracks"], [])
        maint.index.review("album", song["edition"], "incomplete", {"id": RELEASE, "missing": [[1, 2, "Outro"]]})
        query = maint.query("track", song["edition"])
        self.assertEqual(query["release_id"], RELEASE)
        self.assertEqual(query["missing_tracks"], [[1, 2, "Outro"]])

    def test_lyrics_quota_skips_network_but_keeps_local_text_provider_distinct(self):
        from _parole_sources import configure_limits, provider_limits, ready_categories
        seed(self.index)
        self.assertEqual(provider_limits({"host": "lrclib.net"}), (40_000, 1))
        self.assertEqual(provider_limits({"host": "musicbrainz.org"}), (200, 0))
        with self.index.db() as db:
            db.execute("UPDATE sources SET state='disabled' WHERE id NOT IN ('LRCLIB','LyricDown')")
        configure_limits(self.index, "LRCLIB", 1, 2)
        self.assertTrue(self.index.reserve_daily("provider:LRCLIB", 1))
        ready = ready_categories(self.index, time())
        self.assertNotIn("lyrics", ready)
        self.assertNotIn("lrc", ready)
        self.assertIn("lrc_text", ready)
        engine = lyrics_engine()
        clients = engine.LyricsSources()
        with patch.object(clients.lrc, "find", side_effect=AssertionError("quota épuisé")):
            with self.assertRaises(engine.ServiceUnavailable):
                clients.find("Chanson", "Groupe", "Album", 30, "Groupe", synced=False,
                             registry=self.index, strict=True)

    def test_lrclib_limits_preserve_overrides_and_bound_the_request_cadence(self):
        from _parole_sources import configure_limits, provider_policy, wait_provider

        seed(self.index)
        self.assertEqual(lyrics_engine().LrcLib().gate.interval, 1)
        configure_limits(self.index, "LRCLIB", 40_000, 1)
        self.assertEqual(provider_policy(self.index, "LRCLIB"), (40_000, 1))
        # Older versions let users store zero. The registered client's floor
        # still applies when that configuration is loaded.
        configure_limits(self.index, "LRCLIB", 300, 0)
        with patch("_parole_sources.wait_service") as gate:
            wait_provider(self.index, "LRCLIB", "lrclib.net", .75)
            gate.assert_called_once_with("lrclib.net", 1, max_wait=5)
        with self.assertRaises(ValueError):
            configure_limits(self.index, "LRCLIB", 40_001, 1)
        with self.assertRaises(ValueError):
            configure_limits(self.index, "MusicBrainz", 2001, 1)
        self.assertEqual(provider_policy(self.index, "LRCLIB"), (300, 1))

    def test_provider_quotas_and_intervals_are_independent(self):
        from _parole_sources import ProviderUnavailable, configure_limits, wait_provider

        seed(self.index)
        configure_limits(self.index, "LRCLIB", 1, 6)
        configure_limits(self.index, "MusicBrainz", 2, 0)
        with patch("_parole_sources.wait_service") as host:
            wait_provider(self.index, "LRCLIB", "lrclib.net", .75)
            host.assert_called_with("lrclib.net", 6, max_wait=5)
            host.reset_mock()
            with self.assertRaises(ProviderUnavailable):
                wait_provider(self.index, "LRCLIB", "lrclib.net", .75)
            host.assert_not_called()
            wait_provider(self.index, "MusicBrainz", "musicbrainz.org", 1.2)
            host.assert_called_with("musicbrainz.org", 1.2, max_wait=5)
            controls(self.index, "MusicBrainz", "disabled")
            host.reset_mock()
            with self.assertRaises(ProviderUnavailable):
                wait_provider(self.index, "MusicBrainz", "musicbrainz.org", 1.2)
            host.assert_not_called()

    def response(self, source):
        return {"research_id": "id", "identification": "Chanson", "status": "found", "sources": [source],
                "missing": [], "matches": [], "contradictions": [], "confidence": "high", "proposal": "", "restrictions": []}

    def source(self, url="https://lyrics.example.org/api/search"):
        return dict(url=url, documentation="https://lyrics.example.org/docs",
                    terms="https://lyrics.example.org/terms", category="lrc", adapter="lrclib")

    def test_lyricsify_is_listed_for_manual_consultation(self):
        from _parole_sources import LYRICSIFY_URL, ready_sources

        seed(self.index)
        seed(self.index)
        identity = "host:www.lyricsify.com"
        controls(self.index, identity, "active")
        with self.index.db() as db:
            source, = db.execute("SELECT name,state,adapter,config FROM sources WHERE id=?", (identity,)).fetchall()
        self.assertEqual(tuple(source)[:3], ("Lyricsify", "pending", "custom"))
        self.assertEqual(json.loads(source["config"])["url"], LYRICSIFY_URL)
        self.assertNotIn(identity, ready_sources(self.index, time()))

    def test_discovered_import_adapter_stays_pending(self):
        maint = Maintenance(self.root, None, state=self.base / "state")
        self.addCleanup(maint.close)
        self.assertFalse(maint.queue_provider_discovery("Artiste / Album"))
        maint.index.configure(codex=True)
        maint.current_settings = maint.index.settings()
        self.assertTrue(maint.queue_provider_discovery("Artiste / Album"))
        with maint.index.db() as db:
            task = db.execute("SELECT subject,payload FROM tasks WHERE kind='codex'").fetchone()
        query = json.loads(task["payload"])
        self.assertTrue(query["manual"])
        self.assertEqual(query["kind"], "provider_search")
        with self.assertRaises(ValueError):
            validate(self.response(self.source()), "id", discovering=True)
        source = self.source("https://archives.example.org/music") | {
            "category": "import", "adapter": "custom", "documentation": "https://archives.example.org/docs"}
        answer = self.response(source) | {"research_id": task["subject"]}
        validate(answer, task["subject"], discovering=True)
        with patch("_parole_maintenance.research", return_value=(answer, "")):
            self.assertEqual(maint.do_codex(task)[0], "done")
        with maint.index.db() as db:
            found = db.execute("SELECT * FROM sources WHERE id='host:archives.example.org'").fetchone()
        self.assertEqual((found["category"], found["state"]), ("import", "pending"))
        controls(maint.index, found["id"], "active")
        self.assertFalse(maint.index.source_enabled(found["id"]))
        self.assertTrue(maint.queue_adapter(found))
        with maint.index.db() as db:
            tasks = [json.loads(row[0]) for row in db.execute("SELECT payload FROM tasks WHERE kind='codex'")]
        self.assertTrue(any(data["kind"] == "adapter" and data["category"] == "import" for data in tasks))

    def test_schema_url_quota_and_discovery(self):
        source = self.source()
        self.assertEqual(validate(self.response(source), "id")["status"], "found")
        for bad in ("https://127.0.0.1/a", "http://example.org", "file:///etc/passwd",
                    "https://secret@music.org/path", "https://music.org:123/a", "https://a.local/a"):
            with self.subTest(url=bad), self.assertRaises(ValueError):
                validate(self.response(self.source(bad)), "id")
        with patch("socket.getaddrinfo", return_value=[(None, None, None, None, ("192.168.0.1", 443))]):
            with self.assertRaises(ValueError):
                external_ips("music.example.org")
        seed(self.index)
        identity, added = discover(self.index, source, "id")
        self.assertTrue(added)
        self.assertEqual(discover(self.index, source, "x"), (identity, False))
        controls(self.index, identity, "active")
        with self.index.db() as db:
            self.assertEqual(db.execute("SELECT state FROM sources WHERE id=?", (identity,)).fetchone()[0], "pending")
        self.assertTrue(daily_slot(self.index, 1, now=1500))
        self.assertFalse(daily_slot(self.index, 1, now=1700))
        self.assertTrue(daily_slot(self.index, 1, now=90000))
        with self.assertRaises(PermissionError):
            authenticate(self.base, lambda: False, self.base / "auth.json")

    def test_disabled_musicbrainz_cannot_issue_catalogue_requests(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from _parole_work import main

        seed(self.index)
        controls(self.index, "MusicBrainz", "disabled")
        output = StringIO()
        with patch("_parole_work.Index", return_value=self.index), patch(
                "_parole_work.edition", side_effect=AssertionError("fournisseur désactivé")), patch.object(
                sys, "argv", ["_parole_work.py", "album", "fixture"]), redirect_stdout(output):
            main()
        self.assertEqual(json.loads(output.getvalue())["state"], "temporary")

    def test_validated_endpoint_is_reused_and_can_be_disabled(self):
        seed(self.index)
        source = self.source()
        identity, _ = discover(self.index, source, "id")
        engine = lyrics_engine()
        text = "[00:01.000]Enfin la musique"
        record = dict(trackName="Chanson", artistName="Groupe", albumName="Album", duration=30,
                      syncedLyrics=text)
        fixtures = [{"title": title, "artist": "Groupe", "album": "Album", "duration": 30, "synced": True,
                     "sha256": sha256(text.encode()).hexdigest() if title != "Fausse" else None}
                    for title in ("Chanson", "Autre", "Fausse")]

        def lookup(_, title, *_args, **transport):
            self.assertIs(transport["registry"], self.index)
            self.assertEqual(transport["provider"], identity)
            return [{**record, "trackName": title}] if title != "Fausse" else []

        endpoint = LyricsEndpoint("lyrics.example.org", "/api/search")
        controls(self.index, "LRCLIB", "disabled")
        controls(self.index, "NetEase", "disabled")
        controls(self.index, "QQ Music", "disabled")
        controls(self.index, "LyricDown", "disabled")
        with patch("_parole_sources.fetch", return_value=b"Conditions"), patch.object(LyricsEndpoint, "search", lookup):
            validate_endpoint(self.index, identity, endpoint, source["terms"], fixtures, engine.best_transcript)
            self.assertEqual(engine.LyricsSources().find("Chanson", "Groupe", "Album", 30, "Groupe", synced=True,
                                                         registry=self.index), (text, identity))
            controls(self.index, identity, "excluded")
            self.assertEqual(engine.LyricsSources().find("Chanson", "Groupe", "Album", 30, "Groupe", synced=True,
                                                         registry=self.index), (None, None))


@unittest.skipUnless(os.environ.get("PAROLE_TEST_GTK") == "1", "Session GTK isolée requise")
class GtkTests(Fixture):
    def test_main_import_settings_details_and_tv(self):
        os.environ["KARA_SILENT"] = "1"
        os.environ["KARA_MUSIC_LIBRARY"] = str(self.root)
        loader = importlib.machinery.SourceFileLoader("gtk_parole_fixture", str(ROOT / "bin/paroles-strawberry"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        app_module = importlib.util.module_from_spec(spec)
        loader.exec_module(app_module)
        from gi.repository import Gdk, Gio, GLib, Gtk
        from types import SimpleNamespace

        app_module.LIBRARY = self.root
        Gtk.init()
        app = Gtk.Application(application_id="fr.labfy.TestParoleV3", flags=Gio.ApplicationFlags.NON_UNIQUE)
        self.assertTrue(app.register(None))
        style = Gtk.CssProvider()
        style.load_from_data(app_module.CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), style,
                                                 Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        path = self.audio()
        from _kara_import_queue import ImportQueue
        fixture_queue = ImportQueue(self.base / "state", self.root)
        with patch.object(app_module, "https_configured", return_value=False), patch(
                "_kara_import.ImportQueue", return_value=fixture_queue), patch.object(
                app_module, "Maintenance", side_effect=lambda root, collection, **kwargs: Maintenance(
                    root, None, state=self.base / "state", **kwargs)):
            window = app_module.LyricsWindow(app)
            window.start_maintenance(background=True)
            background = window.maintenance
            self.assertIsNone(window.parole_ui)
            self.assertFalse(background.foreground.is_set())
            window.open_parole()
        self.assertIs(window.maintenance, background)
        self.assertTrue(background.foreground.is_set())
        view = window.parole_ui
        def wait_library():
            context = GLib.MainContext.default()
            deadline = monotonic() + 3
            while view.library_pending:
                if monotonic() >= deadline:
                    self.fail("Le résultat SQLite n’est pas revenu dans GTK")
                if not context.iteration(False):
                    sleep(.005)

        self.addCleanup(window.destroy)
        self.addCleanup(window.close_window, window)
        window.maintenance.pause(True)
        inventory(window.maintenance.index, None, window.maintenance.inspect_cache,
                  lambda: False, lambda *_: None)
        window.maintenance.revision += 1
        view.refresh_state()
        wait_library()
        self.assertEqual(view.cards["total"].get_label(), "1")
        self.assertEqual(view.songs.get_n_items(), 1)

        def descendants(widget):
            yield widget
            child = widget.get_first_child()
            while child:
                yield from descendants(child)
                child = child.get_next_sibling()

        context = GLib.MainContext.default()
        deadline = monotonic() + 3
        while True:
            action = next((widget for widget in descendants(view.root)
                           if isinstance(widget, Gtk.Button) and widget.has_css_class("song-lrc-search")
                           and widget.get_visible() and getattr(widget, "lrc_target", None)), None)
            if action is not None:
                break
            self.assertLess(monotonic(), deadline, "Le bouton LRC n’est pas apparu dans la colonne Titre")
            if not context.iteration(False):
                sleep(.005)
        identity = view.songs.get_item(0).data["id"]
        self.assertEqual(action.lrc_target[0], identity)
        action.emit("clicked")
        deadline = monotonic() + 3
        while "maintenance en pause" not in view.lrc_feedback.get_text():
            self.assertLess(monotonic(), deadline, "La demande LRC n’est pas revenue dans GTK")
            if not context.iteration(False):
                sleep(.005)
        with window.maintenance.index.db() as db:
            task, = db.execute("SELECT subject,state,priority FROM tasks WHERE kind='lrc'").fetchall()
            self.assertEqual(tuple(task), (identity, "queued", 12))
        cell = view.create_title_cell()
        from _parole_ui import Row
        view.render_title_cell(cell, Row(dict(view.songs.get_item(0).data) | {"lrc": "local"}))
        self.assertFalse(cell.get_last_child().get_visible())

        view.tree_selection.set_selected(0)
        self.assertTrue(view.search_lyrics.get_sensitive())
        view.search_lyrics.emit("clicked")
        search = view.artist_search
        self.addCleanup(search["window"].destroy)
        context = GLib.MainContext.default()
        deadline = monotonic() + 4
        while search["paths"] is None and monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            sleep(.01)
        self.assertEqual(set(search["paths"]), {str(path)})
        widgets_on_dialog = []
        widget = search["window"].get_child().get_first_child()
        while widget is not None:
            widgets_on_dialog.append(widget)
            widget = widget.get_next_sibling()
        cancel = next(widget for widget in widgets_on_dialog
                      if isinstance(widget, Gtk.Button) and widget.get_label() == "Annuler la recherche")
        cancel.emit("clicked")
        deadline = monotonic() + 4
        while not search["done"] and monotonic() < deadline:
            while context.pending():
                context.iteration(False)
            sleep(.01)
        self.assertTrue(search["done"])
        view.all()
        wait_library()
        view.card_action("no_lyrics")
        wait_library()
        self.assertEqual(view.songs.get_n_items(), 1)
        view.all()
        wait_library()
        visible = view.songs.get_item(0)
        view.song_selection.set_selected(0)
        modifications = []
        view.songs.connect("items-changed", lambda *_: modifications.append(True))
        window.maintenance.index.update(visible.data["id"], checked=42.)
        window.maintenance.revision += 1
        view.refresh_state()
        wait_library()
        self.assertEqual(modifications, [])
        self.assertIs(view.song_selection.get_selected_item(), visible)
        self.assertEqual(visible.data["checked"], 42.)
        window.maintenance.index.update(visible.data["id"], lyrics="Strawberry")
        window.maintenance.revision += 1
        view.refresh_state()
        wait_library()
        self.assertEqual(modifications, [True])
        self.assertEqual(view.song_selection.get_selected_item().data["id"], visible.data["id"])
        from _kara_files import file_token
        from _parole_lyrics_lookup import cache_value, save_candidates
        from _parole_sources import KUGOU

        offered_lrc = "\ufeff[00:00.20]Paroles à confirmer  \r\n"
        entry = dict(cache_value(offered_lrc), provider=KUGOU, decision="unverified")
        save_candidates(window.maintenance.index, (path, file_token(path)), [entry], synced=True)
        view.details(view.songs.get_item(0).data)
        detail = next(w for w in Gtk.Window.get_toplevels() if w.get_transient_for() is window
                      and w.get_title() == visible.data["title"])

        from _parole_sources import configure_limits

        configure_limits(window.maintenance.index, "LRCLIB", 0, 0)
        view.settings("lyrics_sources")
        source_buttons = {widget.get_label(): widget for widget in descendants(view.settings_dialog)
                          if isinstance(widget, Gtk.Button)}
        self.assertTrue({"Monter", "Descendre", "Tester", "Limites…"} <= source_buttons.keys())
        test_source = source_buttons["Tester"]
        with patch.dict(os.environ, {"XDG_STATE_HOME": str(self.base / "state")}):
            test_source.emit("clicked")
        self.assertFalse(test_source.get_sensitive())
        deadline = monotonic() + 6
        while not test_source.get_sensitive() and monotonic() < deadline:
            if not context.iteration(False):
                sleep(.005)
        self.assertTrue(test_source.get_sensitive())
        self.assertTrue(any(isinstance(widget, Gtk.Label) and "LRCLIB · Quota local en pause" in widget.get_text()
                            for widget in descendants(view.settings_dialog)))
        view.settings_dialog.close()

        editor_buttons = {widget.get_label(): widget for widget in descendants(detail) if isinstance(widget, Gtk.Button)}
        formats = next(widget for widget in descendants(detail) if isinstance(widget, Gtk.DropDown))
        editor = next(widget for widget in descendants(detail) if isinstance(widget, Gtk.TextView))
        contents = editor.get_buffer()
        formats.set_selected(1)
        editor_buttons["Corriger"].emit("clicked")
        self.assertTrue(editor.get_editable())
        self.assertFalse(formats.get_sensitive())
        contents.insert_at_cursor("[00:01.000]Texte de vérification")
        contents.undo()
        self.assertFalse(contents.get_can_undo())
        editor_buttons["Annuler la correction"].emit("clicked")
        self.assertTrue(formats.get_sensitive())
        self.assertFalse(path.with_suffix(".lrc").exists())
        editor_buttons["Vérifier le LRC KuGou"].emit("clicked")
        review = next(w for w in Gtk.Window.get_toplevels() if w.get_title() == "Vérifier le LRC KuGou")
        self.assertFalse(path.with_suffix(".lrc").exists())
        confirm = next(widget for widget in descendants(review) if isinstance(widget, Gtk.Button)
                       and widget.get_label() == "Confirmer et importer le LRC")
        confirm.emit("clicked")
        self.assertEqual(path.with_suffix(".lrc").read_bytes(), offered_lrc.encode())

        view.tree_selection.set_selected(0)
        self.assertTrue(view.import_artist.get_sensitive())
        view.import_artist.emit("clicked")
        self.assertEqual(window.album_import.artist.get_text(), view.scope[0])
        self.assertTrue(window.album_import.get_reveal_child())
        self.assertEqual(window.album_import.get_root(), window.import_window)
        self.assertIs(window.import_window.get_application(), app)
        window.import_window.close()
        self.assertFalse(window.import_window.get_visible())
        window.open_import()
        self.assertTrue(window.import_window.get_visible())
        imports = window.album_import
        self.assertEqual(imports.selected_provider(), "Toutes les sources")
        providers = imports.provider.get_model()
        names = [providers.get_string(i) for i in range(providers.get_n_items())]
        imports.provider.set_selected(names.index("Bandcamp"))
        self.assertEqual(imports.official_download.get_uri(), "https://bandcamp.com/")
        self.assertTrue(imports.official_download.get_visible())
        self.assertFalse(imports.artist.get_sensitive())
        imports.provider.set_selected(names.index("YouTube Music"))
        self.assertFalse(imports.official_download.get_visible())
        self.assertTrue(imports.artist.get_sensitive())
        imports.provider.set_selected(names.index("Internet Archive"))
        self.assertEqual(imports.artist.get_placeholder_text(), "Artiste ou album")
        self.assertTrue(imports.can_search_archive())
        self.assertFalse(imports.can_search_youtube())
        with patch.dict(os.environ, {"KARA_JAMENDO_CLIENT_ID": ""}):
            imports.provider.set_selected(names.index("Jamendo"))
            self.assertFalse(imports.can_search_jamendo())
            self.assertTrue(imports.official_download.get_visible())
            self.assertTrue(imports.download_license.get_visible())
        imports.provider.set_selected(names.index("Toutes les sources"))
        from _parole_import_providers import youtube_track_target

        album_id = "MPREb_FIXTURE"
        album_url = "https://music.youtube.com/browse/" + album_id
        release = {"title": "Album avec titres", "id": album_id, "url": album_url, "year": 2026}
        results = {"id": album_id, "tracks": [{"title": "Premier", "video_id": "discoGOOD01"},
                                              {"title": "Second", "video_id": "discoGOOD02"}]}
        def track_list(action, value, callback):
            self.assertEqual((action, value), ("edition", album_id))
            callback(results)

        with patch.object(imports, "search_next_catalogue", return_value=False), patch.object(
                imports, "search", side_effect=track_list), patch.object(
                imports, "start_queue", return_value=True) as enqueue:
            imports.albums_found({"name": "Atelier", "artist_id": "UC" + "a" * 22, "albums": [release]})
            choose = next(widget for widget in descendants(imports.results) if isinstance(widget, Gtk.Button)
                          and widget.get_label() == "Titres…")
            choose.emit("clicked")
            selector = next(widget for widget in Gtk.Window.get_toplevels() if widget.get_title() == release["title"])
            buttons = [widget for widget in descendants(selector) if isinstance(widget, Gtk.Button)
                       and widget.get_label() == "Télécharger le titre et le LRC"]
            self.assertEqual(len(buttons), 2)
            buttons[1].emit("clicked")
            enqueue.assert_called_once_with([("Second", youtube_track_target(album_id, 2, "discoGOOD02"))])
            self.assertFalse(selector.get_visible())
        imports.clear_results()

        facts = {"title": "Album de qualification", "artist": "Atelier", "count": 1,
                 "release_id": "b90181d2-ff52-4bfb-aeb5-f8c66c8fed25",
                 "tracks": [{"title": "Piste", "disc": 1, "number": 1, "duration": 120, "isrc": "FRABC1900001"}]}
        offer = {"title": facts["title"], "artist": facts["artist"], "tracks": 1, "formats": ["FLAC"],
                 "license": "https://creativecommons.org/licenses/by/4.0/", "price": 0, "facts": facts}
        arch = offer | {"provider": "Internet Archive", "url": "https://archive.org/details/album"}
        jam = offer | {"provider": "Jamendo", "url": "https://www.jamendo.com/album/48123"}
        with patch.object(imports, "search_next_catalogue", return_value=False):
            imports.remote_results([arch], arch["provider"], "Atelier")
            imports.remote_results([jam], jam["provider"], "Atelier")
        candidate_row = imports.results.get_first_child()
        self.assertIsNone(candidate_row.get_next_sibling())
        self.assertIn("Jamendo", candidate_row.get_child().get_first_child().get_label())
        with patch.object(imports, "start_queue") as queued:
            imports.start_offer((arch["title"], arch["url"]))
        self.assertTrue(queued.call_args.args[0][0][1].startswith("parole://edition/"))
        for page in ("general", "sources", "codex", "storage", "resources", "night"):
            view.settings(page)
            self.assertEqual(view.settings_dialog.get_child().get_end_child().get_visible_child_name(), page)
        view.settings("sources")
        sources = view.settings_dialog.get_child().get_end_child().get_visible_child()
        self.assertTrue(any(isinstance(widget, Gtk.LinkButton) and widget.get_uri() == "https://www.lyricsify.com/"
                            for widget in descendants(sources)))
        view.settings("general")
        settings_widgets = list(descendants(view.settings_dialog.get_child().get_end_child().get_visible_child()))
        pause = next(widget for widget in settings_widgets if isinstance(widget, Gtk.CheckButton)
                     and widget.get_label() == "Suspendre la maintenance automatique")
        self.assertTrue(pause.get_active())
        with patch.object(window.maintenance, "pause") as set_paused:
            pause.set_active(False)
            set_paused.assert_called_once_with(False)
            pause.set_active(True)
        journal = next(widget for widget in settings_widgets if isinstance(widget, Gtk.Button)
                       and widget.get_label() == "Historique de maintenance")
        with patch("_parole_ui.show_details") as show_history:
            journal.emit("clicked")
            self.assertIn("[SYSTEM] [INFO] Maintenance suspendue", show_history.call_args.args[2])
        view.refresh_night_summary()
        summary = view.night_summary.get_label()
        self.assertIn("1 morceaux · 0 avec LRC · 1 sans LRC", summary)
        self.assertIn("0 LRC récupérés cette nuit", summary)
        self.assertIn("Prochaine reprise", summary)

        from _parole_index import document, sidecar_token
        from _parole_word_upgrade import KIND

        window.set_track(path)
        window.load_lines()
        self.assertFalse(any(window.word_marks))
        word_lrc = "[00:00.20]<00:00.20>Paroles <00:00.60>à <00:00.80>confirmer"
        self.index.review(KIND, encoded_key(str(path)), "verified",
                          {"audio": document(file_token(path)), "base": sidecar_token(path.with_suffix(".lrc")),
                           "text": word_lrc, "source": KUGOU})
        window.next_word_poll = 0.
        window.load_lines()
        self.assertEqual(len(window.word_marks[0]), 3)
        self.assertEqual(path.with_suffix(".lrc").read_bytes(), offered_lrc.encode())
        path.with_suffix(".lrc").write_text("[00:01.00]Paroles à confirmer")
        window.load_lines()
        self.assertFalse(any(window.word_marks))

        # Exercise the real multi-selection, preview and confirmation in a
        # mounted GTK dialog. The fixture collection alone is mutated.
        (self.root / "Lune").mkdir()
        album = self.root / "Soleil" / "Édition locale"
        album.mkdir(parents=True)
        (album / "Piste.opus").write_bytes(path.read_bytes())
        view.artist_groups(view.root)
        grouping = next(item for item in Gtk.Window.list_toplevels() if item.get_title() == "Regrouper les artistes")
        self.addCleanup(grouping.destroy)

        def widgets(widget):
            yield widget
            child = widget.get_first_child()
            while child:
                yield from widgets(child)
                child = child.get_next_sibling()

        children = list(widgets(grouping))
        selection = next(item.get_model() for item in children if isinstance(item, Gtk.ListView))
        for i in range(selection.get_n_items()):
            if selection.get_item(i).data in ("Lune", "Soleil"):
                selection.select_item(i, False)
        target = next(item for item in children if isinstance(item, Gtk.DropDown))
        for i in range(target.get_model().get_n_items()):
            if target.get_model().get_item(i).get_string() == "Lune":
                target.set_selected(i)
                break
        lookup = {item.get_label(): item for item in children if isinstance(item, Gtk.Button)}
        lookup["Prévisualiser"].emit("clicked")
        context = GLib.MainContext.default()
        for _ in range(300):
            while context.pending():
                context.iteration(False)
            if lookup["Confirmer le regroupement"].get_sensitive():
                break
            sleep(.01)
        self.assertTrue(lookup["Confirmer le regroupement"].get_sensitive())
        self.assertFalse((self.root / "Lune" / album.name).exists())
        # This fixture mutates its own library while the real Strawberry
        # process can be playing in the desktop session.
        with patch.object(window, "maintenance_busy", return_value=False):
            lookup["Confirmer le regroupement"].emit("clicked")
        for _ in range(300):
            while context.pending():
                context.iteration(False)
            if any(isinstance(item, Gtk.Label) and item.get_label().startswith("Artistes regroupés") for item in children):
                break
            sleep(.01)
        self.assertTrue((self.root / "Lune" / album.name / "Piste.opus").is_file(),
                        [item.get_label() for item in children if isinstance(item, Gtk.Label)])

        # A publication receipt must traverse the real background owner and
        # the GTK list without a manual inventory or a provider request.
        fresh = self.audio("02 Événement.flac", title="Événement")
        views = window.maintenance
        views.index.configure(startup=False, lyrics=False, lrc=False, autoprepare=False, night_enabled=False)
        views.pause(False)
        begin = monotonic()
        views.index.notify([fresh], proofs={str(fresh): {"token": revision(fresh.stat()), "tags": {
            "title": "Événement", "artist": "Groupe, Invité", "albumartist": "Groupe", "album": "Album",
            "track": "2", "duration_seconds": 5., "codec": "flac"}}})
        views.index_wake.set()
        deadline = begin + 3
        while not any(view.songs.get_item(i).data["path"] == str(fresh) for i in range(view.songs.get_n_items())):
            if monotonic() >= deadline:
                self.fail("La piste publiée n’est pas apparue dans la vue GTK")
            if not context.iteration(False):
                sleep(.005)
        if os.environ.get("PAROLE_TEST_INDEX_TIMING"):
            print(f"SQLite → liste GTK sur fixture: {monotonic()-begin:.3f} s; "
                  f"mise à jour GTK: {views.metrics['gtk_library_update']*1000:.2f} ms")
        window.maintenance.journal.emit("SCAN", "Fixture")
        view.refresh_state()
        idle = "\nEn cours · 0 recherches LRC · 0 pistes audio en réception"
        self.assertEqual(view.lrc_summary.get_text(), "Dernière session · 0 LRC téléchargés\nSources · Aucune" + idle)
        window.maintenance.record_lrc_download("LRCLIB")
        view.refresh_state()
        self.assertEqual(view.lrc_summary.get_text(), "Dernière session · 1 LRC téléchargé\nSources · LRCLIB" + idle)
        window.maintenance.record_lrc_download("LRCLIB")
        window.maintenance.record_lrc_download("Unison")
        view.refresh_state()
        self.assertEqual(view.lrc_summary.get_text(), "Dernière session · 3 LRC téléchargés\nSources · LRCLIB, Unison" + idle)
        rows, summary = window.album_import.imports_snapshot
        with patch.object(window.album_import, "imports_snapshot", (rows, {**summary, "downloads": 2})), \
                patch.object(window.maintenance, "lrc_search_count", return_value=1):
            view.refresh_state()
            self.assertEqual(view.lrc_summary.get_text().splitlines()[-1],
                             "En cours · 1 recherche LRC · 2 pistes audio en réception")
        view.refresh_state()
        self.assertTrue(view.lrc_summary.get_text().endswith(idle))
        panel = view.root.get_last_child().get_end_child()
        self.assertIs(panel.get_first_child(), view.lrc_summary)
        self.assertIs(view.lrc_summary.get_next_sibling(), view.journal_view)
        self.assertIs(panel.get_last_child(), view.journal_view)
        events = view.journal_view.store
        rows = [events.get_item(i) for i in range(events.get_n_items())]
        fixture = next(row for row in rows if row.data[-1] == "Fixture")
        window.maintenance.journal.emit("SYNC", "Nouvel événement de la fixture")
        view.refresh_state()
        rows = [events.get_item(i) for i in range(events.get_n_items())]
        self.assertIn(fixture, rows)
        self.assertTrue(any(row.data[1:] == ("SYNC", "INFO", "Nouvel événement de la fixture") for row in rows))
        fresh_row = next(view.songs.get_item(i).data for i in range(view.songs.get_n_items())
                         if view.songs.get_item(i).data["path"] == str(fresh))
        view.details(fresh_row)
        fresh_dialog = next(dialog for dialog in Gtk.Window.get_toplevels()
                            if dialog.get_transient_for() is window and dialog.get_title() == fresh_row["title"])
        self.addCleanup(fresh_dialog.destroy)
        import_lrc = next(widget for widget in descendants(fresh_dialog)
                          if isinstance(widget, Gtk.Button) and widget.get_label() == "Importer un LRC…")
        source = self.base / "local.lrc"
        source.write_text("[00:01.00]Paroles importées\n")
        chooser = Mock()
        chooser.get_file.return_value = Gio.File.new_for_path(str(source))
        with patch.object(Gtk.FileChooserNative, "new", return_value=chooser):
            import_lrc.emit("clicked")
        chooser.show.assert_called_once()
        chooser.connect.call_args.args[1](chooser, Gtk.ResponseType.ACCEPT)
        deadline = monotonic() + 4
        while not any(isinstance(widget, Gtk.Label) and widget.get_text() == "LRC importé"
                      for widget in descendants(fresh_dialog)):
            self.assertLess(monotonic(), deadline, "L’import LRC n’est pas revenu dans GTK")
            if not context.iteration(False):
                sleep(.005)
        self.assertEqual(fresh.with_suffix(".lrc").read_bytes(), source.read_bytes())

        with patch.object(window, "receiver", SimpleNamespace(https_listener=True, secure_tv_seen=__import__("time").monotonic())):
            view.update_tv()
            self.assertTrue(view.tv.has_css_class("tv-ok"))
        view.update_tv()
        self.assertTrue(view.tv.has_css_class("tv-off"))
        context = GLib.MainContext.default()
        for _ in range(30):
            if context.pending():
                context.iteration(False)


if __name__ == "__main__":
    unittest.main()
