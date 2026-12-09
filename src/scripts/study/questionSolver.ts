import type { QuestionBankRef, QuestionChoice, StudyQuestion } from '../../types/questions';
import { loadQuestions } from '../../data/questions';

type Answered = { question: StudyQuestion; selected: number };
const motion = '(prefers-reduced-motion: reduce)';
const settingsKey = 'asumed_question_settings';

function shuffled<T>(items: T[]): T[] {
  const values = [...items];
  for (let i = values.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [values[i], values[j]] = [values[j], values[i]];
  }
  return values;
}

function hasOrderDependentChoice(question: StudyQuestion): boolean {
  return question.choices.some(({ text }) =>
    /\b(?:above|below|preceding|following choices)\b|\b[a-f]\s*(?:and|or|\+|&)\s*[a-f]\b/i.test(text || '')
  );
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

  const settings = get<HTMLDetailsElement>('settings');
  const body = get('question-body');
  const results = get('results');
  const mode = get<HTMLSelectElement>('feedback-mode');
  const shuffleQuestions = get<HTMLInputElement>('shuffle-questions');
  const shuffleAnswers = get<HTMLInputElement>('shuffle-answers');
  const progress = get<HTMLProgressElement>('progress');
  const position = get('position');
  const frame = get('question-frame');
  const prompt = get('prompt');
  const questionSource = root.querySelector<HTMLElement>('[data-question-source]');
  const image = get<HTMLImageElement>('prompt-image');
  const choices = get('choices');
  const answerTemplate = get<HTMLTemplateElement>('answer-template');
  const feedback = get('feedback');
  const check = get<HTMLButtonElement>('check');
  const next = get<HTMLButtonElement>('next');
  const retry = get<HTMLButtonElement>('retry');
  const previous = get<HTMLButtonElement>('previous');
  const autoHint = get('auto-hint');
  const questionOrder = new Map(questions.map((question, index) => [question.id, index]));
  const answerOrders = new Map<string, number[]>();
  const selections = new Map<string, number>();
  let index = 0;
  let session: StudyQuestion[] = [];
  const answered = new Map<string, Answered>();
  let inputs: HTMLInputElement[] = [];

  const animate = (element: HTMLElement) => {
    if (!window.matchMedia(motion).matches) {
      element.animate([{ opacity: 0.6, transform: 'translateY(4px)' }, { opacity: 1, transform: 'translateY(0)' }], {
        duration: 160, easing: 'ease-out',
      });
    }
  };

  try {
    const saved = JSON.parse(localStorage.getItem(settingsKey) || '{}');
    if (['manual', 'automatic', 'end'].includes(saved.mode)) mode.value = saved.mode;
    shuffleQuestions.checked = saved.shuffleQuestions === true;
    shuffleAnswers.checked = saved.shuffleAnswers === true;
  } catch {
    // Practice remains available when this browser blocks storage.
  }
  status.hidden = true;

  function gradingControls() {
    const automatic = mode.value === 'automatic';
    check.hidden = automatic;
    check.disabled = !inputs.some(input => input.checked);
    check.textContent = mode.value === 'end' ? 'Submit answer' : 'Check answer';
    autoHint.hidden = !automatic;
  }

  function renderQuestion(focus = true) {
    const question = session[index];
    const existing = answered.get(question.id);
    feedback.textContent = '';
    delete feedback.dataset.outcome;
    next.hidden = true;
    previous.disabled = index === 0;
    progress.max = session.length;
    progress.value = answered.size;
    choices.replaceChildren();
    image.hidden = !question.image;
    if (question.image) image.src = question.image;
    else image.removeAttribute('src');

    position.textContent = `Question ${index + 1} of ${session.length}`;
    prompt.textContent = question.text || 'Choose the answer that matches the figure.';
    if (questionSource) {
      const sourceText = question.source?.trim() || '';
      questionSource.hidden = !sourceText;
      questionSource.textContent = sourceText ? `Source: ${sourceText}` : '';
    }
    let indexes = answerOrders.get(question.id);
    if (!indexes) {
      indexes = question.choices.map((_, i) => i);
      if (shuffleAnswers.checked && !hasOrderDependentChoice(question)) indexes = shuffled(indexes);
      answerOrders.set(question.id, indexes);
    }
    inputs = indexes.map((i, order) => {
      const row = answerTemplate.content.firstElementChild!.cloneNode(true) as HTMLLabelElement;
      const input = row.querySelector<HTMLInputElement>('input')!;
      input.value = String(i);
      input.checked = (existing?.selected ?? selections.get(question.id)) === i;
      input.disabled = Boolean(existing);
      input.addEventListener('change', () => {
        selections.set(question.id, i);
        check.disabled = false;
        if (mode.value === 'automatic') grade(i);
      });
      input.addEventListener('click', () => {
        if (mode.value === 'automatic' && input.checked) grade(i);
      });
      row.querySelector('[data-answer-number]')!.textContent = String(order + 1);
      row.querySelector('[data-answer-content]')!.append(choiceContent(question.choices[i], 'Answer option figure'));
      choices.append(row);
      return input;
    });
    if (existing) revealAnswer(existing);
    else gradingControls();
    if (focus) {
      animate(frame);
      prompt.focus();
    }
  }

  function start(nextQuestions: StudyQuestion[], focus = true) {
    session = shuffleQuestions.checked ? shuffled(nextQuestions) : [...nextQuestions];
    answered.clear();
    answerOrders.clear();
    selections.clear();
    index = 0;
    settings.open = false;
    results.hidden = true;
    body.hidden = false;
    renderQuestion(focus);
  }

  function showResults() {
    body.hidden = true;
    results.hidden = false;
    settings.open = false;
    const responses = session.flatMap(question => answered.get(question.id) ?? []);
    const points = responses.filter(({ question, selected }) => question.answer === selected).length;
    get('score').textContent = responses.length
      ? `You answered ${points} of ${responses.length} correctly.`
      : 'No questions answered.';
    retry.hidden = points === responses.length;
    const review = get('review');
    review.replaceChildren();
    const reviewPanel = review.closest('details');
    if (reviewPanel) {
      reviewPanel.hidden = !responses.length;
      reviewPanel.open = false;
    }
    for (const { question, selected } of responses) {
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
      if (question.source?.trim()) {
        const source = document.createElement('p');
        source.className = 'text-xs text-zinc-500 dark:text-zinc-400';
        source.dir = 'auto';
        source.textContent = `Source: ${question.source.trim()}`;
        row.append(source);
      }
      review.append(row);
    }
    get('result-heading').focus();
    animate(results);
  }

  function advance() {
    if (index >= session.length - 1) showResults();
    else {
      index++;
      renderQuestion();
    }
  }

  function revealAnswer({ question, selected }: Answered) {
    check.hidden = true;
    autoHint.hidden = true;
    inputs.forEach(option => { option.disabled = true; });
    next.textContent = index + 1 < session.length ? 'Next question' : 'See results';
    next.hidden = false;
    if (mode.value === 'end') return;
    const correct = selected === question.answer;
    const correctInput = inputs.find(option => Number(option.value) === question.answer);
    if (correctInput?.parentElement) correctInput.parentElement.dataset.answerState = 'correct';
    const selectedCard = inputs.find(option => Number(option.value) === selected)?.parentElement;
    if (!correct && selectedCard) selectedCard.dataset.answerState = 'incorrect';
    feedback.dataset.outcome = correct ? 'correct' : 'incorrect';
    feedback.textContent = [
      correct ? 'Correct.' : `Correct answer: ${question.choices[question.answer].text || 'the highlighted option'}`,
      question.explanation,
    ].filter(Boolean).join('\n\n');
  }

  function grade(selected: number) {
    const question = session[index];
    if (answered.has(question.id)) return;
    const response = { question, selected };
    answered.set(question.id, response);
    progress.value = answered.size;
    if (mode.value === 'end') {
      advance();
      return;
    }
    revealAnswer(response);
    animate(feedback);
    next.focus({ preventScroll: true });
  }

  check.addEventListener('click', () => {
    const selected = inputs.find(option => option.checked);
    if (selected) grade(Number(selected.value));
  });

  settings.addEventListener('change', event => {
    try {
      localStorage.setItem(settingsKey, JSON.stringify({
        mode: mode.value, shuffleQuestions: shuffleQuestions.checked, shuffleAnswers: shuffleAnswers.checked,
      }));
    } catch { /* Settings still apply to this attempt. */ }
    if (event.target === shuffleQuestions) {
      const current = session[index];
      const visited = session.filter((item, i) => i <= index || answered.has(item.id));
      const upcoming = session.filter(item => !visited.includes(item));
      session = [...visited, ...(shuffleQuestions.checked ? shuffled(upcoming) :
        upcoming.sort((a, b) => questionOrder.get(a.id)! - questionOrder.get(b.id)!))];
      index = session.indexOf(current);
    }
    if (event.target === shuffleAnswers) {
      for (const question of session) {
        if (!answered.has(question.id)) answerOrders.delete(question.id);
      }
    }
    // Changing the settings never grades or discards an answer.
    renderQuestion(false);
  });

  const settingsListeners = new AbortController();
  document.addEventListener('astro:before-swap', () => settingsListeners.abort(), { once: true });
  document.addEventListener('pointerdown', event => {
    if (settings.open && event.target instanceof Node && !settings.contains(event.target)) settings.open = false;
  }, { signal: settingsListeners.signal });
  settings.addEventListener('keydown', event => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    settings.open = false;
    settings.querySelector('summary')?.focus();
  });
  body.addEventListener('keydown', event => {
    if (settings.open || event.altKey || event.ctrlKey || event.metaKey || event.shiftKey || event.repeat) return;
    if (/^[1-9]$/.test(event.key)) {
      const input = inputs[Number(event.key) - 1];
      if (!input || input.disabled) return;
      event.preventDefault();
      input.click();
      if (!input.disabled) input.focus({ preventScroll: true });
    } else if (event.key === 'Enter' && !(event.target instanceof HTMLButtonElement)) {
      const action = next.hidden ? check : next;
      if (action.disabled || action.hidden) return;
      event.preventDefault();
      action.click();
    }
  });
  previous.addEventListener('click', () => {
    if (index === 0) return;
    index--;
    renderQuestion();
  });
  next.addEventListener('click', advance);
  retry.addEventListener('click', () => start([...answered.values()]
    .filter(item => item.question.answer !== item.selected).map(item => item.question)));
  get('end-practice').addEventListener('click', showResults);
  get('new-attempt').addEventListener('click', () => start(questions));
  start(questions, false);
}
