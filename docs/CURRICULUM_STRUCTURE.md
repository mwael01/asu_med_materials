# Ain Shams University Medicine Curriculum Structure

This document outlines the standard 5-year modular curriculum at Ain Shams University Faculty of Medicine (FOM-ASU) used to organize study materials.

---

## 1. Academic Structure Overview

The medical program spans 5 years divided into two primary phases:
1. **Pre-Clerkship / Integrated Phase (Years 1–3)**: System-based integrated modules covering basic medical sciences (Anatomy, Histology, Physiology, Biochemistry, Pathology, Pharmacology, Microbiology, Parasitology) along with clinical skills and community medicine.
2. **Clerkship / Clinical Phase (Years 4–5)**: Rotations through clinical specialties (Internal Medicine, General Surgery, Pediatrics, Obstetrics & Gynecology, and subspecialties).

---

## 2. Currently Active & Configured Modules on the Platform

### Year 1 — Semester 1 (Active & Visible)
- **Introduction Module (MED101)**: `year1-introduction`
  - **Subjects**: Anatomy, Physiology, Histology, Biochemistry, Immunology, Genetics, Embryology, Presentation Skills.
  - **Resources**: Central Drives, SharePoint revisions, MCQs, practical lab revisions, YouTube playlists, and previous year recordings.
- **ICT Module (MED102)**: `year1-ict`
  - **Subjects**: ICT.
  - **Resources**: Office 365, Generative AI, Outlook, OneDrive, Microsoft Word, PowerPoint, Excel, Microsoft Forms, Teams, and OneNote comprehensive courses.

### Year 1 — Semester 2 (Stored in Firestore & Hidden for Now)
> [!NOTE]
> Second semester modules are stored directly in Cloud Firestore with `semester: 2`. The application code filters out second semester modules and materials from public views to keep the UI clean and relevant during Semester 1. When Semester 2 begins, removing the `semester !== 2` filter will instantly reveal all 79 curated resources across these modules.

- **General Pharmacology (MED103)**: `year1-general-pharmacology` (`semester: 2`)
- **General Pathology (MED104)**: `year1-general-pathology` (`semester: 2`)
- **Infection Module (MED105)**: `year1-infection` (`semester: 2`)
- **Locomotor Module (MED106)**: `year1-locomotor` (`semester: 2`)

### Year 2 — Semester 1 (Chronological Curriculum Order)
- **Blood & Lymphatic System (MED201)**: `year2-blood` (`semester: 1`, `order: 1`, `active: false`, `icon: 'droplet'`, `color: 'red'`)
  - **Subjects**: Anatomy, Physiology, Histology, Biochemistry, Pharmacology, Pathology, Parasitology, Microbiology, Clinical Lectures.
  - **Resources**: Central Drives, Video Playlists & Embedded Players, Telegram Lecture Recordings, Audio Revisions, MCQs & Essay Banks, Formatives, and Past Finals.
- **Respiratory Module (MED202)**: `year2-respiratory` (`semester: 1`, `order: 2`, `active: false`, `icon: 'lungs'`, `color: 'cyan'`)
  - **Subjects**: Anatomy, Histology, Physiology, Biochemistry, Pathology, Pharmacology, Microbiology, Parasitology.
  - **Curriculum Structure**: 52 lessons across Weeks 5–9 mapped from the faculty timetable, featuring shared multi-department lecture slots (e.g. Nose & Paranasal sinuses in Anatomy and Histology) with isolated subject material assignments.
- **Cardiovascular System (MED203 — Default Active Module)**: `year2-cvs` (`semester: 1`, `order: 3`, `active: true`, `icon: 'heart'`, `color: 'rose'`)
  - **Subjects**: Physiology, Anatomy & Embryology, Histology, Biochemistry, Pharmacology, Pathology, Microbiology, Cardiology.
  - **Curriculum Structure**: Weeks 10–15, 22 November to 31 December 2026. Firestore records L1–L83, the practical sessions, and assessment dates. The subject directory opens teacher materials and keeps the syllabus available alongside them.

---

## 3. Full Faculty Curriculum Mapping (Reference)

### Year 1: Foundation & Early Systems
- **Foundation Module (MED101)**
- **Musculoskeletal System (MED102)**
- **Cardiovascular System 1 (MED103)**

### Year 2: Major Organ Systems
- **Blood & Lymphatic System (MED201 - Active)**
- **Respiratory System (MED202)**
- **Gastrointestinal System & Nutrition (MED203)**
- **Endocrine & Metabolism (MED204)**
- **Renal & Urinary System (MED205)**

### Year 3: Neurosciences, Reproduction & Pre-clinical Integration
- **Central Nervous System (MED301)**: Neuroanatomy, neurophysiology, neuropathology, neuropharmacology.
- **Special Senses (MED302)**: Eye, ear, nose, throat fundamentals.
- **Reproductive System (MED303)**: Male and female reproductive systems, embryology, genetics.
- **Integumentary & Multi-system Integration (MED304)**: Dermatology fundamentals, systemic pathology, transition to clinical practice.

### Year 4: Major Clinical Specialties (Part 1)
- **General Surgery**: Upper GI, lower GI, vascular, breast, endocrine surgery, emergency surgery.
- **Internal Medicine (Part 1)**: Cardiology, pulmonology, gastroenterology, nephrology.
- **Pediatrics**: Neonatology, growth & development, pediatric infections, pediatric nutrition.
- **Community & Occupational Medicine**: Epidemiology, biostatistics, public health, preventive medicine.

### Year 5: Major Clinical Specialties (Part 2) & Subspecialties
- **Obstetrics & Gynecology**: Normal & high-risk pregnancy, labor, gynecologic oncology, reproductive endocrinology.
- **Internal Medicine (Part 2) & Subspecialties**: Neurology, rheumatology, hematology, oncology, infectious diseases.
- **Specialized Surgery**: Orthopedics, ophthalmology, ENT, neurosurgery, urology.
- **Forensic Medicine & Clinical Toxicology**: Medical ethics, legal medicine, toxic exposure management.

---

## 3. General & Cross-Year Resource Categories

In addition to modular resources, students require cross-cutting materials:
- **General Drives**: Comprehensive batch drives containing multi-year archives.
- **Student Activity & Channels**: Official ASU batch channels, exam coordination, student union announcements.
- **Medical Skills & USMLE / IFOM Prep**: Question banks, First Aid references, clinical examination video guides.

---

# General Instructions

- Investigate and purify the provided data before adding them to the website
- Make sure no duplicate materials in the website for the same year and module
