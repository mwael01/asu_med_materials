import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';

class Element {
  dataset = {};
  listeners = new Map();
  selectors = new Map();
  lists = new Map();
  open = false;
  focused = false;
  isConnected = true;

  querySelector(selector) {
    return this.selectors.get(selector) || null;
  }
  querySelectorAll(selector) {
    return this.lists.get(selector) || [];
  }
  addEventListener(name, callback, options) {
    const list = this.listeners.get(name) || [];
    list.push({ callback, options });
    this.listeners.set(name, list);
  }
  dispatch(name, detail = {}) {
    for (const handler of [...(this.listeners.get(name) || [])]) {
      handler.callback({ preventDefault() {}, target: this, ...detail });
      if (handler.options?.once) {
        this.listeners.set(
          name,
          (this.listeners.get(name) || []).filter((item) => item !== handler)
        );
      }
    }
  }
  focus() {
    this.focused = true;
  }
  showModal() {
    this.open = true;
  }
  close() {
    if (!this.open) return;
    this.open = false;
    this.dispatch('close');
  }
}

async function loadClient(relativePath, dependencies, globals) {
  const source = await readFile(new URL(`../src/${relativePath}`, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const exports = {};
  runInNewContext(code, {
    exports,
    require: (name) => {
      if (!(name in dependencies)) throw new Error(`Unmocked dependency ${name}`);
      return dependencies[name];
    },
    URL,
    URLSearchParams,
    console,
    ...globals,
  });
  return exports;
}

function createBrowser(url = 'https://example.org/module/year2-respiratory', options = {}) {
  const window = new Element();
  const document = new Element();
  const location = new URL(url);
  const storageMap = new Map(Object.entries(options.initialStorage || {}));

  const localStorage = options.blockStorage
    ? {
        getItem() {
          throw new Error('Blocked');
        },
        setItem() {
          throw new Error('Blocked');
        },
        removeItem() {
          throw new Error('Blocked');
        },
      }
    : {
        getItem: (key) => (storageMap.has(key) ? storageMap.get(key) : null),
        setItem: (key, value) => storageMap.set(key, String(value)),
        removeItem: (key) => storageMap.delete(key),
      };

  const globals = {
    window,
    document,
    location,
    localStorage,
    CustomEvent: class {
      constructor(type, opts) {
        this.type = type;
        this.detail = opts?.detail;
      }
    },
  };

  window.dispatchEvent = (event) => window.dispatch(event.type, event);

  return { window, document, location, storageMap, globals };
}

function createWelcomeDialog() {
  const dialog = new Element();
  const closeIconBtn = new Element();
  const primaryCloseBtn = new Element();
  dialog.lists.set('[data-close-developer-welcome]', [closeIconBtn, primaryCloseBtn]);
  dialog.selectors.set('[data-developer-welcome-primary]', primaryCloseBtn);
  return { dialog, closeIconBtn, primaryCloseBtn };
}

test('developer welcome opens once on public routes, focuses primary button, and persists dismissal', async () => {
  const env = createBrowser('https://example.org/module/year2-respiratory', {
    initialStorage: { asumed_user_year: '2' },
  });
  const { dialog, primaryCloseBtn } = createWelcomeDialog();
  env.document.selectors.set('#developer-welcome', dialog);

  const storage = await loadClient('utils/storage.ts', {}, env.globals);
  const { initDeveloperWelcome } = await loadClient(
    'scripts/navigation/developerWelcome.ts',
    { '../../utils/storage': storage },
    env.globals
  );

  initDeveloperWelcome();
  assert.equal(dialog.open, true);
  assert.equal(primaryCloseBtn.focused, true);
  assert.equal(storage.hasSeenDeveloperWelcome(), false);

  // Clicking primary button closes modal and saves versioned flag
  primaryCloseBtn.dispatch('click');
  assert.equal(dialog.open, false);
  assert.equal(storage.hasSeenDeveloperWelcome(), true);
  assert.equal(env.storageMap.get('asumed_developer_welcome_seen'), storage.DEVELOPER_WELCOME_VERSION);

  // Subsequent route swap installs a fresh dialog element: must NOT open again
  const nextDialog = createWelcomeDialog().dialog;
  env.document.selectors.set('#developer-welcome', nextDialog);
  initDeveloperWelcome();
  assert.equal(nextDialog.open, false);
});

test('developer welcome closes on backdrop click and ignores clicks inside inner content', async () => {
  const env = createBrowser('https://example.org/year/2', {
    initialStorage: { asumed_user_year: '2' },
  });
  const { dialog } = createWelcomeDialog();
  const innerContent = new Element();
  env.document.selectors.set('#developer-welcome', dialog);

  const storage = await loadClient('utils/storage.ts', {}, env.globals);
  const { initDeveloperWelcome } = await loadClient(
    'scripts/navigation/developerWelcome.ts',
    { '../../utils/storage': storage },
    env.globals
  );

  initDeveloperWelcome();
  assert.equal(dialog.open, true);

  // Click on inner child must keep dialog open
  dialog.dispatch('click', { target: innerContent });
  assert.equal(dialog.open, true);
  assert.equal(storage.hasSeenDeveloperWelcome(), false);

  // Click directly on dialog backdrop closes and persists
  dialog.dispatch('click', { target: dialog });
  assert.equal(dialog.open, false);
  assert.equal(storage.hasSeenDeveloperWelcome(), true);
});

test('developer welcome stays dismissed in memory when localStorage is blocked', async () => {
  const env = createBrowser('https://example.org/search', { blockStorage: true });
  const { dialog, closeIconBtn } = createWelcomeDialog();
  env.document.selectors.set('#developer-welcome', dialog);

  const storage = await loadClient('utils/storage.ts', {}, env.globals);
  const { initDeveloperWelcome } = await loadClient(
    'scripts/navigation/developerWelcome.ts',
    { '../../utils/storage': storage },
    env.globals
  );

  initDeveloperWelcome();
  assert.equal(dialog.open, true);

  closeIconBtn.dispatch('click');
  assert.equal(dialog.open, false);
  assert.equal(storage.hasSeenDeveloperWelcome(), true);

  const nextDialog = createWelcomeDialog().dialog;
  env.document.selectors.set('#developer-welcome', nextDialog);
  initDeveloperWelcome();
  assert.equal(nextDialog.open, false);
});

test('developer welcome does not open on excluded routes (/admin and /profile)', async () => {
  for (const url of ['https://example.org/admin', 'https://example.org/admin/lessons', 'https://example.org/profile']) {
    const env = createBrowser(url, { initialStorage: { asumed_user_year: '2' } });
    const { dialog } = createWelcomeDialog();
    env.document.selectors.set('#developer-welcome', dialog);

    const storage = await loadClient('utils/storage.ts', {}, env.globals);
    const { initDeveloperWelcome } = await loadClient(
      'scripts/navigation/developerWelcome.ts',
      { '../../utils/storage': storage },
      env.globals
    );

    initDeveloperWelcome();
    assert.equal(dialog.open, false, `Must not open on ${url}`);
    assert.equal(storage.hasSeenDeveloperWelcome(), false);
  }
});

test('developer welcome defers on / while home auto-redirect is active, but opens with ?redirect=false', async () => {
  // Active redirect on /
  {
    const env = createBrowser('https://example.org/', { initialStorage: { asumed_user_year: '2' } });
    const homeRoot = new Element();
    homeRoot.dataset.autoRedirect = 'true';
    const { dialog } = createWelcomeDialog();
    env.document.selectors.set('[data-home-year-redirect]', homeRoot);
    env.document.selectors.set('#developer-welcome', dialog);

    const storage = await loadClient('utils/storage.ts', {}, env.globals);
    const { initDeveloperWelcome } = await loadClient(
      'scripts/navigation/developerWelcome.ts',
      { '../../utils/storage': storage },
      env.globals
    );

    initDeveloperWelcome();
    assert.equal(dialog.open, false);
    assert.equal(storage.hasSeenDeveloperWelcome(), false);
  }

  // Explicit ?redirect=false on /
  {
    const env = createBrowser('https://example.org/?redirect=false', { initialStorage: { asumed_user_year: '2' } });
    const homeRoot = new Element();
    homeRoot.dataset.autoRedirect = 'false';
    const { dialog } = createWelcomeDialog();
    env.document.selectors.set('[data-home-year-redirect]', homeRoot);
    env.document.selectors.set('#developer-welcome', dialog);

    const storage = await loadClient('utils/storage.ts', {}, env.globals);
    const { initDeveloperWelcome } = await loadClient(
      'scripts/navigation/developerWelcome.ts',
      { '../../utils/storage': storage },
      env.globals
    );

    initDeveloperWelcome();
    assert.equal(dialog.open, true);
  }
});

test('developer welcome defers while #year-selector is open and coordinates with dismissal vs year selection', async () => {
  // Case 1: User closes #year-selector without choosing a year -> welcome opens immediately
  {
    const env = createBrowser('https://example.org/modules');
    const yearDialog = new Element();
    yearDialog.open = true;
    const { dialog } = createWelcomeDialog();
    env.document.selectors.set('#year-selector', yearDialog);
    env.document.selectors.set('#developer-welcome', dialog);

    const storage = await loadClient('utils/storage.ts', {}, env.globals);
    const { initDeveloperWelcome } = await loadClient(
      'scripts/navigation/developerWelcome.ts',
      { '../../utils/storage': storage },
      env.globals
    );

    initDeveloperWelcome();
    assert.equal(dialog.open, false);

    yearDialog.close();
    assert.equal(dialog.open, true);
  }

  // Case 2: User selects a year before #year-selector closes -> does not flash before navigation
  {
    const env = createBrowser('https://example.org/modules');
    const yearDialog = new Element();
    yearDialog.open = true;
    const { dialog } = createWelcomeDialog();
    env.document.selectors.set('#year-selector', yearDialog);
    env.document.selectors.set('#developer-welcome', dialog);

    const storage = await loadClient('utils/storage.ts', {}, env.globals);
    const { initDeveloperWelcome } = await loadClient(
      'scripts/navigation/developerWelcome.ts',
      { '../../utils/storage': storage },
      env.globals
    );

    initDeveloperWelcome();
    assert.equal(dialog.open, false);

    storage.setUserStoredYear(2);
    yearDialog.close();
    assert.equal(dialog.open, false);
    assert.equal(storage.hasSeenDeveloperWelcome(), false);
  }
});

test('DeveloperWelcomeModal.astro renders the exact Arabic content, WhatsApp link, and is mounted in Layout.astro', async () => {
  const modalSource = await readFile(
    new URL('../src/components/common/DeveloperWelcomeModal.astro', import.meta.url),
    'utf8'
  );
  const layoutSource = await readFile(new URL('../src/layouts/Layout.astro', import.meta.url), 'utf8');

  assert.match(modalSource, /id="developer-welcome"/);
  assert.match(modalSource, /dir="rtl"/);
  assert.match(modalSource, /lang="ar"/);
  assert.match(modalSource, /أهلاً بيك في <span dir="ltr">ASU Med<\/span> 👋/);
  assert.match(modalSource, /الموقع ده جمعناه بمجهود كبير، لكنه مش مجهودي لوحدي؛/);
  assert.match(modalSource, /جمعنا الماتيريالز والفيديوهات والمصادر المجانية في مكان واحد منظم،/);
  assert.match(modalSource, /بالتوفيق للكل، وعسى أن يكون صدقة جارية لينا ولكل من ساهم في نشر المحتوى المجاني للطلاب\. رجاءً ادعوا لنا بظهر الغيب 🤍/);
  assert.match(modalSource, /لو حابب تسيب ملاحظة أو تساعد في نمو المشروع، تقدر تراسلنا على واتساب:/);
  assert.match(modalSource, /https:\/\/wa\.me\/201281496590/);
  assert.match(modalSource, /01281496590/);
  assert.doesNotMatch(modalSource, /رسالة الترحيب المقترحة/);

  assert.match(layoutSource, /DeveloperWelcomeModal/);
  assert.match(layoutSource, /<DeveloperWelcomeModal\s*\/>/);
});
