# Question banks

Lesson questions open from the lesson page. Module banks with IDs beginning with `assessment-` or `practical-` appear on the corresponding module study page. Each solver loads one bank. Question content and images are immutable R2 objects. The existing versioned Firestore catalogue carries only bank references.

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

Keep past papers grouped by their original exam names at module level. Set `teacher` only when the author is verified. That metadata places a bank under Teacher exams. The optional source field is reserved for internal provenance.

Practice opens on the first question. The gear menu switches between manual checking, automatic grading, and end-of-attempt feedback, and can shuffle upcoming questions or answer options. Preferences are stored on the device. Previous and Next preserve submitted answers, and the results page supports review and retrying missed questions. Number keys select an answer and Enter continues. The solver respects reduced-motion preferences.

Module **Chapter questions** groups available practice by subject and lesson, and the subject page opens directly to its chapters. Module **Teacher questions** organizes sourced question banks by subject, and verified chapter sections also appear on the corresponding lesson. When converting PDFs, preserve the original answer key and any shared case context. Keep written questions and unavailable keys in the original resource. External practical quizzes stay as links in their practical sections.
