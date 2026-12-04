import type { QuestionBankRef, QuestionChoice, StudyQuestion } from '../../types/questions';
import { loadQuestions } from '../../data/questions';

type Answered = { question: StudyQuestion; selected: number };
const motion = '(prefers-reduced-motion: reduce)';

function shuffled<T>(items: T[]): T[] {
  const values = [...items];
  for (let i = values.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [values[i], values[j]] = [values[j], values[i]];
  }
  return values;
}

function choiceContent(choice: QuestionChoice, alt: string): HTMLSpanElement {
  const content = document.createElement('span');
  content.textContent = choice.text || '';
  if (choice.image) {
    const image = document.createElement('img');
    image.src = choice.image;
    image.alt = alt;
    image.loading = 'lazy';
    image.className = 'mt-1 max-h-48 max-w-full rounded object-contain';
    content.append(image);
  }
  return content;
}

export async function initQuestionSolver() {
  const root = document.querySelector<HTMLElement>('[data-question-solver]');
  if (!root || root.dataset.ready) return;
  root.dataset.ready = 'true';

  const get = <T extends HTMLElement>(name: string) => root.querySelector<T>(`[data-${name}]`)!;
  const status = get('load-status');
  let questions: StudyQuestion[];
  try {
    const bank: Pick<QuestionBankRef, 'url' | 'count'> = JSON.parse(get('question-bank').textContent || '{}');
    questions = await loadQuestions(bank);
  } catch {
    status.textContent = 'This question bank could not load. Reload the page to try again.';
    return;
  }
  if (!root.isConnected) return;

  const setup = get<HTMLFormElement>('setup');
  const body = get('question-body');
  const results = get('results');
  const amount = get<HTMLSelectElement>('amount');
  const mode = get<HTMLSelectElement>('feedback-mode');
  const shuffleQuestions = get<HTMLInputElement>('shuffle-questions');
  const shuffleAnswers = get<HTMLInputElement>('shuffle-answers');
  const progress = get<HTMLProgressElement>('progress');
  const position = get('position');
  const frame = get('question-frame');
  const prompt = get('prompt');
  const image = get<HTMLImageElement>('prompt-image');
  const choices = get('choices');
  const feedback = get('feedback');
  const check = get<HTMLButtonElement>('check');
  const next = get<HTMLButtonElement>('next');
  const retry = get<HTMLButtonElement>('retry');
  let session: StudyQuestion[] = [];
  let answered: Answered[] = [];
  let inputs: HTMLInputElement[] = [];

  const animate = (element: HTMLElement) => {
    if (!window.matchMedia(motion).matches) {
      element.animate([{ opacity: 0.6, transform: 'translateY(4px)' }, { opacity: 1, transform: 'translateY(0)' }], {
        duration: 160, easing: 'ease-out',
      });
    }
  };

  [10, 20, 40].filter(size => size < questions.length).forEach(size => {
    amount.add(new Option(String(size), String(size)));
  });
  amount.add(new Option(`All ${questions.length}`, String(questions.length)));
  status.hidden = true;
  setup.hidden = false;

  function showSetup() {
    body.hidden = true;
    results.hidden = true;
    setup.hidden = false;
    get('setup-heading').focus();
  }

  function renderQuestion() {
    const question = session[answered.length];
    feedback.textContent = '';
    delete feedback.dataset.outcome;
    check.disabled = true;
    check.hidden = false;
    check.textContent = mode.value === 'end' ? 'Submit answer' : 'Check answer';
    next.hidden = true;
    progress.max = session.length;
    progress.value = answered.length;
    choices.replaceChildren();
    image.hidden = !question.image;
    if (question.image) image.src = question.image;
    else image.removeAttribute('src');

    position.textContent = `Question ${answered.length + 1} of ${session.length}`;
    prompt.textContent = question.text || 'Choose the answer that matches the figure.';
    const indexes = question.choices.map((_, i) => i);
    inputs = (shuffleAnswers.checked ? shuffled(indexes) : indexes).map((i, order) => {
      const row = document.createElement('label');
      row.className = 'flex min-h-12 cursor-pointer items-start gap-3 rounded-lg border border-zinc-300 p-3 whitespace-pre-wrap transition-colors hover:border-emerald-500 focus-within:ring-2 focus-within:ring-emerald-500 has-checked:border-emerald-500 has-checked:bg-emerald-50 dark:border-zinc-700 dark:has-checked:bg-emerald-950/40';
      const input = document.createElement('input');
      input.type = 'radio';
      input.name = 'question-answer';
      input.value = String(i);
      input.className = 'mt-1 accent-emerald-600';
      input.addEventListener('change', () => { check.disabled = false; });
      const shortcut = document.createElement('span');
      shortcut.className = 'hidden shrink-0 rounded border border-zinc-300 px-1.5 text-xs leading-5 text-zinc-600 sm:inline-block dark:border-zinc-700 dark:text-zinc-400';
      shortcut.setAttribute('aria-hidden', 'true');
      shortcut.textContent = String(order + 1);
      const content = choiceContent(question.choices[i], 'Answer option figure');
      content.dir = 'auto';
      row.append(input, shortcut, content);
      choices.append(row);
      return input;
    });
    animate(frame);
    prompt.focus();
  }

  function start(nextQuestions: StudyQuestion[]) {
    session = nextQuestions;
    answered = [];
    setup.hidden = true;
    results.hidden = true;
    body.hidden = false;
    renderQuestion();
  }

  function showResults() {
    body.hidden = true;
    results.hidden = false;
    const points = answered.filter(({ question, selected }) => question.answer === selected).length;
    get('score').textContent = `You answered ${points} of ${answered.length} correctly.`;
    retry.hidden = points === answered.length;
    const review = get('review');
    review.replaceChildren();
    for (const { question, selected } of answered) {
      const row = document.createElement('li');
      row.className = 'space-y-2 py-3 text-sm';
      const heading = document.createElement('p');
      heading.className = 'font-semibold whitespace-pre-wrap';
      heading.dir = 'auto';
      heading.textContent = question.text || 'Image question';
      row.append(heading);
      if (question.image) row.append(choiceContent({image: question.image}, 'Question figure'));
      const feedback = document.createElement('p');
      feedback.textContent = selected === question.answer ? 'Correct' : 'Incorrect';
      const answer = document.createElement('div');
      answer.append('Correct answer: ', choiceContent(question.choices[question.answer], 'Correct answer figure'));
      row.append(feedback, answer);
      if (selected !== question.answer) {
        const response = document.createElement('div');
        response.append('Your answer: ', choiceContent(question.choices[selected], 'Your answer figure'));
        row.append(response);
      }
      if (question.explanation) {
        const explanation = document.createElement('p');
        explanation.className = 'whitespace-pre-wrap';
        explanation.dir = 'auto';
        explanation.textContent = question.explanation;
        row.append(explanation);
      }
      review.append(row);
    }
    get('result-heading').focus();
    animate(results);
  }

  function advance() {
    if (answered.length >= session.length) showResults();
    else renderQuestion();
  }

  setup.addEventListener('submit', event => {
    event.preventDefault();
    const pool = shuffleQuestions.checked ? shuffled(questions) : questions;
    start(pool.slice(0, Number(amount.value)));
  });
  check.addEventListener('click', () => {
    const question = session[answered.length];
    const input = inputs.find(option => option.checked);
    if (!question || !input || check.disabled) return;
    const selected = Number(input.value);
    answered.push({ question, selected });
    progress.value = answered.length;
    if (mode.value === 'end') {
      advance();
      return;
    }
    check.hidden = true;
    inputs.forEach(option => { option.disabled = true; });
    const correct = selected === question.answer;
    const correctInput = inputs.find(option => Number(option.value) === question.answer);
    correctInput?.parentElement?.classList.add('ring-2', 'ring-emerald-500');
    if (!correct) input.parentElement?.classList.add('ring-2', 'ring-rose-500');
    feedback.dataset.outcome = correct ? 'correct' : 'incorrect';
    feedback.textContent = [
      correct ? 'Correct.' : `Correct answer: ${question.choices[question.answer].text || 'the highlighted option'}`,
      question.explanation,
    ].filter(Boolean).join('\n\n');
    next.textContent = answered.length < session.length ? 'Next question' : 'See results';
    next.hidden = false;
    animate(feedback);
    next.focus();
  });
  body.addEventListener('keydown', event => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.repeat) return;
    if (/^[1-9]$/.test(event.key) && !check.hidden) {
      const input = inputs[Number(event.key) - 1];
      if (!input || input.disabled) return;
      event.preventDefault();
      input.click();
      input.focus();
    } else if (event.key === 'Enter' && !(event.target instanceof HTMLButtonElement)) {
      const action = next.hidden ? check : next;
      if (action.disabled || action.hidden) return;
      event.preventDefault();
      action.click();
    }
  });
  next.addEventListener('click', advance);
  retry.addEventListener('click', () => start(answered.filter(item => item.question.answer !== item.selected).map(item => item.question)));
  get('change-settings').addEventListener('click', () => {
    if (answered.length) showResults();
    else showSetup();
  });
  get('new-attempt').addEventListener('click', showSetup);
}
