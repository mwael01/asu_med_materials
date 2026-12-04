import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';

const projectRoot = process.cwd();

test('Service worker uses demand-driven catalogue requests and isolates the home redirect', () => {
  const swContent = fs.readFileSync(path.join(projectRoot, 'public/sw.js'), 'utf-8');

  const precache = swContent.match(/const PRECACHE_ASSETS = \[([\s\S]*?)\];/)?.[1];
  assert.ok(precache);
  assert.doesNotMatch(precache, /\/api\/|\/search|pdf\.worker/);

  // Verify timeout is relaxed to 12s
  assert.match(swContent, /fetchWithTimeout\(request,\s*12000\)/, 'Service worker navigation timeout must be at least 12000ms');

  // Verify that sub-routes never fall back to home ('/')
  assert.match(swContent, /if\s*\(path === '\/' \|\| path === '\/index\.html'\)/, 'Only root path may fall back to cached /');
  assert.match(swContent, /const offlineFallback = await cache\.match\('\/offline\.html'/, 'Sub-routes must fall back to /offline.html');
});

test('Material and Playlist viewers redirect non-existent resources to /404', () => {
  const viewerContent = fs.readFileSync(path.join(projectRoot, 'src/pages/viewer/[id].astro'), 'utf-8');
  const playlistContent = fs.readFileSync(path.join(projectRoot, 'src/pages/playlist/[id].astro'), 'utf-8');

  assert.doesNotMatch(viewerContent, /return Astro\.redirect\('\/\?redirect=false'\)/, 'Viewer must not redirect missing items to /?redirect=false');
  assert.match(viewerContent, /return Astro\.redirect\('\/404'\)/, 'Viewer must redirect missing items to /404');

  assert.doesNotMatch(playlistContent, /return Astro\.redirect\('\/\?redirect=false'\)/, 'Playlist player must not redirect missing items to /?redirect=false');
  assert.match(playlistContent, /return Astro\.redirect\('\/404'\)/, 'Playlist player must redirect missing items to /404');
});

test('Index page respects redirect=false query parameter', () => {
  const indexContent = fs.readFileSync(path.join(projectRoot, 'src/pages/index.astro'), 'utf-8');
  const controller = fs.readFileSync(path.join(projectRoot, 'src/scripts/navigation/homeYearRedirect.ts'), 'utf-8');

  assert.match(indexContent, /Astro\.url\.searchParams\.get\('redirect'\) !== 'false'/, 'SSR must check redirect=false');
  assert.match(controller, /params\.get\('redirect'\) === 'false'/, 'Client script must check redirect=false');
  assert.doesNotMatch(indexContent, /year2-respiratory|defaultActiveModuleId/, 'Home must not hardcode a Year 2 fallback');
});

test('Layout.astro includes global navigation loading indicator', () => {
  const layoutContent = fs.readFileSync(path.join(projectRoot, 'src/layouts/Layout.astro'), 'utf-8');

  assert.match(layoutContent, /id="global-nav-progress"/, 'Layout must contain global-nav-progress element');
  assert.match(layoutContent, /astro:before-preparation/, 'Layout must listen to astro:before-preparation');
  assert.match(layoutContent, /astro:page-load/, 'Layout must listen to astro:page-load');
});

test('Astro client transitions are the only opt-in for navigation animations', () => {
  const layout = fs.readFileSync(path.join(projectRoot, 'src/layouts/Layout.astro'), 'utf-8');
  const css = fs.readFileSync(path.join(projectRoot, 'src/styles/global.css'), 'utf-8');
  assert.match(layout, /<ClientRouter\s*\/>/);
  assert.doesNotMatch(css, /@view-transition\s*\{[^}]*navigation\s*:\s*auto/);
});
