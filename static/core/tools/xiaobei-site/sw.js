/* One-time retirement bridge. Deployment and final removal require approval. */
'use strict';
const RETIRED_SCOPE = '/static/core/tools/xiaobei-site/';
const RETIRED_SCRIPT = RETIRED_SCOPE + 'sw.js';
self.addEventListener('install', event => {
  const scope = new URL(self.registration.scope);
  if (scope.origin === self.location.origin && scope.pathname === RETIRED_SCOPE &&
      self.location.pathname === RETIRED_SCRIPT) event.waitUntil(self.skipWaiting());
});
self.addEventListener('activate', event => {
  const scope = new URL(self.registration.scope);
  if (scope.origin !== self.location.origin || scope.pathname !== RETIRED_SCOPE ||
      self.location.pathname !== RETIRED_SCRIPT) return;
  event.waitUntil((async () => {
    // Only the cache name established by the reviewed source is authorized.
    await caches.delete('xiaobei-v3');
    await self.registration.unregister();
  })());
});
// No fetch handler, caches.keys(), clients.claim(), navigation or storage access.
