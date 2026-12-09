"""Take a single read-only Firestore snapshot for local question-bank analysis.

Minimizes Firestore reads by dumping modules, lessons, materials, and
material_lesson_links once into an ignored tmp directory so downstream
extraction and lesson-mapping scripts work entirely offline.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))
from telegram_materials.store import get_db


def _json_default(obj):
    if isinstance(obj, datetime):
        return obj.isoformat()
    if hasattr(obj, "isoformat"):
        return obj.isoformat()
    return str(obj)


def take_snapshot(output_path: Path) -> dict:
    db = get_db()

    def dump(collection: str) -> list[dict]:
        return [{**doc.to_dict(), "id": doc.id} for doc in db.collection(collection).stream()]

    data = {
        "capturedAt": datetime.utcnow().isoformat() + "Z",
        "modules": dump("modules"),
        "lessons": dump("lessons"),
        "materials": dump("materials"),
        "material_lesson_links": dump("material_lesson_links"),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=_json_default), encoding="utf-8")
    return data


def print_summary(data: dict) -> None:
    modules = sorted(data["modules"], key=lambda m: (m.get("year", 99), m.get("semester", 99), m.get("order", 99), m["id"]))
    lessons_by_mod = defaultdict(list)
    for l in data["lessons"]:
        if l.get("active", True) is not False:
            lessons_by_mod[l.get("moduleId", "")].append(l)

    mats_by_mod = defaultdict(list)
    for m in data["materials"]:
        mats_by_mod[m.get("moduleId", "")].append(m)

    total_lessons = 0
    total_lessons_with_q = 0
    total_lesson_q = 0
    total_mod_q = 0

    print("=== MODULES & QUESTION COVERAGE ===")
    for mod in modules:
        mid = mod["id"]
        ls = lessons_by_mod[mid]
        mod_banks = mod.get("questionBanks") or []
        mod_q = sum(b.get("count", 0) for b in mod_banks)
        ls_with_q = [l for l in ls if l.get("questionBanks")]
        ls_q = sum(sum(b.get("count", 0) for b in (l.get("questionBanks") or [])) for l in ls)
        total_lessons += len(ls)
        total_lessons_with_q += len(ls_with_q)
        total_lesson_q += ls_q
        total_mod_q += mod_q
        print(
            f"- {mid} (Y{mod.get('year')} S{mod.get('semester')} active={mod.get('active')}): "
            f"{len(ls)} active lessons ({len(ls_with_q)} w/ banks, {ls_q} lesson Qs) | "
            f"{len(mod_banks)} module banks ({mod_q} mod Qs) | {len(mats_by_mod[mid])} materials"
        )
        for b in mod_banks:
            print(f"    [mod bank] {b.get('id')}: {b.get('title')} ({b.get('count')} Qs) src={b.get('source')!r} teacher={b.get('teacher')!r}")

    print(
        f"\nTOTAL: {len(modules)} modules | {total_lessons} active lessons "
        f"({total_lessons_with_q} with question banks, {total_lesson_q} lesson Qs) | {total_mod_q} module Qs"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT / "tmp" / "question-harvest" / "catalogue.json",
        help="Destination path for the local snapshot JSON",
    )
    parser.add_argument("--read-only", action="store_true", help="Print summary from existing snapshot without reading Firestore")
    args = parser.parse_args()
    if args.read_only and args.out.is_file():
        data = json.loads(args.out.read_text(encoding="utf-8"))
    else:
        data = take_snapshot(args.out)
    print_summary(data)


if __name__ == "__main__":
    main()
