import type { QuestionBankRef, StudyQuestion } from '../types/questions';

export function questionBanks(value: unknown): QuestionBankRef[] {
  return Array.isArray(value) ? value.filter(entry =>
    typeof entry?.id === 'string' && /^[a-z0-9-]+$/.test(entry.id) &&
    typeof entry.title === 'string' && typeof entry.url === 'string' &&
    entry.url.startsWith('https://') && Number.isInteger(entry.count) && entry.count > 0
  ) : [];
}

export async function loadQuestions(bank: Pick<QuestionBankRef, 'url' | 'count'>): Promise<StudyQuestion[]> {
  const response = await fetch(bank.url, { signal: AbortSignal.timeout(8000) });
  if (!response.ok) throw new Error('Question bank unavailable');
  const data: unknown = await response.json();
  if (!Array.isArray(data) || data.length !== bank.count) throw new Error('Incomplete question bank');
  const ids = new Set<string>();
  for (const q of data) {
    if (typeof q?.id !== 'string' || ids.has(q.id) || !Array.isArray(q.choices) ||
        q.choices.length < 2 || !Number.isInteger(q.answer) || q.answer < 0 || q.answer >= q.choices.length) {
      throw new Error('Invalid question bank');
    }
    ids.add(q.id);
  }
  return data;
}
