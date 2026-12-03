"""Unit tests for CVS module profile scoping, multi-pass bot loop, and single-bump batched publication."""
from __future__ import annotations

import asyncio
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from telegram_materials.cli import parser
from telegram_materials.collector import Collector, content_in_scope, is_mixed_index, is_scoped, may_traverse
from telegram_materials.core import Stage, clearly_other_module, get_module_profile, normalize_scope, propose_lessons
from telegram_materials.store import publish

from tests.test_publication import Database, transactional


CVS_LESSONS = [
    {"id": "year2-cvs-anat-heart", "title": "Heart Chambers & Valves", "subject": "Anatomy", "moduleId": "year2-cvs", "active": True},
    {"id": "year2-cvs-physio-cycle", "title": "Cardiac Cycle & ECG", "subject": "Physiology", "moduleId": "year2-cvs", "active": True},
    {"id": "year2-resp-anat-larynx", "title": "Larynx & Trachea", "subject": "Anatomy", "moduleId": "year2-respiratory", "active": True},
]


class CvsModuleProfileTests(unittest.TestCase):
    def test_cvs_profile_scoping_includes_cvs_and_excludes_respiratory_and_other_modules(self):
        profile = get_module_profile("year2-cvs")
        self.assertTrue(is_scoped(["ASUMedZonebot", "2nd year", "1st semester", "CVS ❤️"], profile))
        self.assertTrue(is_scoped(["ASU_MedDataBot", "الفرقة الثانية", "موديول القلب والأوعية"], profile))
        self.assertFalse(is_scoped(["ASUMedZonebot", "2nd year", "1st semester", "Resp 🫁"], profile))
        self.assertFalse(is_scoped(["ASUMedZonebot", "3rd year", "CVS"], profile))

        self.assertTrue(may_traverse(["ASUMedZonebot", "2nd year"], {"text": "CVS"}, profile))
        self.assertFalse(may_traverse(["ASUMedZonebot", "2nd year"], {"text": "Respiratory"}, profile))
        self.assertFalse(may_traverse(["ASUMedZonebot", "2nd year"], {"text": "Blood"}, profile))

        self.assertTrue(content_in_scope("Cardiovascular Physiology Lecture 1", CVS_LESSONS, profile))
        self.assertTrue(content_in_scope("Heart Chambers & Valves notes", CVS_LESSONS, profile))
        self.assertFalse(content_in_scope("Respiratory module", CVS_LESSONS, profile))

        self.assertTrue(is_mixed_index("فهرس موديولات الفرقة الثانية:\nCVS\nRespiratory\nBlood", profile))
        self.assertTrue(clearly_other_module("Respiratory Revision.pdf", profile))
        self.assertFalse(clearly_other_module("CVS Cardiac Cycle.pdf", profile))

    def test_stage_persists_cvs_module_id_and_blocks_switching(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Stage(Path(tmp), module_id="year2-cvs")
            self.assertEqual(stage.profile().module_id, "year2-cvs")
            self.assertTrue(stage.setting("run_id").startswith("telegram-cvs-"))
            stage.db.close()

            reopened = Stage(Path(tmp))
            self.assertEqual(reopened.profile().module_id, "year2-cvs")
            reopened.db.close()

            with self.assertRaises(ValueError):
                Stage(Path(tmp), module_id="year2-respiratory")

    def test_normalize_scope_and_propose_lessons_respect_cvs_profile(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Stage(Path(tmp), module_id="year2-cvs")
            stage.put({"id": "cvs-entry", "title": "CVS Heart Chambers & Valves", "kind": "link", "url": "https://example.org/1", "status": "unreviewed"})
            stage.put({"id": "resp-entry", "title": "Respiratory Larynx Summary", "kind": "link", "url": "https://example.org/2", "status": "unreviewed"})
            excluded = normalize_scope(stage)
            self.assertEqual(excluded, 1)
            self.assertEqual(stage.get("resp-entry")["status"], "rejected")
            self.assertEqual(stage.get("cvs-entry")["status"], "unreviewed")

            proposals = propose_lessons("Heart Chambers & Valves", ["ASUMedZonebot", "Anatomy"], CVS_LESSONS, "year2-cvs")
            self.assertEqual([p["lessonId"] for p in proposals], ["year2-cvs-anat-heart"])
            stage.db.close()

    def test_cli_parser_accepts_module_scope_and_loop_flags(self):
        args = parser().parse_args([
            "collect", "--run", "tmp/telegram-materials/cvs",
            "--module", "year2-cvs", "--queued-only",
            "--loop", "--max-passes", "4", "--loop-delay", "5",
        ])
        self.assertEqual(args.module, "year2-cvs")
        self.assertTrue(args.loop)
        self.assertEqual(args.max_passes, 4)
        self.assertEqual(args.loop_delay, 5.0)

        qargs = parser().parse_args([
            "queue", "--run", "tmp/telegram-materials/cvs",
            "--module", "year2-cvs", "--bot", "Medicine_way_bot",
            "--route", "Basic data", "--route", "CVS module", "--scope-module",
        ])
        self.assertEqual(qargs.module, "year2-cvs")
        self.assertTrue(qargs.scope_module)


class ResumableLoopTests(unittest.TestCase):
    def test_run_loop_retries_transient_failures_and_stops_when_converged(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Stage(Path(tmp), module_id="year2-cvs")
            key_ok = stage.source("http_file", "https://example.org/a.pdf", ["ASUMedZonebot", "2nd year", "CVS"])
            key_flaky = stage.source("http_file", "https://example.org/b.pdf", ["ASUMedZonebot", "2nd year", "CVS"])
            key_blocked = stage.source("http_file", "https://example.org/c.pdf", ["ASUMedZonebot", "2nd year", "CVS"])

            attempts = {key_ok: 0, key_flaky: 0, key_blocked: 0}
            collector = Collector(stage, None, CVS_LESSONS)

            async def fake_process(source):
                key = source["key"]
                attempts[key] += 1
                if key == key_ok:
                    stage.status(key, "done")
                elif key == key_flaky:
                    if attempts[key] == 1:
                        stage.status(key, "failed", "Transient timeout")
                    else:
                        stage.status(key, "done")
                elif key == key_blocked:
                    stage.status(key, "blocked", "PermissionError: Private channel")

            collector.process_source = fake_process
            passes = asyncio.run(collector.run_loop(max_passes=5, retry_transient=True, loop_delay=0))

            # Pass 1 processes all 3 (b fails, c blocks). Pass 2 retries b -> done. Pass 3 sees no pending/failed -> stops early.
            self.assertEqual(passes, 2)
            self.assertEqual(attempts[key_ok], 1)
            self.assertEqual(attempts[key_flaky], 2)
            self.assertEqual(attempts[key_blocked], 1)
            self.assertEqual(stage.source_by_key(key_flaky)["status"], "done")
            self.assertEqual(stage.source_by_key(key_blocked)["status"], "blocked")
            stage.db.close()


class BatchedCvsPublicationTests(unittest.TestCase):
    def test_cvs_batch_publish_bumps_materials_version_once_for_multiple_materials(self):
        with tempfile.TemporaryDirectory() as tmp:
            stage = Stage(Path(tmp), module_id="year2-cvs")
            db = Database()
            db.records["lessons/year2-cvs-anat-heart"] = {"moduleId": "year2-cvs", "subject": "Anatomy", "active": True}
            db.records["lessons/year2-cvs-physio-cycle"] = {"moduleId": "year2-cvs", "subject": "Physiology", "active": True}

            stage.put({"id": "cvs1", "title": "Heart Anatomy Notes", "url": "https://example.org/cvs1", "kind": "link",
                       "status": "approved", "lessonIds": ["year2-cvs-anat-heart"]})
            stage.put({"id": "cvs2", "title": "Cardiac Cycle Notes", "url": "https://example.org/cvs2", "kind": "link",
                       "status": "approved", "lessonIds": ["year2-cvs-physio-cycle"]})

            def fake_catalogue(_db, module_id=None):
                self.assertEqual(module_id, "year2-cvs")
                lessons = [{"id": p.split("/")[1], **d} for p, d in db.records.items() if p.startswith("lessons/")]
                materials = [{"id": p.split("/")[1], **d} for p, d in db.records.items() if p.startswith("materials/")]
                return {"id": "year2-cvs", "active": True, "semester": 1, "year": 2}, lessons, materials

            with patch("telegram_materials.store.catalogue", side_effect=fake_catalogue), \
                 patch("firebase_admin.firestore.transactional", transactional):
                publish(stage, db, True)
                # Second call must be idempotent and NOT bump materials_version again
                publish(stage, db, True)

            materials = {p: d for p, d in db.records.items() if p.startswith("materials/")}
            self.assertEqual(len(materials), 2)
            self.assertTrue(all(p.startswith("materials/telegram-cvs-") for p in materials))
            self.assertTrue(all(d["moduleId"] == "year2-cvs" for d in materials.values()))
            self.assertEqual(db.records["materials_version/current"]["version"], 1)
            run_doc = db.records["material_imports/" + stage.setting("run_id")]
            self.assertEqual(run_doc["moduleId"], "year2-cvs")
            self.assertEqual(run_doc["publishedCount"], 2)
            self.assertEqual(run_doc["status"], "complete")
            self.assertFalse(run_doc["catalogueUpdatePending"])
            stage.db.close()


if __name__ == "__main__":
    unittest.main()
