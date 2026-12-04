# UI Component Specification & Catalog

This document details all UI components, their props, intended reuse guidelines, and responsive behavior for **ASU Med Materials**.

---

## 1. Principles & Rules

- **Minimalist & Convenient**: Omit fluff, boilerplate slogans, and filler copy. Prioritize getting students to the resource link in as few clicks as possible.
- **English-First Platform with Arabic Search Tolerance**: Clean English interface tailored to the 100% English medical curriculum at Ain Shams University Faculty of Medicine, with full Arabic alias tolerance in search for Egyptian doctor names.
- **Permanent Dark Theme**: Deep zinc background (`#09090b`) with translucent borders and luminous pastel accents tailored for low-light studying and distraction-free readability.
- **Component Reuse**: Reuse shared components across Year views, Module views, and the Search page.
- **Small Button Icons**: Use SVG icons for compact buttons and type badges; do not replace substantive visual elements with misleading standalone icons.

---

## 2. Component Inventory

### Selection & Onboarding

#### `MultistageSelector.astro`

A native, scrollable dialog with five year choices, a Close action, and the reusable CSS-animated `StudyIllustration.astro`. It accepts the cached `modules` catalogue to resolve year destinations without extra reads. The browser controller in `src/scripts/navigation/yearSelector.ts` opens it when a public visitor has no valid stored year; dismissing it leaves the current route intact. Selecting a year saves the preference and navigates to its explicitly active module, or its year directory when none is active. Year-selection triggers reopen it with the saved year highlighted and focused. Animation respects reduced-motion preferences.

#### `DeveloperWelcomeModal.astro`

A native, RTL Arabic `<dialog>` mounted in `Layout.astro` that displays a one-time welcome message from the developer with a clickable WhatsApp contact link (`https://wa.me/201281496590`). Controlled by `src/scripts/navigation/developerWelcome.ts` and persisted via versioned `localStorage` (`asumed_developer_welcome_seen`) with an in-memory fallback in `src/utils/storage.ts`. It excludes `/admin` and `/profile`, defers during active homepage year redirects and while `#year-selector` is open, supports closing via primary button, close icon, `Escape`, or backdrop click, and respects `prefers-reduced-motion`.

---

### Navigation & Shell

#### `Navbar.astro` and `MobileMenu.astro`

Primary navigation offers Home, Videos, PDFs, Flashcards, Team, and a prominent Contribute button, with Search, profile, and saved-material actions. (Theme toggle removed in favor of permanent dark mode). Mobile menu includes all destinations. Year links and the navbar year badge are removed; year changes live on Home and profile.

#### [`Footer.astro`](file:///workspaces/asu_med_materials/src/components/navigation/Footer.astro)
- **Location**: `src/components/navigation/Footer.astro`
- **Purpose**: Minimalist site footer with creator attribution ("Made by M. Wael" linked to GitHub `@mwael01`), GitHub repository link, contribution guide link, and search index link.
- **Props**: None.

---

### Material Display

#### [`GroupedResourceList.astro`](file:///workspaces/asu_med_materials/src/components/materials/GroupedResourceList.astro)
- **Location**: `src/components/materials/GroupedResourceList.astro`
- **Purpose**: Groups study materials into functional categories:
  1. Central Drives & Channels (درايفات وقنوات الدفعة)
  2. Lectures & Playlists (محاضرات وشروحات فيديو)
  3. Practical, Labs & Dissections (سكاشن وعملي ومعامل)
  4. Summaries & Notes (ورق ومذكرات وملخصات)
  5. Past Exams & Recalls (امتحانات سابقة وريكولات)
  6. Books & References (كتب ومراجع)
- **Props**:
  ```typescript
  interface Props {
    materials: MaterialItem[];
    showYear?: boolean;
    href?: string; // ResourceCard destination override
  }
  ```

