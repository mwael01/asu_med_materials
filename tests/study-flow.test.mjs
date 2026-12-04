import test from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { runInNewContext } from 'node:vm';
import ts from 'typescript';
import * as imageCaptions from '../src/scripts/study/imageCaption.ts';
import * as progressHelpers from '../src/utils/studyProgress.ts';
import * as searchHelpers from '../src/utils/search.ts';
import * as documentHelpers from '../src/utils/documentViewer.ts';
import * as materialIdentity from '../src/utils/materialIdentity.ts';
import * as folderHelpers from '../src/utils/localFolderManager.ts';

class Element {
  dataset = {}; attributes = new Map(); children = []; listeners = new Map(); selectors = new Map(); lists = new Map();
  textContent = ''; style = {}; hidden = false; value = ''; checked = false; tabIndex = 0; pauseCount = 0;
  classList = { toggle() {} };
  querySelector(selector) { return this.selectors.get(selector) || null; }
  querySelectorAll(selector) { return this.lists.get(selector) || []; }
  setAttribute(name, value) { this.attributes.set(name, value); }
  getAttribute(name) { return this.attributes.get(name); }
  removeAttribute(name) { this.attributes.delete(name); if (name === 'src') this.src = ''; }
  addEventListener(name, callback, options) {
    const list = this.listeners.get(name) || []; list.push({ callback, options }); this.listeners.set(name, list);
  }
  dispatch(name, detail = {}) {
    for (const handler of [...(this.listeners.get(name) || [])]) {
      if (!handler.options?.signal?.aborted) handler.callback({ preventDefault() {}, ...detail });
      if (handler.options?.once) this.listeners.set(name, this.listeners.get(name).filter(item => item !== handler));
    }
  }
  append(...children) { this.children.push(...children); }
  focus() { this.focused = true; }
  pause() { this.pauseCount++; }
  load() {}
  showModal() { this.open = true; }
  close() { this.open = false; }
}
async function loadClient(path, dependencies, globals) {
  const source = await readFile(new URL(`../src/${path}`, import.meta.url), 'utf8');
  const code = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 } }).outputText;
  const exports = {};
  runInNewContext(code, { exports, require: name => {
    if (!(name in dependencies)) throw new Error(`Unmocked dependency ${name}`);
    return dependencies[name];
  }, URL, URLSearchParams, AbortController, console, ...globals });
  return exports;
}
function browser(url = 'https://example.org/') {
  const window = new Element(), document = new Element();
  let location = new URL(url);
  const state = { get location() { return location; }, window, document,
    history: { replaceState(_state, _unused, href) { location = new URL(href, location); } },
    navigator: { clipboard: { async writeText(value) { state.copied = value; } } },
    storage: new Map(), studied: [], bookmarks: [], changes: [],
    globals() { return { window, document, get location() { return location; }, history: state.history,
      navigator: state.navigator, localStorage: { getItem: key => state.storage.get(key) || null, setItem: (key,value) => state.storage.set(key,value) },
      CustomEvent: class { constructor(type, options) { this.type = type; this.detail = options.detail; } } }; },
  };
  window.dispatchEvent = event => window.dispatch(event.type, event);
  return state;
}
function playerEntry(materialId, itemId, tab = 'videos') {
  return { key: JSON.stringify([materialId, tab, itemId]), materialId, itemId, title: itemId, bundleTitle: materialId,
    tab, url: `https://example.org/${itemId}`, embedUrl: tab === 'links' ? null : `https://example.org/embed/${itemId}`,
    embedType: tab === 'links' ? 'none' : itemId === 'direct' ? 'video' : 'iframe', playlistProgress: tab === 'videos' };
}
async function playerHarness(entries, requested, unavailableStorage = false) {
  const state = browser(`https://example.org/lesson/doctor${requested ? `?${new URLSearchParams({ item: requested })}` : ''}`);
  const root = new Element(); state.document.selectors.set('[data-doctor-player]', root);
  const selectors = ['[data-study-entries]', '[data-study-frame]', '[data-interactive-document]', '[data-study-video]', '[data-study-audio]', '[data-study-image]', '[data-study-done]', '[data-study-save]', '[data-study-external]', '[data-study-title]', '[data-study-open]', '[data-study-download]', '[data-study-status]', '[data-study-share]'];
  for (const selector of selectors) root.selectors.set(selector, new Element());
  root.querySelector('[data-study-entries]').textContent = JSON.stringify(entries);
  const tabs = [...new Set(entries.map(entry => entry.tab))].map(tab => { const element = new Element(); element.dataset.studyTab = tab; return element; });
  const panels = tabs.map(tab => { const element = new Element(); element.dataset.studyPanel = tab.dataset.studyTab; return element; });
  const items = entries.map(entry => { const element = new Element(); element.dataset.studyItem = entry.key; return element; });
  root.lists.set('[data-study-tab]', tabs); root.lists.set('[data-study-panel]', panels); root.lists.set('[data-study-item]', items);
  state.storage.set('asumed_playlist_bundle', '{"v1":true,"unrelated":true}');
  const storage = { getStoredBookmarkIds: () => state.bookmarks, getStoredStudiedIds: () => state.studied,
    saveStudiedIds(ids) { state.studied = Array.from(ids); state.window.dispatch('studied-updated'); } };
  const exports = await loadClient('scripts/study/doctorPlayer.ts', {
    './imageCaption': imageCaptions,
    '../../utils/storage': storage,
    '../../utils/bookmarks': { setMaterialBookmarked(id, added) { state.bookmarks = added ? [...state.bookmarks,id] : state.bookmarks.filter(item => item !== id); state.window.dispatch('bookmarks-updated'); } },
    '../../utils/userSync': { syncStudiedToggle: async (id, done) => state.changes.push([id, done]) },
    '../../utils/studyProgress': progressHelpers,
    '../../utils/documentViewer': documentHelpers,
    '../../utils/localFolderManager': folderHelpers,
  }, { ...state.globals(), ...(unavailableStorage ? { localStorage: {
    getItem() { throw new Error('Unavailable'); }, setItem() { throw new Error('Unavailable'); },
  } } : {}) });
  exports.initDoctorPlayer();
  return { state, root, tabs, panels, items, init: exports.initDoctorPlayer };
}

