"""Harvest strictly curriculum-matched MCQs from free open-access medical exam datasets.

Downloads public open-access medical question banks (MedQA USMLE Step 1/2 4-option JSONL)
and filters them strictly through our Ain Shams curriculum taxonomy (lesson_taxonomy.py)
so only questions directly relevant to active Ain Shams modules and lessons are retained,
with explicit source attribution.
"""
from __future__ import annotations

import argparse
import json
import re
import urllib.request
from collections import Counter
from pathlib import Path

from lesson_taxonomy import classify_question
from pdf_mcq_extractor import IMAGE_DEPENDENCY_RE, clean_text, is_clean_text

ROOT = Path(__file__).resolve().parents[2]

MEDQA_URLS = [
    ("train", "https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options/resolve/main/phrases_no_exclude_train.jsonl"),
    ("test", "https://huggingface.co/datasets/GBaker/MedQA-USMLE-4-options/resolve/main/phrases_no_exclude_test.jsonl"),
]

MEDMCQA_URLS = [
    ("dev", "https://huggingface.co/datasets/lighteval/med_mcqa/resolve/main/dev.json"),
    ("train", "https://huggingface.co/datasets/lighteval/med_mcqa/resolve/main/train.json"),
]

MEDMCQA_SUBJECT_MAP = {
    "Anatomy": "Anatomy",
    "Physiology": "Physiology",
    "Biochemistry": "Biochemistry",
    "Pathology": "Pathology",
    "Pharmacology": "Pharmacology",
    "Microbiology": "Microbiology",
    "Medicine": "Clinical",
    "Pediatrics": "Clinical",
    "ENT": "Clinical",
}

# Pure basic-science subjects: NEVER pollute with USMLE Step 2 clinical MedQA vignettes or Medicine/Pediatrics MedMCQA rows
BASIC_SCIENCE_SUBJECTS = {"Anatomy", "Anatomy & Embryology", "Histology", "Physiology", "Biochemistry"}
CLINICAL_ALLOWED_SUBJECTS = {"Cardiology", "Pathology", "Pharmacology", "Microbiology", "Parasitology"}
INLINE_MULTI_RE = re.compile(r"\ba\)\s*\S.*?\bb\)\s*\S", re.I)
COMBO_OPT_RE = re.compile(r"^[a-e](?:[\s,/&]+[a-e])+$|^[a-e]{2,5}$", re.I)


def download_file(url: str, dest: Path) -> Path:
    if dest.is_file() and dest.stat().st_size > 10_000:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "ASUMedMaterials-OpenMedHarvest/1.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        with dest.open("wb") as out:
            while chunk := resp.read(1024 * 1024):
                out.write(chunk)
    return dest


def harvest_medqa(out_dir: Path, min_score: int = 12, max_per_lesson: int = 35) -> list[dict]:
    """Download MedQA USMLE 4-option JSONL and retain high-confidence ASU-lesson matches."""
    cache_dir = out_dir / "open_datasets" / "medqa"
    kept: list[dict] = []
    per_lesson_counts: Counter = Counter()
    seen_stems = set()

    for split, url in MEDQA_URLS:
        path = download_file(url, cache_dir / f"medqa_{split}.jsonl")
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            stem = clean_text(row.get("question", ""))
            if len(stem) < 20 or len(stem) > 1200 or not is_clean_text(stem) or IMAGE_DEPENDENCY_RE.search(stem):
                continue
            opts_dict = row.get("options") or {}
            ans_letter = (row.get("answer_idx") or "").strip().upper()
            if not isinstance(opts_dict, dict) or ans_letter not in opts_dict:
                continue
            ordered_keys = sorted(opts_dict.keys())
            choices = []
            ans_idx = None
            seen_opt = set()
            valid = True
            for i, k in enumerate(ordered_keys):
                txt = clean_text(str(opts_dict[k]))
                if not txt or not is_clean_text(txt) or txt.casefold() in seen_opt:
                    valid = False
                    break
                seen_opt.add(txt.casefold())
                choices.append({"text": txt})
                if k == ans_letter:
                    ans_idx = i
            if not valid or ans_idx is None or len(choices) < 2:
                continue

            norm_stem = stem.casefold()
            if norm_stem in seen_stems:
                continue

            choices_text = " ".join(c["text"] for c in choices)
            # Reject figure-dependent point labels (e.g. "Point I", "Point II")
            if all(re.fullmatch(r"(?:Point\s+[IVX0-9]+|[A-Za-z](?:[\s\-–/]+[A-Za-z])?)", c["text"], re.I) for c in choices):
                continue
            mod, subj, lid, score = classify_question(stem, choices_text)
            # Only keep high-confidence lesson-matched clinical/disease/drug questions from MedQA;
            # never pollute basic-science Anatomy/Histology/Physiology/Biochemistry lessons with USMLE clinical management vignettes
            if not lid or score < min_score or subj in BASIC_SCIENCE_SUBJECTS:
                continue
            if per_lesson_counts[lid] >= max_per_lesson:
                continue

            seen_stems.add(norm_stem)
            per_lesson_counts[lid] += 1
            kept.append({
                "text": stem,
                "choices": choices,
                "answer": ans_idx,
                "source": "MedQA — USMLE Step 1/2 Open Medical Bank",
                "method": "open_medqa",
                "meta": {
                    "origin": "open_medqa",
                    "moduleId": mod,
                    "subject": subj,
                    "lessonIds": [lid],
                    "title": f"MedQA ({row.get('meta_info', 'USMLE')})",
                    "score": score,
                },
            })

    out_path = out_dir / "open_medqa_questions.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for q in kept:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print(f"MedQA harvest: kept {len(kept)} high-confidence ASU-curriculum MCQs across {len(per_lesson_counts)} lessons -> {out_path}")
    return kept