#### [`ResourceCard.astro`](file:///workspaces/asu_med_materials/src/components/materials/ResourceCard.astro)
- **Location**: `src/components/materials/ResourceCard.astro`
- **Purpose**: Fast, minimalist card that functions as a single clickable link opening external resources in a new tab, or routing playlists to `/playlist/[id]` and Drive PDF documents to the in-app document viewer at `/viewer/[id]`.
- **Interactivity**:
  - Uses an accessible body-scoped link pattern (`<div class="relative group/body"><a href={material.url}><span class="absolute inset-0"></span>...</a></div>`) strictly bounded to the title and description, guaranteeing that the top action header and footer tags are completely separated from the link hit target.
  - Title shows a visible underline on hover and active click (`group-hover/body:underline underline-offset-4 decoration-emerald-500`) with smooth transition feedback.
  - Dedicated bookmark toggle button (`.bookmark-btn`) with prominent `w-5.5 h-5.5` SVG icon, amber active/hover styling, and capture-phase event listeners to save materials to offline local bookmarks without triggering card navigation.
  - Dedicated studied / done checkbox toggle button (`.studied-btn`) with prominent `w-6 h-6` checkbox, emerald theme styling, spring pop micro-animation (`.animate-studied-pop`, `.animate-checkmark`), dynamic localized tooltips (`title` / `aria-label`), and instant `localStorage` persistence (`asumed_studied_materials`) with memory fallback. Uses centralized capture-phase click interception to eliminate card link interference and ensure reliable toggle state sync across all active views.
- **Author Attribution ("إعداد")**:
  - Displays `author` supporting single or multiple names (array up to 5 names).
  - Displays first 2 names and appends `...` if more names exist to preserve card responsiveness and avoid line wrapping.
  - Full author list preserved in the HTML `title` tooltip for hover credit.
  - Clean, muted styling (`text-[11px] text-zinc-500 font-medium`).
- **Props**:
  ```typescript
  interface Props {
    material: MaterialItem;
    showYear?: boolean;
  }
  ```

#### [`ResourceGrid.astro`](file:///workspaces/asu_med_materials/src/components/materials/ResourceGrid.astro)
- **Location**: `src/components/materials/ResourceGrid.astro`
- **Purpose**: Responsive grid container wrapping resource cards with empty and loading states.
- **Props**:
  ```typescript
  interface Props {
    materials: MaterialItem[];
    emptyMessage?: string;
    showYear?: boolean;
    hrefs?: Record<string, string>;
  }
  ```

#### [`TypeBadge.astro`](file:///workspaces/asu_med_materials/src/components/materials/TypeBadge.astro)
- **Location**: `src/components/materials/TypeBadge.astro`
- **Purpose**: Compact badge with authentic, downloaded brand icons (Google Drive, Telegram, YouTube, WhatsApp, Summary, Exam, Book) and localized label.
- **Icons**:
  - Downloaded official SVGs located in `public/icons/` (`google-drive.svg`, `youtube.svg`, `telegram.svg`, `whatsapp.svg`, etc.).
  - Rendered with modern neutral pill styling and crisp vector clarity.
- **Props**:
  ```typescript
  interface Props {
    type: ResourceType;
    size?: 'sm' | 'md';
  }
  ```

#### [`ModuleCard.astro`](file:///workspaces/asu_med_materials/src/components/materials/ModuleCard.astro)
- **Location**: `src/components/materials/ModuleCard.astro`
- **Purpose**: Card for navigation on the Year overview page, representing an academic module.
- **Props**:
  ```typescript
  interface Props {
    module: ModuleInfo;
    resourceCount?: number;
  }
  ```

#### [`SubjectBar.astro`](file:///workspaces/asu_med_materials/src/components/materials/SubjectBar.astro)
- **Location**: `src/components/materials/SubjectBar.astro`
- **Purpose**: Horizontal scrollable navigation and filtration bar for module subjects, linking to dedicated subject pages (`/module/[id]/[subject]`).
- **Props**:
  ```typescript
  interface Props {
    moduleId: string;
    subjects: string[];
    activeSubjectSlug?: string;
    activeSubjectName?: string;
    totalCount?: number;
    materialCounts?: Record<string, number>;
  }
  ```