test('audio stops and releases its URL when switching to a document', async () => {
  const entry = { ...playerEntry('recording', 'voice', 'audio'), embedType: 'audio' };
  const { root, items } = await playerHarness([entry, playerEntry('notes', 'pdf', 'pdfs')]);
  const audio = root.querySelector('[data-study-audio]');
  assert.equal(audio.hidden, false); assert.equal(audio.src, entry.embedUrl);
  const before = audio.pauseCount;
  items[1].dispatch('click');
  assert.equal(audio.hidden, true); assert.equal(audio.src, ''); assert.ok(audio.pauseCount > before);
});

test('download action follows the active hosted document and hides for external resources', async () => {
  const hosted = playerEntry('notes', 'page-1', 'pdfs');
  hosted.url = `https://asumed.eduvour.com/materials/sha256/${'a'.repeat(64)}.pdf?v=${'a'.repeat(64)}`;
  const { root, items } = await playerHarness([hosted, playerEntry('links', 'external', 'links')]);
  const download = root.querySelector('[data-study-download]');
  assert.equal(download.hidden, false);
  const downloadUrl = new URL(download.href, 'https://example.org');
  assert.equal(downloadUrl.pathname, '/api/material-download');
  assert.equal(downloadUrl.searchParams.get('material'), 'notes');
  assert.equal(downloadUrl.searchParams.get('document'), 'page-1');
  assert.equal(downloadUrl.searchParams.get('source'), hosted.url);
  items[1].dispatch('click');
  assert.equal(download.hidden, true);
});

