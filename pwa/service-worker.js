'use strict';

const CACHE = 'billetera-ia-publico-v1';
const OFFLINE = '/static/billetera/sin-conexion.html';
const PUBLICOS = [
    OFFLINE,
    '/static/billetera/icon-192.png',
    '/static/billetera/icon-512.png',
    '/static/billetera/icon-maskable.png',
    '/static/billetera/apple-touch-icon.png',
];

self.addEventListener('install', (event) => {
    event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(PUBLICOS)));
});

self.addEventListener('activate', (event) => {
    event.waitUntil(caches.keys().then((claves) => Promise.all(
        claves.filter((clave) => clave.startsWith('billetera-ia-publico-') && clave !== CACHE)
            .map((clave) => caches.delete(clave))
    )).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (event) => {
    const request = event.request;
    const url = new URL(request.url);
    if (request.method !== 'GET' || url.origin !== self.location.origin) return;
    if (request.mode === 'navigate' && !url.pathname.startsWith('/api/')) {
        event.respondWith(fetch(request).catch(() => caches.match(OFFLINE)));
    } else if (!url.search && PUBLICOS.includes(url.pathname)) {
        event.respondWith(fetch(request).catch(() => caches.match(request)));
    }
});
