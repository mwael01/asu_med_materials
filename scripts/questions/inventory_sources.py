"""Inventory all free question sources from the catalogue snapshot, local staging, and Telegram.

Strictly excludes blocked third-party domains (such as medluxury.vercel.app).
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
BLOCKED_DOMAINS = {"medluxury.vercel.app"}
QUESTION_KEYWORDS = re.compile(
    r"\b(mcq|mcqs|question|questions|exam|exams|quiz|quizzes|test|tests|formative|"
    r"assessment|assessments|bank|banks|qbank|midterm|final|past\s*paper|practice|"
    r"solved|case|cases|review\s*questions|asئلة|اسئلة|امتحان|امتحانات|كويز)\b",
    re.IGNORECASE,
)


def is_blocked_url(url: str) -> bool:
    if not url or not isinstance(url, str):
        return False
    host = (urlsplit(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS)


def audit_catalogue(snapshot_path: Path) -> dict:
    data = json.loads(snapshot_path.read_text(encoding="utf-8"))
    lessons = [l for l in data["lessons"] if l.get("active", True) is not False]
    by_mod_subj = defaultdict(list)
    for l in lessons:
        by_mod_subj[(l["moduleId"], l["subject"])].append(l)

    print("=== ACTIVE LESSONS BY MODULE & SUBJECT ===")
    for (mid, subj), ls in sorted(by_mod_subj.items()):
        with_q = sum(1 for l in ls if l.get("questionBanks"))
        q_cnt = sum(sum(b.get("count", 0) for b in (l.get("questionBanks") or [])) for l in ls)
        print(f"  {mid} | {subj}: {len(ls)} lessons ({with_q} w/ Qs, {q_cnt} Qs)")

    print("\n=== EXISTING LESSON QUESTION BANKS ===")
    for l in sorted(lessons, key=lambda x: (x["moduleId"], x["subject"], x.get("order", 999))):
        for b in (l.get("questionBanks") or []):
            print(
                f"  {l['moduleId']} | {l['subject']} | {l['id']} ({l['title']}) -> "
                f"{b['id']}: {b['title']} ({b['count']} Qs) src={b.get('source')!r} teacher={b.get('teacher')!r}"
            )

    # Extract all candidate question resources from materials
    candidates = {
        "r2_pdfs": [],
        "drive_links": [],
        "telegram_links": [],
        "other_links": [],
        "all_exam_materials": [],
    }
    seen_urls = set()

    for m in data["materials"]:
        mid = m.get("moduleId", "")
        title = m.get("title", "")
        cat = m.get("category", "")
        author = m.get("author", "")
        subject = m.get("subject", "")
        lesson_id = m.get("lessonId", "")
        urls = []
        if m.get("url"):
            urls.append((title, m["url"]))
        for doc in (m.get("documents") or []):
            if doc.get("url"):
                urls.append((f"{title} — {doc.get('title', '')}", doc["url"]))
        for imp in (m.get("importSources") or []):
            if isinstance(imp, str) and imp.startswith("http"):
                urls.append((f"{title} [importSource]", imp))

        is_exam_like = (
            cat == "exams"
            or bool(QUESTION_KEYWORDS.search(title))
            or any(QUESTION_KEYWORDS.search(t) for t, _ in urls)
        )

        if is_exam_like:
            candidates["all_exam_materials"].append({
                "id": m["id"],
                "moduleId": mid,
                "subject": subject,
                "lessonId": lesson_id,
                "title": title,
                "author": author,
                "category": cat,
                "type": m.get("type"),
                "url": m.get("url"),
                "docCount": len(m.get("documents") or []),
            })

        for label, u in urls:
            if not isinstance(u, str) or not u.startswith("http") or is_blocked_url(u):
                continue
            host = (urlsplit(u).hostname or "").lower()
            path = urlsplit(u).path.lower()
            rec = {
                "materialId": m["id"],
                "moduleId": mid,
                "subject": subject,
                "lessonId": lesson_id,
                "title": label,
                "author": author,
                "category": cat,
                "url": u,
                "examLike": is_exam_like or bool(QUESTION_KEYWORDS.search(label)),
            }
            if u in seen_urls:
                continue
            seen_urls.add(u)
            if "asumed.eduvour.com" in host and path.endswith(".pdf"):
                candidates["r2_pdfs"].append(rec)
            elif "drive.google.com" in host or "docs.google.com" in host:
                candidates["drive_links"].append(rec)
            elif host in {"t.me", "telegram.me"}:
                candidates["telegram_links"].append(rec)
            elif rec["examLike"]:
                candidates["other_links"].append(rec)

    print("\n=== DATABASE CANDIDATE QUESTION SOURCES ===")
    print(f"  Exam-like materials total: {len(candidates['all_exam_materials'])}")
    print(f"  R2 PDFs total: {len(candidates['r2_pdfs'])} (exam-like: {sum(1 for r in candidates['r2_pdfs'] if r['examLike'])})")
    print(f"  Google Drive/Docs links total: {len(candidates['drive_links'])} (exam-like: {sum(1 for r in candidates['drive_links'] if r['examLike'])})")
    print(f"  Telegram links total: {len(candidates['telegram_links'])} (exam-like: {sum(1 for r in candidates['telegram_links'] if r['examLike'])})")
    print(f"  Other exam-like links: {len(candidates['other_links'])}")

    by_mod_exam = Counter(m["moduleId"] for m in candidates["all_exam_materials"])
    print("  Exam-like materials by module:")
    for mod, cnt in sorted(by_mod_exam.items()):
        print(f"    {mod}: {cnt}")

    return candidates


def audit_local_staging() -> dict:
    info = {}
    resp_db = ROOT / "tmp" / "telegram-materials" / "respiratory" / "stage.sqlite3"
    if resp_db.is_file():
        conn = sqlite3.connect(resp_db)
        cur = conn.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        info["resp_tables"] = tables
        if "entries" in tables:
            rows = cur.execute("SELECT count(*) FROM entries").fetchone()[0]
            info["resp_entries"] = rows
        conn.close()
    resp_files = ROOT / "tmp" / "telegram-materials" / "respiratory" / "files"
    if resp_files.is_dir():
        pdfs = list(resp_files.glob("*.pdf"))
        info["resp_local_pdfs"] = len(pdfs)
    inbox_files = ROOT / "tmp" / "telegram-inbox" / "files"
    if inbox_files.is_dir():
        pdfs = list(inbox_files.glob("*.pdf"))
        info["inbox_local_pdfs"] = len(pdfs)
    print("\n=== LOCAL STAGING FILES ===")
    for k, v in info.items():
        print(f"  {k}: {v}")
    return info


async def audit_telegram_dialogs() -> list[dict]:
    sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))
    from telethon import TelegramClient
    from telegram_materials.cli import AUTH_DIRECTORY, client_credentials

    api_id, api_hash = client_credentials(interactive=False)
    client = TelegramClient(str(AUTH_DIRECTORY / "account"), api_id, api_hash, flood_sleep_threshold=60)
    await client.connect()
    if not await client.is_user_authorized():
        print("Telegram session is NOT authorized.")
        await client.disconnect()
        return []
    dialogs = []
    async for d in client.iter_dialogs(limit=250):
        ent = d.entity
        username = getattr(ent, "username", None)
        is_bot = bool(getattr(ent, "bot", False))
        kind = "bot" if is_bot else ("channel" if d.is_channel else ("group" if d.is_group else "user"))
        dialogs.append({
            "id": d.id,
            "name": d.name,
            "username": username,
            "kind": kind,
            "unread": d.unread_count,
        })
    await client.disconnect()
    print(f"\n=== TELEGRAM DIALOGS ({len(dialogs)}) ===")
    for d in dialogs:
        if d["kind"] in ("bot", "channel", "group"):
            uname = f"@{d['username']}" if d["username"] else ""
            print(f"  [{d['kind']:7s}] {d['name']} {uname} (id={d['id']})")
    return dialogs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "tmp" / "question-harvest" / "catalogue.json")
    parser.add_argument("--out", type=Path, default=ROOT / "tmp" / "question-harvest" / "sources_inventory.json")
    parser.add_argument("--telegram", action="store_true", help="Also list authenticated Telegram dialogs")
    args = parser.parse_args()

    result = {
        "database": audit_catalogue(args.snapshot),
        "local": audit_local_staging(),
    }
    if args.telegram:
        result["telegram_dialogs"] = asyncio.run(audit_telegram_dialogs())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nSaved inventory to {args.out}")


if __name__ == "__main__":
    main()