test('doctor player restores shared PDF, navigates tabs by keyboard and stops hidden media', async () => {
  const entries = [playerEntry('bundle', 'v1'), playerEntry('bundle', 'direct'), playerEntry('notes', 'pdf', 'pdfs'), playerEntry('links', 'link', 'links')];
  const { root, state, tabs, panels, items, init } = await playerHarness(entries, entries[2].key);
  assert.equal(root.querySelector('[data-study-title]').textContent, 'pdf');
  assert.equal(tabs[1].getAttribute('aria-selected'), 'true');
  assert.equal(panels[0].hidden, true);
  assert.equal(root.querySelector('[data-study-frame]').style.height, '70vh');
  tabs[1].dispatch('keydown', { key: 'Home' });
  assert.equal(tabs[0].focused, true);
  assert.equal(root.querySelector('[data-study-title]').textContent, 'v1');
  items[1].dispatch('click');
  assert.equal(root.querySelector('[data-study-frame]').hidden, true);
  assert.equal(root.querySelector('[data-study-video]').hidden, false);
  tabs[2].dispatch('click');
  assert.equal(root.querySelector('[data-study-video]').src, '');
  assert.equal(root.querySelector('[data-study-external]').hidden, false);
  assert.equal(root.querySelector('[data-study-open]').href, entries[3].url);
  init(); // Reinitializing must not bind actions twice.
  root.querySelector('[data-study-save]').dispatch('click');
  assert.deepEqual(state.bookmarks, ['links']);
  root.querySelector('[data-study-share]').dispatch('click');
  await Promise.resolve();
  assert.equal(new URL(state.copied).searchParams.get('item'), entries[3].key);
  state.document.dispatch('astro:before-swap');
  assert.equal(root.querySelector('[data-study-frame]').src, '');
});

test('doctor progress preserves legacy video IDs and only completes the whole source after every entry', async () => {
  const entries = [playerEntry('bundle', 'v1'), playerEntry('bundle', 'v2')];
  const { root, state, items } = await playerHarness(entries);
  assert.equal(root.querySelector('[data-study-done]').getAttribute('aria-pressed'), 'true');
  items[1].dispatch('click');
  root.querySelector('[data-study-done]').dispatch('click');
  assert.deepEqual(state.studied, ['bundle']);
  assert.deepEqual(JSON.parse(state.storage.get('asumed_playlist_bundle')), { v1: true, unrelated: true, v2: true });
  items[0].dispatch('click');
  root.querySelector('[data-study-done]').dispatch('click');
  assert.deepEqual(state.studied, []);
  assert.equal(JSON.parse(state.storage.get('asumed_playlist_bundle')).v2, true);
  assert.equal(JSON.parse(state.storage.get('asumed_playlist_bundle')).v1, false);
});

test('image albums switch between ordered pages and release the hidden image source', async () => {
  const image = { ...playerEntry('album', 'page-1', 'pdfs'), embedType: 'image', embedUrl: 'https://example.org/page.jpg' };
  const video = playerEntry('recording', 'direct');
  const { root, items } = await playerHarness([image, video], image.key);
  assert.equal(root.querySelector('[data-study-image]').hidden, false);
  assert.equal(root.querySelector('[data-study-image]').src, image.embedUrl);
  assert.equal(root.querySelector('[data-study-image]').alt, image.title);
  assert.equal(root.querySelector('[data-study-frame]').hidden, true);
  items[1].dispatch('click');
  assert.equal(root.querySelector('[data-study-image]').hidden, true);
  assert.equal(root.querySelector('[data-study-image]').src, '');
  assert.equal(root.querySelector('[data-study-video]').hidden, false);
});

