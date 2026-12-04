import type { QuestionBankRef, StudyQuestion } from '../../types/questions';
import { loadQuestions } from '../../data/questions';

export async function initQuestionSolver() {
  const root = document.querySelector<HTMLElement>('[data-question-solver]');
  if (!root || root.dataset.ready) return;
  root.dataset.ready = 'true';

  const get = <T extends HTMLElement>(name: string) => root.querySelector<T>(`[data-${name}]`)!;
  const status = get('load-status');
  let questions: StudyQuestion[];
  try {
    const bank: QuestionBankRef = JSON.parse(get('question-bank').textContent || '{}');
    questions = await loadQuestions(bank);
  } catch {
    status.textContent = 'This question bank could not load. Reload the page to try again.';
    return;
  }
  if (!root.isConnected) return;
  status.hidden = true;
  get('question-body').hidden = false;
  const position = get('position');
  const prompt = get('prompt');
  const image = get<HTMLImageElement>('prompt-image');
  const choices = get('choices');
  const feedback = get('feedback');
  const check = get<HTMLButtonElement>('check');
  const next = get<HTMLButtonElement>('next');
  let index = 0;
  let points = 0;
  let inputs: HTMLInputElement[] = [];

  function render() {
    const question = questions[index];
    feedback.textContent = '';
    check.disabled = true;
    check.hidden = !question;
    next.hidden = true;
    choices.replaceChildren();
    image.hidden = !question?.image;
    if (question?.image) image.src = question.image;
    else image.removeAttribute('src');

    if (!question) {
      position.textContent = 'Practice complete';
      prompt.textContent = `You answered ${points} of ${questions.length} correctly.`;
      next.textContent = 'Start again';
      next.hidden = false;
      return;
    }
    position.textContent = `Question ${index + 1} of ${questions.length}`;
    prompt.textContent = question.text || 'Choose the answer that matches the figure.';
    inputs = question.choices.map((choice, i) => {
      const row = document.createElement('label');
      row.className = 'flex min-h-12 cursor-pointer items-start gap-3 rounded-lg border border-zinc-300 p-3 whitespace-pre-wrap focus-within:ring-2 focus-within:ring-emerald-500 dark:border-zinc-700';
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = 'question-answer';
      input.value = String(i);
      input.className = 'mt-1 accent-emerald-600';
      input.addEventListener('change', () => { check.disabled = false; });
      const body = document.createElement('span');
      body.textContent = choice.text || '';
      if (choice.image) {
        const option = document.createElement('img');
        option.src = choice.image;
        option.alt = `Option ${i + 1} figure`;
        option.className = 'mt-1 max-h-48 max-w-full rounded object-contain';
        body.append(option);
      }
      row.append(input, body);
      choices.append(row);
      return input;
    });
  }

  check.addEventListener('click', () => {
    const question = questions[index];
    const selected = inputs.findIndex(input => input.checked);
    if (!question || selected < 0 || check.disabled) return;
    check.disabled = true;
    inputs.forEach(input => { input.disabled = true; });
    const correct = selected === question.answer;
    if (correct) points++;
    const answer = question.choices[question.answer].text || `option ${question.answer + 1}`;
    feedback.textContent = [
      correct ? 'Correct.' : `Correct answer: ${answer}`,
      question.explanation,
    ].filter(Boolean).join('\n\n');
    next.textContent = index + 1 < questions.length ? 'Next question' : 'See results';
    next.hidden = false;
    next.focus();
  });
  next.addEventListener('click', () => {
    if (index >= questions.length) {
      index = 0;
      points = 0;
    } else {
      index++;
    }
    render();
    prompt.focus();
  });
  render();
}
