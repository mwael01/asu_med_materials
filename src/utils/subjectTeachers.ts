import type { Lesson } from '../types/lessons';
import type { MaterialItem } from '../types/materials';
import { lessonDoctors } from './lessons';
import { isMaterialAssignedToLesson } from './materialLessonLinks';
import { isPracticalImageMaterial } from './practicalImages';
import { subjectToSlug } from './slug';
import { isFlashcards, studyEntries } from './studyContent';
import { isDepartmentMaterial } from './teacherGrouping';

export function usesSubjectTeachers(moduleId: string): boolean {
  return moduleId === 'year2-cvs' || moduleId === 'year2-respiratory';
}

export function subjectTeacherPath(moduleId: string, subject: string, key: string): string {
  return `/module/${encodeURIComponent(moduleId)}/${subjectToSlug(subject)}/teacher/${encodeURIComponent(key)}`;
}

export function subjectTeachers(materials: MaterialItem[]) {
  return lessonDoctors(materials.filter(item =>
    !isDepartmentMaterial(item) && !isFlashcards(item) && !isPracticalImageMaterial(item) &&
    studyEntries([item]).length > 0
  ));
}

export function departmentLessons(lessons: Lesson[], materials: MaterialItem[]): Lesson[] {
  const department = materials.filter(item =>
    isDepartmentMaterial(item) && !isFlashcards(item) && !isPracticalImageMaterial(item)
  );
  return lessons.filter(lesson => department.some(item => isMaterialAssignedToLesson(item, lesson)));
}
