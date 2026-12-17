import type { QuestionBankRef } from '../types/questions';
import { subjectToSlug } from './slug';

export const OTHER_SUBJECTS = 'Other subjects';

export function isAssessmentBank(bank: QuestionBankRef): boolean {
  return !bank.teacher && bank.id.startsWith('assessment-');
}

export function isPracticalBank(bank: QuestionBankRef): boolean {
  return !bank.teacher && bank.id.startsWith('practical-');
}

export function isPracticeBank(bank: QuestionBankRef): boolean {
  return !bank.teacher && !isAssessmentBank(bank) && !isPracticalBank(bank);
}

export function bankBelongsToSubject(bank: QuestionBankRef, subject: string): boolean {
  return Boolean(bank.subject) && subjectToSlug(bank.subject!) === subjectToSlug(subject);
}

export function groupBanksBySubject(banks: QuestionBankRef[]): { title: string; banks: QuestionBankRef[] }[] {
  const subjects = [...new Set(banks.map(bank => bank.subject || OTHER_SUBJECTS))].sort((a, b) =>
    a === OTHER_SUBJECTS ? 1 : b === OTHER_SUBJECTS ? -1 : a.localeCompare(b)
  );
  return subjects.map(subject => ({
    title: subject,
    banks: banks.filter(bank => (bank.subject || OTHER_SUBJECTS) === subject)
  }));
}
