// Service Worker for ASU Med Materials PWA
// Cache visited pages for offline access without fetching the entire catalogue.

const CACHE_NAME = 'asumed-cache-v13';

// Keep installation independent of the catalogue and document viewer.
const PRECACHE_ASSETS = [
  '/manifest.webmanifest',
  '/favicon.svg',
  '/icons/icon-192.png',
  '/icons/icon-512.png',
  '/icons/icon-maskable-512.png',
  '/offline.html'
];

const HOSTED_DOWNLOAD = /^https:\/\/asumed\.eduvour\.com\/materials\/sha256\/[a-f0-9]{64}\.(pdf|jpg|jpeg|png|gif|webp|avif|bmp|mp3|ogg|m4a|wav|flac|mp4|webm)(?:\?v=[a-f0-9]{64})?$/;

async function downloadFromStorage(request, source, title, extension) {
  try {
    const cache = await caches.open('asumed-flashcard-media');
    let response = await cache.match(source);
    if (!response?.ok || !response.body) {
      response = await fetch(source, { mode: 'cors', credentials: 'omit', redirect: 'error' });
    }
    if (response.ok && response.body) {
      const clean = Array.from((title || 'Document').replace(/[\x00-\x1f/\\]/g, ' ').trim()).slice(0, 160).join('') || 'Document';
      const filename = clean.toLowerCase().endsWith(`.${extension}`) ? clean : `${clean}.${extension}`;
      const encoded = encodeURIComponent(filename).replace(/['()*]/g, value => `%${value.charCodeAt(0).toString(16).toUpperCase()}`);
      return new Response(response.body, {
        headers: {
          'Content-Type': response.headers.get('Content-Type') || 'application/octet-stream',
          'Content-Disposition': `attachment; filename="document.${extension}"; filename*=UTF-8''${encoded}`,
          'Cache-Control': 'no-store',
          'X-Content-Type-Options': 'nosniff'
        }
      });
    }
  } catch {
    // Fall back to the existing endpoint if the browser cannot access storage directly.
  }
  return fetch(request);
}

// Helper: fetch with network timeout
function fetchWithTimeout(request, timeoutMs = 2500) {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error('Network timeout')), timeoutMs);
    fetch(request)
      .then((response) => {
        clearTimeout(timer);
        resolve(response);
      })
      .catch((err) => {
        clearTimeout(timer);
        reject(err);
      });
  });
}

// ─── Install ──────────────────────────────────────────────────────────────────
self.addEventListener('install', (event) => {
  event.waitUntil(
    (async () => {
      const cache = await caches.open(CACHE_NAME);

      await Promise.all(
        PRECACHE_ASSETS.map((asset) =>
          cache.add(new Request(asset, { cache: 'default' })).catch(() => {})
        )
      );

      // Activate immediately
      await self.skipWaiting();
    })()
  );
});

// ─── Activate ─────────────────────────────────────────────────────────────────
self.addEventListener('activate', (event) => {
  event.waitUntil(
    (async () => {
      const keys = await caches.keys();
      await Promise.all(
        keys.map((key) => {
          if (key.startsWith('asumed-cache-') && key !== CACHE_NAME) {
            return caches.delete(key);
          }
        })
      );
      await self.clients.claim();
    })()
  );
});

