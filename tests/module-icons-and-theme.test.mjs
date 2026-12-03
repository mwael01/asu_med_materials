import test from 'node:test';
import assert from 'node:assert/strict';
import {
  getModuleAppearance,
  MODULE_COLOR_PALETTE,
  AVAILABLE_MODULE_ICONS
} from '../src/utils/subjectAppearance.ts';
import { moduleConverter } from '../src/firebase/schema.ts';
import {
  getClientModules,
  getClientModuleById,
  getClientLessons,
  warmupCatalogueCache
} from '../src/utils/catalogueClient.ts';

test('getModuleAppearance resolves explicit icons and dark mode colors', () => {
  const blood = getModuleAppearance({
    id: 'year2-blood',
    title: 'Blood & Lymphatic System',
    icon: 'droplet',
    color: 'red'
  });
  assert.equal(blood.icon, 'droplet');
  assert.equal(blood.colors, MODULE_COLOR_PALETTE.red);
  assert.match(blood.colors, /bg-red-950\/50/);
  assert.match(blood.colors, /text-red-300/);

  const intro = getModuleAppearance({
    id: 'year1-introduction',
    title: 'Introduction Module',
    icon: 'compass',
    color: 'indigo'
  });
  assert.equal(intro.icon, 'compass');
  assert.equal(intro.colors, MODULE_COLOR_PALETTE.indigo);
  assert.match(intro.colors, /bg-indigo-950\/50/);
  assert.match(intro.colors, /text-indigo-300/);
});

test('getModuleAppearance gracefully infers fallback icons and colors when fields are absent', () => {
  const bloodInferred = getModuleAppearance({
    id: 'year2-blood',
    title: 'Blood & Lymphatic System'
  });
  assert.equal(bloodInferred.icon, 'droplet');
  assert.equal(bloodInferred.colors, MODULE_COLOR_PALETTE.red);

  const pharmInferred = getModuleAppearance({
    id: 'year1-general-pharmacology',
    title: 'General Pharmacology'
  });
  assert.equal(pharmInferred.icon, 'pill');
  assert.equal(pharmInferred.colors, MODULE_COLOR_PALETTE.emerald);

  const unknown = getModuleAppearance({
    id: 'custom-module',
    title: 'Some Advanced System'
  });
  assert.equal(unknown.icon, 'book');
  assert.equal(unknown.colors, MODULE_COLOR_PALETTE.slate);
});

test('Dark mode color palette contains exclusively dark-mode-compatible classes for all colors', () => {
  const expectedColors = [
    'red', 'rose', 'orange', 'amber', 'emerald', 'teal', 'cyan',
    'sky', 'blue', 'indigo', 'violet', 'purple', 'pink', 'lime', 'slate'
  ];

  for (const col of expectedColors) {
    const classStr = MODULE_COLOR_PALETTE[col];
    assert.ok(classStr, `Color ${col} must exist in MODULE_COLOR_PALETTE`);
    // All colors must have a dark background tint (950 or 800) and pastel text (300)
    assert.match(classStr, /bg-(?:[a-z]+-950\/(?:40|50)|slate-800\/60)/, `${col} must have dark background tint`);
    assert.match(classStr, /text-(?:[a-z]+-300|slate-300)/, `${col} must have soft pastel text color`);
  }
});

test('AVAILABLE_MODULE_ICONS includes newly added icons', () => {
  assert.ok(AVAILABLE_MODULE_ICONS.includes('droplet'));
  assert.ok(AVAILABLE_MODULE_ICONS.includes('compass'));
  assert.ok(AVAILABLE_MODULE_ICONS.includes('brain'));
  assert.ok(AVAILABLE_MODULE_ICONS.includes('activity'));
  assert.ok(AVAILABLE_MODULE_ICONS.includes('lungs'));
});

test('getModuleAppearance resolves respiratory module with lungs icon and cyan color', () => {
  const resp = getModuleAppearance({
    id: 'year2-respiratory',
    title: 'Respiratory Module',
    icon: 'lungs',
    color: 'cyan'
  });
  assert.equal(resp.icon, 'lungs');
  assert.equal(resp.colors, MODULE_COLOR_PALETTE.cyan);

  const inferred = getModuleAppearance({
    id: 'year2-respiratory',
    title: 'Respiratory System'
  });
  assert.equal(inferred.icon, 'lungs');
  assert.equal(inferred.colors, MODULE_COLOR_PALETTE.cyan);
});

test('getModuleAppearance resolves CVS module with heart icon and rose color', () => {
  const cvs = getModuleAppearance({
    id: 'year2-cvs',
    title: 'Cardiovascular System',
    icon: 'heart',
    color: 'rose'
  });
  assert.equal(cvs.icon, 'heart');
  assert.equal(cvs.colors, MODULE_COLOR_PALETTE.rose);

  const inferred = getModuleAppearance({
    id: 'year2-cvs',
    title: 'Cardiovascular System'
  });
  assert.equal(inferred.icon, 'heart');
  assert.equal(inferred.colors, MODULE_COLOR_PALETTE.rose);
});