#### [`SubjectSelectionCards.astro`](file:///workspaces/asu_med_materials/src/components/materials/SubjectSelectionCards.astro)
- **Location**: `src/components/materials/SubjectSelectionCards.astro`
- **Purpose**: Single scrollable row of clean subject selection boxes on the module page for instant client-side subject filtration.
- **Props**:
  ```typescript
  interface Props {
    moduleId: string;
    moduleTitle: string;
    subjects: string[];
    totalCount?: number;
    materialCounts?: Record<string, number>;
  }
  ```

#### [`YearSelector.astro`](file:///workspaces/asu_med_materials/src/components/materials/YearSelector.astro)
- **Location**: `src/components/materials/YearSelector.astro`
- **Purpose**: Fast switcher bar between Academic Years 1 to 5.
- **Props**:
  ```typescript
  interface Props {
    currentYear?: AcademicYear | 'all';
  }
  ```

---

### Search & Filtering

#### [`SearchBar.astro`](file:///workspaces/asu_med_materials/src/components/search/SearchBar.astro)
- **Location**: `src/components/search/SearchBar.astro`
- **Purpose**: High-performance search input with debounced input, keyboard shortcuts (`/` to focus, `ArrowUp`/`ArrowDown`/`Enter`/`Esc` to navigate), and realtime autocomplete suggestions dropdown.
- **Features**:
  - **Asynchronous Search Suggestions**: Lazy-loads catalogue data (`getClientMaterials()`) on hover/focus in the background with zero Firestore reads and zero initial page blocking.
  - **Categorized Results**: Surfaces matching video playlists (opening `/playlist/[id]` directly in-app) and standalone YouTube videos separately from documents, past exams, and drives.
  - **Fast Navigation**: Keyboard accessible combobox with direct click actions and Enter submission to the full catalog (`/search?q=...`).
- **Props**:
  ```typescript
  interface Props {
    placeholder?: string;
    initialQuery?: string;
    autofocus?: boolean;
    size?: 'md' | 'lg';
    enableSuggestions?: boolean; // defaults to true; set to false on /search
  }
  ```

#### [`FilterToolbar.astro`](file:///workspaces/asu_med_materials/src/components/search/FilterToolbar.astro)
- **Location**: `src/components/search/FilterToolbar.astro`
- **Purpose**: Horizontal pill filters for resource types. Selecting the **YouTube** filter matches both standalone YouTube videos (`type: 'youtube'`) and structured YouTube playlists (`type: 'playlist'`).
- **Props**:
  ```typescript
  interface Props {
    selectedType?: ResourceType | 'all';
  }
  ```

---

### Bookmarks & Common

#### [`BookmarksDrawer.astro`](file:///workspaces/asu_med_materials/src/components/bookmarks/BookmarksDrawer.astro)
- **Location**: `src/components/bookmarks/BookmarksDrawer.astro`
- **Purpose**: RTL slide-over Smart Drawer displaying the student's saved bookmarks organized by automatic academic hierarchy (`Module > Subject > Materials`).
- **Features**:
  - **Automatic Smart Grouping**: Materials are grouped by Module, and subdivided into clean Subject groups without bloated count pills.
  - **Quick Filters**: Instant toggle between `All` and `To Study` (unstudied only) to keep exam prep focused.
  - **Inline Studied Checkbox**: Interactive `w-6 h-6` checkbox matching the website theme for toggling completion directly inside the drawer.
  - **Home Page Shortcut**: Quick jump link to the student's Home Page Library.
- **Props**: None.

#### `ThemeToggle.astro` (Removed)
- **Status**: Removed. The website permanently enforces dark mode with a dark HTML class (`<html class="dark">`), deep zinc theme (`#09090b`), and luminous pastel accents for unified contrast.