// ─── Fetch ────────────────────────────────────────────────────────────────────
self.addEventListener('fetch', (event) => {
  const { request } = event;

  // Only GET requests on http/https
  if (request.method !== 'GET' || !request.url.startsWith('http')) return;

  const url = new URL(request.url);

  // Cache Google Fonts for clean offline typography
  if (url.hostname === 'fonts.googleapis.com' || url.hostname === 'fonts.gstatic.com') {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return res;
        }).catch(() => new Response('', { status: 503 }));
      })
    );
    return;
  }

  // Cache Cloudflare R2 (asumed.eduvour.com) and Firebase Storage media assets (diagrams, images)
  if (
    url.hostname === 'asumed.eduvour.com' ||
    url.hostname.endsWith('.eduvour.com') ||
    url.hostname.includes('firebasestorage.googleapis.com') ||
    url.pathname.startsWith('/flashcard-media/')
  ) {
    event.respondWith(
      caches.open('asumed-flashcard-media').then((mediaCache) =>
        mediaCache.match(request).then((cached) => {
          if (cached) return cached;
          return fetch(request).then((res) => {
            if (res && res.status === 200) {
              mediaCache.put(request, res.clone());
            }
            return res;
          }).catch(() => cached || new Response('', { status: 503 }));
        })
      )
    );
    return;
  }

  // Ignore other external origins (YouTube iframe embeds, drives, etc.)
  if (url.origin !== self.location.origin) return;

  if (url.pathname === '/api/material-download') {
    const source = url.searchParams.get('source') || url.searchParams.get('url');
    const match = source?.match(HOSTED_DOWNLOAD);
    if (match) event.respondWith(downloadFromStorage(request, source, url.searchParams.get('filename'), match[1]));
    return;
  }

  // Use browser/CDN freshness online and keep requested snapshots for offline use.
  if (
    url.pathname === '/api/materials' ||
    url.pathname === '/api/modules' ||
    url.pathname === '/api/lessons' ||
    url.pathname === '/api/collections' ||
    url.pathname === '/api/version'
  ) {
    event.respondWith(
      (async () => {
        const cache = await caches.open(CACHE_NAME);
        const response = await fetch(request).catch(() => null);
        if (response?.ok) {
          event.waitUntil(cache.put(request, response.clone()).catch(() => {}));
          return response;
        }
        return (await cache.match(request)) || response || new Response(null, { status: 503 });
      })()
    );
    return;
  }

  // Skip other API routes — always network
  if (url.pathname.startsWith('/api/')) return;

  // Private pages must never enter the offline response cache.
  if (/^\/(admin|profile)(?:\/|$)/.test(url.pathname)) return;

  // 1. Static assets (_astro bundles, icons, manifest, fonts, images)
  // Strategy: Cache-First with Network fallback & cache put
  const isStaticAsset =
    url.pathname.startsWith('/_astro/') ||
    url.pathname.startsWith('/icons/') ||
    /\.(?:js|css|svg|png|jpg|jpeg|webp|ico|webmanifest|woff|woff2)$/i.test(url.pathname);

  if (isStaticAsset) {
    event.respondWith(
      caches.match(request).then((cached) => {
        if (cached) return cached;
        return fetch(request).then((networkRes) => {
          if (networkRes && networkRes.status === 200) {
            const copy = networkRes.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy));
          }
          return networkRes;
        });
      })
    );
    return;
  }

  // 2. Navigation / HTML pages
  // Strategy: Stale-While-Revalidate for instant page transitions & offline access
  event.respondWith(
    (async () => {
      const cache = await caches.open(CACHE_NAME);
      const path = url.pathname;
      const hasSearch = Boolean(url.search);
      const withSlash = path.endsWith('/') ? path : path + '/';
      const noSlash = path.endsWith('/') && path !== '/' ? path.slice(0, -1) : path;

      // 1. Check if cached version exists (exact request match; do not ignore search parameters)
      const cached = hasSearch
        ? await cache.match(request)
        : (await cache.match(request)) ||
          (await cache.match(path)) ||
          (await cache.match(withSlash)) ||
          (await cache.match(noSlash));

      // 2. Network fetch promise that updates the cache in background
      const fetchPromise = (async () => {
        try {
          const networkResponse = await fetchWithTimeout(request, 12000);
          if (networkResponse && networkResponse.status === 200) {
            const copy = networkResponse.clone();
            await cache.put(request, copy);
            // Only associate bare path with unparameterized responses to avoid poisoning root routes!
            if (!hasSearch) {
              await cache.put(path, networkResponse.clone());
              if (withSlash !== path) await cache.put(withSlash, networkResponse.clone());
              if (noSlash !== path) await cache.put(noSlash, networkResponse.clone());
            }
          }
          return networkResponse;
        } catch {
          return null;
        }
      })();

      // 3. If cached, serve immediately (0ms) and update cache in background
      if (cached) {
        event.waitUntil(fetchPromise);
        return cached;
      }

      // 4. Not in cache yet: await network fetch
      const networkResponse = await fetchPromise;
      if (networkResponse) return networkResponse;

      // 5. Offline or network failed:
      // If the user requested root '/', fall back to cached '/' or index.html.
      // Sub-routes (viewer, playlist, module, etc.) MUST NEVER fall back to '/' because '/' contains
      // an active module redirect script that hijacks navigation. They fall back strictly to offline.html!
      if (path === '/' || path === '/index.html') {
        const homeFallback =
          (await cache.match('/', { ignoreSearch: true })) ||
          (await cache.match('/index.html', { ignoreSearch: true }));
        if (homeFallback) return homeFallback;
      }

      const offlineFallback = await cache.match('/offline.html', { ignoreSearch: true });
      if (offlineFallback) return offlineFallback;

      return new Response('الموقع غير متصل بالإنترنت حالياً.', {
        status: 503,
        statusText: 'Offline',
        headers: { 'Content-Type': 'text/plain; charset=utf-8' }
      });
    })()
  );
});