test('moduleConverter preserves icon, color, and order across Firestore serialization', () => {
  const sampleModule = {
    id: 'year2-blood',
    code: 'MED201',
    title: 'Blood & Lymphatic System',
    titleAr: 'موديول الدم',
    year: 2,
    semester: 1,
    subjects: ['Anatomy', 'Physiology', 'Histology', 'Pathology'],
    description: 'Blood module',
    active: true,
    icon: 'droplet',
    color: 'red',
    order: 2
  };

  const firestoreData = moduleConverter.toFirestore(sampleModule);
  assert.equal(firestoreData.icon, 'droplet');
  assert.equal(firestoreData.color, 'red');
  assert.equal(firestoreData.order, 2);

  const mockSnapshot = {
    id: sampleModule.id,
    data: () => firestoreData
  };

  const parsedModule = moduleConverter.fromFirestore(mockSnapshot);
  assert.equal(parsedModule.icon, 'droplet');
  assert.equal(parsedModule.color, 'red');
  assert.equal(parsedModule.order, 2);
  assert.equal(parsedModule.id, sampleModule.id);
});

test('getClientModules and getClientModuleById resolve from memory and localStorage snapshot', async () => {
  const mockModules = [
    {
      id: 'year2-blood',
      code: 'MED201',
      title: 'Blood & Lymphatic System',
      year: 2,
      subjects: ['Pathology'],
      icon: 'droplet',
      color: 'red'
    },
    {
      id: 'year1-ict',
      code: 'MED102',
      title: 'ICT Module',
      year: 1,
      subjects: ['ICT'],
      icon: 'monitor',
      color: 'sky'
    }
  ];

  // Mock window & localStorage
  const storageMap = new Map();
  global.window = {
    __CACHED_MODULES: undefined,
    localStorage: {
      getItem: (key) => storageMap.get(key) || null,
      setItem: (key, val) => storageMap.set(key, String(val))
    }
  };

  // Seed localStorage with fresh snapshot
  storageMap.set('asumed_modules_snapshot', JSON.stringify({
    timestamp: Date.now(),
    modules: mockModules
  }));

  const loaded = await getClientModules();
  assert.equal(loaded.length, 2);
  assert.equal(loaded[0].id, 'year2-blood');
  assert.equal(loaded[0].icon, 'droplet');
  assert.equal(loaded[0].color, 'red');
  assert.equal(global.window.__CACHED_MODULES?.length, 2);

  const bloodMod = await getClientModuleById('year2-blood');
  assert.ok(bloodMod);
  assert.equal(bloodMod?.code, 'MED201');
  assert.equal(bloodMod?.icon, 'droplet');

  const nonExistent = await getClientModuleById('unknown-mod');
  assert.equal(nonExistent, null);
});

test('getClientLessons resolves from localStorage snapshot', async () => {
  const mockLessons = [
    { id: 'les-1', title: 'Staphylococcus', moduleId: 'year1-infection', subject: 'Microbiology', order: 1, active: true },
    { id: 'les-2', title: 'Streptococcus', moduleId: 'year1-infection', subject: 'Microbiology', order: 2, active: true }
  ];

  const storageMap = new Map();
  global.window = {
    __CACHED_LESSONS: undefined,
    localStorage: {
      getItem: (key) => storageMap.get(key) || null,
      setItem: (key, val) => storageMap.set(key, String(val))
    }
  };

  storageMap.set('asumed_lessons_snapshot', JSON.stringify({
    timestamp: Date.now(),
    lessons: mockLessons
  }));

  const lessons = await getClientLessons();
  assert.equal(lessons.length, 2);
  assert.equal(lessons[0].title, 'Staphylococcus');
  assert.equal(global.window.__CACHED_LESSONS?.length, 2);
});

test('warmupCatalogueCache immediately restores materials, modules, and lessons to in-memory window cache', () => {
  const storageMap = new Map();
  storageMap.set('asumed_catalogue_snapshot', JSON.stringify({
    timestamp: Date.now(),
    materials: [{ id: 'mat-1', title: 'Hematology Lecture', url: 'https://youtube.com', year: 2, type: 'youtube' }]
  }));
  storageMap.set('asumed_modules_snapshot', JSON.stringify({
    timestamp: Date.now(),
    modules: [{ id: 'year2-blood', title: 'Blood & Lymph', year: 2, subjects: ['Pathology'], icon: 'droplet', color: 'red' }]
  }));
  storageMap.set('asumed_lessons_snapshot', JSON.stringify({
    timestamp: Date.now(),
    lessons: [{ id: 'les-1', title: 'Red Blood Cells', moduleId: 'year2-blood', subject: 'Physiology', order: 1, active: true }]
  }));

  global.window = {
    __CACHED_MATERIALS: undefined,
    __CACHED_MODULES: undefined,
    __CACHED_LESSONS: undefined,
    localStorage: {
      getItem: (key) => storageMap.get(key) || null,
      setItem: (key, val) => storageMap.set(key, String(val))
    }
  };

  warmupCatalogueCache();

  assert.equal(global.window.__CACHED_MATERIALS?.length, 1);
  assert.equal(global.window.__CACHED_MATERIALS[0].id, 'mat-1');
  assert.equal(global.window.__CACHED_MODULES?.length, 1);
  assert.equal(global.window.__CACHED_MODULES[0].id, 'year2-blood');
  assert.equal(global.window.__CACHED_LESSONS?.length, 1);
  assert.equal(global.window.__CACHED_LESSONS[0].id, 'les-1');
});