test('saved-year home scopes update immediately and reveal the empty-year state', async () => {
  const state = browser(), root = new Element(), label = new Element(), empty = new Element();
  const sections = [1,2].map(year => { const element = new Element(); element.dataset.scopeYear = String(year); return element; });
  let year = null;
  root.lists.set('[data-scope-year]', sections); root.lists.set('[data-year-label]', [label]); root.selectors.set('[data-year-empty]', empty);
  state.document.selectors.set('[data-saved-year-scope]', root);
  const { initYearScope } = await loadClient('scripts/navigation/yearScope.ts', { '../../utils/storage': { getUserStoredYear: () => year } }, state.globals());
  initYearScope(); assert.equal(sections.every(section => section.hidden), true);
  year = 2; state.window.dispatch('user-preferences-updated');
  assert.equal(sections[1].hidden, false); assert.equal(sections[0].hidden, true); assert.equal(label.textContent, 'Year 2');
  year = 5; state.window.dispatch('storage'); assert.equal(empty.hidden, false);
});

test('first-visit year prompt preserves the route on dismissal, then selection navigates to the chosen year', async () => {
  const state = browser('https://example.org/module/test/anatomy'), dialog = new Element(), close = new Element();
  const button = new Element(); button.dataset.selectYear = '3'; button.dataset.yearHref = '/year/3';
  const trigger = new Element(); let year = null;
  const destinations = [];
  dialog.selectors.set('[data-close-year]', close); dialog.lists.set('[data-select-year]', [button]);
  state.document.selectors.set('#year-selector', dialog); state.document.lists.set('.trigger-multistage-selector', [trigger]);
  const { initYearSelector } = await loadClient('scripts/navigation/yearSelector.ts', {
    'astro:transitions/client': { navigate: destination => destinations.push(destination) }, '../../utils/storage': {
    getUserStoredYear: () => year, setUserStoredYear(value) { year = value; },
  } }, state.globals());
  initYearSelector(); assert.equal(dialog.open, true);
  close.dispatch('click'); assert.equal(state.location.pathname, '/module/test/anatomy');
  assert.deepEqual(destinations, []);
  trigger.dispatch('click'); assert.equal(dialog.open, true);
  button.dispatch('click'); assert.equal(year, 3); assert.equal(dialog.open, false);
  assert.deepEqual(destinations, ['/year/3']);
  trigger.dispatch('click'); assert.equal(button.getAttribute('aria-pressed'), 'true'); assert.equal(button.focused, true);
});

test('homepage only redirects for valid saved years, uses their destinations, and respects redirect=false', async () => {
  for (const [url, year, target, expected] of [
    ['https://example.org/', null, null, null],
    ['https://example.org/', 1, '/module/year1-introduction', '/module/year1-introduction'],
    ['https://example.org/', 2, '/module/year2-respiratory', '/module/year2-respiratory'],
    ['https://example.org/', 3, '/year/3', '/year/3'],
    ['https://example.org/', 5, null, '/year/5'],
    ['https://example.org/?redirect=false', 2, '/module/year2-respiratory', null],
    ['https://example.org/module/shared', 2, '/module/year2-respiratory', null],
  ]) {
    const state = browser(url), root = new Element(), link = new Element(), choice = new Element();
    root.dataset.autoRedirect = 'true'; choice.dataset.yearHref = target;
    root.selectors.set('#direct-active-link', link);
    state.document.selectors.set('[data-home-year-redirect]', root);
    state.document.selectors.set(`#year-selector [data-select-year="${year}"]`, choice);
    const destinations = [];
    const { initHomeYearRedirect } = await loadClient('scripts/navigation/homeYearRedirect.ts', {
      '../../utils/storage': { getUserStoredYear: () => year },
      'astro:transitions/client': { navigate(destination, options) { destinations.push(destination); assert.equal(options.history, 'replace'); } },
    }, state.globals());
    initHomeYearRedirect(); initHomeYearRedirect();
    assert.deepEqual(destinations, expected ? [expected] : [], `${url}, Year ${year}`);
    if (year && state.location.pathname === '/') assert.equal(link.href, target || `/year/${year}`);
    // Astro installs a fresh root on each visit: initialize that root as well.
    const nextRoot = new Element(); nextRoot.dataset.autoRedirect = 'false';
    state.document.selectors.set('[data-home-year-redirect]', nextRoot);
    initHomeYearRedirect(); assert.equal(nextRoot.dataset.initialized, state.location.pathname === '/' ? 'true' : undefined);
    assert.deepEqual(destinations, expected ? [expected] : []);
  }
});

