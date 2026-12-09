"""Classify, deduplicate, validate, and package harvested MCQs into publishable bank exports.

Produces cleanly attributed question banks:
  1. Lesson-level banks:
     - 'asu-egypt-mcqs': Authentic Ain Shams & Egyptian university / teacher MCQs
     - 'open-medical-bank': Curriculum-matched open medical exam questions (MedMCQA & MedQA) with explanations
  2. Module-level Past Papers ('assessment-...'): Named faculty exams and formatives
  3. Module-level Teacher & Other-University Banks (with teacher, subject, and source):
     Recognized Ain Shams and other Egyptian university teachers/booklets
     (Kasr Al Ainy, Alexandria University, Dr. Abdelhameed, Dr. Zahra, Dr. Omar,
     Dr. Hegazy, Dr. Khalifa, Dr. Tarek, Dr. Ayman Ibrahim, Dr. Alaa, Dr. Osama,
     Dr. Nagi, Dr. Iman Nabil, Dr. Sameh Ghazy, Dr. Wahdan, MedZone, Sahwa, etc.)
  4. Module-level Subject Banks for Year 1 modules (which do not have individual lesson pages).

Reads:
  - tmp/question-harvest/catalogue.json
  - tmp/question-harvest/raw_questions.jsonl

Produces:
  - tmp/question-harvest/exports/batch_*.json (ready for scripts/publish-question-banks.py)
  - tmp/question-harvest/coverage_report.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
import urllib.request
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

from lesson_taxonomy import _COMPILED_MODULES, classify_question, normalize_subject

ROOT = Path(__file__).resolve().parents[2]

# Verified Ain Shams & Other Egyptian University Teachers / Medical Teams
# (pattern, canonical_teacher_display_name, university_or_source_tag)
TEACHER_PATTERNS: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"\b(kasr\s*al\s*ainy|kasr\s*el\s*ainy|elqasr|qasr\s*el\s*ainy)\b|قصر\s*العين|القصر\s*العين", re.I), "Kasr Al Ainy (Cairo University)", "Kasr Al Ainy — Cairo University"),
    (re.compile(r"\b(alexandria|alex[_\s-]*(?:resp|cvs|blood|anat|physio|histo|patho|pharma|bio|micro|para))\b|اسكندري[هة]|إسكندري[هة]", re.I), "Alexandria University", "Alexandria University Faculty of Medicine"),
    (re.compile(r"\b(mansoura)\b|المنصور[هة]|منصور[هة]", re.I), "Mansoura University", "Mansoura University Faculty of Medicine"),
    (re.compile(r"\b(menoufia|monoufia|menofia)\b|المنوفي[هة]|منوفي[هة]", re.I), "Menoufia University", "Menoufia University Faculty of Medicine"),
    (re.compile(r"\b(tanta)\b|طنطا", re.I), "Tanta University", "Tanta University Faculty of Medicine"),
    (re.compile(r"\b(zagazig)\b|الزقازيق|زقازيق", re.I), "Zagazig University", "Zagazig University Faculty of Medicine"),
    (re.compile(r"\b(assiut|asyut)\b|اسيوط|أسيوط", re.I), "Assiut University", "Assiut University Faculty of Medicine"),
    (re.compile(r"\b(azhar|al.?azhar)\b|الازهر|الأزهر", re.I), "Al-Azhar University", "Al-Azhar University Faculty of Medicine"),
    (re.compile(r"\b(benha|banha)\b|بنها", re.I), "Benha University", "Benha University Faculty of Medicine"),
    (re.compile(r"\b(suez\s*canal)\b|قناة\s*السويس", re.I), "Suez Canal University", "Suez Canal University Faculty of Medicine"),
    (re.compile(r"\b(sohag|minia|minya|fayoum|beni\s*suef|helwan|kafrelsheikh)\b|سوهاج|المنيا|الفيوم|بني\s*سويف|حلوان|كفر\s*الشيخ", re.I), "Egyptian Medical Universities", "Egyptian Medical Universities Question Bank"),
    (re.compile(r"\b(abbas.*elqasr|elqasr.*abbas)\b", re.I), "Dr. Abbas (Kasr Al Ainy)", "Dr. Abbas — Kasr Al Ainy"),
    (re.compile(r"\b(nagi|naji)\b", re.I), "Dr. Nagi Iskander", "Dr. Nagi Iskander — Physiology"),
    (re.compile(r"\b(iman\s*nabil)\b", re.I), "Dr. Iman Nabil (Alexandria)", "Dr. Iman Nabil — Alexandria Histology"),
    (re.compile(r"\b(sameh\s*ghazy)\b", re.I), "Dr. Sameh Ghazy", "Dr. Sameh Ghazy — Anatomy"),
    (re.compile(r"\b(wahdan)\b", re.I), "Dr. Wahdan", "Dr. Wahdan — Anatomy"),
    (re.compile(r"\b(ahmed\s*farid)\b", re.I), "Dr. Ahmed Farid", "Dr. Ahmed Farid — Anatomy"),
    (re.compile(r"\b(ayman\s*khanfour)\b", re.I), "Dr. Ayman Khanfour", "Dr. Ayman Khanfour — Anatomy"),
    (re.compile(r"\b(ahmed\s*essam)\b|د\.?\s*عصام", re.I), "Dr. Ahmed Essam", "Dr. Ahmed Essam — Microbiology & Immunology"),
    (re.compile(r"\b(elsayed\s*emara|el[\s\-]?sayed\s*emara)\b", re.I), "Dr. Elsayed Emara", "Dr. Elsayed Emara — Physiology"),
    (re.compile(r"\b(elsherif|elshiref|el[\s\-]?sharif)\b", re.I), "Dr. Mohamed El-Sherif", "Dr. Mohamed El-Sherif — Physiology"),
    (re.compile(r"\b(khaled\s*abd\s*el[\s\-]?sater)\b", re.I), "Dr. Khaled Abd El-Sater", "Dr. Khaled Abd El-Sater — Physiology"),
    (re.compile(r"\b(dr\.?\s*marwa|marwa\s*22)\b", re.I), "Dr. Marwa", "Dr. Marwa — Biochemistry"),
    (re.compile(r"\b(abdel[\s\-]?ham[ie]+d|abdul[\s\-]?ham[ie]+d)\b", re.I), "Dr. Abdelhameed", "Dr. Abdelhameed — Physiology"),
    (re.compile(r"\b(alarabi|al[\s\-]?arabi)\b", re.I), "Dr. Ahmad Alarabi", "Dr. Ahmad Alarabi — Physiology"),
    (re.compile(r"\b(mohamed\s*fayez|محمد\s*فايز)\b", re.I), "Dr. Mohamed Fayez", "Dr. Mohamed Fayez — Physiology"),
    (re.compile(r"\b(osama)\b", re.I), "Dr. Osama", "Dr. Osama — Physiology"),
    (re.compile(r"\b(shorb[ao]?gy|el[\s\-]?shorbagy)\b", re.I), "Dr. Mohamed El-Shorbagy", "Dr. Mohamed El-Shorbagy — Pharmacology"),
    (re.compile(r"\b(badawy)\b", re.I), "Dr. Badawy", "Dr. Badawy — Pharmacology"),
    (re.compile(r"\b(alaa\s*abou\s*taleb|\balaa\b)\b", re.I), "Dr. Alaa Abou Taleb", "Dr. Alaa Abou Taleb"),
    (re.compile(r"\b(shaae?ir|el[\.\s\-]?shaae?ir)\b", re.I), "Dr. El-Shaaer", "Dr. El-Shaaer — Pharmacology"),
    (re.compile(r"\b(khalifa)\b", re.I), "Dr. Abdelrahman Khalifa", "Dr. Abdelrahman Khalifa — Pathology"),
    (re.compile(r"\b(hegazy)\b", re.I), "Dr. Mohamed Hegazy", "Dr. Mohamed Hegazy"),
    (re.compile(r"\b(el\s*nemr|elnemr)\b", re.I), "Dr. Ahmed El Nemr", "Dr. Ahmed El Nemr — Pathology"),
    (re.compile(r"\b(tarek|dr\.?\s*tark)\b", re.I), "Dr. Tarek", "Dr. Tarek — Pathology"),
    (re.compile(r"\b(abu[\s\-]?bakr)\b", re.I), "Dr. Abu-Bakr", "Dr. Abu-Bakr — Pathology"),
    (re.compile(r"\b(zahra)\b", re.I), "Dr. Ahmed Zahra", "Dr. Ahmed Zahra — Histology"),
    (re.compile(r"\b(gehan)\b", re.I), "Dr. Gehan", "Dr. Gehan — Histology"),
    (re.compile(r"\b(dr\.?\s*omar|\bomar\b)\b", re.I), "Dr. Omar", "Dr. Omar — Biochemistry"),
    (re.compile(r"\b(bashee?r|a\.?\s*bashee?r)\b", re.I), "Dr. Ayman Basheer", "Dr. Ayman Basheer — Biochemistry"),
    (re.compile(r"\b(oraby|saeed\s*oraby)\b", re.I), "Dr. Saeed Oraby", "Dr. Saeed Oraby — Biochemistry"),
    (re.compile(r"\b(ettaweel|el[\s\-]?taweel)\b", re.I), "Dr. El-Taweel", "Dr. El-Taweel — Biochemistry"),
    (re.compile(r"\b(karim\s*emad)\b", re.I), "Dr. Karim Emad", "Dr. Karim Emad — Microbiology"),
    (re.compile(r"\b(m\.?\s*ashraf|محمد\s*اشرف)\b", re.I), "Dr. Mohamed Ashraf", "Dr. Mohamed Ashraf — Microbiology"),
    (re.compile(r"\b(ayman\s*ibrahim|\bayman\b)\b", re.I), "Dr. Ayman Ibrahim", "Dr. Ayman Ibrahim — Parasitology"),
    (re.compile(r"\b(ashraf\s*ramzy|ashraf\s*ra\b)\b", re.I), "Dr. Ashraf Ramzy", "Dr. Ashraf Ramzy — Anatomy"),
    (re.compile(r"\b(shoukry|shokry)\b", re.I), "Dr. Youssef Shoukry", "Dr. Youssef Shoukry — Anatomy"),
    (re.compile(r"\b(galal|jalal)\b", re.I), "Dr. Ahmed Galal", "Dr. Ahmed Galal — Anatomy"),
    (re.compile(r"\b(mahmood\s*alaa)\b", re.I), "Dr. Mahmood Alaa", "Dr. Mahmood Alaa — Anatomy"),
    (re.compile(r"\b(medzone)\b", re.I), "MedZone Family", "MedZone Family — ASU Question Bank"),
    (re.compile(r"\b(sahwa)\b", re.I), "Sahwa Family", "Sahwa Family — ASU Question Bank"),
    (re.compile(r"\b(medico)\b", re.I), "Medico Team", "Medico Team — Question Bank"),
    (re.compile(r"\b(mazen)\b", re.I), "Mazen (ASU Student Bank)", "Mazen — ASU Med Question Bank"),
]

# Dedicated single-topic Ain Shams lecture MCQ files -> fallback lessonId when stem is generic
FILE_LESSON_FALLBACKS: list[tuple[re.Pattern, str]] = [
    (re.compile(r"cvs\s*questions\s*-\s*1\b", re.I), "year2-cvs-phys-l-overview"),
    (re.compile(r"cvs\s*questions\s*-\s*2\b", re.I), "year2-cvs-phys-l-electric-activity"),
    (re.compile(r"vascular\s*histology\s*mcq|histo\s*vascular\s*mcq|mcq\s*vascular", re.I), "year2-cvs-histo-l-vessel-structure"),
    (re.compile(r"cvs\s*histol[oi]gy\s*mcq\s*heart", re.I), "year2-cvs-histo-l-heart-wall"),
    (re.compile(r"cardiac\s*fuels", re.I), "year2-cvs-bio-l-cardiac-fuels"),
    (re.compile(r"heart\s*&\s*pericardium", re.I), "year2-cvs-anat-l-pericardium-heart"),
    (re.compile(r"development\s*of\s*(?:arteries|veins)", re.I), "year2-cvs-anat-l-vessel-embryology"),
    (re.compile(r"diuretics\s*mcqs", re.I), "year2-cvs-pharm-l-diuretics"),
    (re.compile(r"heart\s*failure\s*mcqs", re.I), "year2-cvs-pharm-l-heart-failure-drugs"),
    (re.compile(r"angina\s*questions\s*and\s*answers", re.I), "year2-cvs-pharm-l-ihd-drugs"),
]

PAST_PAPER_RE = re.compile(
    r"(final|assessment|formative|midterm|past\s*paper|201[89]|202[0-6]|نموذج|فورماتيف|فاينل|department\s*(?:book|mcq)|القسم|الكلية)",
    re.IGNORECASE,
)

# Source PDFs verified to have corrupted/shifted printed answer keys or off-module content
BLACKLISTED_SOURCE_RE = re.compile(
    r"(bg\s*anatomy\s*cvs\s*mcqs\s*-\s*[67]\b|8-\s*physiology\s*mcq\s*of\s*cardio|anatomy\s*cvs\s*mcqs\s*-\s*14\b)",
    re.IGNORECASE,
)


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).casefold().split())


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def question_identity(q: dict) -> tuple[str, tuple[str, ...], str]:
    """Match scripts/publish-question-banks.py canonical question identity."""
    prompt_key = (normalized(q.get("text", "")), "")
    opt_keys = [(normalized(c.get("text", "")), "") for c in q["choices"]]
    qid = digest(json.dumps([prompt_key, sorted(opt_keys)], ensure_ascii=False).encode())
    ans_key = opt_keys[q["answer"]][0]
    return qid, tuple(k[0] for k in opt_keys), ans_key


def slugify(text: str, max_len: int = 44) -> str:
    s = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii").lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    s = re.sub(r"-{2,}", "-", s)
    return s[:max_len].strip("-") or "bank"


def detect_teacher(meta: dict, source_raw: str) -> tuple[str, str]:
    """Return (teacher_name, clean_source_tag) if a verified teacher or university is detected."""
    author = (meta.get("author") or "").strip()
    haystack = " ".join([
        author,
        meta.get("title") or "",
        meta.get("materialTitle") or "",
        meta.get("channel") or "",
        source_raw or "",
    ])
    for pat, tname, stag in TEACHER_PATTERNS:
        if pat.search(haystack):
            return tname, stag
    if author and author.lower() not in ("asu faculty staff", "unknown"):
        return author, author
    return "", ""


def clean_source_label(raw: str) -> str:
    s = (raw or "").strip()
    s = re.sub(r"\.pdf\b", "", s, flags=re.I)
    s = re.sub(r"[\U00010000-\U0010ffff\u2600-\u27bf]+", "", s)
    s = re.sub(r"\s+", " ", s).strip(" -–—|/")
    s = re.sub(r"\(@?ASUMedZonebot\s*/[^)]*\)", "(ASU MedZone Bot)", s)
    s = re.sub(r"\(@?ASU_MedDataBot\s*/[^)]*\)", "(ASU MedData Bot)", s)
    s = re.sub(r"\(@?Medicine_way_bot\s*/[^)]*\)", "(Medicine Way Bot)", s)
    s = re.sub(r"\)\)+", ")", s)
    s = re.sub(r"𝗠𝗚 𝗔𝗦𝗨 𝗠𝗘𝗗.*?(?:ʸᵉᵃʳ)?", "MG ASU MED", s)
    s = re.sub(r"\s+", " ", s).strip(" -–—|/")
    if len(s) > 105:
        s = s[:102].rstrip() + "..."
    return s or "ASU Med Free Study Archive"


def summarize_sources(sources: list[str], max_items: int = 3) -> str:
    counts = Counter(clean_source_label(s) for s in sources if s)
    if not counts:
        return "ASU Med Free Study Archive"
    top = [name for name, _ in counts.most_common(max_items)]
    if len(counts) > max_items:
        return f"{', '.join(top)} (+{len(counts) - max_items} more sources)"
    return ", ".join(top)


def norm_alpha(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").casefold()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return " ".join(s.split())


def norm_loose_stem(text: str) -> str:
    s = norm_alpha(text)
    s = re.sub(r"\b(the|a|an|is|are|was|were|of|in|to|by|for|on|at|with|following|which|that|this|all|about|concerning|regarding)\b", " ", s)
    return " ".join(s.split())


def question_signature(q: dict) -> tuple[str, str, str, tuple[str, ...]]:
    """Return (strict_alpha_stem, loose_stem, strict_alpha_answer, sorted_alpha_choices)."""
    choices = q.get("choices") or []
    ans_idx = q.get("answer", 0)
    ans_text = choices[ans_idx].get("text", "") if isinstance(ans_idx, int) and 0 <= ans_idx < len(choices) else ""
    s_stem = norm_alpha(q.get("text", ""))
    l_stem = norm_loose_stem(q.get("text", ""))
    s_ans = norm_alpha(ans_text)
    s_choices = tuple(sorted(norm_alpha(c.get("text", "")) for c in choices))
    return s_stem, l_stem, s_ans, s_choices


def is_near_duplicate(sig_a: tuple[str, str, str, tuple[str, ...]], sig_b: tuple[str, str, str, tuple[str, ...]]) -> bool:
    """Detect punctuation, article, phrasing, and choice-set duplicates (same question asked twice)."""
    s1, l1, a1, c1 = sig_a
    s2, l2, a2, c2 = sig_b
    if not s1 or not s2:
        return False
    # 1. Identical alphanumeric stem + same/overlapping answer
    if s1 == s2 and a1 and a2:
        if a1 == a2 or (min(len(a1), len(a2)) >= 3 and (a1 in a2 or a2 in a1)) or SequenceMatcher(None, a1, a2).ratio() >= 0.78:
            return True
    # 2. High loose-stem similarity (sequential OR reordered token-set Jaccard) + same/overlapping answer
    if l1 and l2 and a1 and a2:
        ans_match = (
            a1 == a2
            or (min(len(a1), len(a2)) >= 3 and (a1 in a2 or a2 in a1))
            or SequenceMatcher(None, a1, a2).ratio() >= 0.78
        )
        if ans_match:
            if l1 == l2 or (
                abs(len(l1) - len(l2)) <= max(18, int(max(len(l1), len(l2)) * 0.35))
                and SequenceMatcher(None, l1, l2).ratio() >= 0.85
            ):
                return True
            t1 = {w.rstrip("s") for w in l1.split() if len(w) > 1}
            t2 = {w.rstrip("s") for w in l2.split() if len(w) > 1}
            if t1 and t2 and min(len(t1), len(t2)) >= 3:
                inter = len(t1 & t2)
                union = len(t1 | t2)
                if union and (inter / union) >= 0.72:
                    return True
    # 3. Identical sorted choice texts + strongly similar stem (catches reordered stems with identical options)
    if c1 and c1 == c2 and SequenceMatcher(None, s1, s2).ratio() >= 0.72:
        return True
    return False


def fetch_existing_question_data(
    catalogue: dict,
    cache_dir: Path,
    skip_bank_ids: set[str] | None = None,
) -> tuple[dict[tuple[str, str], set[str]], dict[tuple[str, str], list[tuple[str, str, str, tuple[str, ...]]]]]:
    """Fetch existing published R2 question IDs and near-duplicate signatures per destination."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    skip = skip_bank_ids or set()
    url_cache: dict[str, tuple[set[str], list[tuple[str, str, str, tuple[str, ...]]]]] = {}

    def get_bank_data(url: str) -> tuple[set[str], list[tuple[str, str, str, tuple[str, ...]]]]:
        if url in url_cache:
            return url_cache[url]
        key = hashlib.sha256(url.encode()).hexdigest()[:16]
        cpath = cache_dir / f"{key}.json"
        if cpath.is_file():
            data = json.loads(cpath.read_text(encoding="utf-8"))
        else:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "ASUMedMaterials-Builder/1.0"})
                with urllib.request.urlopen(req, timeout=20) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                cpath.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
            except Exception:
                data = []
        ids: set[str] = set()
        sigs: list[tuple[str, str, str, tuple[str, ...]]] = []
        for q in data:
            if isinstance(q, dict) and q.get("id"):
                ids.add(q["id"])
                if q.get("text") and q.get("choices"):
                    sigs.append(question_signature(q))
        url_cache[url] = (ids, sigs)
        return ids, sigs

    dest_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    dest_sigs: dict[tuple[str, str], list[tuple[str, str, str, tuple[str, ...]]]] = defaultdict(list)
    for mod in catalogue["modules"]:
        for b in (mod.get("questionBanks") or []):
            if b.get("url") and b.get("id") not in skip:
                ids, sigs = get_bank_data(b["url"])
                dest_ids[("modules", mod["id"])].update(ids)
                dest_sigs[("modules", mod["id"])].extend(sigs)
    for les in catalogue["lessons"]:
        if les.get("active", True) is False:
            continue
        for b in (les.get("questionBanks") or []):
            if b.get("url") and b.get("id") not in skip:
                ids, sigs = get_bank_data(b["url"])
                dest_ids[("lessons", les["id"])].update(ids)
                dest_sigs[("lessons", les["id"])].extend(sigs)
    return dest_ids, dest_sigs


