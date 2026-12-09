"""Unit tests for the reusable question extraction and curriculum classification pipeline."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import build_question_banks as builder
import lesson_taxonomy as tax
import pdf_mcq_extractor as ex


class TestQuestionPipeline(unittest.TestCase):
    def test_moodle_attempt_review_parsing(self):
        sample = """
Question 1
Complete
Mark 1.00 out of 1.00
Select one:
Which drug is the fastest acting inhaled bronchodilator in acute asthma?
a. Salmeterol
b. Salbutamol
c. Tiotropium
d. Montelukast
Feedback
The correct answer is: Salbutamol

Question 2
Complete
Mark 1.00 out of 1.00
Which structure produces pulmonary surfactant?
a. Type I pneumocyte
b. Type II pneumocyte
c. Clara cell
d. Alveolar macrophage
The correct answer is: Type II pneumocyte
"""
        qs = ex._parse_moodle_attempt_review(sample)
        self.assertEqual(len(qs), 2)
        self.assertEqual(qs[0]["answer"], 1)
        self.assertEqual(qs[1]["answer"], 1)

    def test_clean_text_rejects_broken_concatenation_and_image_stems(self):
        self.assertFalse(ex.is_clean_text("Whichofthefollowingdrugsispenicillinaseresistant"))
        self.assertTrue(ex.is_clean_text("Which of the following drugs is penicillinase-resistant?"))
        self.assertIsNotNone(ex.IMAGE_DEPENDENCY_RE.search("Identify the structure shown in the figure below:"))
        self.assertIsNone(ex.IMAGE_DEPENDENCY_RE.search("Which nerve supplies the diaphragm?"))

    def test_normalize_subject_microbiology_not_biochemistry(self):
        self.assertEqual(tax.normalize_subject("Microbiology", "year2-cvs"), "Microbiology")
        self.assertEqual(tax.normalize_subject("Biochemistry", "year2-cvs"), "Biochemistry")
        self.assertEqual(tax.normalize_subject("Anatomy", "year2-cvs"), "Anatomy & Embryology")
        self.assertEqual(tax.normalize_subject("Anatomy", "year2-respiratory"), "Anatomy")

    def test_stem_weighted_lesson_classification(self):
        # Stem is clearly Pulmonary TB even if distractors mention lung carcinoma
        mod, subj, lid, score = tax.classify_question(
            "Secondary pulmonary TB with caseous necrosis and Ghon complex commonly affects:",
            "Squamous cell carcinoma Adenocarcinoma Small cell carcinoma Apex of the lung",
            module_hint="year2-respiratory",
            subject_hint="Pathology",
        )
        self.assertEqual(mod, "year2-respiratory")
        self.assertEqual(lid, "year2-resp-patho-pulmonary-tb")
        self.assertGreaterEqual(score, 10)

    def test_teacher_and_university_detection(self):
        teacher, _ = builder.detect_teacher({"title": "anatomy questions of CVS المنوفيه.pdf"}, "")
        self.assertEqual(teacher, "Menoufia University")
        teacher2, _ = builder.detect_teacher({"title": "vessels القصر العيني.pdf"}, "")
        self.assertEqual(teacher2, "Kasr Al Ainy (Cairo University)")
        teacher3, _ = builder.detect_teacher({"title": "د_خالد_موافي_+_د_البلقاسي_المنصوره.pdf"}, "")
        self.assertEqual(teacher3, "Mansoura University")

    def test_clean_source_label_removes_double_parens(self):
        cleaned = builder.clean_source_label("Micro MCQ by Mazen [RSP] (Medicine_way_bot / Basic data / Resp))")
        self.assertNotIn("))", cleaned)
        self.assertIn("Medicine Way Bot", cleaned)


if __name__ == "__main__":
    unittest.main()
