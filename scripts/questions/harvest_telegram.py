"""Harvest Ain Shams medical MCQs, quiz polls, and MCQ PDFs from Telegram.

Supports:
  - scan-channels: scans Ain Shams Telegram channels/groups for MCQ PDFs,
    formatted text MCQs (including spoiler-tagged answers), native Telegram
    quiz polls, and Drive links.
  - fetch-mg-blood: fetches @MG_ASU_MED MCQ sections (Blood, CVS, Resp, Y1).
  - crawl-bot: inspects and crawls MCQ/Exam menus of Ain Shams Telegram bots
    (e.g. @ASUMedZonebot, @ASU_MedDataBot, @Medicine_way_bot,
    @second_year_ASU_MED_data_bot, @Introduction_ModulesBot).

Strictly excludes blocked domains (e.g. medluxury.vercel.app) and records exact
source provenance for UI attribution.
"""
from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))

BLOCKED_DOMAINS = {"medluxury.vercel.app"}

# Curated Ain Shams medical channels/groups (by username or dialog ID)
DEFAULT_CHANNELS = [
    {"ref": "MG_ASU_MED", "label": "MG ASU MED", "moduleHint": ""},
    {"ref": "MG_ASU_MED_1ST_YEAR", "label": "MG ASU MED 1st Year", "moduleHint": "year1-introduction"},
    {"ref": "ASUMed2ndYear", "label": "ASU Med 2nd Year (Blood/Resp/CVS)", "moduleHint": "year2-blood"},
    {"ref": "pathobro2026", "label": "Pathology Bro Year 2", "moduleHint": "year2-cvs", "subjectHint": "Pathology"},
    {"ref": "Elshiref_Physiology", "label": "Dr. Mohammed Elsharif Physiology", "moduleHint": "", "subjectHint": "Physiology"},
    {"ref": "DrShorbgy_Pharmacology", "label": "Dr. Mohamed El-Shorbagy Pharmacology", "moduleHint": "", "subjectHint": "Pharmacology"},
    {"ref": "anatmistry", "label": "Anatomistry 2025", "moduleHint": "", "subjectHint": "Anatomy"},
    {"ref": "drimannabil", "label": "Dr. Iman Nabil Histology", "moduleHint": "", "subjectHint": "Histology"},
    {"ref": "MCQs_Pharma", "label": "Dr. Badawy Pharmacology MCQs", "moduleHint": "", "subjectHint": "Pharmacology"},
    {"ref": -1004336339648, "label": "Pharmacology - Dr. Badawy ASU", "moduleHint": "", "subjectHint": "Pharmacology"},
    {"ref": -1003752126184, "label": "Physiology 2nd Year (Dr. Mina Fathi)", "moduleHint": "year2-cvs", "subjectHint": "Physiology"},
    {"ref": -1003716399257, "label": "Parasitology 2nd Year (Dr. Khaled Habib)", "moduleHint": "", "subjectHint": "Parasitology"},
    {"ref": -1002925896666, "label": "Pulse ASU 2nd Year", "moduleHint": ""},
    {"ref": -1002592152005, "label": "Pulse Team ASU 2nd Year", "moduleHint": ""},
    {"ref": -1003024950171, "label": "Autocross ASU 2nd Students", "moduleHint": ""},
    {"ref": -1003198205684, "label": "Dr. Alaa Ahmed 2nd Year ASU", "moduleHint": ""},
    {"ref": -1003713183166, "label": "Dr. Marsafy General Pathology (Y1)", "moduleHint": "year1-general-pathology", "subjectHint": "Pathology"},
    {"ref": -1002584841329, "label": "Past Year Questions 1st Year ASU", "moduleHint": "year1-introduction"},
    {"ref": -1002114869672, "label": "AN QUIZ Locomotor Module ASU", "moduleHint": "year1-locomotor", "subjectHint": "Anatomy"},
    {"ref": "asumedmaterials", "label": "ASU Med Materials Archive", "moduleHint": ""},
]

MCQ_FILE_RE = re.compile(
    r"(mcq|mcqs|question|questions|exam|exams|quiz|quizzes|test|tests|formative|"
    r"assessment|assessments|bank|qbank|midterm|final|past|practice|solved|case|"
    r"review|attempt|answer|answers|key|"
    r"اسئلة|أسئلة|امتحان|امتحانات|كويز|نموذج|فورماتيف|بنك|تجميع|اجابات|إجابات)",
    re.IGNORECASE,
)