#### [`Toast.astro`](file:///workspaces/asu_med_materials/src/components/common/Toast.astro)
- **Location**: `src/components/common/Toast.astro`
- **Purpose**: Floating toast notification container and global event listener (`window.showToast`).
- **Features**:
  - Supports `info`, `success`, `warning`, `error`, and `pwa` notification variants with matched icons.
  - Action buttons, dismiss button, auto-dismiss timeout, and smooth translation animations.

#### [`PwaInstallToast.astro`](file:///workspaces/asu_med_materials/src/components/pwa/PwaInstallToast.astro)
- **Location**: `src/components/pwa/PwaInstallToast.astro`
- **Purpose**: Detects device environment and prompts user to download and install the website as a PWA.
- **Rules & Guardrails**:
  - Checks if the website is already running in standalone mode (`display-mode: standalone`, `fullscreen`, iOS standalone, or already installed). If already a PWA, it strictly **never** displays the toast.

---

### Video Playlists & Embedded Player System

#### [`/playlist/[id]`](file:///workspaces/asu_med_materials/src/pages/playlist/[id].astro) (Dedicated Player Page)
- **Location**: `src/pages/playlist/[id].astro`
- **Purpose**: Distraction-free, interactive study player for watching playlists and tracking lecture progress.
- **Features**:
  - **Embedded YouTube Player**: 16:9 responsive embed supporting both multi-part video series (`youtube.com/embed/{id}`) and full YouTube playlists (`videoseries?list={playlistId}`).
  - **Watch Progress Tracking**: Interactive "Mark as Done" (تمت المشاهدة) checkmarks on individual lectures/parts, with real-time percentage progress bar.
  - **Persistence**: Watch progress persisted in `localStorage` under `asumed_playlist_{id}`.
  - **Sequential Stepper**: Previous/Next navigation controls for multi-part video collections.

---

### Contribution & Materials Sharing

#### [`ContributeForm.astro`](file:///workspaces/asu_med_materials/src/components/contribute/ContributeForm.astro)
- **Location**: `src/components/contribute/ContributeForm.astro`
- **Purpose**: Unified, zero-friction material sharing component supporting both single resource links and bulk/WhatsApp dumps in a single streamlined interface.
- **Features**:
  - Live client-side URL detection badge showing count of recognized links in real time.
  - Multi-line smart input accepting single URLs, multiple links, or complete WhatsApp messages.
  - Optional title/notes and contributor attribution inputs.
  - Dynamic module dropdown filtering based on selected academic year.
  - Automatic submission mode selection (`single` for individual link submissions, `dump` for bulk text/multiple links).
  - Submits payload to `/api/submit-material` with fallback to direct GitHub issue creation if serverless tokens are unconfigured.
  - Interactive success card replacing the form upon completion with issue link preview.
- **Props**:
  ```typescript
  interface Props {
    modules: ModuleInfo[];
  }
  ```

---

### Contributors & Site Team (`/contributors`)

The Core Team is dynamic, loaded directly from website administrators in Firestore (`role === 'admin'`), strictly limited to 8 cards. Each admin card displays their display name, avatar/initials, Admin role pill, `adminRoleDescription` (custom responsibility/role description), bio, and their contact buttons. The resource contributors and content creators are derived from materials data.

#### [`ContactButtons.astro`](file:///workspaces/asu_med_materials/src/components/contributors/ContactButtons.astro)
- **Location**: `src/components/contributors/ContactButtons.astro`
- **Purpose**: Unified, branded contact pills for WhatsApp, Telegram, Facebook, YouTube, LinkedIn, GitHub, Instagram, Linktree, Email, Website, and Other platforms. Accepts both `PersonContacts` and `UserContact[]` arrays.
- **Props**:
  ```typescript
  interface Props {
    contacts?: PersonContacts | UserContact[];
    showLabels?: boolean;
  }
  ```

