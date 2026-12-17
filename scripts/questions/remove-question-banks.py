"""Remove question banks from module documents.

Reads only the modules named in the requested removals, validates that every
bank exists, removes the references in one batch, and bumps
``materials_version/current`` once. Content-addressed R2 question files are left
untouched because another bank may reference the same immutable object.

Example:
  python scripts/questions/remove-question-banks.py \
    --remove year2-cvs:practical-cvs-pathology-stations \
    --remove year2-cvs:practical-cvs-hegazy-histology --apply
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))


def parse_target(raw: str) -> tuple[str, str]:
    module_id, separator, bank_id = raw.partition(":")
    if not separator or not module_id.strip() or not bank_id.strip():
        raise argparse.ArgumentTypeError(
            f"Expected MODULE_ID:BANK_ID, received {raw!r}"
        )
    return module_id.strip(), bank_id.strip()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--remove",
        dest="targets",
        action="append",
        type=parse_target,
        required=True,
        metavar="MODULE:BANK",
        help="Question bank reference to remove (repeatable)",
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
    module_ids = sorted({module_id for module_id, _ in args.targets})
    refs = {module_id: db.collection("modules").document(module_id) for module_id in module_ids}
    snapshots = {snapshot.id: snapshot for snapshot in db.get_all(list(refs.values()), timeout=25)}

    working: dict[str, list[dict]] = {}
    changed: dict[str, list[dict]] = {}
    for module_id, bank_id in args.targets:
        snapshot = snapshots.get(module_id)
        if snapshot is None or not snapshot.exists:
            raise ValueError(f"Unknown module: {module_id}")
        banks = working.setdefault(
            module_id,
            [dict(bank) for bank in ((snapshot.to_dict() or {}).get("questionBanks") or [])],
        )
        remaining = [bank for bank in banks if bank.get("id") != bank_id]
        removed = next((bank for bank in banks if bank.get("id") == bank_id), None)
        if removed is None:
            raise ValueError(f"Unknown question bank {bank_id!r} in {module_id}")
        print(f"Remove: {module_id}:{bank_id} {removed.get('title', '')}")
        working[module_id] = remaining
        changed[module_id] = remaining

    if not args.apply:
        print(f"Preview only. {len(changed)} module(s) would be updated; add --apply to write.")
        return

    batch = db.batch()
    for module_id, banks in changed.items():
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
    print(f"Updated {len(changed)} module(s) and bumped materials_version.")


if __name__ == "__main__":
    main()
