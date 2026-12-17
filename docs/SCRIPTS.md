# Helper Scripts & Tooling

## Material source review

The [source review guide](./MATERIAL_REVIEW.md) covers verified sources, lesson corrections, doctor-name deduplication and resumable Firestore publication. Resume saved plans with `review-session` and use exact material IDs to avoid repeated catalog scans. Schema sync now uses count aggregations and accepts `--collections=materials,modules,lessons,material_lesson_links`.

This document outlines automated helper scripts designed to assist AI agents and developers in maintaining, synchronizing, and expanding educational materials in the ASU Med Materials platform.

## Question bank harvesting & MCQ extraction

Reusable scripts in `scripts/questions/` snapshot the catalogue once, harvest MCQ PDFs/polls from our database, Google Drive, Ain Shams & multi-university Egyptian Telegram channels/bots, and open medical exam banks, extract verified answer-keyed MCQs (`pdf_mcq_extractor.py`), classify them to active curriculum lessons (`lesson_taxonomy.py`), and package validated batches with full source attribution for `scripts/publish-question-banks.py`. Use `scripts/questions/set-bank-subjects.py` to assign subjects to module question banks and `scripts/questions/remove-question-banks.py` to delete rejected banks, each with one guarded batch and version bump. See [QUESTION_BANKS.md](./QUESTION_BANKS.md) for full CLI usage.

## CVS syllabus and materials

Run `python scripts/publish-cvs-materials.py PATH_TO_REVIEWED_PLAN` with the importer Python environment. Keep the temporary JSON plan outside Git. It contains `lessons` and `materials`, with optional `subjects` and `schedule`. The preview checks the exact destination documents. Add `--apply` to create the reviewed records and update the module in one batch with a single catalogue version increment. Existing matching records are skipped. [CVS plan and verification](CVS_MODULE_PLAN.md)

## ASU2Learn respiratory sync

Use `pnpm materials:asu2learn login`, `scan`, `status`, then review and `publish --apply`. The [ASU2Learn guide](./ASU2LEARN.md) covers links-only collection, university login, multi-lesson assignments, recording playlists and future rescans. Metadata and review checkpoints live directly in Firestore; no course files or videos are downloaded or uploaded.

## Telegram module bot importer

For ongoing submissions to `@asumedmaterials`, use the persistent, curriculum-wide **[Telegram inbox queue](./TELEGRAM_INBOX.md)**: `pnpm materials:telegram inbox sync`, `inbox analyze`, then review before explicit publication. Firestore remembers all states and decisions; local downloads are disposable.

`pnpm materials:telegram` supports module-scoped bot imports (`--module year2-cvs` or `--module year2-respiratory`, plus resumable `--loop --max-passes N` collection), collects bot files/links into an ignored temporary run, generates a review report, and publishes approved entries with a single `materials_version/current` increment per batch only through an explicit `publish --apply` command. See [TELEGRAM_MATERIALS.md](./TELEGRAM_MATERIALS.md) for login, archive coverage, multi-lesson assignments, review, and resumable R2/Firestore publication. Temporary staging is the explicit exception to the local material-data restriction; the website always reads Firestore.

---

## 1. Cloud Firestore Schema Synchronizer