test('unavailable or malformed year storage never sends a fresh visitor to Respiratory', async () => {
  for (const raw of [null, '2abc', '2.5', '6', 'unavailable']) {
    const state = browser(), root = new Element(); root.dataset.autoRedirect = 'true';
    state.document.selectors.set('[data-home-year-redirect]', root);
    const globals = { ...state.globals(), localStorage: {
      getItem() { if (raw === 'unavailable') throw new Error('Blocked'); return raw; },
    } };
    const storage = await loadClient('utils/storage.ts', { './materialIdentity': materialIdentity }, globals);
    const { initHomeYearRedirect } = await loadClient('scripts/navigation/homeYearRedirect.ts', {
      '../../utils/storage': storage,
      'astro:transitions/client': { navigate() { assert.fail(`Unexpected redirect for ${raw}`); } },
    }, globals);
    initHomeYearRedirect();
  }
});

test('module menu prioritizes page year, otherwise saved year, and year tabs do not save preferences', async () => {
  for (const [pageYear, savedYear, expected] of [['2', 1, 2], ['', 2, 2], ['', null, null]]) {
    const state = browser(), menu = new Element(), empty = new Element(); let year = savedYear;
    menu.dataset.currentYear = pageYear;
    const tabs = [1, 2, 3, 4, 5].map(value => { const tab = new Element(); tab.dataset.targetYear = String(value); return tab; });
    const panels = [1, 2, 3, 4, 5].map(value => { const panel = new Element(); panel.dataset.panelYear = String(value); return panel; });
    menu.lists.set('.nav-module-year-tab', tabs); menu.lists.set('.nav-module-year-panel', panels);
    menu.selectors.set('[data-module-year-empty]', empty);
    const { initModuleYearMenu } = await loadClient('scripts/navigation/moduleMenu.ts', {
      '../../utils/storage': { getUserStoredYear: () => year },
    }, state.globals());
    initModuleYearMenu(menu); initModuleYearMenu(menu);
    assert.equal(empty.hidden, expected !== null);
    panels.forEach((panel, index) => assert.equal(panel.hidden, index + 1 !== expected));
    if (expected) assert.equal(tabs[expected - 1].getAttribute('aria-pressed'), 'true');
    tabs[3].dispatch('click', { stopPropagation() {} });
    assert.equal(panels[3].hidden, false); assert.equal(year, savedYear);
    year = 5; state.window.dispatch('user-preferences-updated');
    assert.equal(panels[pageYear ? 1 : 4].hidden, false);
    state.document.dispatch('astro:before-swap');
    year = 3; state.window.dispatch('storage');
    assert.equal(panels[2].hidden, true);
  }
});

test('search scopes query results to the saved year and keeps explicit all-years URLs shareable', async () => {
  const state = browser('https://example.org/search?q=anatomy'), root = new Element(), input = new Element(), all = new Element(), results = new Element(), grid = new Element(), empty = new Element(), form = new Element(), label = new Element();
  const materials = [1,2].map(year => ({ id: `m${year}`, title: 'Anatomy', type: 'website', year, tags: [], url: 'https://example.org' }));
  const data = new Element(); data.textContent = JSON.stringify({ materials, modules: [] });
  for (const [selector, element] of [['[data-search-data]',data],['#site-search-input',input],['[data-search-all]',all],['[data-search-results]',results],['[data-search-empty]',empty],['form',form],['[data-search-year]',label]]) root.selectors.set(selector,element);
  const cards = materials.map(material => { const element = new Element(); element.dataset.materialId = material.id; return element; });
  results.selectors.set('.materials-grid',grid); results.lists.set('[data-material-id]',cards);
  state.document.selectors.set('[data-search-page]',root); state.document.createDocumentFragment = () => new Element();
  const { initSearchPage } = await loadClient('scripts/search/page.ts', {
    '../../utils/search': searchHelpers, '../../utils/storage': { getUserStoredYear: () => 1 },
  }, { ...state.globals(), setTimeout, clearTimeout });
  initSearchPage(); assert.equal(cards[0].hidden,false); assert.equal(cards[1].hidden,true);
  all.checked = true; all.dispatch('change');
  assert.equal(cards[1].hidden,false); assert.equal(state.location.searchParams.get('year'),'all');
  input.value = 'absentword'; form.dispatch('submit'); assert.equal(empty.hidden,false); assert.equal(results.hidden,true);
});

