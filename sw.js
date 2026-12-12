/* Cairo Quran service worker.
   It makes the site installable as a home-screen app, shows a short notice when there is no internet, and shows
   the prayer alerts the visitor turned on (sent by the alert server at each prayer's time; see .github/push).
   Nothing is cached, so every visit always gets the latest version of the site, and audio streams,
   images and other requests never pass through here. */
const OFFLINE = '<!doctype html><html lang="ar" dir="rtl"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">' +
  '<title>Cairo Quran</title><body style="margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#050816;color:#fdf6e9;font-family:Tahoma,sans-serif;text-align:center">' +
  '<div><h1 style="color:#e8c27a;font-family:serif;margin:0 0 12px">Cairo Quran</h1><p>لا يوجد اتصال بالإنترنت الآن.<br>تأكد من الاتصال ثم أعد المحاولة.</p>' +
  '<button onclick="location.reload()" style="margin-top:12px;padding:10px 22px;border:0;border-radius:10px;background:#e8c27a;color:#1a1405;font-size:16px">إعادة المحاولة</button></div></body></html>';
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', e => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', e => {
  if (e.request.mode !== 'navigate') return;
  e.respondWith(fetch(e.request).catch(() => new Response(OFFLINE, { headers: { 'content-type': 'text/html; charset=utf-8' } })));
});

// Prayer alert from the alert server: { t: title, b: text, tag, lang, dir }.
self.addEventListener('push', e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch (x) {}
  e.waitUntil(self.registration.showNotification(d.t || 'Cairo Quran', {
    body: d.b || '', tag: d.tag || 'prayer', renotify: true, lang: d.lang || 'ar', dir: d.dir || 'rtl',
    icon: 'icon-192.png', badge: 'icon-192.png', data: { url: './' },
  }));
});
// Tapping a prayer alert opens the site (or brings an open one to the front) and plays the adhan sound
// the visitor chose; the page receives the prayer as ?adhan=<prayer> or as a message.
self.addEventListener('notificationclick', e => {
  e.notification.close();
  const m = /^prayer-(fajr|dhuhr|asr|maghrib|isha)$/.exec(e.notification.tag || '');
  const k = m ? m[1] : '';
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then(list => {
    for (const c of list) if ('focus' in c) { if (k) c.postMessage({ adhan: k }); return c.focus(); }
    return self.clients.openWindow ? self.clients.openWindow(k ? './?adhan=' + k : './') : null;
  }));
});
