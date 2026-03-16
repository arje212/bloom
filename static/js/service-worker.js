// ── BloomAR Service Worker ─────────────────────────────────────────────────
// Handles offline caching so the app works without internet after first load.
// Cache version — increment this (e.g. 'v2') every time you update the app
// so users get the latest files automatically.

const CACHE_NAME = 'bloomar-v1';

// ── App Shell: files to cache immediately on install ──────────────────────
// These are the core pages and assets needed to run the app.
const APP_SHELL = [
  '/',
  '/category/',
  '/camera/',
  '/editor/',
  '/ar-preview/',

  // Static CSS / JS (update paths to match your actual static files)
  '/static/css/base.css',          // if you have separate CSS files
  '/static/js/main.js',            // if you have separate JS files

  // Flower SVGs (always available offline)
  '/static/flowers/rose.svg',
  '/static/flowers/hibiscus.svg',
  '/static/flowers/cosmos.svg',
  '/static/flowers/lily.svg',
  '/static/flowers/tulip.svg',
  '/static/flowers/sunflower.svg',
  '/static/flowers/daisy.svg',
  '/static/flowers/orchid.svg',
  '/static/flowers/wildflower.svg',

  // Wrapper and ribbon SVGs
  '/static/flowers/bouquet-a1.svg',
  '/static/flowers/bouquet-b1.svg',
  '/static/flowers/pink.svg',
  '/static/flowers/mint.svg',

  // App icons
  '/static/icons/icon-192.png',
  '/static/icons/icon-512.png',
];

// ── Files to load from network FIRST (always fresh) ───────────────────────
// GLB files are large — load from network, cache as fallback.
const NETWORK_FIRST = [
  '/api/detect/',
  '/static/flowers/rose.glb',
  '/static/flowers/a_pink_tulip..glb',
  '/static/flowers/sunflower.glb',
  '/static/flowers/classical_rhyme_daisy.glb',
  '/static/flowers/white_eternal_spring_daisy.glb',
];

// ── Install: cache the app shell ──────────────────────────────────────────
self.addEventListener('install', event => {
  console.log('[BloomAR SW] Installing...');
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then(cache => {
        console.log('[BloomAR SW] Caching app shell');
        // Cache what we can — don't fail if one file is missing
        return Promise.allSettled(
          APP_SHELL.map(url =>
            cache.add(url).catch(err =>
              console.warn(`[BloomAR SW] Could not cache ${url}:`, err)
            )
          )
        );
      })
      .then(() => self.skipWaiting())  // activate immediately
  );
});

// ── Activate: remove old caches ───────────────────────────────────────────
self.addEventListener('activate', event => {
  console.log('[BloomAR SW] Activating...');
  event.waitUntil(
    caches.keys().then(cacheNames =>
      Promise.all(
        cacheNames
          .filter(name => name !== CACHE_NAME)
          .map(name => {
            console.log('[BloomAR SW] Deleting old cache:', name);
            return caches.delete(name);
          })
      )
    ).then(() => self.clients.claim())
  );
});

// ── Fetch: serve from cache or network ────────────────────────────────────
self.addEventListener('fetch', event => {
  const { request } = event;
  const url = new URL(request.url);

  // Only handle same-origin requests
  if (url.origin !== location.origin) return;

  // Skip non-GET requests (POST to /api/detect/ must always go to network)
  if (request.method !== 'GET') return;

  // Network-first strategy for API and large GLB files
  if (NETWORK_FIRST.some(path => url.pathname.startsWith(path))) {
    event.respondWith(networkFirst(request));
    return;
  }

  // Cache-first strategy for everything else (pages, SVGs, icons)
  event.respondWith(cacheFirst(request));
});

// ── Cache-first: serve from cache, fallback to network ────────────────────
async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;

  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch (err) {
    // Offline and not cached — return a simple offline page for HTML requests
    if (request.headers.get('accept')?.includes('text/html')) {
      return offlinePage();
    }
    throw err;
  }
}

// ── Network-first: try network, fallback to cache ─────────────────────────
async function networkFirst(request) {
  try {
    const response = await fetch(request);
    if (response.ok) {
      const cache = await caches.open(CACHE_NAME);
      cache.put(request, response.clone());
    }
    return response;
  } catch (err) {
    const cached = await caches.match(request);
    if (cached) return cached;
    throw err;
  }
}

// ── Offline fallback page ─────────────────────────────────────────────────
function offlinePage() {
  const html = `
<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>BloomAR — Offline</title>
  <style>
    body {
      background: #0d0407;
      color: #fff;
      font-family: 'DM Sans', sans-serif;
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      height: 100vh;
      margin: 0;
      text-align: center;
      padding: 24px;
    }
    .emoji { font-size: 64px; margin-bottom: 24px; }
    h1 { font-size: 24px; margin-bottom: 12px; color: #FF5C8A; }
    p  { font-size: 14px; color: rgba(255,255,255,0.5); line-height: 1.6; }
    button {
      margin-top: 28px;
      padding: 12px 28px;
      background: #FF5C8A;
      color: #fff;
      border: none;
      border-radius: 20px;
      font-size: 14px;
      font-weight: 700;
      cursor: pointer;
    }
  </style>
</head>
<body>
  <div class="emoji">💐</div>
  <h1>You're offline</h1>
  <p>BloomAR needs an internet connection to<br>load for the first time. Please check your<br>connection and try again.</p>
  <button onclick="location.reload()">Try Again</button>
</body>
</html>`;
  return new Response(html, {
    headers: { 'Content-Type': 'text/html; charset=utf-8' }
  });
}
