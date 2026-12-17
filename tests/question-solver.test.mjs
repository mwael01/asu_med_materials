import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import * as questionData from '../src/data/questions.ts';
import * as bankGroups from '../src/utils/questionBankGroups.ts';

class Element {
  dataset = {};
  attributes = new Map();
  children = [];
  listeners = new Map();
  selectors = new Map();
  textContent = '';
  className = '';
  dir = '';
  hidden = false;
  disabled = false;
  value = '';
  checked = false;
  open = false;
  max = 0;
  type = '';
  parentElement = null;
  querySelector(selector) { return this.selectors.get(selector) || null; }
  setAttribute(name, value) { this.attributes.set(name, value); }
  removeAttribute(name) { this.attributes.delete(name); if (name === 'src') this.src = ''; }
  addEventListener(name, callback, options) {
    const list = this.listeners.get(name) || [];
    list.push({ callback, options });
    this.listeners.set(name, list);
  }
  dispatch(name, detail = {}) {
    for (const handler of [...(this.listeners.get(name) || [])]) {
      if (!handler.options?.signal?.aborted) handler.callback({ preventDefault() {}, target: this, ...detail });
      if (handler.options?.once) this.listeners.set(name, this.listeners.get(name).filter(item => item !== handler));
    }
  }
  append(...children) {
    for (const child of children) {
      if (child && typeof child === 'object') child.parentElement = this;
      this.children.push(child);
    }
  }
  replaceChildren(...children) {
    this.children = [];
    this.append(...children);
  }
  focus() { this.focused = true; }
  animate() {}
  contains() { return false; }
  closest() { return null; }
  cloneNode() {
    const label = new Element();
    const input = new Element();
    input.parentElement = label;
    const num = new Element();
    const content = new Element();
    label.selectors.set('input', input);
    label.selectors.set('[data-answer-number]', num);
    label.selectors.set('[data-answer-content]', content);
    return label;
  }
}

async function loadSolver(questions) {
  const source = await readFile(new URL('../src/scripts/study/questionSolver.ts', import.meta.url), 'utf8');
  const code = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;

  const document = new Element();
  document.createElement = () => new Element();
  const window = new Element();
  window.matchMedia = () => ({ matches: true });

  const root = new Element();
  root.isConnected = true;
  document.selectors.set('[data-question-solver]', root);

  const fields = [
    'load-status', 'question-bank', 'settings', 'question-body', 'results',
    'feedback-mode', 'shuffle-questions', 'shuffle-answers', 'progress',
    'position', 'question-frame', 'prompt', 'question-source', 'prompt-image',
    'choices', 'answer-template', 'feedback', 'check', 'next', 'retry',
    'previous', 'auto-hint', 'end-practice', 'new-attempt', 'score', 'review', 'result-heading',
  ];
  for (const name of fields) {
    root.selectors.set(`[data-${name}]`, new Element());
  }
  root.querySelector('[data-question-bank]').textContent = JSON.stringify({
    url: 'https://asumed.eduvour.com/materials/sha256/test.json',
    count: questions.length,
  });
  root.querySelector('[data-feedback-mode]').value = 'manual';
  const tmpl = root.querySelector('[data-answer-template]');
  tmpl.content = { firstElementChild: new Element() };

  const exports = {};
  runInNewContext(code, {
    exports,
    require: name => {
      if (name === '../../data/questions') {
        return { loadQuestions: async () => questions };
      }
      throw new Error(`Unmocked dependency ${name}`);
    },
    window,
    document,
    localStorage: { getItem: () => null, setItem() {} },
    AbortController,
    HTMLElement: Element,
    HTMLButtonElement: class {},
    Node: Element,
    console,
  });

  await exports.initQuestionSolver();
  return { root, document };
}

test('questionBanks validates bank references while preserving source attribution', () => {
  const valid = questionData.questionBanks([
    {
      id: 'asu-practice',
      title: 'Lung compliance — Practice MCQs',
      url: 'https://asumed.eduvour.com/materials/sha256/abc.json',
      count: 12,
      source: 'Dr. Ahmad Alarabi — Respiration MCQs',
    },
    { id: 'BAD ID', title: 'Invalid', url: 'https://example.org/a.json', count: 5 },
    { id: 'empty', title: 'Zero', url: 'https://example.org/b.json', count: 0 },
  ]);
  assert.equal(valid.length, 1);
  assert.equal(valid[0].source, 'Dr. Ahmad Alarabi — Respiration MCQs');
});

