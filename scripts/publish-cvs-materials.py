#!/usr/bin/env python3
"""Preview or publish reviewed CVS lessons and links from a temporary input plan."""

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

from firebase_admin import firestore

sys.path.insert(0, str(Path(__file__).resolve().parent / "telegram-materials"))
from telegram_materials.store import get_db

MODULE = "year2-cvs"
ID_PATTERN = re.compile(r"year2-cvs-[a-z0-9]+(?:-[a-z0-9]+)*")


def https_url(value):
    parsed = urlsplit(value)
    return parsed.scheme == "https" and bool(parsed.hostname) and not parsed.username


def records(database, plan, subjects):
    lessons = {}
    lecture_numbers = []
    for row in plan["lessons"]:
        identifier, title, subject = row["id"], row["title"], row["subject"]
        if not ID_PATTERN.fullmatch(identifier) or identifier in lessons or not title.strip() or subject not in subjects:
            raise ValueError(f"Invalid CVS lesson: {identifier}")
        lessons[identifier] = {
            "id": identifier, "title": title, "subject": subject, "moduleId": MODULE,
            "order": int(row["order"]), "active": True,
        }
        for field in ("lectureNumbers", "lecturer", "sessionWeeks"):
            if field in row:
                lessons[identifier][field] = row[field]
        lecture_numbers.extend(row.get("lectureNumbers", []))
    if "schedule" in plan and sorted(lecture_numbers) != list(range(1, 84)):
        raise ValueError("The scheduled theory lessons must cover L1–L83 exactly once.")

    materials = {}
    for row in plan["materials"]:
        identifier, lesson = row["id"], lessons.get(row["lessonId"])
        if not ID_PATTERN.fullmatch(identifier) or identifier in materials or not lesson or not row["title"].strip():
            raise ValueError(f"Invalid CVS material: {identifier}")
        if not https_url(row["url"]) or not row["importSources"] or not all(map(https_url, row["importSources"])):
            raise ValueError(f"Missing HTTPS material or evidence URL: {identifier}")
        if any(urlsplit(url).hostname in {"asu2learn.asu.edu.eg", "moodle.asu.edu.eg"} for url in row["importSources"]):
            if row.get("author") != "ASU Faculty Staff":
                raise ValueError(f"Official ASU source requires staff credit: {identifier}")
        videos = row.get("videos", [])
        if row["type"] not in {"playlist", "website", "telegram", "drive", "other"} or (
            (row["type"] == "playlist") != bool(videos)
        ):
            raise ValueError(f"Recordings require structured playlist items: {identifier}")
        if len({video["id"] for video in videos}) != len(videos) or any(
            not video["title"].strip() or not https_url(video["url"]) for video in videos
        ):
            raise ValueError(f"Invalid or duplicate playlist items: {identifier}")
        materials[identifier] = {
            **row, "moduleId": MODULE, "year": 2, "semester": 1, "subject": lesson["subject"],
            "importReviewStatus": "reviewed",
        }

    return {
        database.collection(collection).document(identifier): data
        for collection, entries in (("lessons", lessons), ("materials", materials))
        for identifier, data in entries.items()
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path, help="Reviewed JSON plan kept outside Git")
    parser.add_argument("--apply", action="store_true", help="Commit one atomic batch")
    args = parser.parse_args()
    plan = json.loads(args.plan.read_text(encoding="utf-8-sig"))
    database = get_db()
    module = database.collection("modules").document(MODULE).get(timeout=15)
    if not module.exists or module.get("year") != 2:
        raise ValueError("The Year 2 CVS module is missing.")
    subjects = plan.get("subjects", module.get("subjects"))
    if not subjects or len(set(subjects)) != len(subjects):
        raise ValueError("CVS subjects must be unique.")
    metadata = {"subjects": subjects}
    if "schedule" in plan:
        schedule = plan["schedule"]
        start, end = date.fromisoformat(schedule["startDate"]), date.fromisoformat(schedule["endDate"])
        for item in schedule["assessments"]:
            first = date.fromisoformat(item["startDate"])
            last = date.fromisoformat(item.get("endDate", item["startDate"]))
            if not item["title"].strip() or not start <= first <= last <= end:
                raise ValueError("Assessment dates must fall within the module schedule.")
        metadata["schedule"] = schedule
    module_changes = {field: value for field, value in metadata.items() if module.to_dict().get(field) != value}
    desired = records(database, plan, set(subjects))
    if not desired or len(desired) + bool(module_changes) > 499:
        raise ValueError("The plan must fit in one Firestore batch.")
    existing = {snapshot.reference: snapshot for snapshot in database.get_all(desired, timeout=30)}
    creates = {}
    for ref, data in desired.items():
        snapshot = existing[ref]
        if not snapshot.exists:
            creates[ref] = data
        elif any(snapshot.to_dict().get(field) != value for field, value in data.items()):
            raise ValueError(f"Existing document differs. Review it before changing {ref.path}.")
    print(f"{len(creates)} new records; {len(desired) - len(creates)} already match.")
    if module_changes:
        print(f"Update modules/{MODULE}: {', '.join(module_changes)}")
    for ref, data in creates.items():
        print(f"{ref.path}: {data['subject']} / {data['title']}")
    if args.apply and (creates or module_changes):
        batch = database.batch()
        if module_changes:
            batch.update(module.reference, module_changes, database.write_option(last_update_time=module.update_time))
        for ref, data in creates.items():
            batch.create(ref, data)
        batch.set(database.collection("materials_version").document("current"), {
            "version": firestore.Increment(1), "updatedAt": firestore.SERVER_TIMESTAMP,
        }, merge=True)
        print(f"Committed {len(batch.commit(timeout=45)) - 1} records and one catalogue version increment.")


if __name__ == "__main__":
    main()