def resolve_deduplicated_pool(
    questions: list[dict],
    existing_ids: set[str],
    existing_sigs: list[tuple[str, str, str, tuple[str, ...]]] | None = None,
) -> tuple[list[dict], int, int]:
    """Deduplicate questions by canonical ID and near-duplicate signature, resolve answer conflicts, skip existing."""
    grouped: dict[str, list[tuple[dict, str]]] = defaultdict(list)
    for q in questions:
        qid, _, ans_key = question_identity(q)
        if qid in existing_ids:
            continue
        grouped[qid].append((q, ans_key))

    pre_final = []
    conflicts_dropped = 0
    dups_merged = 0

    for qid, entries in grouped.items():
        if len(entries) > 1:
            dups_merged += len(entries) - 1
        votes = Counter(ans_key for _, ans_key in entries)
        if len(votes) > 1:
            top = votes.most_common(2)
            if top[0][1] <= top[1][1]:
                conflicts_dropped += 1
                continue
            winning_ans = top[0][0]
            candidates = [q for q, ak in entries if ak == winning_ans]
        else:
            candidates = [q for q, _ in entries]

        candidates.sort(key=lambda x: (bool(x.get("explanation")), len(x.get("text", ""))), reverse=True)
        chosen = dict(candidates[0])
        # Clean any leaked inline answer suffix from choice text (e.g. "... The correct answer is C")
        for c in chosen["choices"]:
            c["text"] = re.sub(
                r"\s*(?:The\s+correct\s+answer\s+is|Correct\s+answer\s*:|Ans(?:wer)?\s*:).*$",
                "",
                c.get("text", ""),
                flags=re.I,
            ).strip()
        if any(not c["text"] for c in chosen["choices"]):
            continue
        if len({normalized(c["text"]) for c in chosen["choices"]}) != len(chosen["choices"]):
            continue
        chosen["source"] = clean_source_label(chosen.get("source", ""))
        chosen.pop("meta", None)
        chosen.pop("method", None)
        pre_final.append(chosen)

    # Prefer richer questions (with explanation and clean full wording) when merging near-duplicates
    pre_final.sort(key=lambda x: (bool(x.get("explanation")), len(x.get("text", ""))), reverse=True)
    seen_sigs: list[tuple[str, str, str, tuple[str, ...]]] = list(existing_sigs or [])
    final = []
    for q in pre_final:
        sig = question_signature(q)
        if any(is_near_duplicate(sig, prev) for prev in seen_sigs):
            dups_merged += 1
            continue
        seen_sigs.append(sig)
        final.append(q)

    return final, dups_merged, conflicts_dropped


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--harvest-dir", type=Path, default=ROOT / "tmp" / "question-harvest")
    parser.add_argument("--min-lesson-q", type=int, default=1)
    parser.add_argument("--min-module-q", type=int, default=8)
    parser.add_argument("--only-module", default="", help="Optional: export banks only for one moduleId (e.g. year2-cvs)")
    parser.add_argument(
        "--replace-bank-ids",
        nargs="*",
        default=[],
        help="Bank IDs being regenerated/replaced (excluded from existing-bank deduplication)",
    )
    args = parser.parse_args()

    catalogue = json.loads((args.harvest_dir / "catalogue.json").read_text(encoding="utf-8"))
    modules_by_id = {m["id"]: m for m in catalogue["modules"]}
    active_lessons = {l["id"]: l for l in catalogue["lessons"] if l.get("active", True) is not False}
    replace_set = set(args.replace_bank_ids or [])
    existing_mod_bank_ids = {
        (m["id"], b["id"]) for m in catalogue["modules"] for b in (m.get("questionBanks") or [])
        if b["id"] not in replace_set
    }

    existing_ids, existing_sigs = fetch_existing_question_data(catalogue, args.harvest_dir / "existing_r2_cache", skip_bank_ids=replace_set)
    print(f"Loaded existing published question IDs & signatures across {len(existing_ids)} destinations.", flush=True)

    raw_path = args.harvest_dir / "raw_questions.jsonl"
    raw_items = [json.loads(line) for line in raw_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    print(f"Loaded {len(raw_items)} raw extracted questions.", flush=True)

    # Buckets:
    lesson_local_buckets: dict[str, list[dict]] = defaultdict(list)   # ASU + Egyptian univ/teachers
    lesson_open_buckets: dict[str, list[dict]] = defaultdict(list)    # MedMCQA + MedQA
    teacher_mod_buckets: dict[tuple[str, str, str], list[dict]] = defaultdict(list)  # (mod, subject, teacher)
    past_paper_buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)        # (mod, paper_name)
    module_subject_buckets: dict[tuple[str, str], list[dict]] = defaultdict(list)    # (mod, subject)

    stats = Counter()
    for item in raw_items:
        meta = item.get("meta") or {}
        origin = meta.get("origin", "")
        is_open = origin in ("open_medqa", "open_medmcqa")
        raw_title_check = f"{meta.get('title', '')} {item.get('source', '')}"
        if BLACKLISTED_SOURCE_RE.search(raw_title_check):
            stats["blacklisted_source"] += 1
            continue
        # Skip verified individual source-PDF key typos or missing-figure stems caught during medical audit
        stem_low = item.get("text", "").lower()
        ans_low = item["choices"][item["answer"]].get("text", "").lower()
        if (
            ("fibrous pericardium is supplied by" in stem_low and "coronary" in ans_low)
            or ("affected in acute rheumatic fever" in stem_low and "myocardium only" in ans_low)
            or ("total peripheral resistance decreases" in stem_low and "baroreceptors inhibition" in ans_low)
            or ("decrease during prolonged standing" in stem_low and "capillary permeability" in ans_low)
            or ("cardiac output of this ventricle" in stem_low)
        ):
            stats["verified_source_typo_skipped"] += 1
            continue
        title_ctx = " ".join(
            str(x) for x in [
                meta.get("title", ""),
                meta.get("materialTitle", ""),
                meta.get("channel", ""),
                meta.get("caption", ""),
                " ".join(meta.get("breadcrumbs") or []),
                " ".join(meta.get("contextHeaders") or []),
            ] if x
        )
        choices_text = " ".join(c.get("text", "") for c in item["choices"])
        mod_hint = meta.get("moduleId", "")
        subj_hint = meta.get("subject", "")
        # Other universities teach Immunology inside Blood; in Ain Shams it belongs to Year 1 Introduction (Immunology)
        if re.search(r"\b(immunology|immunity|hypersensitivity|immunoglobulin|complement\s+system|mhc\s+class|cytokine|interleukin|autoimmune|transplant\s+rejection)\b", f"{meta.get('title', '')} {item['text']}", re.I):
            if mod_hint == "year2-blood" and not re.search(r"\b(malaria|anemia|leukemia|lymphoma|hemostasis|coagulation|hemoglobin|blood\s+group)\b", f"{item['text']} {choices_text}", re.I):
                mod_hint = "year1-introduction"
                subj_hint = "Immunology"
        mod, subj, lid, score = classify_question(
            item["text"],
            choices_text,
            module_hint=mod_hint,
            subject_hint=subj_hint,
            lesson_hints=meta.get("lessonIds") or [],
            title_context=title_ctx,
        )
        if not mod or mod not in modules_by_id:
            stats["unclassified_module"] += 1
            continue
        if args.only_module and mod != args.only_module:
            continue

        # Fallback for dedicated single-lesson Ain Shams lecture MCQ PDFs when stem is generic
        if not lid and not is_open:
            raw_title = meta.get("title") or ""
            for fpat, flid in FILE_LESSON_FALLBACKS:
                if fpat.search(raw_title) and flid in active_lessons and active_lessons[flid]["moduleId"] == mod:
                    lid = flid
                    subj = active_lessons[flid]["subject"]
                    break

        clean_subj = normalize_subject(subj, mod) or "General"

        # Enrich source label for Egyptian teachers/universities
        teacher_name, teacher_src = ("", "")
        if not is_open:
            teacher_name, teacher_src = detect_teacher(meta, item.get("source", ""))

        # 1. Lesson routing
        in_mod_scope = True
        if mod in ("year2-blood", "year2-respiratory", "year2-cvs"):
            pats = _COMPILED_MODULES.get(mod, [])
            q_body = f"{item['text']} {choices_text}"
            in_mod_scope = any(p.search(q_body) for p in pats)

        if lid and lid in active_lessons:
            if is_open:
                lesson_open_buckets[lid].append(item)
                stats["lesson_open"] += 1
            else:
                lesson_local_buckets[lid].append(item)
                stats["lesson_asu_egypt"] += 1
        else:
            if in_mod_scope and (not is_open or mod.startswith("year1-")):
                module_subject_buckets[(mod, clean_subj)].append(item)
                stats["module_subject"] += 1
            else:
                stats["filtered_out_of_scope"] += 1

        # 2. Teacher & Other-University module banks (for non-open Egyptian/ASU PDFs/channels!)
        # Prefer explicit source subject (e.g. "Microbiology" from "Micro MCQ by Mazen") over fallback inference
        explicit_subj = normalize_subject(meta.get("subject", ""), mod)
        if not explicit_subj:
            tl = (meta.get("title") or "").lower()
            for kw, sname in [
                ("micro", "Microbiology"), ("pharma", "Pharmacology"), ("patho", "Pathology"),
                ("physio", "Physiology"), ("histo", "Histology"), ("biochem", "Biochemistry"),
                ("bio ", "Biochemistry"), ("para", "Parasitology"),
                ("anat", "Anatomy & Embryology" if mod == "year2-cvs" else "Anatomy"),
                ("embryo", "Anatomy & Embryology" if mod == "year2-cvs" else "Anatomy"),
            ]:
                if kw in tl:
                    explicit_subj = sname
                    break
        bank_subj = explicit_subj or clean_subj
        if not is_open and teacher_name and bank_subj != "General":
            if lid or in_mod_scope:
                teacher_mod_buckets[(mod, bank_subj, teacher_name)].append(item)

        # 3. Named Faculty Past Papers / Formatives / Department Books
        doc_title = (meta.get("title") or "").strip()
        if (
            not is_open
            and (lid or in_mod_scope)
            and mod in ("year2-blood", "year2-respiratory", "year2-cvs", "year1-introduction", "year1-locomotor", "year1-general-pharmacology", "year1-general-pathology", "year1-infection")
            and PAST_PAPER_RE.search(doc_title)
            and re.search(r"\b(final|assessment|formative|midterm|department|القسم|الكلية)\b", doc_title, re.I)
            and not re.search(r"\b(essay|written)\b", doc_title, re.I)
        ):
            paper_name = clean_source_label(doc_title)
            past_paper_buckets[(mod, paper_name)].append(item)

    print(f"Classification stats: {dict(stats)}", flush=True)

    banks: list[dict] = []
    total_conflicts = 0
    total_dups = 0
    # Track IDs & signatures used per destination across multiple banks emitted in the SAME batch so zero exact or near duplicates appear!
    dest_used_ids: dict[tuple[str, str], set[str]] = defaultdict(set)
    dest_used_sigs: dict[tuple[str, str], list[tuple[str, str, str, tuple[str, ...]]]] = defaultdict(list)
    for dest, ids in existing_ids.items():
        dest_used_ids[dest].update(ids)
    for dest, sigs in existing_sigs.items():
        dest_used_sigs[dest].extend(sigs)

    # 1A. Lesson-level ASU & Egyptian University/Teacher banks FIRST (highest priority!)
    for lid in sorted(set(lesson_local_buckets) | set(lesson_open_buckets)):
        lesson = active_lessons[lid]
        mod_id = lesson["moduleId"]
        dest = ("lessons", lid)

        if lid in lesson_local_buckets:
            deduped, dups, confs = resolve_deduplicated_pool(lesson_local_buckets[lid], dest_used_ids[dest], dest_used_sigs[dest])
            total_dups += dups
            total_conflicts += confs
            if len(deduped) >= args.min_lesson_q:
                for q in deduped:
                    dest_used_ids[dest].add(question_identity(q)[0])
                    dest_used_sigs[dest].append(question_signature(q))
                banks.append({
                    "moduleId": mod_id,
                    "lessonId": lid,
                    "id": "asu-egypt-mcqs",
                    "title": f"{lesson['title']} — ASU & Egyptian MCQs",
                    "source": summarize_sources([q["source"] for q in deduped]),
                    "questions": deduped,
                })

        if lid in lesson_open_buckets:
            deduped, dups, confs = resolve_deduplicated_pool(lesson_open_buckets[lid], dest_used_ids[dest], dest_used_sigs[dest])
            total_dups += dups
            total_conflicts += confs
            if len(deduped) >= args.min_lesson_q:
                for q in deduped:
                    dest_used_ids[dest].add(question_identity(q)[0])
                    dest_used_sigs[dest].append(question_signature(q))
                banks.append({
                    "moduleId": mod_id,
                    "lessonId": lid,
                    "id": "open-medical-bank",
                    "title": f"{lesson['title']} — High-Yield Medical Bank",
                    "source": summarize_sources([q["source"] for q in deduped], max_items=2),
                    "questions": deduped,
                })

    # 2. Module-level Teacher & Other-University Banks
    used_mod_bank_ids: set[tuple[str, str]] = set(existing_mod_bank_ids)
    for (mod_id, subj, teacher_name), qlist in sorted(teacher_mod_buckets.items(), key=lambda x: -len(x[1])):
        dest = ("modules", mod_id)
        deduped, dups, confs = resolve_deduplicated_pool(qlist, dest_used_ids[dest], dest_used_sigs[dest])
        total_dups += dups
        total_conflicts += confs
        if len(deduped) < 10:
            continue
        bid = f"teacher-{slugify(teacher_name + '-' + subj, 40)}"
        if (mod_id, bid) in used_mod_bank_ids:
            continue
        used_mod_bank_ids.add((mod_id, bid))
        for q in deduped:
            dest_used_ids[dest].add(question_identity(q)[0])
            dest_used_sigs[dest].append(question_signature(q))
        banks.append({
            "moduleId": mod_id,
            "id": bid,
            "title": f"{subj} MCQs — {teacher_name}",
            "teacher": teacher_name,
            "subject": subj,
            "source": summarize_sources([q["source"] for q in deduped]),
            "questions": deduped,
        })

    # 3. Module-level Past Papers (assessment-*)
    for (mod_id, paper_name), qlist in sorted(past_paper_buckets.items(), key=lambda x: -len(x[1])):
        dest = ("modules", mod_id)
        deduped, dups, confs = resolve_deduplicated_pool(qlist, dest_used_ids[dest], dest_used_sigs[dest])
        total_dups += dups
        total_conflicts += confs
        if len(deduped) < 10:
            continue
        bid = f"assessment-{slugify(paper_name, 40)}"
        if (mod_id, bid) in used_mod_bank_ids:
            continue
        used_mod_bank_ids.add((mod_id, bid))
        for q in deduped:
            dest_used_ids[dest].add(question_identity(q)[0])
            dest_used_sigs[dest].append(question_signature(q))
        banks.append({
            "moduleId": mod_id,
            "id": bid,
            "title": paper_name,
            "source": summarize_sources([q["source"] for q in deduped]),
            "questions": deduped,
        })

    # 4. Module-level Subject Banks (especially Year 1 modules without lesson pages + remaining unmapped subject MCQs)
    for (mod_id, subj), qlist in sorted(module_subject_buckets.items()):
        dest = ("modules", mod_id)
        deduped, dups, confs = resolve_deduplicated_pool(qlist, dest_used_ids[dest], dest_used_sigs[dest])
        total_dups += dups
        total_conflicts += confs
        if len(deduped) < args.min_module_q:
            continue
        bid = f"assessment-{slugify(mod_id.split('-', 1)[-1] + '-' + subj, 38)}"
        if (mod_id, bid) in used_mod_bank_ids:
            continue
        used_mod_bank_ids.add((mod_id, bid))
        for q in deduped:
            dest_used_ids[dest].add(question_identity(q)[0])
            dest_used_sigs[dest].append(question_signature(q))
        mod_title = modules_by_id[mod_id].get("title", mod_id)
        banks.append({
            "moduleId": mod_id,
            "id": bid,
            "title": f"{subj} Question Bank — {mod_title}",
            "subject": subj if subj != "General" else "",
            "source": summarize_sources([q["source"] for q in deduped]),
            "questions": deduped,
        })

    # Export in batches of <= 400 unique destinations
    export_dir = args.harvest_dir / "exports"
    export_dir.mkdir(parents=True, exist_ok=True)
    for old in export_dir.glob("batch_*.json"):
        old.unlink()

    batches: list[list[dict]] = []
    cur_batch: list[dict] = []
    cur_dests: set[tuple[str, str]] = set()
    for b in banks:
        dest = ("lessons", b["lessonId"]) if b.get("lessonId") else ("modules", b["moduleId"])
        if dest not in cur_dests and len(cur_dests) >= 400:
            batches.append(cur_batch)
            cur_batch = []
            cur_dests = set()
        cur_batch.append(b)
        cur_dests.add(dest)
    if cur_batch:
        batches.append(cur_batch)

    for idx, batch in enumerate(batches, 1):
        bpath = export_dir / f"batch_{idx:02d}.json"
        bpath.write_text(json.dumps({"banks": batch}, ensure_ascii=False, indent=2), encoding="utf-8")

    # Rich coverage summary
    lesson_banks = [b for b in banks if b.get("lessonId")]
    mod_banks = [b for b in banks if not b.get("lessonId")]
    covered_lessons = {b["lessonId"] for b in lesson_banks}
    mod_summary = defaultdict(lambda: {"lessons_asu": 0, "qs_asu": 0, "lessons_open": 0, "qs_open": 0, "mod_banks": 0, "mod_qs": 0})
    for b in lesson_banks:
        st = mod_summary[b["moduleId"]]
        if b["id"] == "asu-egypt-mcqs":
            st["lessons_asu"] += 1
            st["qs_asu"] += len(b["questions"])
        else:
            st["lessons_open"] += 1
            st["qs_open"] += len(b["questions"])
    for b in mod_banks:
        st = mod_summary[b["moduleId"]]
        st["mod_banks"] += 1
        st["mod_qs"] += len(b["questions"])

    print("\n=== BUILD SUMMARY ===")
    print(f"Total new banks: {len(banks)} ({len(lesson_banks)} lesson banks across {len(covered_lessons)} unique lessons, {len(mod_banks)} module banks)")
    print(f"Total new question placements: {sum(len(b['questions']) for b in banks)}")
    print(f"Duplicates merged: {total_dups} | Conflicting answer ties safely dropped: {total_conflicts}")
    print(f"Exported {len(batches)} batch file(s) to {export_dir}")
    print("\nPer-module breakdown:")
    for mid, st in sorted(mod_summary.items()):
        print(
            f"  {mid:28s} | ASU/Egypt: {st['lessons_asu']:3d} lessons ({st['qs_asu']:5d} Qs) | "
            f"Open Bank: {st['lessons_open']:3d} lessons ({st['qs_open']:5d} Qs) | "
            f"Mod banks: {st['mod_banks']:2d} ({st['mod_qs']:5d} Qs)"
        )

    theory_lessons = [
        lid for lid, l in active_lessons.items()
        if not any(k in lid for k in ("-session-", "-practical", "-assessments", "-finals", "-essay"))
    ]
    theory_covered = [
        lid for lid in theory_lessons
        if lid in covered_lessons or bool(active_lessons[lid].get("questionBanks"))
    ]
    theory_missing = sorted(set(theory_lessons) - set(theory_covered))
    print(f"\nTheory lessons covered (existing + new): {len(theory_covered)} / {len(theory_lessons)}")
    if theory_missing:
        print(f"Theory lessons still at 0 ({len(theory_missing)}): {theory_missing}")

    report = {
        "totalBanks": len(banks),
        "lessonBanks": len(lesson_banks),
        "uniqueLessonsCovered": len(covered_lessons),
        "theoryLessonsTotal": len(theory_lessons),
        "theoryLessonsCovered": len(theory_covered),
        "theoryLessonsMissing": theory_missing,
        "moduleBanks": len(mod_banks),
        "totalQuestions": sum(len(b["questions"]) for b in banks),
        "duplicatesMerged": total_dups,
        "conflictsDropped": total_conflicts,
        "byModule": dict(mod_summary),
    }
    (args.harvest_dir / "coverage_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