test('question solver displays per-question source when present, hides it when absent, and includes it in review', async () => {
  const questions = [
    {
      id: 'q1',
      text: 'Which drug is fastest acting in acute asthma?',
      choices: [{ text: 'Salbutamol' }, { text: 'Salmeterol' }],
      answer: 0,
      source: 'ASU Med Pharmacology Department MCQs',
    },
    {
      id: 'q2',
      text: 'Which structure produces surfactant?',
      choices: [{ text: 'Type I pneumocyte' }, { text: 'Type II pneumocyte' }],
      answer: 1,
    },
  ];

  const { root } = await loadSolver(questions);
  const sourceEl = root.querySelector('[data-question-source]');
  assert.equal(sourceEl.hidden, false);
  assert.equal(sourceEl.textContent, 'Source: ASU Med Pharmacology Department MCQs');

  // Answer Q1 and advance to Q2
  const firstInput = root.querySelector('[data-choices]').children[0].querySelector('input');
  firstInput.checked = true;
  firstInput.dispatch('change');
  root.querySelector('[data-check]').dispatch('click');
  root.querySelector('[data-next]').dispatch('click');

  assert.equal(sourceEl.hidden, true);
  assert.equal(sourceEl.textContent, '');

  // End practice and verify review includes source for Q1
  root.querySelector('[data-end-practice]').dispatch('click');
  const reviewItems = root.querySelector('[data-review]').children;
  assert.equal(reviewItems.length, 1);
  assert.ok(
    reviewItems[0].children.some(child => child.textContent === 'Source: ASU Med Pharmacology Department MCQs'),
    'Expected review row to include the question source'
  );
});

test('question bank components render bank source attribution', async () => {
  const cards = await readFile(new URL('../src/components/study/QuestionBankCards.astro', import.meta.url), 'utf8');
  const page = await readFile(new URL('../src/components/study/QuestionBankPage.astro', import.meta.url), 'utf8');
  const solver = await readFile(new URL('../src/components/study/QuestionSolver.astro', import.meta.url), 'utf8');
  assert.match(cards, /Source:\s*\{bank\.source\}/);
  assert.match(page, /Source:\s*\{bank\.source\}/);
  assert.match(solver, /data-question-source/);
});

test('question banks classify practical, assessment, and practice banks', () => {
  const bank = (id, extra = {}) => ({
    id,
    title: id,
    url: 'https://example.org/questions.json',
    count: 2,
    ...extra,
  });
  assert.equal(bankGroups.isPracticalBank(bank('practical-cvs-histology')), true);
  assert.equal(bankGroups.isPracticalBank(bank('practical-cvs-histology', { teacher: 'Dr. X' })), false);
  assert.equal(bankGroups.isAssessmentBank(bank('assessment-cvs-pathology')), true);
  assert.equal(bankGroups.isPracticeBank(bank('asu-egypt-mcqs')), true);
  assert.equal(bankGroups.isPracticeBank(bank('practical-cvs-pathology')), false);
  assert.equal(bankGroups.isPracticeBank(bank('assessment-cvs-pathology')), false);
});

test('question banks group by subject with unknown subjects last', () => {
  const bank = (id, subject) => ({
    id,
    title: id,
    url: 'https://example.org/questions.json',
    count: 2,
    ...(subject ? { subject } : {}),
  });
  const groups = bankGroups.groupBanksBySubject([
    bank('pathology-1', 'Pathology'),
    bank('histology-1', 'Histology'),
    bank('unassigned'),
    bank('pathology-2', 'Pathology'),
  ]);
  assert.deepEqual(
    groups.map(group => [group.title, group.banks.map(item => item.id)]),
    [
      ['Histology', ['histology-1']],
      ['Pathology', ['pathology-1', 'pathology-2']],
      ['Other subjects', ['unassigned']],
    ]
  );
  assert.equal(bankGroups.bankBelongsToSubject(bank('anatomy', 'Anatomy & Embryology'), 'anatomy-embryology'), true);
  assert.equal(bankGroups.bankBelongsToSubject(bank('missing'), 'Pathology'), false);
});

test('practical banks have a dedicated subject-grouped list', async () => {
  const page = await readFile(new URL('../src/components/study/QuestionBankPage.astro', import.meta.url), 'utf8');
  const practical = await readFile(new URL('../src/pages/module/[id]/practical-banks.astro', import.meta.url), 'utf8');
  const questions = await readFile(new URL('../src/pages/module/[id]/questions.astro', import.meta.url), 'utf8');
  const module = await readFile(new URL('../src/pages/module/[id].astro', import.meta.url), 'utf8');
  const sessions = await readFile(new URL('../src/pages/module/[id]/practical.astro', import.meta.url), 'utf8');
  assert.match(page, /kind === 'practical' && !hasSubject[\s\S]*groupBanksBySubject\(practicalBanks\)/);
  assert.match(page, /kind === 'practical' \? 'Practical banks'/);
  assert.match(practical, /QuestionBankPage/);
  assert.match(practical, /filter\(isPracticalBank\)/);
  assert.match(practical, /!banks.length[\s\S]*redirect\(`\/module\/\$\{module.id\}`\)/);
  assert.match(practical, /kind="practical"/);
  assert.match(sessions, /ModuleExamPage/);
  assert.match(questions, /mode === 'practical' \? isPracticalBank\(bank\)/);
  assert.match(questions, /bankBelongsToSubject\(bank, subject\)/);
  assert.match(module, /path: 'practical-banks', title: 'Practical banks'/);
  assert.match(module, /isPracticeBank\(bank\)/);
});
