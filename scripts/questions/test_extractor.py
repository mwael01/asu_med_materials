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

    def test_asu2learn_split_header_moodle_review(self):
        sample = """
QUESTION
Not answered
Marked out of 1.00
1
Pulmonary circulation has lower resistance than systemic circulation because:
a. It is longer
b. It is wider than systemic circulation
c. It has higher pressure
d. It has thicker walls
The correct answer is: It is wider than systemic circulation
"""
        qs = ex._parse_moodle_attempt_review(sample)
        self.assertEqual(len(qs), 1)
        self.assertEqual(qs[0]["answer"], 1)

    def test_al_azhar_inline_answer_and_footer_cleaning(self):
        self.assertEqual(ex.INLINE_ANS_RE.match("(CORRECT/ e)").group(1).lower(), "e")
        self.assertEqual(ex.INLINE_ANS_RE.match("( EXCEPT / c )").group(1).lower(), "c")
        self.assertFalse(ex.is_clean_text("c~:~:~:ctic"))
        self.assertFalse(ex.is_clean_text("The best indicator of vagal tone is Hea rate"))
        res = ex._finalize_questions(
            [
                {
                    "text": "Which is not true concerning capillaries:",
                    "choices": [
                        {"text": "Thin wall"},
                        {"text": "Exchange vessels"},
                        {"text": "They are pressure stores. Page | 12 CVS Questions- 1"},
                        {"text": "High total cross-sectional area"},
                    ],
                    "answer": 2,
                    "method": "answer_key_table",
                },
                {
                    "text": "Which segment corresponds to ventricular ejection?",
                    "choices": [{"text": "A-B"}, {"text": "B-C"}, {"text": "C-D"}, {"text": "D-A"}],
                    "answer": 1,
                    "method": "answer_key_table",
                },
            ],
            source_label="Test",
            pages=1,
        )
        self.assertEqual(len(res["questions"]), 1)
        self.assertEqual(res["questions"][0]["choices"][2]["text"], "They are pressure stores.")
        self.assertEqual(res["skippedImage"], 1)

    def test_cvs_taxonomy_prevents_false_hijacks(self):
        # Word "If" must NOT hijack into electric-activity (funny current)
        _, _, lid, _ = tax.classify_question(
            "If pressure-volume loops of both ventricles are compared, they will have:",
            "The same width only The same height only Different stroke volumes",
            module_hint="year2-cvs",
            subject_hint="Physiology",
        )
        self.assertEqual(lid, "year2-cvs-phys-l-cardiac-cycle")
        # Skull base foramen ovale (mandibular nerve) must NOT route to heart embryology
        _, _, lid2, _ = tax.classify_question(
            "Injury to the right mandibular nerve as it passes through foramen ovale produces:",
            "Loss of general sensation to anterior 2/3 of tongue",
            module_hint="year2-cvs",
            subject_hint="Anatomy & Embryology",
        )
        self.assertNotEqual(lid2, "year2-cvs-anat-l-heart-embryology-2-3")

    def test_near_duplicate_and_cross_bank_deduplication(self):
        q1 = {
            "text": "The right coronary artery arises from:",
            "choices": [{"text": "Anterior aortic sinus."}, {"text": "Left posterior sinus."}],
            "answer": 0,
            "source": "ASU Heart Questions",
        }
        q2 = {
            "text": "Right coronary artery arises from which sinus?",
            "choices": [{"text": "Anterior aortic sinus"}, {"text": "Coronary sinus"}],
            "answer": 0,
            "source": "MedMCQA",
        }
        q3 = {
            "text": "Anterior cardiac vein opens into -",
            "choices": [{"text": "Right atrium"}, {"text": "Coronary sinus"}],
            "answer": 0,
            "source": "MedMCQA",
        }
        q4 = {
            "text": "Anterior cardiac vein open into ?",
            "choices": [{"text": "Right atrium"}, {"text": "Left atrium"}],
            "answer": 0,
            "source": "MedMCQA",
        }
        q5 = {
            "text": "During heavy exercise, which of the following decreases:",
            "choices": [{"text": "TPR."}, {"text": "Heart rate."}],
            "answer": 0,
            "source": "Egyptian Physio",
        }
        q6 = {
            "text": "Which of the following decreases during heavy exercise:",
            "choices": [{"text": "TPR."}, {"text": "Cardiac output."}],
            "answer": 0,
            "source": "Egyptian Physio",
        }
        deduped_local, dups1, _ = builder.resolve_deduplicated_pool([q1, q5, q6], set(), [])
        self.assertEqual(len(deduped_local), 2)
        self.assertEqual(dups1, 1)
        sigs = [builder.question_signature(q) for q in deduped_local]
        # Cross-bank dedup must drop q2 (near-dup of q1) AND merge q3+q4 into 1
        deduped_open, dups2, _ = builder.resolve_deduplicated_pool([q2, q3, q4], set(), sigs)
        self.assertEqual(len(deduped_open), 1)
        self.assertEqual(dups2, 2)


if __name__ == "__main__":
    unittest.main()
