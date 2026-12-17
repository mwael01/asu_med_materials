# Question banks

Lesson questions open from the lesson page. Module banks with IDs beginning with `assessment-` or `practical-` appear on the corresponding module study page. Practical banks require a `subject` belonging to the module; the dedicated **Practical banks** list at `/module/[id]/practical-banks` groups them by subject, and generic **Practice questions** excludes them. The page redirects to the module when no practical banks remain. Each solver loads one bank. Question content and images are immutable R2 objects. The existing versioned Firestore catalogue carries only bank references.

## Import

Prepare an export for content you can publish. Use the existing ASU Med lesson IDs and include the source credit. To import a previous paper, keep its questions together as a module bank. Use this JSON structure:

```json
{
  "banks": [{
    "moduleId": "year2-cvs",
    "lessonId": "year2-cvs-phys-l-overview",
    "id": "practice",
    "title": "Overview practice",
    "source": "Source attribution",
    "questions": [{
      "text": "Question stem",
      "image": "images/figure.png",
      "choices": [{"text": "Choice A"}, {"text": "Choice B"}],
      "answer": 0,
      "explanation": "Reason for the answer"
    }]
  }]
}
```

Omit `lessonId` for a module bank. The answer index starts at zero. Prompts and options can use text, a local JPEG, PNG, or WebP, or both. Paths are relative to the export directory.

Use the existing Telegram materials Python environment and Wrangler upload configuration. Preview with `python scripts/publish-question-banks.py EXPORT.json`, then use `--apply` to publish. The preview validates the input, deduplicates equivalent questions within each destination even when answer choices change order, and flags conflicting answer keys. Publication checks existing banks at the destination, stores images by file checksum, and updates catalogue references in one guarded batch. Keep exports, images and credentials outside Git.

An optional `newLessons` list can define missing destinations using `id`, `moduleId`, `subject`, `title`, `order`, and `active`. The importer checks that each subject exists on its module and creates the lesson and its question reference atomically. Use a complete bank export when replacing an existing bank ID. A bank that spans several existing ASU Med lesson parts can use the same immutable R2 object from each lesson.

Keep past papers grouped by their original exam names at module level. Set `teacher` only when the author or Egyptian university is verified. That metadata places a bank under Teacher questions. Both bank-level `source` (`QuestionBankRef.source`) and optional per-question `source` (`StudyQuestion.source`) are displayed cleanly in the UI (bank cards, practice page header, active question prompt, and end-of-attempt review) so students always see where each question came from.

Practice opens on the first question. The gear menu switches between manual checking, automatic grading, and end-of-attempt feedback, and can shuffle upcoming questions or answer options. Preferences are stored on the device. Previous and Next preserve submitted answers, and the results page supports review and retrying missed questions. Number keys select an answer and Enter continues. The solver respects reduced-motion preferences.

Module **Chapter questions** groups available practice by subject and lesson, and the subject page opens directly to its chapters. Module **Teacher questions** organizes sourced question banks by subject, and verified chapter sections also appear on the corresponding lesson. Module **Practical banks** groups `practical-` banks by subject in a dedicated list, separate from lessons and generic practice. When converting PDFs, preserve the original answer key and any shared case context. Keep written questions and unavailable keys in the original resource. External practical quizzes stay as links in their practical sections.

## Publish the original and interactive questions

For each new PDF or other study material containing MCQs, publish the original through the material workflow and publish its verified questions through the question-bank publisher in the same import. This applies to standalone question PDFs, lecture notes with an MCQ section, and other supported sources. Keep the original file or resource in its reviewed lesson and author folder.

1. Extract the questions in source order using the existing extractor or a source-specific parser. Keep named papers and sets intact, retain case context, and map reviewed chapter subsets to the matching lessons. Preserve attribution and review any figures, highlighted choices, or tables against the original.
2. Check that each question has a complete prompt, usable options, and a single answer supported by the source key or verified markings. Defer ambiguous, unkeyed, or unreadable questions. Publish the original if it is otherwise verified, and record which questions still need review.
3. Preview the export and deduplicate against the existing banks. Use stable bank IDs and preserve the question order. Publish the bank and verify both the original resource and the interactive listing on the live site, including the displayed count and source attribution.