- **Location**: [`scripts/sync-firebase-schema.mjs`](file:///workspaces/asu_med_materials/scripts/sync-firebase-schema.mjs)
- **Purpose**: Inspects live remote Cloud Firestore collections, pulls accurate document counts and metadata, and synchronizes [`firebase/schema.json`](file:///workspaces/asu_med_materials/firebase/schema.json).
- **Usage**:
```bash
node scripts/sync-firebase-schema.mjs
# or via npm script:
pnpm run schema:sync
```

---

## 2. All Playlists Synchronizer (Cloud Firestore)

- **Location**: [`scripts/sync-all-playlists.js`](file:///workspaces/asu_med_materials/scripts/sync-all-playlists.js)
- **Purpose**: Queries all playlist records directly in Cloud Firestore (`materials` collection) that have a `playlistId` or YouTube playlist link, fetches live lecture videos with authentic titles and video IDs without requiring Google API credentials, and updates the corresponding Firestore documents with the `videos` array.
- **Usage**:
```bash
# Sync all playlists missing video chapters in Firestore:
node scripts/sync-all-playlists.js

# Sync a specific playlist document by its Firestore ID:
node scripts/sync-all-playlists.js --id yr1-intro-physiology-m-fayez-practical
```

---

## 3. Module & Material Seeding Scripts

- **Year 2 CVS Module Seeder**: [`scripts/seed-cvs-module.mjs`](file:///workspaces/asu_med_materials/scripts/seed-cvs-module.mjs)
  - **Purpose**: Idempotently normalizes Year 2 chronological order (`year2-blood` order 1, `year2-respiratory` order 2, `year2-cvs` MED203 order 3 `active: true`, `icon: 'heart'`, `color: 'rose'`) via targeted single-doc reads and a single atomic batch commit + 1x `materials_version/current` bump.
  - **Usage**:
  ```bash
  node scripts/seed-cvs-module.mjs --dry-run
  node scripts/seed-cvs-module.mjs
  ```

- **Location**: [`scripts/seed-first-year-materials.mjs`](file:///workspaces/asu_med_materials/scripts/seed-first-year-materials.mjs)
- **Purpose**: Authenticates with Cloud Firestore via Service Account OAuth token, creates and updates First Year curriculum modules (`year1-introduction`, `year1-ict`, `year1-general-pharmacology`, `year1-general-pathology`, `year1-infection`, `year1-locomotor`), and populates all curated study materials with automatic URL deduplication and cache version increments.
- **Usage**:
```bash
node scripts/seed-first-year-materials.mjs
```

- **General Seeding**: [`scripts/seed-firestore.mjs`](file:///workspaces/asu_med_materials/scripts/seed-firestore.mjs)
- **Purpose**: Seeds new curriculum modules and batch materials directly into Cloud Firestore (`modules` and `materials` collections).
- **Usage**:
```bash
node scripts/seed-firestore.mjs
```

---

## 4. Cloud Firestore Indexes & Deployment

- **Index Definition**: [`firebase/firestore.indexes.json`](file:///workspaces/asu_med_materials/firebase/firestore.indexes.json)
- **Configuration**: Linked in [`firebase.json`](file:///workspaces/asu_med_materials/firebase.json) under `firestore.indexes`.
- **Purpose**: Configures all multi-field composite indexes (for materials, submissions, user rankings, and feedback) and single-field index exemptions to optimize query execution and prevent index bloat.
- **Usage**:
```bash
# Deploy composite indexes directly to remote Firebase project:
pnpm run deploy:indexes
# or via Firebase CLI directly:
firebase deploy --only firestore:indexes
```

## 5. Official Anki Flashcards Importer & Processor

- **Location**: [`scripts/flashcards/`](file:///home/mwael/work/asu_med_materials/scripts/flashcards)
- **Tooling**: Managed with `uv` (Python 3.12+), official `anki` library, `nh3` HTML sanitization, and `firebase-admin`.
- **Purpose**: Inspects, stages, classifies (`Subject > Unit > Chapter`), validates, and publishes Anki APKG/ZIP packages directly to Cloud Firestore.
- **Usage**:
```bash
# Inspect archive without remote writes:
uv run --project scripts/flashcards flashcards inspect "path/to/deck.apkg"

# Stage archive into Firestore drafts:
uv run --project scripts/flashcards flashcards stage "path/to/deck.apkg"

# Review staged import findings:
uv run --project scripts/flashcards flashcards review <import_id>

# Validate import completeness:
uv run --project scripts/flashcards flashcards validate <import_id>

# Publish import atomically to active website decks and linked materials:
uv run --project scripts/flashcards flashcards publish <import_id>

# Configure CORS rules on Cloudflare R2 bucket (asumed) via pnpm wrangler:
uv run --project scripts/flashcards flashcards set-cors

# Upload images from archive or directory to Cloudflare R2 (https://asumed.eduvour.com):
uv run --project scripts/flashcards flashcards upload-media "path/to/archive.apkg"

# Scan existing Firestore cards, rewrite relative image paths to R2, and link media:
uv run --project scripts/flashcards flashcards link-images
```

> **Image Hosting Attribution**: Image and media asset hosting for flashcards is powered by **Cloudflare R2** and covered by **[eduvour.com](https://eduvour.com)** via bucket `asumed` and custom domain `https://asumed.eduvour.com/`. Images are cached on-demand when students open decks.

---


## Instructions for AI Agents
- **Single Source of Truth**: All study materials, curriculum modules, user profiles, and contributors live directly in Cloud Firestore. Never store or look for local JSON or static data files for materials.
- **Minimize Firebase Reads & Writes (Free-Tier Quota)**: Strictly minimize direct Firestore reads and updates. Query specific document IDs or narrow filters instead of scanning entire collections, compare existing fields before writing to skip no-op updates, group mutations into a `WriteBatch`, and increment `materials_version/current` only once after a batch finishes.
- When adding new YouTube playlists, use YouTube fetch helpers to populate the `videos` array with accurate chapter titles and IDs directly in Cloud Firestore.
- Maintain error handling and rate-limiting timeouts between YouTube fetches to prevent network bans.
- Only run `pnpm run schema:sync` when introducing new collections or changing document schema fields (avoid running it after routine content updates to save Firestore read quota).
- **Flashcards Direct Upload**: When uploading or updating flashcard decks and card documents, read [`docs/AI_FLASHCARDS_GUIDE.md`](file:///home/mwael/work/asu_med_materials/docs/AI_FLASHCARDS_GUIDE.md) for complete instructions on Anki package processing, R2 media hosting (sponsored by eduvour.com), sanitization invariants, and batch writes to Cloud Firestore.
- Always run static validation (`pnpm astro check && pnpm build`) after code edits to ensure build and SSR integrity.

---

## 4. PWA Icon Generator

- **Location**: [`scripts/generate-icons.mjs`](file:///workspaces/asu_med_materials/scripts/generate-icons.mjs)
- **Purpose**: Generates the required PNG icons for PWA installability (`icon-192.png`, `icon-512.png`, `icon-maskable-512.png`) from the project's SVG favicon.
- **Requires**: `sharp` dev-dependency (`pnpm add -D sharp`).

### Usage:
```bash
node scripts/generate-icons.mjs
```

**Outputs** written to `public/icons/`:
| File | Size | Purpose |
|---|---|---|
| `icon-192.png` | 192×192 | Android home screen icon |
| `icon-512.png` | 512×512 | High-res / splash screen |
| `icon-maskable-512.png` | 512×512 | Maskable (adaptive icon safe zone) |

Re-run this script any time the favicon changes.

---

## PWA / Offline Architecture

The site uses a native Service Worker located at [`public/sw.js`](file:///workspaces/asu_med_materials/public/sw.js):

- **Service worker** is placed in `public/sw.js` and automatically copied to `dist/sw.js` upon build.
- **Registration**: Registered globally in [`src/layouts/Layout.astro`](file:///workspaces/asu_med_materials/src/layouts/Layout.astro) via [`src/utils/pwa.ts`](file:///workspaces/asu_med_materials/src/utils/pwa.ts).
- **Precache list**: Covers all 51 static routes (years, modules, subjects, playlists, search, contribute) and all brand icons and manifests.
- **Dynamic Asset Caching**: On install and runtime fetch, all `_astro/*.css` and `_astro/*.js` bundles are automatically discovered and cached using a Cache-First strategy.
- **Navigation Caching**: Network-First strategy with timeout (2.5s) and automatic multi-path cache fallback (matching canonical path, trailing-slash, and without trailing-slash).
- **Offline Fallback**: Branded RTL fallback page at [`public/offline.html`](file:///workspaces/asu_med_materials/public/offline.html) and home page fallback.



## Catalogue cache regression checks

Run `node --experimental-strip-types scripts/test-catalogue-cache.mjs` with Node 22.12 or newer. Uses an in-memory test adapter and synthetic records; never reads or writes Firestore. Covers shared reuse, daily expiry, empty collections, incomplete or invalid chunks, cache outages, failed origin reads, oversized catalogues, and concurrent request deduplication.

### Admin AI regression tests

Run `pnpm test:admin-ai` (Node 22.12+). The suite covers extraction normalization, bilingual persistence/search, attribution, curriculum uncertainty, public-preview protections, and endpoint authorization using synthetic fixtures and mocked services. `scripts/register-typescript.mjs` loads TypeScript in memory using the installed compiler; it does not generate material data files or access live Firestore.

Practical image collections, English study descriptions, annotation commands and viewer behavior: [Practical image uploads](./PRACTICAL_IMAGES.md).

Standalone HTML embeds and Clinical PDF lessons: [Interactive materials](./INTERACTIVE_MATERIALS.md).