ESSAY_ONLY_RE = re.compile(
    r"\b(essay\s*only|written\s*only|written\s*questions|الأسئلة\s*المقالية|مقالي)\b",
    re.IGNORECASE,
)

URL_RE = re.compile(r"https?://[^\s<>\"'\)\]]+")


def is_blocked(url: str) -> bool:
    host = (urlsplit(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


async def make_client():
    from telethon import TelegramClient
    from telegram_materials.cli import AUTH_DIRECTORY, client_credentials

    api_id, api_hash = client_credentials(interactive=False)
    client = TelegramClient(str(AUTH_DIRECTORY / "account"), api_id, api_hash, flood_sleep_threshold=90)
    await client.connect()
    if not await client.is_user_authorized():
        raise RuntimeError("Telegram session is not authenticated.")
    return client


def msg_link(entity, msg_id: int) -> str:
    uname = getattr(entity, "username", None)
    if uname:
        return f"https://t.me/{uname}/{msg_id}"
    cid = str(getattr(entity, "id", "")).removeprefix("-100")
    return f"https://t.me/c/{cid}/{msg_id}"


def extract_spoilers(msg) -> list[str]:
    from telethon.tl.types import MessageEntitySpoiler

    text = msg.message or ""
    out = []
    for ent in (msg.entities or []):
        if isinstance(ent, MessageEntitySpoiler):
            # Telegram offsets are in UTF-16 code units
            raw = text.encode("utf-16-le")
            seg = raw[ent.offset * 2 : (ent.offset + ent.length) * 2].decode("utf-16-le", errors="ignore")
            if seg.strip():
                out.append(seg.strip())
    return out


async def scan_channels(
    out_dir: Path,
    limit_per_channel: int = 800,
    download_pdfs: bool = True,
    max_pdf_mb: float = 35.0,
    vote_quizzes: bool = False,
    only_refs: list[str] | None = None,
) -> None:
    from telethon.tl.types import DocumentAttributeFilename, MessageMediaDocument, MessageMediaPoll
    from telethon.tl.functions.messages import SendVoteRequest
    from telethon.errors import FloodWaitError

    client = await make_client()
    pdf_dir = out_dir / "pdfs" / "telegram"
    pdf_dir.mkdir(parents=True, exist_ok=True)

    pdf_records: list[dict] = []
    poll_records: list[dict] = []
    text_mcq_records: list[dict] = []
    drive_links: list[dict] = []

    seen_doc_ids = set()
    channels = DEFAULT_CHANNELS
    if only_refs:
        wanted = {r.lstrip("@").lower() for r in only_refs}
        channels = [c for c in DEFAULT_CHANNELS if str(c["ref"]).lower() in wanted or c["label"].lower() in wanted]
        # Allow arbitrary channel usernames passed via --only
        known = {str(c["ref"]).lower() for c in channels}
        for r in only_refs:
            clean = r.lstrip("@")
            if clean.lower() not in known:
                channels.append({"ref": int(clean) if clean.lstrip("-").isdigit() else clean, "label": clean, "moduleHint": ""})

    try:
        for ch in channels:
            ref = ch["ref"]
            label = ch["label"]
            try:
                entity = await client.get_entity(ref)
            except Exception as exc:
                print(f"[skip] {label} ({ref}): {exc}", flush=True)
                continue

            ch_title = getattr(entity, "title", None) or label
            ch_uname = getattr(entity, "username", None) or ""
            print(f"\nScanning {ch_title} (@{ch_uname or ref})...", flush=True)

            msg_count = 0
            ch_pdfs = 0
            ch_polls = 0
            ch_text = 0
            ch_drives = 0
            recent_headers: list[str] = []

            try:
                async for msg in client.iter_messages(entity, limit=limit_per_channel):
                    msg_count += 1
                    text = (msg.message or "").strip()
                    link = msg_link(entity, msg.id)

                    # Track short topic header messages (often posted just before a quiz/PDF batch)
                    if text and len(text) < 220 and not msg.media:
                        recent_headers = ([text] + recent_headers)[:3]

                    # 1. Discover Drive links (strictly excluding medluxury.vercel.app)
                    for url in URL_RE.findall(text):
                        url = url.rstrip(".,;:!)")
                        if is_blocked(url):
                            continue
                        if "drive.google.com" in url:
                            drive_links.append({
                                "channel": ch_title,
                                "username": ch_uname,
                                "messageId": msg.id,
                                "messageLink": link,
                                "url": url,
                                "caption": text[:400],
                                "moduleHint": ch.get("moduleHint", ""),
                                "subjectHint": ch.get("subjectHint", ""),
                            })
                            ch_drives += 1

                    # 2. Native Telegram Quiz Polls
                    if isinstance(msg.media, MessageMediaPoll):
                        poll = msg.media.poll
                        if getattr(poll, "quiz", False):
                            results = msg.media.results
                            correct_idx = None
                            solution = getattr(results, "solution", None) if results else None
                            if results and results.results:
                                for i, res in enumerate(results.results):
                                    if getattr(res, "correct", False):
                                        correct_idx = i
                                        break

                            # Optionally vote option 0 on unanswered public quiz polls to reveal official answer key & explanation
                            if correct_idx is None and vote_quizzes and poll.answers:
                                try:
                                    upd = await client(SendVoteRequest(peer=entity, msg_id=msg.id, options=[poll.answers[0].option]))
                                    await asyncio.sleep(0.35)
                                    # Extract PollResults from Updates
                                    for u in getattr(upd, "updates", []):
                                        res_obj = getattr(u, "results", None)
                                        if res_obj and getattr(res_obj, "results", None):
                                            solution = getattr(res_obj, "solution", None) or solution
                                            for i, r in enumerate(res_obj.results):
                                                if getattr(r, "correct", False):
                                                    correct_idx = i
                                                    break
                                            if correct_idx is not None:
                                                break
                                except FloodWaitError as fw:
                                    print(f"  [floodwait] sleeping {fw.seconds}s", flush=True)
                                    await asyncio.sleep(min(fw.seconds + 2, 120))
                                except Exception:
                                    pass

                            q_text = getattr(poll.question, "text", str(poll.question))
                            opts = [getattr(a.text, "text", str(a.text)) for a in poll.answers]
                            poll_records.append({
                                "channel": ch_title,
                                "username": ch_uname,
                                "messageId": msg.id,
                                "messageLink": link,
                                "date": msg.date.isoformat() if msg.date else "",
                                "question": q_text,
                                "choices": opts,
                                "answer": correct_idx,
                                "explanation": solution or "",
                                "contextHeaders": recent_headers,
                                "moduleHint": ch.get("moduleHint", ""),
                                "subjectHint": ch.get("subjectHint", ""),
                                "source": f"{ch_title} (Telegram Quiz)",
                            })
                            ch_polls += 1

                    # 3. PDF Documents
                    elif isinstance(msg.media, MessageMediaDocument) and msg.media.document:
                        doc = msg.media.document
                        fname = ""
                        for attr in (doc.attributes or []):
                            if isinstance(attr, DocumentAttributeFilename):
                                fname = attr.file_name or ""
                        mime = getattr(doc, "mime_type", "") or ""
                        is_pdf = mime == "application/pdf" or fname.lower().endswith(".pdf")
                        if is_pdf and doc.id not in seen_doc_ids:
                            combined = f"{fname} {text}"
                            # In dedicated MCQ/exam channels (e.g. Past Year Questions, MCQs_Pharma, AN QUIZ), take all PDFs; otherwise filter by MCQ keywords
                            dedicated = bool(re.search(r"mcq|quiz|اسئل|أسئل|امتحان|past", ch_title, re.I))
                            if (dedicated or MCQ_FILE_RE.search(combined)) and not (ESSAY_ONLY_RE.search(combined) and "mcq" not in combined.lower()):
                                size_mb = (doc.size or 0) / (1024 * 1024)
                                if size_mb <= max_pdf_mb:
                                    seen_doc_ids.add(doc.id)
                                    safe_ch = re.sub(r"[^a-zA-Z0-9_-]+", "_", ch_uname or str(ref))[:32]
                                    dest = pdf_dir / safe_ch / f"msg_{msg.id}_{doc.id}.pdf"
                                    dest.parent.mkdir(parents=True, exist_ok=True)
                                    downloaded = False
                                    if download_pdfs:
                                        if dest.is_file() and dest.stat().st_size > 256:
                                            downloaded = True
                                        else:
                                            try:
                                                await client.download_media(msg, file=str(dest))
                                                downloaded = dest.is_file() and dest.stat().st_size > 256
                                                await asyncio.sleep(0.25)
                                            except FloodWaitError as fw:
                                                print(f"  [floodwait] sleeping {fw.seconds}s", flush=True)
                                                await asyncio.sleep(min(fw.seconds + 2, 120))
                                            except Exception as exc:
                                                print(f"  [warn] pdf download msg {msg.id}: {exc}", flush=True)
                                    if downloaded or not download_pdfs:
                                        pdf_records.append({
                                            "origin": "telegram_channel",
                                            "channel": ch_title,
                                            "username": ch_uname,
                                            "messageId": msg.id,
                                            "messageLink": link,
                                            "date": msg.date.isoformat() if msg.date else "",
                                            "title": fname or f"Telegram PDF #{msg.id}",
                                            "caption": text[:600],
                                            "contextHeaders": recent_headers,
                                            "moduleId": ch.get("moduleHint", ""),
                                            "subject": ch.get("subjectHint", ""),
                                            "source": f"{ch_title} — {fname}" if fname else ch_title,
                                            "url": link,
                                            "path": str(dest) if downloaded else "",
                                            "sha256": sha256_file(dest) if downloaded else "",
                                        })
                                        ch_pdfs += 1

                    # 4. Formatted Text MCQs (with A/B/C/D options and answer or spoiler)
                    if text and len(text) >= 40 and re.search(r"(?m)^\s*(?:[a-eA-E][\)\.\-:]|[1-5][\)\.])\s+\S", text):
                        spoilers = extract_spoilers(msg)
                        has_ans = bool(spoilers or re.search(r"\b(ans(?:wer)?|correct|key)\s*[:=\-]", text, re.I))
                        if has_ans:
                            text_mcq_records.append({
                                "channel": ch_title,
                                "username": ch_uname,
                                "messageId": msg.id,
                                "messageLink": link,
                                "date": msg.date.isoformat() if msg.date else "",
                                "text": text,
                                "spoilers": spoilers,
                                "contextHeaders": recent_headers,
                                "moduleHint": ch.get("moduleHint", ""),
                                "subjectHint": ch.get("subjectHint", ""),
                                "source": f"{ch_title} (Telegram)",
                            })
                            ch_text += 1
            except Exception as exc:
                print(f"  [warn] error scanning {ch_title}: {exc}", flush=True)

            print(
                f"  -> {msg_count} msgs | {ch_pdfs} MCQ PDFs | {ch_polls} quiz polls | "
                f"{ch_text} text MCQs | {ch_drives} Drive links",
                flush=True,
            )
    finally:
        await client.disconnect()

    def write_jsonl(path: Path, items: list[dict]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as f:
            for item in items:
                f.write(json.dumps(item, ensure_ascii=False) + "\n")

    write_jsonl(out_dir / "telegram_pdf_manifest.jsonl", pdf_records)
    write_jsonl(out_dir / "telegram_polls.jsonl", poll_records)
    write_jsonl(out_dir / "telegram_text_mcqs.jsonl", text_mcq_records)
    write_jsonl(out_dir / "telegram_drive_links.jsonl", drive_links)
    print(
        f"\nDONE! Saved: {len(pdf_records)} PDFs, {len(poll_records)} quiz polls, "
        f"{len(text_mcq_records)} text MCQs, {len(drive_links)} Drive links."
    )


async def fetch_channel_range(
    out_dir: Path,
    channel_ref: str,
    min_id: int,
    max_id: int,
    tag: str,
    module_hint: str = "",
    subject_hint: str = "",
    vote_quizzes: bool = False,
    max_pdf_mb: float = 35.0,
) -> None:
    """Fetch MCQ PDFs, quiz polls, and text MCQs from a specific message-ID range of a Telegram channel."""
    from telethon.tl.types import DocumentAttributeFilename, MessageMediaDocument, MessageMediaPoll
    from telethon.tl.functions.messages import SendVoteRequest
    from telethon.errors import FloodWaitError

    client = await make_client()
    pdf_dir = out_dir / "pdfs" / "telegram" / tag
    pdf_dir.mkdir(parents=True, exist_ok=True)
    pdf_records: list[dict] = []
    poll_records: list[dict] = []
    text_records: list[dict] = []
    seen_doc_ids = set()

    try:
        ref = int(channel_ref) if channel_ref.lstrip("-").isdigit() else channel_ref.lstrip("@")
        entity = await client.get_entity(ref)
        ch_title = getattr(entity, "title", None) or channel_ref
        ch_uname = getattr(entity, "username", None) or ""
        print(f"Fetching range [{min_id}..{max_id}] from {ch_title} (@{ch_uname})...", flush=True)

        recent_headers: list[str] = []
        async for msg in client.iter_messages(entity, min_id=min_id, max_id=max_id, reverse=True):
            text = (msg.message or "").strip()
            link = msg_link(entity, msg.id)
            if text and len(text) < 250 and not msg.media:
                recent_headers = ([text] + recent_headers)[:3]

            if isinstance(msg.media, MessageMediaPoll) and getattr(msg.media.poll, "quiz", False):
                poll = msg.media.poll
                results = msg.media.results
                correct_idx = None
                solution = getattr(results, "solution", None) if results else None
                if results and results.results:
                    for i, res in enumerate(results.results):
                        if getattr(res, "correct", False):
                            correct_idx = i
                            break
                if correct_idx is None and vote_quizzes and poll.answers:
                    try:
                        upd = await client(SendVoteRequest(peer=entity, msg_id=msg.id, options=[poll.answers[0].option]))
                        await asyncio.sleep(0.35)
                        for u in getattr(upd, "updates", []):
                            res_obj = getattr(u, "results", None)
                            if res_obj and getattr(res_obj, "results", None):
                                solution = getattr(res_obj, "solution", None) or solution
                                for i, r in enumerate(res_obj.results):
                                    if getattr(r, "correct", False):
                                        correct_idx = i
                                        break
                                if correct_idx is not None:
                                    break
                    except FloodWaitError as fw:
                        await asyncio.sleep(min(fw.seconds + 2, 120))
                    except Exception:
                        pass
                q_text = getattr(poll.question, "text", str(poll.question))
                opts = [getattr(a.text, "text", str(a.text)) for a in poll.answers]
                poll_records.append({
                    "channel": ch_title,
                    "username": ch_uname,
                    "messageId": msg.id,
                    "messageLink": link,
                    "question": q_text,
                    "choices": opts,
                    "answer": correct_idx,
                    "explanation": solution or "",
                    "contextHeaders": recent_headers,
                    "moduleHint": module_hint,
                    "subjectHint": subject_hint,
                    "source": f"{ch_title} (Telegram Quiz)",
                })
            elif isinstance(msg.media, MessageMediaDocument) and msg.media.document:
                doc = msg.media.document
                fname = ""
                for attr in (doc.attributes or []):
                    if isinstance(attr, DocumentAttributeFilename):
                        fname = attr.file_name or ""
                mime = getattr(doc, "mime_type", "") or ""
                if (mime == "application/pdf" or fname.lower().endswith(".pdf")) and doc.id not in seen_doc_ids:
                    combined = f"{fname} {text} {' '.join(recent_headers)}"
                    if MCQ_FILE_RE.search(combined) and not (ESSAY_ONLY_RE.search(combined) and "mcq" not in combined.lower()):
                        if (doc.size or 0) / (1024 * 1024) <= max_pdf_mb:
                            seen_doc_ids.add(doc.id)
                            dest = pdf_dir / f"msg_{msg.id}_{doc.id}.pdf"
                            if not (dest.is_file() and dest.stat().st_size > 256):
                                try:
                                    await client.download_media(msg, file=str(dest))
                                    await asyncio.sleep(0.25)
                                except FloodWaitError as fw:
                                    await asyncio.sleep(min(fw.seconds + 2, 120))
                                except Exception as exc:
                                    print(f"  [warn] msg {msg.id}: {exc}", flush=True)
                                    continue
                            if dest.is_file() and dest.stat().st_size > 256:
                                pdf_records.append({
                                    "origin": "telegram_range",
                                    "channel": ch_title,
                                    "username": ch_uname,
                                    "messageId": msg.id,
                                    "messageLink": link,
                                    "title": fname or f"Telegram PDF #{msg.id}",
                                    "caption": text[:600],
                                    "contextHeaders": recent_headers,
                                    "moduleId": module_hint,
                                    "subject": subject_hint,
                                    "source": f"{ch_title} — {fname}" if fname else ch_title,
                                    "url": link,
                                    "path": str(dest),
                                    "sha256": sha256_file(dest),
                                })
                                print(f"  [pdf] #{msg.id} {fname[:70]}", flush=True)
            if text and len(text) >= 40 and re.search(r"(?m)^\s*(?:[a-eA-E][\)\.\-:]|[1-5][\)\.])\s+\S", text):
                spoilers = extract_spoilers(msg)
                if spoilers or re.search(r"\b(ans(?:wer)?|correct|key)\s*[:=\-]", text, re.I):
                    text_records.append({
                        "channel": ch_title,
                        "username": ch_uname,
                        "messageId": msg.id,
                        "messageLink": link,
                        "text": text,
                        "spoilers": spoilers,
                        "contextHeaders": recent_headers,
                        "moduleHint": module_hint,
                        "subjectHint": subject_hint,
                        "source": f"{ch_title} (Telegram)",
                    })
    finally:
        await client.disconnect()

    def dump(path: Path, items: list[dict]):
        with path.open("w", encoding="utf-8") as f:
            for it in items:
                f.write(json.dumps(it, ensure_ascii=False) + "\n")

    dump(out_dir / f"bot_range_{tag}_manifest.jsonl", pdf_records)
    if poll_records:
        dump(out_dir / f"telegram_polls_{tag}.jsonl", poll_records)
    if text_records:
        dump(out_dir / f"telegram_text_{tag}.jsonl", text_records)
    print(f"Range {tag} done: {len(pdf_records)} PDFs, {len(poll_records)} polls, {len(text_records)} text MCQs.")


async def discover_public_channels(out_dir: Path, queries: list[str]) -> None:
    """Search Telegram globally for public Egyptian medical university & teacher MCQ channels."""
    from telethon.tl.functions.contacts import SearchRequest

    client = await make_client()
    found: dict[int, dict] = {}
    try:
        for q in queries:
            try:
                res = await client(SearchRequest(q=q, limit=20))
                await asyncio.sleep(1.2)
            except Exception as exc:
                print(f"[warn] search {q!r}: {exc}", flush=True)
                continue
            for chat in (getattr(res, "chats", None) or []):
                uname = getattr(chat, "username", None)
                title = getattr(chat, "title", None) or ""
                if not uname or not title:
                    continue
                if chat.id not in found:
                    found[chat.id] = {
                        "id": chat.id,
                        "username": uname,
                        "title": title,
                        "participants": getattr(chat, "participants_count", 0) or 0,
                        "query": q,
                    }
    finally:
        await client.disconnect()

    items = sorted(found.values(), key=lambda x: -x["participants"])
    out_path = out_dir / "discovered_egyptian_channels.json"
    out_path.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Discovered {len(items)} public channels -> {out_path}")
    for it in items[:40]:
        print(f"  @{it['username']:32s} ({it['participants']:6d}) | {it['title'][:65]} [q={it['query']}]")


async def crawl_bot_mcqs(
    out_dir: Path,
    bot_username: str,
    routes: list[list[str]],
    module_hint: str = "",
    max_depth: int = 6,
    max_steps: int = 120,
) -> None:
    """Walk specific MCQ/exam/module menus of an Ain Shams Telegram bot and download PDFs."""
    from telethon.tl.types import DocumentAttributeFilename, MessageMediaDocument
    from telethon.errors import FloodWaitError

    client = await make_client()
    bot_dir = out_dir / "pdfs" / "bots" / bot_username.lstrip("@")
    bot_dir.mkdir(parents=True, exist_ok=True)

    records: list[dict] = []
    seen_doc_ids = set()
    steps_taken = 0

    SKIP_BUTTON_RE = re.compile(
        r"(back|رجوع|الرئيسي|main\s*menu|home|contact|تواصل|youtube|يوتيوب|record|ريكورد|video|فيديو|voice|صوت|audio|شرح|lecture|محاضر|slide|سلايد|book|كتاب|عملي|practical|histology\s*slide|museum|jar)",
        re.IGNORECASE,
    )
    PREFER_BUTTON_RE = re.compile(
        r"(mcq|exam|quiz|question|formative|assessment|bank|final|midterm|past|solved|revision|اسئل|أسئل|امتحان|كويز|فورماتيف|بنك|مراجع|تجميع)",
        re.IGNORECASE,
    )

    try:
        entity = await client.get_entity(bot_username)

        async def send_and_collect(text_or_cb, is_callback=False, msg_for_cb=None):
            nonlocal steps_taken
            steps_taken += 1
            before = await client.get_messages(entity, limit=1)
            last_id = before[0].id if before else 0
            try:
                if is_callback and msg_for_cb is not None:
                    await msg_for_cb.click(data=text_or_cb)
                else:
                    await client.send_message(entity, text_or_cb)
            except FloodWaitError as fw:
                await asyncio.sleep(min(fw.seconds + 2, 90))
                return []
            except Exception as exc:
                print(f"  [warn] bot action failed: {exc}", flush=True)
                return []
            await asyncio.sleep(2.2)
            # Collect newly arrived messages (or edited message for inline keyboard)
            new_msgs = []
            async for m in client.iter_messages(entity, min_id=last_id, limit=30):
                if m.out:
                    continue
                new_msgs.append(m)
            if not new_msgs and is_callback and msg_for_cb is not None:
                refreshed = await client.get_messages(entity, ids=msg_for_cb.id)
                if refreshed:
                    new_msgs = [refreshed]
            return list(reversed(new_msgs))

        def extract_buttons(msgs):
            buttons = []
            for m in reversed(msgs):
                if not m.buttons:
                    continue
                for row in m.buttons:
                    for btn in row:
                        label = (btn.text or "").strip()
                        if not label:
                            continue
                        if getattr(btn, "data", None):
                            buttons.append(("cb", label, btn.data, m))
                        elif not getattr(btn, "url", None):
                            buttons.append(("reply", label, label, m))
                if buttons:
                    break
            return buttons

        async def save_pdfs(msgs, crumbs: list[str]):
            for m in msgs:
                if isinstance(m.media, MessageMediaDocument) and m.media.document:
                    doc = m.media.document
                    fname = ""
                    for attr in (doc.attributes or []):
                        if isinstance(attr, DocumentAttributeFilename):
                            fname = attr.file_name or ""
                    mime = getattr(doc, "mime_type", "") or ""
                    if (mime == "application/pdf" or fname.lower().endswith(".pdf")) and doc.id not in seen_doc_ids:
                        combined = f"{fname} {' '.join(crumbs)}"
                        if ESSAY_ONLY_RE.search(fname) and "mcq" not in fname.lower():
                            continue
                        seen_doc_ids.add(doc.id)
                        dest = bot_dir / f"msg_{m.id}_{doc.id}.pdf"
                        if not (dest.is_file() and dest.stat().st_size > 256):
                            try:
                                await client.download_media(m, file=str(dest))
                                await asyncio.sleep(0.3)
                            except Exception as exc:
                                print(f"  [warn] download {fname}: {exc}", flush=True)
                                continue
                        if dest.is_file() and dest.stat().st_size > 256:
                            records.append({
                                "origin": "telegram_bot",
                                "bot": bot_username,
                                "messageId": m.id,
                                "title": fname or f"Bot PDF #{m.id}",
                                "caption": (m.message or "")[:400],
                                "breadcrumbs": crumbs,
                                "moduleId": module_hint,
                                "subject": "",
                                "source": f"{fname} (@{bot_username.lstrip('@')} / {' / '.join(crumbs[-3:])})",
                                "url": f"https://t.me/{bot_username.lstrip('@')}",
                                "path": str(dest),
                                "sha256": sha256_file(dest),
                            })
                            print(f"    [pdf] {fname} ({' > '.join(crumbs)})", flush=True)

        async def explore(route_prefix: list[str], visited_paths: set[tuple[str, ...]]):
            # Navigate from /start along route_prefix
            msgs = await send_and_collect("/start")
            crumbs = [bot_username]
            for step in route_prefix:
                btns = extract_buttons(msgs)
                match = next((b for b in btns if b[1].strip() == step.strip()), None)
                if not match:
                    match = next((b for b in btns if step.lower() in b[1].lower()), None)
                if not match:
                    print(f"  [warn] button {step!r} not found; available: {[b[1] for b in btns[:15]]}", flush=True)
                    return []
                kind, label, data, m_ref = match
                crumbs.append(label)
                msgs = await send_and_collect(data, is_callback=(kind == "cb"), msg_for_cb=m_ref)
                await save_pdfs(msgs, list(crumbs))
            return extract_buttons(msgs)

        # BFS over button paths starting from each requested route
        queue = [tuple(r) for r in routes]
        visited: set[tuple[str, ...]] = set()
        while queue and steps_taken < max_steps:
            path = queue.pop(0)
            if path in visited:
                continue
            visited.add(path)
            print(f"[bot @{bot_username}] path={list(path)} (steps={steps_taken}/{max_steps})", flush=True)
            btns = await explore(list(path), visited)
            if len(path) >= max_depth:
                continue
            # Enqueue promising child buttons (subjects, MCQ/exam folders)
            for kind, label, _, _ in btns:
                if SKIP_BUTTON_RE.search(label):
                    continue
                next_path = path + (label,)
                if next_path in visited:
                    continue
                # Prioritize MCQ/exam buttons first, also allow subject buttons at shallow depths
                if PREFER_BUTTON_RE.search(label):
                    queue.insert(0, next_path)
                elif len(path) <= len(routes[0]) + 1:
                    queue.append(next_path)
    finally:
        await client.disconnect()

    manifest_path = out_dir / f"bot_{bot_username.lstrip('@')}_manifest.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"\nBot @{bot_username} crawl done: {len(records)} PDFs saved -> {manifest_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan-channels", help="Scan Ain Shams Telegram channels for MCQ PDFs, quiz polls, and text MCQs")
    p_scan.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    p_scan.add_argument("--limit", type=int, default=800, help="Max messages to scan per channel")
    p_scan.add_argument("--no-download", action="store_true", help="Inventory only without downloading PDFs")
    p_scan.add_argument("--vote-quizzes", action="store_true", help="Answer public Telegram quiz polls to retrieve official correct option & solution")
    p_scan.add_argument("--only", nargs="*", help="Optional specific channel usernames or IDs to scan")

    p_bot = sub.add_parser("crawl-bot", help="Crawl MCQ/exam menus of an Ain Shams Telegram bot")
    p_bot.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    p_bot.add_argument("--bot", required=True, help="Bot username (e.g. ASUMedZonebot)")
    p_bot.add_argument("--route", action="append", default=[], help="Colon-separated route e.g. '2nd year:1st semester:CVS'")
    p_bot.add_argument("--module", default="", help="Module ID hint")
    p_bot.add_argument("--max-depth", type=int, default=6)
    p_bot.add_argument("--max-steps", type=int, default=120)

    p_range = sub.add_parser("fetch-range", help="Fetch MCQ PDFs/polls/text from a specific message ID range of a channel")
    p_range.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    p_range.add_argument("--channel", required=True, help="Channel username or numeric ID")
    p_range.add_argument("--min-id", type=int, required=True)
    p_range.add_argument("--max-id", type=int, required=True)
    p_range.add_argument("--tag", required=True, help="Short tag for output files")
    p_range.add_argument("--module", default="")
    p_range.add_argument("--subject", default="")
    p_range.add_argument("--vote-quizzes", action="store_true")

    p_disc = sub.add_parser("discover-public", help="Discover public Egyptian university and teacher medical MCQ channels")
    p_disc.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    p_disc.add_argument("--queries", nargs="*", default=[
        "kasr al ainy mcq",
        "kasr el ainy",
        "alexandria medicine mcq",
        "mansoura medicine mcq",
        "zagazig medicine mcq",
        "tanta medicine mcq",
        "dr nagi physiology",
        "dr sameh ghazy",
        "dr ahmed farid anatomy",
        "dr iman nabil",
        "dr wahdan anatomy",
        "dr ayman khanfour",
        "dr abdelmoteleb",
        "cvs mcq medicine",
        "respiratory mcq medicine",
        "blood module mcq",
    ])

    args = parser.parse_args()
    if args.cmd == "scan-channels":
        asyncio.run(
            scan_channels(
                args.out_dir,
                limit_per_channel=args.limit,
                download_pdfs=not args.no_download,
                vote_quizzes=args.vote_quizzes,
                only_refs=args.only,
            )
        )
    elif args.cmd == "crawl-bot":
        routes = [[seg.strip() for seg in r.split(":") if seg.strip()] for r in args.route] or [[]]
        asyncio.run(
            crawl_bot_mcqs(
                args.out_dir,
                bot_username=args.bot,
                routes=routes,
                module_hint=args.module,
                max_depth=args.max_depth,
                max_steps=args.max_steps,
            )
        )
    elif args.cmd == "fetch-range":
        asyncio.run(
            fetch_channel_range(
                args.out_dir,
                channel_ref=args.channel,
                min_id=args.min_id,
                max_id=args.max_id,
                tag=args.tag,
                module_hint=args.module,
                subject_hint=args.subject,
                vote_quizzes=args.vote_quizzes,
            )
        )
    elif args.cmd == "discover-public":
        asyncio.run(discover_public_channels(args.out_dir, args.queries))


if __name__ == "__main__":
    main()