#### [`AuthorCard.astro`](file:///workspaces/asu_med_materials/src/components/contributors/AuthorCard.astro)
- **Location**: `src/components/contributors/AuthorCard.astro`
- **Purpose**: Core team card with circular avatar (`160px` diameter) or initials fallback, name, role badge, `adminRoleDescription` pill, bio, and responsive contact buttons. Owner badges are omitted to keep cards unified.
- **Props**:
  ```typescript
  interface Props {
    author: AuthorEntry;
  }
  ```

#### [`ContributorCard.astro`](file:///workspaces/asu_med_materials/src/components/contributors/ContributorCard.astro)
- **Purpose**: Compact ranked card (`#rank` + total count). Click opens an accessible anchored popup card directly beneath the clicked contributor card/name with a directional pointer caret, active card highlight, total sources and subject count, top types, per-year breakdown, contacts, and a link to search their materials (`/search?q=<name>`). Supports auto-closing other popups, outside click, and Escape key dismissal. Supports both content creators (`creator`) and platform uploaders/curators (`resource`) with tailored badges and actions.
- **Props**:
  ```typescript
  interface Props {
    contributor: ContributorStats;
    dialogId: string;
    rank: number;
    roleType?: 'creator' | 'resource';
  }
  ```

---

### Home Page Student Hub (`src/pages/index.astro`)
The homepage reuses canonical shared components directly rather than bespoke card implementations:
- **Welcome & Focus Banner**: Minimalist alert matching the original design displaying active year, direct link to year modules, and change year trigger.
- **Personal Study Library**: Reuses [`ResourceCard.astro`](file:///workspaces/asu_med_materials/src/components/materials/ResourceCard.astro) inside responsive subject grids structured by automatic academic hierarchy (`Module > Subject > Materials`). Includes dynamic module filter chips and an unstudied-only toggle. Removes all manual folder dialogs, count boxes, and extraneous pills for a clean, unified presentation.

---

### Feedback & Community Voice (`/feedback`)

#### [`FeedbackForm.astro`](file:///workspaces/asu_med_materials/src/components/feedback/FeedbackForm.astro)
- **Location**: `src/components/feedback/FeedbackForm.astro`
- **Purpose**: Unified feedback and issue reporting form allowing students to submit feature ideas, report broken/outdated links, and log bugs directly to Google Sheets via Google Apps Script.
- **Key Features**:
  - Category selector (`suggestion`, `content_issue`, `bug`, `general`).
  - Contextual Academic Year & Module filters prefilled from `localStorage.getItem('asumed_user_year')`.
  - Attribution & follow-up contact fields (optional).
  - Clean error banner and responsive loading button state.
  - Dedicated warm success card with instant reset action.
  - View Transitions safe (`astro:after-swap`).
- **Props**:
  ```typescript
  interface Props {
    modules: ModuleInfo[];
  }
  ```

---

### Flashcards (`/flashcards/[id]`)

Flashcard decks are integrated directly into module pages ([`src/pages/module/[id].astro`](file:///home/mwael/work/asu_med_materials/src/pages/module/[id].astro)) and filtered via [`FilterToolbar.astro`](file:///home/mwael/work/asu_med_materials/src/components/search/FilterToolbar.astro). Students can bookmark them, mark them as studied, and launch interactive study directly.

#### [`StudyPlayer.astro`](file:///home/mwael/work/asu_med_materials/src/components/flashcards/StudyPlayer.astro)
- **Location**: `src/components/flashcards/StudyPlayer.astro`
- **Purpose**: Interactive study player providing the **Reveal → Again / Known** flow, touch gestures (tap to reveal, horizontal toss with green/pale red side shades), desktop keyboard navigation (`Space / ↑` to reveal, `← / →` for Again/Known), centered typography, interactive hint button/panel, animated gradient progress bar, and pause/reset dialog.

#### Touch interaction and controller lifecycle

- Player orchestration lives in `src/scripts/flashcards/player.ts`; native pointer bindings, pure gesture decisions, animations, rating transactions, and HTML preparation have separate modules in that folder. Interaction types live in `src/types/flashcardInteraction.ts`.
- Vertical gestures scroll the page normally. The card uses `touch-action: pan-y pinch-zoom`, preserving browser pinch zoom. Revealed cards capture deliberate horizontal drags after 10 px of movement and a 1.3:1 horizontal direction ratio. Physical left is Again and right is Known in either language.
- Release distance must reach 22% of card width, bounded to 60–100 px, to rate; shorter drags settle back. Taps under 350 ms reveal an unrevealed card. Long presses, mouse/pen selection within the card, interactive controls, and image taps do not reveal or rate. Image taps still open the viewer; drag-generated clicks are suppressed.
- Touch contacts disable selection on card content in the capture phase of `pointerdown`, so nested text and decorative elements can initiate dragging. Touch text copying is intentionally disabled; editable fields remain selectable, and buttons/links remain tap-only. Mouse/pen contacts restore selection styling, including on hybrid devices. Selection elsewhere on the page never blocks grabbing. The input-mode marker is removed on disposal.
- Pointer ID tracking, cancellation/capture-loss handling, and second-touch cancellation prevent stale drags. Painting is batched per animation frame, with no transform transition during dragging. A stationary viewport clips horizontal toss overflow without creating an inner vertical scroller.
- Touch browsers implicitly capture the original child element. Horizontal dragging transfers capture to the card before applying drag styling; the child's bubbling `lostpointercapture` does not cancel the gesture. Only capture loss targeting the card while it no longer holds capture cancels it. Capture acquisition failures cancel cleanly without rating. Window move/up/cancel listeners run in the capture phase so descendant propagation stops cannot interrupt tracking.
- Gestures, buttons, and keyboard shortcuts share one rating transaction. Accepted ratings update state and save in the background once; cancellable Web Animations API sequences then display the next card. Pause, reset, language changes, navigation, and tab suspension invalidate stale visual callbacks. Reduced motion skips decorative animations.
- Initialization gates interaction until progress is loaded. Instance-owned abort signals remove listeners on disposal. Question/answer DOM is retained for the current card across reveal and language changes, preserving images and hint state. Reveal and advancement never programmatically scroll the page.
- Run `pnpm run test:flashcards` for gesture, pointer-binding, rating-lock, interruption, and reduced-motion regressions; then `pnpm exec astro check` and `pnpm run build`.
- Device acceptance: verify iOS Safari, Android Chrome, and installed PWA mode with long/image-heavy cards, portrait/landscape, Arabic/English, image taps, text-origin touch swipes, desktop text selection, pinch zoom, and repeated ratings. Confirm vertical scrolling never displaces or rates the card and horizontal dragging follows the finger, including when contact starts on nested text. Verify touch-to-mouse switching on hybrid devices and native selection in editable fields. Record a mobile performance trace to check for recurring layout work. Synthetic tests cannot validate browser scrolling or selection arbitration.

#### [`CardContent.astro`](file:///home/mwael/work/asu_med_materials/src/components/flashcards/CardContent.astro)
- **Location**: `src/components/flashcards/CardContent.astro`
- **Purpose**: Renders sanitized card HTML with automatic RTL/LTR detection, centered typography (`text-center`), responsive eager image framing, cloze deletions highlighting, and automatic suppression of empty Anki boilerplate sections.

#### [`ImageViewer.astro`](file:///home/mwael/work/asu_med_materials/src/components/flashcards/ImageViewer.astro)
- **Location**: `src/components/flashcards/ImageViewer.astro`
- **Purpose**: Accessible modal lightbox dialog for zooming and enlarging medical diagrams and cards with full backdrop dismissal.

#### [`FlashcardsManager.astro`](file:///home/mwael/work/asu_med_materials/src/components/admin/FlashcardsManager.astro)
- **Location**: `src/components/admin/FlashcardsManager.astro`
- **Purpose**: Admin dashboard tab for inspecting, filtering, and publishing/unpublishing flashcard decks.

---

### Curated Collections & Featured Timeline Packs

#### [`FeaturedCollections.astro`](file:///home/mwael/work/asu_med_materials/src/components/materials/FeaturedCollections.astro)
- **Location**: `src/components/materials/FeaturedCollections.astro`
- **Purpose**: Replaces the generic "Recently Added Materials" section on the home page. Pre-renders top-level curated collections and packs grouped for key timeline situations (practical exams, finals revision, midterms, high-yield summaries).
- **Zero-Flash SSR Hydration**: Uses inline pre-paint scripts matching `localStorage.getItem('asumed_user_year') || '2'` to eliminate layout shifts when students switch years.
- **Hierarchical Subgroups Support**: Only root collections (`!parentId`) are displayed on the home page to avoid timeline clutter. Clicking into any parent collection (e.g. *Practical Exam Pack*) displays organized doctor subgroups (e.g. *Dr. Marco*, *Dr. Sameh*) and their corresponding materials directly.

#### [`CollectionCard.astro`](file:///home/mwael/work/asu_med_materials/src/components/materials/CollectionCard.astro)
- **Location**: `src/components/materials/CollectionCard.astro`
- **Purpose**: Unified card component representing a curated pack. Displays situation category badges (`practical`, `finals`, `midterm`, `revision`, `general`), year badge, bookmark button with live optimistic counter, and item/subgroup counts.



## Lesson-flow components

- **PageHeading**: Compact page title, optional breadcrumb links, and an action slot. Props: `title`, optional `crumbs: { title, href }[]`.
- **NavigationCards**: Responsive navigation cards with a 112px minimum height (128px from the small breakpoint). Props: `items: NavigationCardItem[]`, optional `emptyMessage`. Supports optional `appearance` (icon + pastel color token) or legacy `subject` prop for softly tinted full-height icon badges. Long titles wrap without fixing card height.
- **SubjectIcon**: Decorative medical SVGs selected by `getSubjectAppearance` or `getModuleAppearance` (supporting `droplet`, `compass`, `brain`, `activity`, `pill`, `microscope`, `bacteria`, `bone`, `monitor`, `book`, etc.) with dark-mode pastel badge styling.
- **ModuleDirectory**: Active curriculum module destinations for the supplied year-scoped module list, rendering module icon and color badges via `getModuleAppearance`. No descriptions or counts.
- **SavedYearScope**: Binds the year-scope controller to sections marked `data-scope-year`. Updates on preference changes and cross-tab storage events; shows one empty state when nothing matches.
- **TypeDiscovery**: Shared Videos/PDFs/Flashcards discovery renderer, with `type` selecting the content class. Groups by module and subject and resolves assigned resources into their doctor workspace.
- **DoctorPlayer**: Responsive viewer plus a tabbed sidebar; props `entries: StudyEntry[]`, `materials: MaterialItem[]`. Only populated Videos/PDFs/Links tabs render. The typed controller handles item selection, media disposal, shared URLs, progress, and bookmarks.
- **AdminLessonManager**: Lazy-loaded lesson editor and per-material assignment controls. Lists inactive lessons for management; validates module/subject relationships before saving.

Public module/subject routes use these components instead of SubjectBar and FilterToolbar. Legacy grouping components remain available to existing consumers. See [Study flow](STUDY_FLOW.md) for data and route details.

Practical image collections, English study descriptions, annotation commands and viewer behavior: [Practical image uploads](./PRACTICAL_IMAGES.md).

Standalone HTML embeds and Clinical PDF lessons: [Interactive materials](./INTERACTIVE_MATERIALS.md).
