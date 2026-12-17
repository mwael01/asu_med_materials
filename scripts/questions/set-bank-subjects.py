"""Assign or correct the subject metadata on module question banks.

Reads only the module documents referenced by the requested changes, validates
that each bank exists and that the subject belongs to the module, then updates
changed modules in one batch with a single materials_version increment.

Example:
  python scripts/questions/set-bank-subjects.py \
    --set year2-cvs:practical-cvs-pathology-stations=Pathology \
    --set year2-cvs:practical-cvs-hegazy-histology=Histology \
    --apply
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))


def parse_assignment(raw: str) -> tuple[str, str, str]:
    target, separator, subject = raw.partition("=")
    module_id, colon, bank_id = target.partition(":")
    if not separator or not colon or not module_id or not bank_id or not subject.strip():
        raise argparse.ArgumentTypeError(
            f"Expected MODULE_ID:BANK_ID=SUBJECT, received {raw!r}"
        )
    return module_id.strip(), bank_id.strip(), subject.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--set",
        dest="assignments",
        action="append",
        type=parse_assignment,
        required=True,
        metavar="MODULE:BANK=SUBJECT",
        help="Question bank to assign to a module subject (repeatable)",
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        help="Write changed module documents and bump materials_version once",
    )
    args = parser.parse_args()

    from firebase_admin import firestore
    from telegram_materials.store import get_db

    db = get_db()
    module_ids = sorted({module_id for module_id, _, _ in args.assignments})
    refs = {module_id: db.collection("modules").document(module_id) for module_id in module_ids}
    snapshots = {snapshot.id: snapshot for snapshot in db.get_all(list(refs.values()), timeout=25)}

    working: dict[str, list[dict]] = {}
    changes: dict[str, list[dict]] = {}
    for module_id, bank_id, subject in args.assignments:
        snapshot = snapshots.get(module_id)
        if snapshot is None or not snapshot.exists:
            raise ValueError(f"Unknown module: {module_id}")
        module = snapshot.to_dict() or {}
        subjects = module.get("subjects") or []
        if subject not in subjects:
            raise ValueError(
                f"Subject {subject!r} does not belong to {module_id}: {subjects}"
            )
        banks = working.setdefault(
            module_id,
            [dict(bank) for bank in (module.get("questionBanks") or [])],
        )
        bank = next((item for item in banks if item.get("id") == bank_id), None)
        if bank is None:
            raise ValueError(f"Unknown question bank {bank_id!r} in {module_id}")
        if bank.get("subject") == subject:
            print(f"Unchanged: {module_id}:{bank_id} already {subject}")
            continue
        print(
            f"Set subject: {module_id}:{bank_id} "
            f"{bank.get('subject') or '(none)'} -> {subject}"
        )
        bank["subject"] = subject
        changes[module_id] = banks

    if not changes:
        print("No changes needed.")
        return
    if not args.apply:
        print(f"Preview only. {len(changes)} module(s) would be updated; add --apply to write.")
        return

    batch = db.batch()
    for module_id, banks in changes.items():
        snapshot = snapshots[module_id]
        batch.update(
            refs[module_id],
            {"questionBanks": banks},
            db.write_option(last_update_time=snapshot.update_time),
        )
    batch.set(
        db.collection("materials_version").document("current"),
        {"version": firestore.Increment(1), "updatedAt": firestore.SERVER_TIMESTAMP},
        merge=True,
    )
    batch.commit(timeout=45)
    print(f"Updated {len(changes)} module(s) and bumped materials_version.")


if __name__ == "__main__":
    main()
