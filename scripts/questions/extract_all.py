"""Batch-extract verified MCQs from all harvested PDFs, Telegram polls, and Telegram text posts.

Automatically pairs companion question/answer PDFs (e.g. 'mcq nose.pdf' + 'answer of mcq nose.pdf'),
runs multi-strategy PDF MCQ extraction, parses Telegram quiz polls & text MCQs, and writes a
unified raw question pool to tmp/question-harvest/raw_questions.jsonl plus an extraction report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from pdf_mcq_extractor import (
    IMAGE_DEPENDENCY_RE,
    clean_text,
    extract_mcq_from_telegram_text,
    extract_mcqs_from_pdf,
    is_clean_text,
    parse_answer_key_only_pdf,
)

ROOT = Path(__file__).resolve().parents[2]
ANSWER_SHEET_RE = re.compile(
    r"(?:^|\b)(?:answers?\s*(?:of|for|to|key)?|model\s*answer|answer\s*key|key\s*of|اجابات|إجابات|نموذج\s*الاجابة)\b",
    re.IGNORECASE,
)


def _norm_key(name: str) -> str:
    s = Path(name).stem.lower()
    s = ANSWER_SHEET_RE.sub(" ", s)
    s = re.sub(r"\b(mcq|mcqs|questions?|bank|resp|respiratory|cvs|blood|pdf|part|set)\b", " ", s)
    s = re.sub(r"[^a-z0-9\u0600-\u06ff]+", " ", s)
    return " ".join(s.split())


def load_pdf_manifests(harvest_dir: Path) -> list[dict]:
    """Load and deduplicate all PDF manifest files in harvest_dir."""
    manifest_files = [
        harvest_dir / "db_pdf_manifest.jsonl",
        *sorted(harvest_dir.glob("telegram_pdf_manifest*.jsonl")),
        *sorted(harvest_dir.glob("bot_*_manifest.jsonl")),
    ]
    by_sha: dict[str, dict] = {}
    for mf in manifest_files:
        if not mf.is_file():
            continue
        for line in mf.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            p = rec.get("path", "")
            if not p or not Path(p).is_file():
                continue
            sha = rec.get("sha256")
            if not sha:
                sha = hashlib.sha256(Path(p).read_bytes()).hexdigest()
                rec["sha256"] = sha
            if sha not in by_sha:
                by_sha[sha] = rec
            else:
                cur = by_sha[sha]
                for field in ("moduleId", "subject", "author", "materialId"):
                    if not cur.get(field) and rec.get(field):
                        cur[field] = rec[field]
                if not cur.get("lessonIds") and rec.get("lessonIds"):
                    cur["lessonIds"] = rec["lessonIds"]
    return list(by_sha.values())


def pair_answer_pdfs(records: list[dict]) -> dict[str, dict]:
    """Pair companion answer-key-only PDFs with their question PDFs."""
    answer_candidates: list[tuple[dict, dict[int, str]]] = []
    for rec in records:
        title = f"{rec.get('docTitle', '')} {rec.get('title', '')}"
        if ANSWER_SHEET_RE.search(title):
            ans_map = parse_answer_key_only_pdf(Path(rec["path"]))
            if len(ans_map) >= 4:
                answer_candidates.append((rec, ans_map))

    paired: dict[str, dict] = {}
    for qrec in records:
        qtitle = f"{qrec.get('docTitle', '')} {qrec.get('title', '')}"
        if ANSWER_SHEET_RE.search(qtitle) and "question" not in qtitle.lower() and "with answers" not in qtitle.lower():
            continue
        qmat = qrec.get("materialId")
        qnorm = _norm_key(qrec.get("docTitle") or qrec.get("title") or "")
        best_map = None
        for arec, amap in answer_candidates:
            if arec["sha256"] == qrec["sha256"]:
                continue
            # Highest confidence: same Firestore material bundle
            if qmat and arec.get("materialId") == qmat:
                best_map = amap
                break
            anorm = _norm_key(arec.get("docTitle") or arec.get("title") or "")
            if qnorm and anorm and (qnorm == anorm or (len(qnorm) >= 4 and (qnorm in anorm or anorm in qnorm))):
                if not qrec.get("moduleId") or not arec.get("moduleId") or qrec["moduleId"] == arec["moduleId"]:
                    best_map = amap
                    break
        if best_map:
            paired[qrec["sha256"]] = best_map
    return paired


def _extract_one(args: tuple[dict, dict[int, str] | None]) -> tuple[dict, dict]:
    rec, ext_ans = args
    p = Path(rec["path"])
    if p.stat().st_size > 45 * 1024 * 1024:
        return rec, {"questions": [], "reason": "oversized_pdf", "pages": 0}
    source = clean_text(rec.get("source") or rec.get("title") or "ASU Med PDF")
    res = extract_mcqs_from_pdf(p, external_answers=ext_ans, source_label=source)
    return rec, res


def extract_telegram_polls(polls_path: Path) -> list[dict]:
    if not polls_path.is_file():
        return []
    out = []
    for line in polls_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        ans = rec.get("answer")
        if not isinstance(ans, int):
            continue
        stem = clean_text(rec.get("question", ""))
        if len(stem) < 12 or not is_clean_text(stem) or IMAGE_DEPENDENCY_RE.search(stem):
            continue
        opts = []
        seen = set()
        ok = True
        for raw_opt in (rec.get("choices") or []):
            t = clean_text(raw_opt)
            if not t or not is_clean_text(t) or t.casefold() in seen:
                ok = False
                break
            seen.add(t.casefold())
            opts.append({"text": t})
        if not ok or len(opts) < 2 or not (0 <= ans < len(opts)):
            continue
        item = {
            "text": stem,
            "choices": opts,
            "answer": ans,
            "source": clean_text(rec.get("source") or rec.get("channel") or "ASU Med Telegram Quiz"),
            "method": "telegram_quiz_poll",
            "meta": {
                "origin": "telegram_poll",
                "channel": rec.get("channel", ""),
                "username": rec.get("username", ""),
                "messageLink": rec.get("messageLink", ""),
                "moduleId": rec.get("moduleHint", ""),
                "subject": rec.get("subjectHint", ""),
                "contextHeaders": rec.get("contextHeaders", []),
            },
        }
        exp = clean_text(rec.get("explanation", ""))
        if exp and is_clean_text(exp):
            item["explanation"] = exp
        out.append(item)
    return out


def extract_telegram_texts(texts_path: Path) -> list[dict]:
    if not texts_path.is_file():
        return []
    out = []
    for line in texts_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        qs = extract_mcq_from_telegram_text(rec)
        for q in qs:
            q["meta"] = {
                "origin": "telegram_text",
                "channel": rec.get("channel", ""),
                "username": rec.get("username", ""),
                "messageLink": rec.get("messageLink", ""),
                "moduleId": rec.get("moduleHint", ""),
                "subject": rec.get("subjectHint", ""),
                "contextHeaders": rec.get("contextHeaders", []),
            }
            out.append(q)
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harvest-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--only-module", default="", help="Optional: only re-extract PDFs relevant to one module (e.g. year2-cvs)")
    args = parser.parse_args()

    pdf_records = load_pdf_manifests(args.harvest_dir)
    if args.only_module == "year2-cvs":
        pdf_records = [
            r for r in pdf_records
            if r.get("moduleId") == "year2-cvs"
            or any(k in (r.get("title") or "").lower() for k in (
                "cvs", "cardio", "heart", "vascular", "arteries", "veins", "cardiac",
                "lipid", "cholesterol", "fatty", "angina", "diuretic", "arrhythmia",
                "solve_it", "solve it", "formative", "embryo", "histo", "physio mcq",
            ))
        ]
    print(f"Loaded {len(pdf_records)} unique PDFs from manifests.", flush=True)

    paired = pair_answer_pdfs(pdf_records)
    print(f"Paired {len(paired)} question PDFs with companion answer-key PDFs.", flush=True)

    raw_questions: list[dict] = []
    report_rows: list[dict] = []
    method_counts = Counter()

    work = [(rec, paired.get(rec["sha256"])) for rec in pdf_records]
    done = 0
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futs = [pool.submit(_extract_one, item) for item in work]
        for fut in as_completed(futs):
            done += 1
            if done % 100 == 0 or done == len(work):
                print(f"  processed {done}/{len(work)} PDFs ({len(raw_questions)} MCQs so far)...", flush=True)
            rec, res = fut.result()
            qs = res.get("questions") or []
            for q in qs:
                method_counts[q.get("method", "unknown")] += 1
                q["meta"] = {
                    "origin": rec.get("origin", "pdf"),
                    "sha256": rec.get("sha256", ""),
                    "title": rec.get("title", ""),
                    "materialTitle": rec.get("materialTitle", ""),
                    "author": rec.get("author", ""),
                    "moduleId": rec.get("moduleId", ""),
                    "subject": rec.get("subject", ""),
                    "lessonIds": rec.get("lessonIds", []),
                    "url": rec.get("url", ""),
                    "breadcrumbs": rec.get("breadcrumbs", []),
                    "caption": rec.get("caption", ""),
                    "channel": rec.get("channel", ""),
                }
                raw_questions.append(q)
            report_rows.append({
                "sha256": rec.get("sha256", "")[:12],
                "origin": rec.get("origin", ""),
                "moduleId": rec.get("moduleId", ""),
                "subject": rec.get("subject", ""),
                "title": rec.get("title", "")[:90],
                "pages": res.get("pages", 0),
                "parsed": res.get("parsedTotal", 0),
                "extracted": len(qs),
                "reason": res.get("reason") or res.get("error") or "",
            })

    poll_qs = []
    for pf in [args.harvest_dir / "telegram_polls.jsonl", *sorted(args.harvest_dir.glob("telegram_polls_*.jsonl"))]:
        poll_qs.extend(extract_telegram_polls(pf))
    for q in poll_qs:
        method_counts["telegram_quiz_poll"] += 1
    raw_questions.extend(poll_qs)

    text_qs = []
    for tf in [args.harvest_dir / "telegram_text_mcqs.jsonl", *sorted(args.harvest_dir.glob("telegram_text_*.jsonl"))]:
        text_qs.extend(extract_telegram_texts(tf))
    for q in text_qs:
        method_counts["telegram_text"] += 1
    raw_questions.extend(text_qs)

    open_qs = []
    for open_file in (
        args.harvest_dir / "open_medqa_questions.jsonl",
        args.harvest_dir / "open_medmcqa_questions.jsonl",
    ):
        if open_file.is_file():
            for line in open_file.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    q = json.loads(line)
                    open_qs.append(q)
                    method_counts[q.get("method", "open_med")] += 1
    raw_questions.extend(open_qs)

    out_path = args.harvest_dir / "raw_questions.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for q in raw_questions:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")

    report_rows.sort(key=lambda r: (-r["extracted"], -r["parsed"]))
    report_path = args.harvest_dir / "extraction_report.json"
    report_path.write_text(json.dumps(report_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    pdfs_with_q = sum(1 for r in report_rows if r["extracted"] > 0)
    print(f"\n=== EXTRACTION SUMMARY ===")
    print(f"Total verified MCQs extracted: {len(raw_questions)}")
    print(f"  From PDFs: {len(raw_questions) - len(poll_qs) - len(text_qs)} (across {pdfs_with_q}/{len(report_rows)} PDFs)")
    print(f"  From Telegram Quiz Polls: {len(poll_qs)}")
    print(f"  From Telegram Text MCQs: {len(text_qs)}")
    print(f"  By method: {dict(method_counts)}")
    print(f"\nTop 25 yielding PDFs:")
    for r in report_rows[:25]:
        print(f"  {r['extracted']:4d} / {r['parsed']:4d} | [{r['moduleId'] or '?':18s}] {r['title']}")


if __name__ == "__main__":
    main()