test('year persistence rejects malformed preferences and remains usable when storage is unavailable', async () => {
  const state = browser();
  const { getUserStoredYear, setUserStoredYear } = await loadClient('utils/storage.ts', { './materialIdentity': materialIdentity }, state.globals());
  state.storage.set('asumed_user_year','2abc'); assert.equal(getUserStoredYear(),null);
  state.storage.set('asumed_user_year','2.5'); assert.equal(getUserStoredYear(),null);
  state.storage.set('asumed_user_year','7'); assert.equal(getUserStoredYear(),null);
  setUserStoredYear(3); assert.equal(state.storage.get('asumed_user_year'),'3'); assert.equal(getUserStoredYear(),3);
  let changes = 0;
  state.window.addEventListener('user-preferences-updated',() => changes++);
  const unavailable = await loadClient('utils/storage.ts', { './materialIdentity': materialIdentity }, { ...state.globals(), localStorage: {
    getItem() { throw new Error('Unavailable'); }, setItem() { throw new Error('Unavailable'); },
  } });
  unavailable.setUserStoredYear(4);
  assert.equal(unavailable.getUserStoredYear(),4); assert.equal(changes,1);
});


test('doctor progress remains in memory when browser storage is unavailable', async () => {
  const entries = [playerEntry('bundle', 'v1'), playerEntry('bundle', 'v2')];
  const { root, state, items } = await playerHarness(entries, null, true);
  root.querySelector('[data-study-done]').dispatch('click');
  assert.equal(root.querySelector('[data-study-done]').getAttribute('aria-pressed'), 'true');
  items[1].dispatch('click');
  root.querySelector('[data-study-done]').dispatch('click');
  assert.deepEqual(state.studied, ['bundle']);
});


test('interactive HTML uses its isolated frame and releases it when changing resource', async () => {
  const url = `https://asumed.eduvour.com/materials/sha256/${'d'.repeat(64)}.html`;
  const quiz = { ...playerEntry('quiz', 'html', 'interactive'), url, embedUrl: url };
  const { root, items } = await playerHarness([quiz, playerEntry('notes', 'pdf', 'pdfs')]);
  const interactive = root.querySelector('[data-interactive-document]');
  assert.equal(interactive.hidden, false);
  assert.equal(interactive.src, url);
  assert.equal(root.querySelector('[data-study-frame]').hidden, true);
  items[1].dispatch('click');
  assert.equal(interactive.hidden, true);
  assert.equal(interactive.src, '');
});


