"""Harvest exam and MCQ PDFs from our Firestore catalogue, local staging, and Google Drive.

Outputs a unified manifest (tmp/question-harvest/pdf_manifest.jsonl) with exact
source provenance for every PDF so downstream extractors can credit the source
in the UI. Strictly excludes blocked domains such as medluxury.vercel.app.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "telegram-materials"))

BLOCKED_DOMAINS = {"medluxury.vercel.app"}

MCQ_KEYWORDS = re.compile(
    r"(mcq|mcqs|question|questions|exam|exams|quiz|quizzes|test|tests|formative|"
    r"assessment|assessments|bank|qbank|midterm|final|past\s*paper|practice|"
    r"solved|case|cases|review|attempt|answer|answers|key|"
    r"اسئلة|أسئلة|امتحان|امتحانات|كويز|نموذج|فورماتيف|بنك|تجميع|اجابات|إجابات)",
    re.IGNORECASE,
)

ESSAY_ONLY = re.compile(
    r"\b(essay\s*only|written\s*only|written\s*questions|college\s*essay|essay\s*questions|الأسئلة\s*المقالية|مقالي)\b",
    re.IGNORECASE,
)

OTHER_MODULE_EXCLUDE = re.compile(
    r"\b(renal|git|gastro|cns|neuro|endocrine|reproductive|musculoskeletal|urinary|special\s*sense)\b",
    re.IGNORECASE,
)


def is_blocked(url: str) -> bool:
    if not url:
        return False
    host = (urlsplit(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in BLOCKED_DOMAINS)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()


def is_valid_pdf(path: Path) -> bool:
    if not path.is_file() or path.stat().st_size < 256:
        return False
    with path.open("rb") as f:
        head = f.read(16)
    return b"%PDF-" in head


def download_url(url: str, dest: Path, timeout: int = 45) -> bool:
    if dest.is_file() and is_valid_pdf(dest):
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ASUMedMaterials-QuestionHarvest/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(120 * 1024 * 1024)
        if b"%PDF-" not in data[:64]:
            return False
        dest.write_bytes(data)
        return True
    except Exception as exc:
        print(f"  [warn] download failed for {url[:80]}: {exc}", flush=True)
        return False


def harvest_r2_pdfs(catalogue: dict, out_dir: Path, include_all: bool = False) -> list[dict]:
    """Download exam/MCQ PDFs already hosted on asumed.eduvour.com."""
    r2_dir = out_dir / "pdfs" / "r2"
    r2_dir.mkdir(parents=True, exist_ok=True)

    # Map materialId -> list of lessonIds from material_lesson_links
    mat_lessons: dict[str, list[str]] = {}
    for link in catalogue.get("material_lesson_links", []):
        mat_lessons.setdefault(link["materialId"], []).append(link["lessonId"])

    tasks = []
    seen_urls = set()
    for m in catalogue["materials"]:
        mid = m.get("moduleId", "")
        title = m.get("title", "")
        cat = m.get("category", "")
        author = m.get("author", "") or ""
        subject = m.get("subject", "") or ""
        lesson_ids = list(dict.fromkeys(([m["lessonId"]] if m.get("lessonId") else []) + mat_lessons.get(m["id"], [])))

        doc_entries = []
        if m.get("documents"):
            for doc in m["documents"]:
                if doc.get("url"):
                    doc_entries.append((doc.get("title") or title, doc["url"]))
        elif m.get("url"):
            doc_entries.append((title, m["url"]))

        for doc_title, url in doc_entries:
            if not isinstance(url, str) or not url.startswith("http") or is_blocked(url):
                continue
            parts = urlsplit(url)
            if "asumed.eduvour.com" not in (parts.hostname or "").lower() or not parts.path.lower().endswith(".pdf"):
                continue
            if url in seen_urls:
                continue
            combined_title = f"{title} — {doc_title}" if doc_title != title else title
            is_mcq = cat == "exams" or bool(MCQ_KEYWORDS.search(combined_title))
            if not include_all and not is_mcq:
                continue
            if ESSAY_ONLY.search(combined_title) and "mcq" not in combined_title.lower():
                continue
            seen_urls.add(url)
            key = hashlib.sha256(url.encode()).hexdigest()[:16]
            dest = r2_dir / f"{key}.pdf"
            source_label = f"{author} — {title}" if author and author.lower() not in title.lower() else title
            tasks.append((url, dest, {
                "origin": "database_r2",
                "materialId": m["id"],
                "moduleId": mid,
                "subject": subject,
                "lessonIds": lesson_ids,
                "title": combined_title,
                "docTitle": doc_title,
                "materialTitle": title,
                "author": author,
                "category": cat,
                "source": source_label,
                "url": url,
                "path": str(dest),
            }))

    records = []
    print(f"Downloading {len(tasks)} R2 PDFs...", flush=True)
    with ThreadPoolExecutor(max_workers=8) as pool:
        futs = {pool.submit(download_url, url, dest): meta for url, dest, meta in tasks}
        for fut in as_completed(futs):
            meta = futs[fut]
            if fut.result():
                meta["sha256"] = sha256_file(Path(meta["path"]))
                records.append(meta)
    print(f"  -> {len(records)}/{len(tasks)} R2 PDFs ready.", flush=True)
    return records


def harvest_local_respiratory_stage(stage_dir: Path) -> list[dict]:
    """Index already-downloaded MCQ/exam PDFs from tmp/telegram-materials/respiratory."""
    db_path = stage_dir / "stage.sqlite3"
    if not db_path.is_file():
        return []
    conn = sqlite3.connect(db_path)
    occ_map: dict[str, list[str]] = {}
    for eid, ctx in conn.execute("SELECT entry_id, context FROM occurrences"):
        occ_map.setdefault(eid, []).append(ctx)

    records = []
    seen_sha = set()
    for eid, raw in conn.execute("SELECT id, payload FROM entries"):
        d = json.loads(raw)
        if d.get("kind") != "file" or not (d.get("file") or "").lower().endswith(".pdf"):
            continue
        pdf_path = stage_dir / d["file"]
        if not is_valid_pdf(pdf_path):
            continue
        title = d.get("title") or pdf_path.name
        ctxs = occ_map.get(eid, [])
        ctx_text = " ".join(ctxs)
        combined = f"{title} {ctx_text}"
        if not MCQ_KEYWORDS.search(combined):
            continue
        if ESSAY_ONLY.search(title) and "mcq" not in title.lower():
            continue
        # Filter out explicitly non-respiratory PDFs unless CVS is explicitly named
        if OTHER_MODULE_EXCLUDE.search(title) and not re.search(r"resp|cvs|cardio|heart|lung|thorax|blood", title, re.I):
            continue
        sha = d.get("sha256") or sha256_file(pdf_path)
        if sha in seen_sha:
            continue
        seen_sha.add(sha)

        # Infer moduleId (note: "MCQ physio CVS & Respiration" covers both!)
        module_id = "year2-respiratory"
        if re.search(r"\b(cvs|cardio|cardiovascular)\b", title, re.I) and not re.search(r"\b(resp|respiratory|respiration)\b", title, re.I):
            module_id = "year2-cvs"

        # Clean breadcrumb for source attribution
        bot_source = "ASU Telegram Bot"
        if ctxs:
            try:
                crumbs = json.loads(ctxs[0])
                if isinstance(crumbs, list) and crumbs:
                    bot_source = " / ".join(str(c) for c in crumbs[:4])
            except Exception:
                bot_source = ctxs[0][:100]

        records.append({
            "origin": "local_telegram_stage",
            "entryId": eid,
            "moduleId": module_id,
            "subject": "",
            "lessonIds": [],
            "title": title,
            "docTitle": title,
            "materialTitle": title,
            "author": "",
            "category": "exams",
            "source": f"{title} ({bot_source})",
            "url": (d.get("sourceUrls") or [""])[0],
            "path": str(pdf_path),
            "sha256": sha,
            "breadcrumbs": ctxs[:3],
        })
    conn.close()
    print(f"Indexed {len(records)} local respiratory/CVS MCQ PDFs from {stage_dir}.", flush=True)
    return records


def extract_drive_id(url: str) -> tuple[str | None, str | None]:
    """Return ('file'|'folder', id) for a Google Drive URL."""
    m = re.search(r"/folders/([a-zA-Z0-9_-]{10,})", url)
    if m:
        return "folder", m.group(1)
    m = re.search(r"/file/d/([a-zA-Z0-9_-]{10,})", url)
    if m:
        return "file", m.group(1)
    m = re.search(r"[?&]id=([a-zA-Z0-9_-]{10,})", url)
    if m:
        return "file", m.group(1)
    return None, None


def list_public_drive_folder(folder_id: str, max_depth: int = 3) -> list[dict]:
    """Recursively enumerate a public Google Drive folder using gdown's embedded view parser."""
    from gdown.download import _get_session
    from gdown.download_folder import _parse_embedded_folder_view

    files_found: list[dict] = []
    visited = set()

    def walk(fid: str, crumbs: list[str], depth: int) -> None:
        if fid in visited or depth > max_depth:
            return
        visited.add(fid)
        session = None
        try:
            session, _ = _get_session(proxy=None, use_cookies=False, user_agent="Mozilla/5.0", cookies_file=None)
            root, children = _parse_embedded_folder_view(sess=session, folder_id=fid, verify=True, timeout=25)
        except Exception as exc:
            print(f"  [warn] drive folder {fid} ({'/'.join(crumbs)}): {exc}", flush=True)
            return
        finally:
            if session:
                session.close()
        folder_name = str(root or fid)
        next_crumbs = crumbs + [folder_name] if folder_name and folder_name != fid else crumbs
        for child_id, cname, ctype in children:
            cname = str(cname or "")
            ctype = str(ctype or "")
            if ctype == "application/vnd.google-apps.folder" or "folder" in ctype.lower():
                walk(child_id, next_crumbs, depth + 1)
            elif cname.lower().endswith(".pdf") or "pdf" in ctype.lower():
                files_found.append({
                    "id": child_id,
                    "name": cname,
                    "breadcrumbs": next_crumbs,
                    "url": f"https://drive.google.com/file/d/{child_id}/view",
                })

    walk(folder_id, [], 0)
    return files_found