def harvest_medmcqa(out_dir: Path, min_score: int = 8, max_per_lesson: int = 60, max_year1_per_subj: int = 80) -> list[dict]:
    """Download MedMCQA (AIIMS/NEET-PG open medical bank with explanations) and match to ASU lessons."""
    cache_dir = out_dir / "open_datasets" / "medmcqa"
    kept: list[dict] = []
    per_lesson_counts: Counter = Counter()
    year1_counts: Counter = Counter()
    seen_stems = set()

    for split, url in MEDMCQA_URLS:
        print(f"Downloading/reading MedMCQA {split}...", flush=True)
        path = download_file(url, cache_dir / f"medmcqa_{split}.jsonl")
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except Exception:
                    continue
                if row.get("choice_type") == "multi":
                    continue
                subj_raw = (row.get("subject_name") or "").strip()
                if subj_raw not in MEDMCQA_SUBJECT_MAP:
                    continue
                cop = row.get("cop")
                # Verified 1-based in lighteval/med_mcqa (1=opa, 2=opb, 3=opc, 4=opd)
                if type(cop) is not int or cop not in (1, 2, 3, 4):
                    continue
                ans_idx = cop - 1

                stem = clean_text(str(row.get("question") or ""))
                # Strip trailing exam-date tags like "September 2012", "AIIMS Nov 2015", "NEET 2018"
                stem = re.sub(
                    r"(?:\s*[\(\[]?\s*(?:AIIMS|NEET|PGI|JIPMER|DNB|FMGE|March|April|May|June|July|Aug|August|Sep|Sept|September|Oct|October|Nov|November|Dec|December|Jan|January|Feb|February)\s*(?:PG|UG|SS|Nov|May|June)?\s*(?:19|20)\d{2}\s*[\)\]]?\s*)+$",
                    "",
                    stem,
                    flags=re.I,
                ).strip()
                if len(stem) < 16 or len(stem) > 900 or not is_clean_text(stem) or IMAGE_DEPENDENCY_RE.search(stem):
                    continue
                if INLINE_MULTI_RE.search(stem):
                    continue
                raw_opts = [row.get("opa"), row.get("opb"), row.get("opc"), row.get("opd")]
                choices = []
                seen_opt = set()
                ok = True
                for ro in raw_opts:
                    txt = clean_text(str(ro or ""))
                    if not txt or not is_clean_text(txt) or len(txt) > 300 or txt.casefold() in seen_opt or COMBO_OPT_RE.fullmatch(txt):
                        ok = False
                        break
                    seen_opt.add(txt.casefold())
                    choices.append({"text": txt})
                if not ok or len(choices) != 4:
                    continue
                if all(re.fullmatch(r"(?:Point\s+[IVX0-9]+|[A-Za-z](?:[\s\-–/]+[A-Za-z])?)", c["text"], re.I) for c in choices):
                    continue

                norm_stem = stem.casefold()
                if norm_stem in seen_stems:
                    continue

                exp = clean_text(str(row.get("exp") or ""))
                # Strip redundant option-letter prefixes like "Ans: B. " or "Ans. (a) i.e. " so shuffled choices stay accurate
                exp = re.sub(r"^(?:Ans(?:wer)?\.?\s*[:=\-]?\s*\(?[A-Da-d]\)?\s*(?:i\.?e\.?|is)?\s*[\.\-:]?\s*)", "", exp, flags=re.I).strip()
                exp = re.sub(r"(?<=[a-z])(?=Ref\s*:)", " ", exp)
                # Prefer clean explanations (trim very long noisy textbook pastes)
                if len(exp) > 800:
                    exp = exp[:797].rsplit(" ", 1)[0] + "..."
                if not is_clean_text(exp):
                    exp = ""

                topic = str(row.get("topic_name") or "")
                choices_text = " ".join(c["text"] for c in choices)
                subj_hint = MEDMCQA_SUBJECT_MAP[subj_raw]
                # Indian NEET-PG groups Histology inside Anatomy: allow Anatomy rows to match Anatomy OR Histology
                if subj_hint == "Anatomy":
                    mod, subj, lid, score = classify_question(
                        stem,
                        choices_text,
                        subject_hint="",
                        title_context=f"{subj_raw} {topic}",
                    )
                    if subj not in ("Anatomy", "Anatomy & Embryology", "Histology"):
                        lid = None
                elif subj_hint == "Clinical":
                    mod, subj, lid, score = classify_question(
                        stem,
                        choices_text,
                        subject_hint="",
                        title_context=f"{subj_raw} {topic}",
                    )
                    if subj not in CLINICAL_ALLOWED_SUBJECTS:
                        lid = None
                else:
                    mod, subj, lid, score = classify_question(
                        stem,
                        choices_text,
                        subject_hint=subj_hint,
                        title_context=f"{subj_raw} {topic}",
                    )

                if lid and score >= min_score:
                    if per_lesson_counts[lid] >= max_per_lesson:
                        continue
                    seen_stems.add(norm_stem)
                    per_lesson_counts[lid] += 1
                    item = {
                        "text": stem,
                        "choices": choices,
                        "answer": ans_idx,
                        "source": f"MedMCQA ({subj_raw} Open Medical Exam Bank)",
                        "method": "open_medmcqa",
                        "meta": {
                            "origin": "open_medmcqa",
                            "moduleId": mod,
                            "subject": subj,
                            "lessonIds": [lid],
                            "title": f"MedMCQA {subj_raw}",
                            "score": score,
                        },
                    }
                    if exp:
                        item["explanation"] = exp
                    kept.append(item)
                elif mod == "year1-introduction" and subj_hint and year1_counts[subj_hint] < max_year1_per_subj and exp:
                    seen_stems.add(norm_stem)
                    year1_counts[subj_hint] += 1
                    item = {
                        "text": stem,
                        "choices": choices,
                        "answer": ans_idx,
                        "source": f"MedMCQA ({subj_raw} Open Medical Exam Bank)",
                        "method": "open_medmcqa",
                        "meta": {
                            "origin": "open_medmcqa",
                            "moduleId": "year1-introduction",
                            "subject": subj_hint,
                            "lessonIds": [],
                            "title": f"MedMCQA {subj_raw}",
                            "score": score,
                        },
                    }
                    item["explanation"] = exp
                    kept.append(item)

    out_path = out_dir / "open_medmcqa_questions.jsonl"
    with out_path.open("w", encoding="utf-8") as f:
        for q in kept:
            f.write(json.dumps(q, ensure_ascii=False) + "\n")
    print(f"MedMCQA harvest: kept {len(kept)} MCQs across {len(per_lesson_counts)} lessons + {sum(year1_counts.values())} Year 1 -> {out_path}")
    return kept


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    parser.add_argument("--source", choices=["medqa", "medmcqa", "all"], default="all")
    parser.add_argument("--min-score", type=int, default=10)
    parser.add_argument("--max-per-lesson", type=int, default=45)
    args = parser.parse_args()
    if args.source in ("medqa", "all"):
        harvest_medqa(args.out_dir, min_score=args.min_score, max_per_lesson=args.max_per_lesson)
    if args.source in ("medmcqa", "all"):
        harvest_medmcqa(args.out_dir, min_score=max(7, args.min_score - 2), max_per_lesson=args.max_per_lesson)


if __name__ == "__main__":
    main()