## Reusable extraction & harvesting scripts (`scripts/questions/`)

Use the Python environment in `scripts/telegram-materials/.venv` and keep all temporary downloads/exports under the ignored `tmp/question-harvest/` directory:

```bash
# 1. Take a single read-only Firestore snapshot (minimizes Firestore reads):
python scripts/questions/snapshot_catalogue.py

# 1b. Assign or correct subjects on module question banks (preview, then --apply):
python scripts/questions/set-bank-subjects.py \
  --set year2-cvs:practical-cvs-pathology-stations=Pathology \
  --set year2-cvs:practical-cvs-hegazy-histology=Histology --apply

# 1c. Remove rejected or incomplete question banks (preview, then --apply):
python scripts/questions/remove-question-banks.py \
  --remove year2-cvs:practical-cvs-pathology-stations \
  --remove year2-cvs:practical-cvs-hegazy-histology --apply

# 2. Inventory database PDFs/Drives/Telegram links and authenticated Telegram dialogs:
python scripts/questions/inventory_sources.py --telegram

# 3. Harvest PDFs from R2, local Telegram staging, and public Google Drive folders:
python scripts/questions/harvest_database_pdfs.py

# 4. Harvest MCQ PDFs, native quiz polls, and text MCQs from Telegram channels & bots:
python scripts/questions/harvest_telegram.py scan-channels --vote-quizzes --limit 1000
python scripts/questions/harvest_telegram.py fetch-range --channel MG_ASU_MED --min-id 795 --max-id 1145 --tag mg_cvs --module year2-cvs
python scripts/questions/harvest_telegram.py crawl-bot --bot ASUMedZonebot --route "2nd year:1st semester:CVS 🫀" --module year2-cvs
python scripts/questions/harvest_telegram.py crawl-bot --bot Medicine_way_bot --route "📚 Basic data:CVS module" --module year2-cvs
python scripts/questions/harvest_telegram.py discover-public

# 5. Optional: filter open-access verified medical exam banks (MedQA & MedMCQA) strictly to active ASU lessons:
python scripts/questions/harvest_open_med.py --source all

# 6. Extract verified MCQs across all harvested PDFs, polls, and datasets (optional: --only-module year2-cvs):
python scripts/questions/extract_all.py --workers 4

# 7. Map to active lessons, deduplicate (exact, near-duplicate & cross-bank) against existing R2 banks, and export batches:
python scripts/questions/build_question_banks.py
# Or rebuild/replace a single module cleanly:
python scripts/questions/build_question_banks.py --only-module year2-cvs --replace-bank-ids asu-egypt-mcqs open-medical-bank

# 8. Preview and publish (set CLOUDFLARE_ACCOUNT_ID to the account owning R2 bucket `asumed`):
python scripts/publish-question-banks.py tmp/question-harvest/exports/batch_01.json
python scripts/publish-question-banks.py tmp/question-harvest/exports/batch_01.json --apply
```

`pdf_mcq_extractor.py` only emits questions with verified original answer keys (ASU2Learn split-header & standard Moodle Attempt Review keys, explicit/Al-Azhar/standalone inline keys, section-bounded and two-row horizontal answer-key tables, companion answer PDFs, geometric PDF highlight rectangles, or consistent `font_dict` bold markers) and automatically excludes image-dependent stems, diagram-only choices, page footers, and garbled OCR text. `harvest_open_med.py` locks `MedMCQA` by subject and keeps clinical USMLE `MedQA` vignettes out of basic-science lessons. `build_question_banks.py` removes exact, punctuation/reordered-word near-duplicates, and cross-bank duplicates per lesson/module. Blocked third-party domains (such as `medluxury.vercel.app`) are excluded across all harvesters.