async function imageGalleryHarness(images, requested) {
  const state = browser(`https://example.org/module/m/histology/lesson/practical/images/computer-lab${requested ? `?${new URLSearchParams({ image: requested })}` : ''}`);
  const root = new Element();
  const fields = ['[data-practical-images]', '[data-practical-image]', '[data-image-stage]', '[data-image-status]', '[data-image-prev]', '[data-image-next]', '[data-image-title]', '[data-image-author]', '[data-image-download]', '[data-image-reset]', '[data-image-fullscreen]', '[data-image-workspace]'];
  for (const selector of fields) root.selectors.set(selector, new Element());
  root.querySelector('[data-practical-images]').textContent = JSON.stringify(images);
  const caption = new Element(), text = new Element(), sources = new Element();
  sources.replaceChildren = (...children) => { sources.children = children; };
  caption.selectors.set('[data-image-description]', text); caption.selectors.set('[data-image-sources]', sources);
  root.selectors.set('[data-image-caption]', caption);
  const buttons = images.map(image => { const button = new Element(); button.dataset.imageKey = image.key; button.scrollIntoView = () => {}; button.closest = () => null; return button; });
  root.contains = node => buttons.includes(node) || [...root.selectors.values()].includes(node);
  root.lists.set('[data-image-key]', buttons); root.lists.set('[data-image-zoom]', []);
  state.document.lists.set('[data-practical-viewer]', [root]);
  const pending = [];
  root.querySelector('[data-practical-image]').decode = () => new Promise((resolve, reject) => pending.push({ resolve, reject }));
  const preloads = [];
  const controller = await loadClient('scripts/study/practicalImageViewer.ts', {
    './imageCaption': imageCaptions, '../../utils/documentViewer': documentHelpers,
  }, { ...state.globals(), HTMLElement: Element, Image: class { set src(url) { preloads.push(url); } } });
  controller.initPracticalImageViewers(); controller.initPracticalImageViewers();
  return { root, state, buttons, text, pending, preloads };
}
const galleryImage = (id, description) => ({ key: JSON.stringify(['source', id]), id, materialId: 'source', folderId: 'computer-lab', title: id, description, url: `https://example.org/${id}.jpg`, sourceUrls: [] });

test('practical player mixes questions with other images, preserves deep links and updates visible captions', async () => {
  const images = [galleryImage('slide', 'Slide description'), galleryImage('question'), galleryImage('another', '<b>plain text</b>')];
  const { root, state, buttons, text, pending, preloads } = await imageGalleryHarness(images, images[1].key);
  assert.equal(root.querySelector('[data-image-prev]').disabled, false);
  root.querySelector('[data-image-next]').dispatch('click');
  assert.equal(text.textContent, '<b>plain text</b>');
  assert.equal(text.hidden, false);
  assert.equal(state.location.searchParams.get('image'), images[2].key);
  assert.equal(root.querySelector('[data-image-next]').disabled, true);
  assert.equal(root.querySelector('[data-practical-image]').style.visibility, 'hidden');
  pending[0].resolve(); await new Promise(resolve => setImmediate(resolve));
  assert.equal(root.querySelector('[data-practical-image]').style.visibility, '');
  assert.ok(preloads.length <= 2);
  buttons[1].dispatch('click');
  assert.equal(text.hidden, true);
  assert.equal(text.textContent, '');
  assert.equal(buttons[1].getAttribute('aria-current'), 'true');
  assert.equal(root.querySelector('[data-image-next]').listeners.get('click').length, 1);
  state.window.dispatch('keydown', { key: 'ArrowRight', target: buttons[1] });
  assert.equal(state.location.searchParams.get('image'), images[2].key);
});

test('rapid image navigation cannot display a stale decode or prefetch the wrong image', async () => {
  const { root, buttons, pending } = await imageGalleryHarness([galleryImage('a'), galleryImage('b'), galleryImage('c')]);
  buttons[1].dispatch('click'); buttons[2].dispatch('click');
  pending[0].resolve(); await new Promise(resolve => setImmediate(resolve));
  assert.equal(root.querySelector('[data-practical-image]').style.visibility, 'hidden');
  assert.equal(root.querySelector('[data-image-title]').textContent, 'c');
  pending[1].reject(new Error('Network')); await new Promise(resolve => setImmediate(resolve));
  assert.match(root.querySelector('[data-image-status]').textContent, /could not load/);
  buttons[2].dispatch('click');
  pending[2].resolve(); await new Promise(resolve => setImmediate(resolve));
  assert.equal(root.querySelector('[data-practical-image]').style.visibility, '');
});