def download_drive_file(file_id: str, dest: Path) -> bool:
    if dest.is_file() and is_valid_pdf(dest):
        return True
    dest.parent.mkdir(parents=True, exist_ok=True)
    import gdown
    url = f"https://drive.google.com/file/d/{file_id}/view"
    try:
        with dest.open("wb") as handle:
            gdown.download(url=url, output=handle, quiet=True, use_cookies=False, timeout=(20, 60))
        if is_valid_pdf(dest):
            return True
        dest.unlink(missing_ok=True)
        return False
    except Exception as exc:
        print(f"  [warn] gdown failed for {file_id}: {exc}", flush=True)
        dest.unlink(missing_ok=True)
        return False


def harvest_drive_pdfs(catalogue: dict, out_dir: Path, max_files: int = 250) -> list[dict]:
    """Enumerate and download exam/MCQ PDFs from Google Drive links in our database."""
    drive_dir = out_dir / "pdfs" / "drive"
    drive_dir.mkdir(parents=True, exist_ok=True)

    candidates: list[dict] = []
    seen_file_ids = set()

    for m in catalogue["materials"]:
        mid = m.get("moduleId", "")
        if mid.endswith("-reference-books"):
            continue
        title = m.get("title", "")
        cat = m.get("category", "")
        author = m.get("author", "") or ""
        subject = m.get("subject", "") or ""
        url = m.get("url", "")
        if not isinstance(url, str) or "drive.google.com" not in url or is_blocked(url):
            continue
        is_exam = cat == "exams" or bool(MCQ_KEYWORDS.search(title))
        if not is_exam:
            continue
        if ESSAY_ONLY.search(title) and "mcq" not in title.lower():
            continue

        kind, did = extract_drive_id(url)
        if not did:
            continue
        if kind == "file":
            if did in seen_file_ids:
                continue
            seen_file_ids.add(did)
            candidates.append({
                "fileId": did,
                "moduleId": mid,
                "subject": subject,
                "lessonIds": [m["lessonId"]] if m.get("lessonId") else [],
                "title": title,
                "docTitle": title,
                "materialTitle": title,
                "author": author,
                "category": cat,
                "source": f"{author} — {title}" if author else title,
                "url": url,
            })
        elif kind == "folder":
            print(f"Listing Drive folder [{mid}] {title[:60]} ({did})...", flush=True)
            found = list_public_drive_folder(did, max_depth=3)
            print(f"  -> {len(found)} PDFs discovered", flush=True)
            for item in found:
                fid = item["id"]
                if fid in seen_file_ids:
                    continue
                fname = item["name"]
                crumb_str = " / ".join(item["breadcrumbs"])
                if ESSAY_ONLY.search(fname) and "mcq" not in fname.lower():
                    continue
                seen_file_ids.add(fid)
                candidates.append({
                    "fileId": fid,
                    "moduleId": mid,
                    "subject": subject,
                    "lessonIds": [],
                    "title": fname,
                    "docTitle": fname,
                    "materialTitle": title,
                    "author": author,
                    "category": "exams",
                    "source": f"{fname} ({crumb_str})" if crumb_str else f"{fname} ({title})",
                    "url": item["url"],
                    "breadcrumbs": item["breadcrumbs"],
                })

    print(f"Downloading up to {min(len(candidates), max_files)} Google Drive PDFs (of {len(candidates)} found)...", flush=True)
    records = []
    consec_fail = 0
    for item in candidates[:max_files]:
        dest = drive_dir / f"{item['fileId']}.pdf"
        already_cached = dest.is_file() and is_valid_pdf(dest)
        if already_cached:
            ok = True
        elif consec_fail >= 12:
            continue
        else:
            ok = download_drive_file(item["fileId"], dest)
            consec_fail = 0 if ok else consec_fail + 1
        if ok:
            item["origin"] = "database_drive"
            item["path"] = str(dest)
            item["sha256"] = sha256_file(dest)
            records.append(item)
    print(f"  -> {len(records)} Google Drive PDFs ready.", flush=True)
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=ROOT / "tmp" / "question-harvest" / "catalogue.json")
    parser.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    parser.add_argument("--skip-r2", action="store_true")
    parser.add_argument("--skip-local", action="store_true")
    parser.add_argument("--skip-drive", action="store_true")
    parser.add_argument("--max-drive-files", type=int, default=300)
    args = parser.parse_args()

    catalogue = json.loads(args.snapshot.read_text(encoding="utf-8"))
    all_records: list[dict] = []

    if not args.skip_r2:
        all_records.extend(harvest_r2_pdfs(catalogue, args.out_dir))
    if not args.skip_local:
        all_records.extend(harvest_local_respiratory_stage(ROOT / "tmp" / "telegram-materials" / "respiratory"))
    if not args.skip_drive:
        all_records.extend(harvest_drive_pdfs(catalogue, args.out_dir, max_files=args.max_drive_files))

    # Deduplicate by sha256 while merging metadata
    by_sha: dict[str, dict] = {}
    for rec in all_records:
        sha = rec["sha256"]
        if sha not in by_sha:
            by_sha[sha] = rec
        else:
            existing = by_sha[sha]
            # Prefer records with lessonIds / subject / author
            if not existing.get("lessonIds") and rec.get("lessonIds"):
                existing["lessonIds"] = rec["lessonIds"]
            if not existing.get("subject") and rec.get("subject"):
                existing["subject"] = rec["subject"]
            if not existing.get("author") and rec.get("author"):
                existing["author"] = rec["author"]

    manifest_path = args.out_dir / "db_pdf_manifest.jsonl"
    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    with manifest_path.open("w", encoding="utf-8") as f:
        for rec in by_sha.values():
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print(f"\nWrote {len(by_sha)} unique PDFs to {manifest_path}")


if __name__ == "__main__":
    main()
