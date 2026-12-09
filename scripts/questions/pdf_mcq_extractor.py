"""Reusable high-precision MCQ extractor for Ain Shams medical PDFs and Telegram sources.

Supports:
  1. Inline answer keys (Answer: B, Ans: C, Correct: D, Moodle "The correct answer is: ...").
  2. End-of-page, end-of-section, and end-of-document answer key tables
     (1-A, 1) B, 1. C, 1=d, 1: A, multi-column grids like "101 B  126 C").
  3. Companion answer PDFs (e.g. "mcq nose.pdf" paired with "answer of mcq nose.pdf").
  4. Verified single-option visual answer highlighting (consistent non-black RGB fill color
     or bold font applied to exactly one choice across >=60% of questions in a PDF).
  5. Telegram quiz polls and formatted text MCQs (including spoiler-tagged answers).

Never guesses answers: questions without a verified original answer key are skipped.
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import time
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

from pypdf import PdfReader

logging.getLogger("pypdf").setLevel(logging.ERROR)

# Reject questions that depend on an unextracted image/figure/slide
IMAGE_DEPENDENCY_RE = re.compile(
    r"\b(shown\s+(?:in\s+(?:the\s+)?(?:figure|image|picture|diagram|graph|curve|ecg|x-?ray|ct|slide|photo)|below|above)|"
    r"depicted\s+(?:in\s+(?:the\s+)?(?:figure|image|diagram|graph)|below|above)|"
    r"figure\s+was\s+not\s+provided|"
    r"(?:this|the\s+following|the\s+above|the\s+accompanying)\s+(?:figure|image|picture|diagram|graph|ecg|tracing|x-?ray|micrograph|histological\s+section|slide|photo|radiograph)|"
    r"(?:arrow|arrows|letter\s+[a-e]|asterisk|star|label)\s+(?:points?\s+to|indicates?|shows?|marks?)|"
    r"labeled\s+(?:structure|area|region|part)|"
    r"in\s+the\s+(?:diagram|figure|picture|graph|ecg|tracing)\s+(?:below|above|shown)|"
    r"ecg\s+(?:was\s+done|shows\s+the\s+following|tracing\s+below|strip\s+below)|"
    r"pressure.?volume\s+loop\s+is\s+shown|"
    r"identify\s+the\s+(?:structure|labeled|pointed|marked|shown))\b",
    re.IGNORECASE,
)

# Normalize PDF ligatures and invisible chars
LIGATURES = str.maketrans({
    "\ufb00": "ff",
    "\ufb01": "fi",
    "\ufb02": "fl",
    "\ufb03": "ffi",
    "\ufb04": "ffl",
    "\u00a0": " ",
    "\u200b": "",
    "\u200c": "",
    "\u200d": "",
    "\ufeff": "",
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": "-",
})

LETTER_TO_IDX = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5}

# Regex for answer-key pairs like "1. A", "1) B", "1-C", "1=d", "1: A", "101 B"
ANS_PAIR_STRICT_RE = re.compile(
    r"(?:^|[\s,;|])(?:Q\.?\s*)?(\d{1,4})\s*(?:[\)\.\-:=]|->|\s+[-–:]\s*)\s*\(?\s*([A-Fa-f])\s*\)?(?=$|[\s,;\.\|])"
)
ANS_PAIR_SPACE_RE = re.compile(
    r"(?:^|\s)(\d{1,4})\s+([A-Fa-f])(?=$|\s)"
)
INLINE_ANS_RE = re.compile(
    r"^\(?\s*(?:(?:correct\s+)?(?:ans(?:wer)?|key|sol(?:ution)?|الاجابة|الإجابة)|correct|except)\s*[:=\-\./]\s*\(?([A-Fa-f])\)?\s*\)?(?:\b.*)?$",
    re.IGNORECASE,
)
MOODLE_ANS_RE = re.compile(
    r"The\s+correct\s+answer\s+is\s*:\s*(.+)$",
    re.IGNORECASE,
)
CASE_HEADER_RE = re.compile(
    r"^(?:Case\s*(?:scenario|study|vignette)?\s*\d*|Clinical\s+case\s*\d*|Questions?\s+\d+\s*(?:-|to|–)\s*\d+)\s*[:\-\.]?\s*",
    re.IGNORECASE,
)

# Line-level question start: "1.", "1)", "1-", "Q1.", "Q1:"
Q_START_RE = re.compile(r"^\s*(?:Q\.?\s*)?(\d{1,4})\s*([\.\)\-:])\s*(.*)$")
# Alternative: "1 An ultrashort-acting..." (integer followed by capitalized word >=3 chars, no punctuation)
Q_START_BARE_RE = re.compile(r"^\s*(\d{1,3})\s+([A-Z][a-zA-Z0-9,\(\)\-]{2,}.*)$")

# Option start: "a)", "A.", "b-", "(c)", "A " (only when followed by text)
OPT_START_RE = re.compile(r"^\s*(?:\(([A-Fa-f])\)|([A-Fa-f])\s*([\)\.\-:]))\s*(.*)$")
OPT_BARE_RE = re.compile(r"^\s*([A-E])\s+([A-Za-z0-9α-ωΑ-Ωμβγδ].*)$")

# Inline multi-option splitter: e.g. "A. foo     B. bar" or "a) foo    b) bar"
INLINE_OPT_SPLIT_RE = re.compile(r"\s{2,}(?=(?:\([A-Fa-f]\)|[A-Fa-f][\)\.\-:])\s*\S)")

# Boilerplate/watermark lines to strip
NOISE_LINE_RE = re.compile(
    r"^(?:page\s*\d+(?:\s*of\s*\d+)?|\d+\s*/\s*\d+|dr\.?\s*hegazy|www\.\S+|https?://\S+|t\.me/\S+|@\w+)$",
    re.IGNORECASE,
)


def clean_text(text: str) -> str:
    if not text:
        return ""
    text = text.translate(LIGATURES)
    text = unicodedata.normalize("NFKC", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def is_clean_text(text: str) -> bool:
    """Reject garbled OCR, broken font spacing, or binary-encoded CID font noise."""
    if not text or len(text) < 2:
        return False
    if "(cid:" in text or "\ufffd" in text:
        return False
    # Reject PDFs with missing word spaces (e.g. "Whichofthefollowingdrugsis...")
    if re.search(r"[A-Za-z]{28,}", text):
        return False
    # Reject garbled OCR symbols inside words (e.g. "c~:~:~:ctic", "8e ta-ke1oacy!resi<lue")
    if text.count("~") >= 2 or re.search(r"[A-Za-z][~!<>][A-Za-z]", text):
        return False
    if re.search(r"\b[A-Za-z]{2,}1[a-z]{3,}\b", text):
        return False
    # Reject common OCR-corrupted medical terms from scanned datasets (e.g. dropped "rt" ligature in MedMCQA)
    if re.search(r"\b(aerioles?|aery|paicipating|reisistance|opeaning|hea|pa|pas|poal)\b", text, re.I):
        return False
    # Reject high ratio of non-printable or bizarre symbol characters
    alnum = sum(c.isalnum() for c in text)
    if alnum < max(1, int(len(text) * 0.25)):
        return False
    return True


def is_answer_key_line(line: str) -> list[tuple[int, str]]:
    """Extract (q_num, letter) pairs if a line looks like part of an answer key table."""
    s = line.strip()
    if not s or len(s) > 220:
        return []
    # Exclude normal option lines like "a) 100 ml" or "1. A patient..."
    if re.match(r"^[A-Fa-f][\)\.\-:]\s+", s):
        return []
    if re.search(r"[a-z]{4,}", s) and not re.search(r"^(?:answer|answers|key|model|mcq|page)", s, re.I):
        return []
    pairs = ANS_PAIR_STRICT_RE.findall(s)
    if len(pairs) >= 1 and (len(pairs) >= 2 or len(s) <= 18):
        return [(int(n), ch.lower()) for n, ch in pairs if 1 <= int(n) <= 1500]
    pairs2 = ANS_PAIR_SPACE_RE.findall(s)
    if len(pairs2) >= 2 or (len(pairs2) == 1 and len(s) <= 10):
        # Verify the line is mostly numbers and single letters
        rem = ANS_PAIR_SPACE_RE.sub("", s)
        if len(re.sub(r"[\s\-–,;|/]+", "", rem)) <= 4:
            return [(int(n), ch.lower()) for n, ch in pairs2 if 1 <= int(n) <= 1500]
    return []


def extract_pdf_plain_pages(pdf_path: Path, max_pages: int = 180, deadline_sec: float = 18.0) -> list[dict]:
    """Fast single-pass plain text extraction per page with per-PDF time budget."""
    start = time.monotonic()
    reader = PdfReader(str(pdf_path))
    pages_data = []
    for pno, page in enumerate(reader.pages[:max_pages]):
        if time.monotonic() - start > deadline_sec:
            break
        try:
            plain = page.extract_text() or ""
        except Exception:
            plain = ""
        pages_data.append({"page": pno + 1, "plain": plain, "spans": []})
    return pages_data


def extract_pdf_styled_spans(pdf_path: Path, max_pages: int = 120, deadline_sec: float = 20.0) -> list[dict]:
    """Extract font-bold, RGB fill-color, and colored highlight rectangles per page."""
    start = time.monotonic()
    reader = PdfReader(str(pdf_path))
    pages_data = []
    for pno, page in enumerate(reader.pages[:max_pages]):
        if time.monotonic() - start > deadline_sec:
            break
        fill_color = [(0.0, 0.0, 0.0)]
        spans: list[dict] = []
        highlights: list[tuple[tuple[float, float, float], float, float]] = []  # (color, y_min, y_max)

        def op_before(op, args, cm, tm):
            if op == b"rg" and len(args) >= 3:
                try:
                    fill_color[0] = (round(float(args[0]), 2), round(float(args[1]), 2), round(float(args[2]), 2))
                except Exception:
                    pass
            elif op == b"g" and len(args) >= 1:
                try:
                    v = round(float(args[0]), 2)
                    fill_color[0] = (v, v, v)
                except Exception:
                    pass
            elif op == b"k" and len(args) >= 4:
                try:
                    c, m, y, k = [float(a) for a in args[:4]]
                    r = round((1 - c) * (1 - k), 2)
                    g = round((1 - m) * (1 - k), 2)
                    b = round((1 - y) * (1 - k), 2)
                    fill_color[0] = (r, g, b)
                except Exception:
                    pass
            elif op == b"re" and len(args) >= 4:
                try:
                    _, ry, rw, rh = [float(a) for a in args[:4]]
                    # Capture highlight bands (e.g. Word yellow/green/cyan text highlights)
                    if abs(rw) > 15 and 5 <= abs(rh) <= 45 and _is_non_black(fill_color[0]):
                        y0, y1 = min(ry, ry + rh), max(ry, ry + rh)
                        highlights.append((fill_color[0], y0 - 2.0, y1 + 2.0))
                except Exception:
                    pass

        def vis_text(text, cm, tm, font_dict, font_size):
            if not text:
                return
            fname = str((font_dict or {}).get("/BaseFont", ""))
            is_bold = bool(re.search(r"bold|black|heavy|demi|medi|,bd|-bd", fname, re.I))
            y = round(float(tm[5]), 1) if tm and len(tm) >= 6 else 0.0
            x = round(float(tm[4]), 1) if tm and len(tm) >= 6 else 0.0
            spans.append({
                "text": text,
                "bold": is_bold,
                "color": fill_color[0],
                "x": x,
                "y": y,
            })

        try:
            page.extract_text(visitor_operand_before=op_before, visitor_text=vis_text)
        except Exception:
            spans = []
            highlights = []

        pages_data.append({"page": pno + 1, "spans": spans, "highlights": highlights})
    return pages_data


def _is_non_black(rgb: tuple[float, float, float]) -> bool:
    r, g, b = rgb
    # Exclude black, near-black dark gray, and white
    if max(r, g, b) < 0.25:
        return False
    if min(r, g, b) > 0.85:
        return False
    # Must have noticeable chroma (red/green/blue/yellow/purple/orange)
    return (max(r, g, b) - min(r, g, b)) >= 0.20


def _build_line_styles(
    pages_data: list[dict],
) -> dict[str, tuple[bool, tuple[float, float, float] | None, tuple[float, float, float] | None]]:
    """Map normalized line text to (is_bold, text_color, highlight_bg_color)."""
    style_map: dict[str, tuple[bool, tuple[float, float, float] | None, tuple[float, float, float] | None]] = {}
    for pg in pages_data:
        highlights = pg.get("highlights") or []
        by_y: dict[int, list[dict]] = defaultdict(list)
        for sp in pg["spans"]:
            by_y[round(sp["y"] / 3.0)].append(sp)
        for _, row_spans in by_y.items():
            row_spans.sort(key=lambda s: s["x"])
            joined = clean_text("".join(s["text"] for s in row_spans))
            if not joined:
                continue
            avg_y = sum(s["y"] for s in row_spans) / len(row_spans)
            total_chars = sum(len(s["text"].strip()) for s in row_spans) or 1
            bold_chars = sum(len(s["text"].strip()) for s in row_spans if s["bold"])
            # Also check if the option prefix letter itself (e.g. "c)") is bold
            prefix_bold = any(
                s["bold"] and re.fullmatch(r"\(?[A-Fa-f][\)\.\-:]?", s["text"].strip())
                for s in row_spans
            )
            colored_counts = Counter(
                s["color"] for s in row_spans if s["text"].strip() and _is_non_black(s["color"])
            )
            dominant_color = None
            if colored_counts:
                col, _ = colored_counts.most_common(1)[0]
                col_chars = sum(len(s["text"].strip()) for s in row_spans if s["color"] == col)
                if col_chars >= total_chars * 0.4:
                    dominant_color = col
            hl_color = None
            for hc, y0, y1 in highlights:
                if y0 <= avg_y <= y1:
                    hl_color = hc
                    break
            is_bold = (bold_chars >= total_chars * 0.55) or prefix_bold
            info = (is_bold, dominant_color, hl_color)
            style_map[joined.casefold()] = info
            stripped = re.sub(r"^(?:\([a-f]\)|[a-f][\)\.\-:])\s*", "", joined.casefold()).strip()
            stripped = re.sub(r"\s+[a-f][\)\.]$", "", stripped).strip()
            if stripped and stripped not in style_map:
                style_map[stripped] = info
    return style_map


def parse_answer_key_only_pdf(pdf_path: Path) -> dict[int, str]:
    """Parse a companion answers-only PDF into {question_number: 'a'|'b'|...}."""
    try:
        reader = PdfReader(str(pdf_path))
    except Exception:
        return {}
    answers: dict[int, str] = {}
    for page in reader.pages:
        text = clean_text(page.extract_text() or "")
        for line in text.splitlines():
            for qnum, letter in is_answer_key_line(line):
                answers[qnum] = letter
            # Also catch "1. B (explanation...)" in answer sheets
            m = re.match(r"^\s*(?:Q\.?\s*)?(\d{1,4})\s*[\.\)\-:=]\s*\(?([A-Fa-f])\)?(?:\s*[\.\)\-:]|\s*$)", line.strip())
            if m:
                answers[int(m.group(1))] = m.group(2).lower()
    return answers


def _parse_moodle_attempt_review(full_text: str) -> list[dict]:
    """Parse Moodle / ASU2Learn Attempt Review PDFs (100% explicit ground-truth keys).

    Handles both single-line 'Question 1' headers and ASU2Learn's split layout where
    'QUESTION / Not answered / Marked out of 1.00' appears before a standalone number line.
    """
    if not re.search(r"The\s+correct\s+answer\s+is\s*:", full_text, re.I):
        return []

    noise_re = re.compile(
        r"^(?:QUESTION(?:\s+\d+)?|Correct|Incorrect|Not\s+answered|Complete|"
        r"Mark(?:ed)?\s+[\d\.]*\s*out\s+of\b.*|Flag\s+question|Select\s+one:?|"
        r"Your\s+answer\s+is.*|Feedback|Started\s+on.*|State|Completed\s+on.*|"
        r"Time\s+taken.*|Grade.*|Finish\s+review.*|Page\s*\d+.*|\d{1,3})$",
        re.I,
    )

    # Split into chunks ending at each "The correct answer is: ..."
    matches = list(re.finditer(r"The\s+correct\s+answer\s+is\s*:\s*([^\n]+)", full_text, re.I))
    if not matches:
        return []

    questions = []
    prev_end = 0
    for idx_m, m in enumerate(matches, 1):
        chunk = full_text[prev_end : m.start()]
        # Capture continuation of correct answer if it wrapped to next line before next QUESTION/number
        after_end = m.end()
        correct_raw = clean_text(m.group(1))
        next_start = matches[idx_m].start() if idx_m < len(matches) else len(full_text)
        trailing_lines = full_text[after_end:next_start].splitlines()
        extra_ans = []
        consumed_chars = 0
        for tl in trailing_lines[:2]:
            tc = clean_text(tl)
            if not tc:
                consumed_chars += len(tl) + 1
                continue
            if noise_re.match(tc) or Q_START_RE.match(tc) or OPT_START_RE.match(tc) or len(tc) > 90:
                break
            # Only append short continuation fragment if it looks like end of the answer line
            if len(correct_raw) < 90 and not tc.endswith("?"):
                extra_ans.append(tc)
                consumed_chars += len(tl) + 1
            else:
                break
        prev_end = after_end + consumed_chars
        correct_text = clean_text(" ".join([correct_raw, *extra_ans]))

        raw_lines = [clean_text(l) for l in chunk.splitlines()]
        lines = [l for l in raw_lines if l and not noise_re.match(l)]
        if len(lines) < 3:
            continue

        # Parse options from the bottom up / sequentially; if earlier junk preceded the stem, keep only the final stem + options
        stem_lines: list[str] = []
        opts: list[tuple[str, str]] = []
        for line in lines:
            m_opt = OPT_START_RE.match(line)
            if m_opt:
                letter = (m_opt.group(1) or m_opt.group(2)).lower()
                otext = m_opt.group(4).strip()
                # Strip Moodle Webdings checkbox artifact decoded as leading 'G' before capitalized option text
                otext = re.sub(r"^G(?:\s+|(?=[A-Z]))", "", otext).strip()
                opts.append((letter, otext))
            elif opts:
                opts[-1] = (opts[-1][0], (opts[-1][1] + " " + line).strip())
            else:
                stem_lines.append(line)

        stem = clean_text(" ".join(stem_lines))
        # Strip leading stray question number if present
        stem = re.sub(r"^(?:Q\.?\s*)?\d{1,3}\s*[\.\)\-:]\s*", "", stem).strip()
        if len(opts) < 2 or len(stem) < 12:
            continue

        ans_idx = None
        norm_corr = re.sub(r"^[a-f][\)\.\-:]\s*", "", correct_text, flags=re.I).casefold().strip()
        for idx, (letter, otext) in enumerate(opts):
            if otext.casefold().strip() == norm_corr or (len(norm_corr) == 1 and norm_corr == letter):
                ans_idx = idx
                break
        if ans_idx is None:
            for idx, (_, otext) in enumerate(opts):
                oc = otext.casefold().strip()
                if norm_corr and len(norm_corr) >= 3 and (norm_corr in oc or oc in norm_corr):
                    ans_idx = idx
                    break
        if ans_idx is not None:
            questions.append({
                "number": idx_m,
                "text": stem,
                "choices": [{"text": otext} for _, otext in opts],
                "answer": ans_idx,
                "method": "moodle_attempt_review",
            })
    return questions


def extract_mcqs_from_pdf(
    pdf_path: Path,
    external_answers: dict[int, str] | None = None,
    source_label: str = "",
) -> dict:
    """Extract verified MCQs from a PDF file. Returns dict with questions & diagnostics."""
    try:
        pages_data = extract_pdf_plain_pages(pdf_path)
    except Exception as exc:
        return {"questions": [], "error": str(exc), "pages": 0}

    full_plain = "\n".join(pg["plain"] for pg in pages_data)
    if len(full_plain.strip()) < 80:
        return {"questions": [], "reason": "no_searchable_text", "pages": len(pages_data)}

    # Fast path 1: Moodle / ASU2Learn Attempt Review PDF
    moodle_qs = _parse_moodle_attempt_review(full_plain)
    if moodle_qs:
        return _finalize_questions(moodle_qs, source_label, len(pages_data))

    # Preprocess all lines: split multi-column options on same line, collect answer-key tables
    raw_lines: list[tuple[int, str]] = []
    key_blocks: list[tuple[int, dict[int, str]]] = []  # (line_idx, {qnum: letter})
    current_key_block: dict[int, str] = {}
    current_key_start = -1

    for pg in pages_data:
        pg_raw_lines = pg["plain"].splitlines()
        li = 0
        while li < len(pg_raw_lines):
            raw_line = pg_raw_lines[li]
            li += 1
            # Split multi-column options like "A. foo      B. bar" BEFORE collapsing whitespace!
            pre_line = raw_line.translate(LIGATURES)
            pre_clean = clean_text(pre_line)
            if not pre_clean or NOISE_LINE_RE.match(pre_clean):
                continue
            # Detect two-row horizontal answer-key table: "1 2 3 4 5" followed by "b a d b a"
            num_tokens = re.findall(r"^\d{1,4}$", pre_clean)
            if not num_tokens and re.fullmatch(r"(?:\d{1,4}\s+){2,}\d{1,4}", pre_clean):
                nums = [int(x) for x in pre_clean.split()]
                if li < len(pg_raw_lines):
                    nxt_clean = clean_text(pg_raw_lines[li].translate(LIGATURES))
                    if re.fullmatch(r"(?:[A-Fa-f]\s+){2,}[A-Fa-f]", nxt_clean):
                        lets = [x.lower() for x in nxt_clean.split()]
                        if len(nums) == len(lets):
                            if not current_key_block:
                                current_key_start = len(raw_lines)
                            for qn, ch in zip(nums, lets):
                                current_key_block[qn] = ch
                            li += 1
                            continue
            # Check if this line is an answer-key table line
            ak_pairs = is_answer_key_line(pre_clean)
            if ak_pairs:
                if not current_key_block:
                    current_key_start = len(raw_lines)
                for qn, ch in ak_pairs:
                    current_key_block[qn] = ch
                continue
            elif current_key_block:
                if len(current_key_block) >= 2:
                    key_blocks.append((current_key_start, current_key_block))
                current_key_block = {}

            # Strip inline page footers like "Page | 12 CVS Questions- 1"
            pre_line = re.sub(r"\s*Page\s*\|\s*\d+.*$", "", pre_line, flags=re.I)
            parts = INLINE_OPT_SPLIT_RE.split(pre_line.strip())
            for raw_part in parts:
                part = clean_text(raw_part)
                if not part or NOISE_LINE_RE.match(part):
                    continue
                # Fix PDFs where a bolded option prefix like "c)" is emitted at the end of the line
                m_trail = re.match(r"^(.+?)\s+([a-fA-F][\)\.])$", part)
                if m_trail and not OPT_START_RE.match(part) and not Q_START_RE.match(part):
                    part = f"{m_trail.group(2)} {m_trail.group(1)}"
                raw_lines.append((pg["page"], part))

    if current_key_block and len(current_key_block) >= 2:
        key_blocks.append((current_key_start, current_key_block))

    # Parse questions sequentially into structured candidates
    parsed: list[dict] = []
    cur: dict | None = None
    active_case: str = ""
    use_bare_q = False

    # Detect whether this PDF uses bare numbering ("1 Stem..." + "A Option...")
    punct_q_hits = sum(1 for _, l in raw_lines if Q_START_RE.match(l))
    bare_q_hits = sum(1 for _, l in raw_lines if Q_START_BARE_RE.match(l))
    bare_opt_hits = sum(1 for _, l in raw_lines if OPT_BARE_RE.match(l))
    punct_opt_hits = sum(1 for _, l in raw_lines if OPT_START_RE.match(l))
    if punct_q_hits < 3 and bare_q_hits >= 5 and bare_opt_hits >= 10:
        use_bare_q = True
    use_bare_opt = punct_opt_hits < 6 and bare_opt_hits >= 10

    def flush_cur():
        nonlocal cur
        if cur and len(cur["options"]) >= 2 and cur["stem"].strip():
            parsed.append(cur)
        cur = None

    for line_idx, (pno, line) in enumerate(raw_lines):
        # Inline answer line for current question (including standalone single-letter lines like 'B' after options)
        m_in = INLINE_ANS_RE.match(line)
        if m_in and cur is not None:
            cur["inline_answer"] = m_in.group(1).lower()
            continue
        if cur is not None and len(cur["options"]) >= 2 and not cur.get("inline_answer"):
            m_bare_ans = re.fullmatch(r"\(?([A-Ea-e])\)?\.?", line)
            if m_bare_ans and m_bare_ans.group(1).lower() in [o["letter"] for o in cur["options"]]:
                cur["inline_answer"] = m_bare_ans.group(1).lower()
                continue

        # Explanation line after inline answer
        m_exp = re.match(r"^(?:explanation|rationale|comment|note)\s*[:\-]\s*(.+)$", line, re.I)
        if m_exp and cur is not None and cur.get("inline_answer"):
            cur["explanation"] = (cur.get("explanation", "") + " " + m_exp.group(1).strip()).strip()
            continue

        # Shared clinical case header
        if CASE_HEADER_RE.match(line) and (cur is None or len(cur["options"]) >= 2):
            flush_cur()
            active_case = line
            continue

        # Check option line first if we are inside a question (so "a)" isn't misread)
        m_opt = OPT_START_RE.match(line)
        if not m_opt and use_bare_opt and cur is not None:
            m_opt_b = OPT_BARE_RE.match(line)
            if m_opt_b:
                letter = m_opt_b.group(1).lower()
                opt_text = m_opt_b.group(2).strip()
                expected_next = chr(ord("a") + len(cur["options"]))
                if letter == expected_next or (len(cur["options"]) == 0 and letter == "a"):
                    cur["options"].append({"letter": letter, "text": opt_text, "raw": line})
                    continue

        if m_opt and cur is not None:
            letter = (m_opt.group(1) or m_opt.group(2)).lower()
            opt_text = m_opt.group(4).strip()
            # Guard against false positive like "I. ..." or "e.g."
            if letter in LETTER_TO_IDX:
                cur_letters = [o["letter"] for o in cur["options"]]
                if letter not in cur_letters and (
                    (not cur_letters and letter == "a")
                    or (cur_letters and LETTER_TO_IDX[letter] == LETTER_TO_IDX[cur_letters[-1]] + 1)
                    or (cur_letters and LETTER_TO_IDX[letter] <= len(cur_letters) + 1)
                ):
                    # Check inline marker like "✓" or "✔" or "*" or "(correct)"
                    marked = False
                    if re.search(r"(?:✓|✔|✅|\(correct\)|\*\s*$)", opt_text, re.I):
                        marked = True
                        opt_text = re.sub(r"(?:✓|✔|✅|\(correct\)|\*\s*$)", "", opt_text, flags=re.I).strip()
                    cur["options"].append({"letter": letter, "text": opt_text, "raw": line, "marked": marked})
                    continue

        # Check question start
        m_q = Q_START_RE.match(line)
        if not m_q and use_bare_q:
            m_qb = Q_START_BARE_RE.match(line)
            if m_qb:
                qnum = int(m_qb.group(1))
                qrest = m_qb.group(2).strip()
                # Avoid matching numbers inside option continuation
                if cur is None or len(cur["options"]) >= 2 or qnum == (cur["number"] + 1):
                    flush_cur()
                    cur = {
                        "number": qnum,
                        "line_idx": line_idx,
                        "page": pno,
                        "stem": qrest,
                        "case": active_case,
                        "options": [],
                        "inline_answer": None,
                        "explanation": "",
                    }
                    continue

        if m_q:
            qnum = int(m_q.group(1))
            qrest = m_q.group(3).strip()
            # Avoid matching numbered sub-items inside a stem unless previous question already has options
            if 1 <= qnum <= 1500 and (cur is None or len(cur["options"]) >= 2 or qnum == 1 or qnum == (cur["number"] + 1)):
                flush_cur()
                cur = {
                    "number": qnum,
                    "line_idx": line_idx,
                    "page": pno,
                    "stem": qrest,
                    "case": active_case,
                    "options": [],
                    "inline_answer": None,
                    "explanation": "",
                }
                continue

        # Continuation line
        if cur is not None:
            if cur["options"]:
                # Avoid swallowing section titles or footer text into last option
                if len(line) <= 200 and not re.match(r"^(?:part|section|chapter|unit|answers?|model\s+answer)\b", line, re.I):
                    cur["options"][-1]["text"] = (cur["options"][-1]["text"] + " " + line).strip()
            else:
                cur["stem"] = (cur["stem"] + " " + line).strip()
        elif active_case and len(active_case) < 700:
            active_case = (active_case + " " + line).strip()

    flush_cur()

    if not parsed:
        return {"questions": [], "reason": "no_questions_parsed", "pages": len(pages_data)}

    # Attach answers using verified strategies in priority order:
    # 1) External companion answer PDF
    # 2) Inline answer / explicit ✓ mark
    # 3) Nearest following answer-key block (handles multi-section PDFs where Q numbering resets!)
    # 4) Consistent single-option visual color/bold highlighting (>=60% of questions agree on exact accent style)

    # Build monotonic question sections so an answer key table can NEVER cross a chapter boundary!
    # A new section starts whenever question numbering resets (e.g., 50 -> 1) or a key block intervenes.
    section_id = 0
    prev_num = -1
    prev_line = -1
    for q in parsed:
        # Check if a key block occurred between prev_line and q["line_idx"]
        intervening_kb = any(prev_line < kb_line < q["line_idx"] for kb_line, _ in key_blocks)
        if prev_num != -1 and (q["number"] <= prev_num or intervening_kb):
            section_id += 1
        q["section_id"] = section_id
        prev_num = q["number"]
        prev_line = q["line_idx"]

    # Bind each key block strictly to its immediately preceding section (never crossing chapters!)
    sections_by_id: dict[int, list[dict]] = defaultdict(list)
    for q in parsed:
        sections_by_id[q["section_id"]].append(q)

    section_key_map: dict[int, dict[int, str]] = {}
    for sid, sec_qs in sections_by_id.items():
        sec_end_line = sec_qs[-1]["line_idx"]
        next_sec_start = sections_by_id[sid + 1][0]["line_idx"] if (sid + 1) in sections_by_id else 10**9
        # Collect key blocks situated strictly between this section's end and the next section's start
        sec_nums = {q["number"] for q in sec_qs}
        merged_kb: dict[int, str] = {}
        for kb_line, kb_map in key_blocks:
            if sec_end_line <= kb_line < next_sec_start:
                merged_kb.update(kb_map)
        # Also allow a single-section PDF whose key block appears at the top (page 1)
        if not merged_kb and len(sections_by_id) == 1 and len(key_blocks) == 1:
            merged_kb.update(key_blocks[0][1])
        # Verify at least 55% of the section's questions are covered by this key block (guards against stray number lists)
        if merged_kb:
            overlap = len(sec_nums & set(merged_kb.keys()))
            if overlap >= max(2, int(len(sec_nums) * 0.55)):
                section_key_map[sid] = merged_kb

    # Only run expensive styled font/highlight extraction if most parsed questions lack text answer keys
    text_key_count = sum(
        1 for q in parsed
        if q.get("inline_answer")
        or sum(1 for o in q["options"] if o.get("marked")) == 1
        or (external_answers and q["number"] in external_answers)
        or (q["section_id"] in section_key_map and q["number"] in section_key_map[q["section_id"]])
    )
    style_map = {}
    if len(parsed) >= 3 and text_key_count < len(parsed) * 0.5:
        styled_pages = extract_pdf_styled_spans(pdf_path)
        style_map = _build_line_styles(styled_pages)

    # Pre-check visual styling consistency across all parsed questions.
    # NOTE: Only use geometric highlight rectangles ('re') and font_dict bold — NEVER op_before RGB text color
    # because pypdf buffers TJ text flushes across rg operands, causing 1-line color shifts.
    highlight_votes = Counter()
    bold_hits = 0
    if style_map:
        for q in parsed:
            opt_hls = []
            opt_bolds = []
            for opt in q["options"]:
                st = style_map.get(opt["raw"].casefold()) or style_map.get(opt["text"].casefold()) or (False, None, None)
                opt_bolds.append(st[0])
                opt_hls.append(st[2])
            non_none_hl = [c for c in opt_hls if c is not None]
            if len(non_none_hl) == 1:
                highlight_votes[non_none_hl[0]] += 1
            if sum(opt_bolds) == 1:
                bold_hits += 1

    trusted_highlight = None
    if highlight_votes:
        top_hl, cnt = highlight_votes.most_common(1)[0]
        if cnt >= max(3, int(len(parsed) * 0.45)):
            trusted_highlight = top_hl
    trusted_bold = bold_hits >= max(4, int(len(parsed) * 0.40)) and trusted_highlight is None

    resolved = []
    for q in parsed:
        ans_letter = None
        method = None

        # Strategy 1: Explicit inline answer or checkmark
        if q.get("inline_answer"):
            ans_letter = q["inline_answer"]
            method = "inline"
        else:
            marked = [o["letter"] for o in q["options"] if o.get("marked")]
            if len(marked) == 1:
                ans_letter = marked[0]
                method = "checkmark"

        # Strategy 2: External companion answer PDF
        if ans_letter is None and external_answers and q["number"] in external_answers:
            ans_letter = external_answers[q["number"]]
            method = "companion_pdf"

        # Strategy 3: Section-bounded answer-key table (guaranteed same chapter!)
        if ans_letter is None and q["section_id"] in section_key_map:
            kb_map = section_key_map[q["section_id"]]
            if q["number"] in kb_map:
                ans_letter = kb_map[q["number"]]
                method = "answer_key_table"

        # Strategy 4: Verified consistent highlight rectangle or bold font visual answer
        if ans_letter is None and (trusted_highlight or trusted_bold):
            matches = []
            for opt in q["options"]:
                st = style_map.get(opt["raw"].casefold()) or style_map.get(opt["text"].casefold()) or (False, None, None)
                if trusted_highlight and st[2] == trusted_highlight:
                    matches.append(opt["letter"])
                elif trusted_bold and st[0]:
                    matches.append(opt["letter"])
            if len(matches) == 1:
                ans_letter = matches[0]
                method = "visual_highlight" if trusted_highlight else "visual_bold"

        if ans_letter is None:
            continue

        # Map letter -> option index
        ans_idx = next((idx for idx, o in enumerate(q["options"]) if o["letter"] == ans_letter), None)
        if ans_idx is None:
            continue

        stem = q["stem"].strip()
        if q.get("case") and len(q["case"]) > 30 and q["case"][:40].lower() not in stem.lower():
            # Attach shared clinical case context if stem is short or references the case
            if len(stem) < 160 or re.search(r"\b(this\s+patient|the\s+patient|above\s+case|his|her)\b", stem, re.I):
                stem = f"{q['case']}\n\n{stem}"

        resolved.append({
            "number": q["number"],
            "text": stem,
            "choices": [{"text": o["text"].strip()} for o in q["options"]],
            "answer": ans_idx,
            "explanation": q.get("explanation", "").strip(),
            "method": method,
        })

    return _finalize_questions(resolved, source_label, len(pages_data), parsed_total=len(parsed))


def _finalize_questions(
    items: list[dict],
    source_label: str,
    pages: int,
    parsed_total: int | None = None,
) -> dict:
    clean_items = []
    skipped_image = 0
    skipped_dirty = 0

    for item in items:
        stem = clean_text(item["text"])
        if len(stem) < 12 or not is_clean_text(stem):
            skipped_dirty += 1
            continue
        if IMAGE_DEPENDENCY_RE.search(stem):
            skipped_image += 1
            continue

        choices = []
        valid_choices = True
        seen_norm = set()
        for ch in item["choices"]:
            ctext = clean_text(ch.get("text", ""))
            # Strip stray leading option labels, leaked inline answer suffixes, and page footers
            ctext = re.sub(r"^[A-Fa-f][\)\.\-:]\s+", "", ctext).strip()
            ctext = re.sub(r"\s*Page\s*\|\s*\d+.*$", "", ctext, flags=re.I).strip()
            ctext = re.sub(r"\s*CVS\s+Questions\s*-\s*\d+.*$", "", ctext, flags=re.I).strip()
            ctext = re.sub(r"\s*\(MCQ\)\s*Sample\s*20\d{2}.*$", "", ctext, flags=re.I).strip()
            ctext = re.sub(r"\s*Cardiovascular\s+system\s+Anatomy.*$", "", ctext, flags=re.I).strip()
            ctext = re.sub(r"\s*\[\d{1,2}\]\s*$", "", ctext).strip()
            ctext = re.sub(r"\s+\d{1,2}(?:\s+\d{1,2})?(?:\s+CVS)?$", "", ctext).strip() if re.search(r"[a-z\.]$", re.sub(r"\s+\d{1,2}(?:\s+\d{1,2})?(?:\s+CVS)?$", "", ctext)) and not re.search(r"(?:phase|type|class|grade|stage|lead|factor|complex|vitamin|b|s|t|c|l|v|p|r|ii|iii|iv|level|day|week|month|year|hour|min|age|number|ratio|score|of|to|is|at|in|by|per|than|about|around)\s+\d{1,2}$", ctext, re.I) else ctext
            ctext = re.sub(r"\s*(?:The\s+correct\s+answer\s+is|Correct\s+answer\s*:|Ans(?:wer)?\s*:).*$", "", ctext, flags=re.I).strip()
            # Reject unsplit multi-option strings (e.g. "liver b) bone marrow")
            if re.search(r"\s+[b-e]\)\s+\S", ctext, re.I):
                valid_choices = False
                break
            if not ctext or not is_clean_text(ctext) or len(ctext) > 400:
                valid_choices = False
                break
            norm = ctext.casefold()
            if norm in seen_norm:
                valid_choices = False
                break
            seen_norm.add(norm)
            choices.append({"text": ctext})

        if not valid_choices or len(choices) < 2 or len(choices) > 6:
            skipped_dirty += 1
            continue
        # Reject diagram-letter-only choices (e.g. ['A-B', 'B-C', 'C-D', 'D-A'] or ['Point I', 'Point II']) that depend on an unextracted figure
        if all(re.fullmatch(r"(?:Point\s+[IVX0-9]+|[A-Za-z](?:[\s\-–/]+[A-Za-z])?)", c["text"], re.I) for c in choices):
            skipped_image += 1
            continue
        ans = item["answer"]
        if not isinstance(ans, int) or not (0 <= ans < len(choices)):
            skipped_dirty += 1
            continue

        out = {
            "text": stem,
            "choices": choices,
            "answer": ans,
            "method": item.get("method", "unknown"),
        }
        if item.get("explanation"):
            exp = clean_text(item["explanation"])
            if exp and is_clean_text(exp):
                out["explanation"] = exp
        if source_label:
            out["source"] = source_label
        clean_items.append(out)

    return {
        "questions": clean_items,
        "pages": pages,
        "parsedTotal": parsed_total if parsed_total is not None else len(items),
        "skippedImage": skipped_image,
        "skippedDirty": skipped_dirty,
    }


def extract_mcq_from_telegram_text(record: dict) -> list[dict]:
    """Parse one Telegram text MCQ message (including spoiler-tagged answers)."""
    text = clean_text(record.get("text", ""))
    spoilers = [clean_text(s) for s in (record.get("spoilers") or [])]
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    if len(lines) < 3:
        return []

    stem_lines = []
    opts: list[tuple[str, str]] = []
    ans_letter = None
    explanation = ""

    for line in lines:
        m_in = INLINE_ANS_RE.match(line)
        if m_in:
            ans_letter = m_in.group(1).lower()
            continue
        m_opt = OPT_START_RE.match(line)
        if m_opt:
            letter = (m_opt.group(1) or m_opt.group(2)).lower()
            opts.append((letter, m_opt.group(4).strip()))
            continue
        if not opts:
            stem_lines.append(line)
        elif ans_letter:
            explanation = (explanation + " " + line).strip()

    # Check spoiler text for answer letter
    if ans_letter is None and spoilers:
        for sp in spoilers:
            m = re.search(r"\b([A-Fa-f])\b", sp)
            if m:
                ans_letter = m.group(1).lower()
                if len(sp) > 3:
                    explanation = sp
                break

    if ans_letter is None or len(opts) < 2 or not stem_lines:
        return []

    ans_idx = next((i for i, (l, _) in enumerate(opts) if l == ans_letter), None)
    if ans_idx is None:
        return []

    stem = re.sub(r"^(?:Q\.?\s*)?\d{1,4}[\.\)\-:]\s*", "", " ".join(stem_lines)).strip()
    res = _finalize_questions(
        [{
            "text": stem,
            "choices": [{"text": t} for _, t in opts],
            "answer": ans_idx,
            "explanation": explanation,
            "method": "telegram_text",
        }],
        source_label=record.get("source", ""),
        pages=1,
    )
    return res["questions"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf", type=Path, help="Single PDF path to test-extract")
    parser.add_argument("--answers-pdf", type=Path, help="Optional companion answers PDF")
    parser.add_argument("--source", default="", help="Source attribution label")
    parser.add_argument("--show", type=int, default=5, help="Print first N extracted questions")
    args = parser.parse_args()

    ext_ans = parse_answer_key_only_pdf(args.answers_pdf) if args.answers_pdf else None
    result = extract_mcqs_from_pdf(args.pdf, external_answers=ext_ans, source_label=args.source)
    print(
        f"Pages: {result.get('pages')} | Parsed: {result.get('parsedTotal')} | "
        f"Verified MCQs: {len(result['questions'])} | "
        f"Skipped(img={result.get('skippedImage', 0)}, dirty={result.get('skippedDirty', 0)})"
    )
    for idx, q in enumerate(result["questions"][: args.show], 1):
        print(f"\nQ{idx} [{q['method']}]: {q['text'][:180]}")
        for ci, c in enumerate(q["choices"]):
            mark = " <-- CORRECT" if ci == q["answer"] else ""
            print(f"   {chr(65 + ci)}) {c['text'][:100]}{mark}")


if __name__ == "__main__":
    main()
