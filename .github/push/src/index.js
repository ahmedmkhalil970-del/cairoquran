// Cairo Quran prayer alerts. The page subscribes a phone with its city and the prayers the visitor chose;
// every minute a cron trigger finds the alerts that are due, sends them, and works out each phone's next prayer.
// Nothing else about the visitor is kept: the push address and keys, the city and the chosen prayers.
import { PRAYERS, METHODS, nextPrayer } from './times.js';
import { newVapidKeys, sendPush } from './webpush.js';

const PUSH_HOSTS = [/^fcm\.googleapis\.com$/, /^updates\.push\.services\.mozilla\.com$/, /\.push\.apple\.com$/,
  /\.notify\.windows\.com$/, /^push\.services\.mozilla\.com$/];
const NAMES = {
  ar: { fajr: 'الفجر', dhuhr: 'الظهر', asr: 'العصر', maghrib: 'المغرب', isha: 'العشاء' },
  en: { fajr: 'Fajr', dhuhr: 'Dhuhr', asr: 'Asr', maghrib: 'Maghrib', isha: 'Isha' },
};
const BATCH = 10;       // pushes per dispatch call (each call has its own CPU and subrequest budget)
const LATE = 15 * 60e3; // an alert more than 15 minutes late is skipped, not sent

function cors(req, env) {
  const o = req.headers.get('Origin') || '';
  const allowed = (env.ALLOW_ORIGINS || 'https://cairoquran.com,https://www.cairoquran.com').split(',');
  return {
    'Access-Control-Allow-Origin': allowed.indexOf(o) >= 0 ? o : allowed[0],
    'Access-Control-Allow-Methods': 'GET, POST, OPTIONS',
    'Access-Control-Allow-Headers': 'Content-Type',
    'Access-Control-Max-Age': '86400',
    Vary: 'Origin',
  };
}
const json = (data, status, h) => new Response(JSON.stringify(data), { status, headers: { 'Content-Type': 'application/json', ...h } });

async function vapid(env) {
  const row = await env.DB.prepare("SELECT v FROM config WHERE k = 'vapid'").first();
  if (row) return JSON.parse(row.v);
  const keys = await newVapidKeys();
  await env.DB.prepare("INSERT OR IGNORE INTO config (k, v) VALUES ('vapid', ?)").bind(JSON.stringify(keys)).run();
  return JSON.parse((await env.DB.prepare("SELECT v FROM config WHERE k = 'vapid'").first()).v);
}

async function idFor(endpoint) {
  const h = new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(endpoint)));
  return [...h.slice(0, 16)].map(b => b.toString(16).padStart(2, '0')).join('');
}

function okEndpoint(u, env) {
  try {
    const url = new URL(u);
    if (env.TEST_PUSH_ORIGIN && url.origin === env.TEST_PUSH_ORIGIN) return true;
    return url.protocol === 'https:' && PUSH_HOSTS.some(r => r.test(url.hostname));
  } catch (e) { return false; }
}

function cleanCity(c) {
  if (!c || typeof c !== 'object') return null;
  const lat = Number(c.lat), lng = Number(c.lng);
  if (!(Math.abs(lat) <= 90 && Math.abs(lng) <= 180)) return null;
  if (METHODS.indexOf(c.method) < 0) return null;
  try { new Intl.DateTimeFormat('en', { timeZone: String(c.tz) }); } catch (e) { return null; }
  return { lat, lng, method: c.method, madhab: c.madhab === 'Hanafi' ? 'Hanafi' : 'Shafi', tz: String(c.tz), name: String(c.name || '').slice(0, 60) };
}

function message(row) {
  const lang = row.lang === 'en' ? 'en' : 'ar';
  const n = NAMES[lang][row.next_prayer];
  const time = new Intl.DateTimeFormat(lang === 'en' ? 'en-US' : 'ar-EG', { timeZone: row.tz, hour: 'numeric', minute: '2-digit' }).format(new Date(row.next_at));
  return lang === 'en'
    ? { t: 'It is time for ' + n + ' prayer', b: (row.city ? row.city + ' · ' : '') + time, tag: 'prayer-' + row.next_prayer, lang, dir: 'ltr' }
    : { t: 'حان الآن موعد صلاة ' + n, b: (row.city ? row.city + ' · ' : '') + time, tag: 'prayer-' + row.next_prayer, lang, dir: 'rtl' };
}

async function subscribe(req, env) {
  const b = await req.json().catch(() => null);
  const s = b && b.sub;
  if (!s || !s.endpoint || !s.keys || !s.keys.p256dh || !s.keys.auth || !okEndpoint(s.endpoint, env)) return { error: 'bad subscription', status: 400 };
  if (String(s.keys.p256dh).length > 120 || String(s.keys.auth).length > 40 || String(s.endpoint).length > 1000) return { error: 'bad subscription', status: 400 };
  const city = cleanCity(b.city);
  if (!city) return { error: 'bad city', status: 400 };
  const prayers = (Array.isArray(b.prayers) ? b.prayers : []).filter(p => PRAYERS.indexOf(p) >= 0);
  const id = await idFor(s.endpoint);
  if (!prayers.length) {
    await env.DB.prepare('DELETE FROM subs WHERE id = ?').bind(id).run();
    return { ok: true, next: null };
  }
  const nx = nextPrayer(city, prayers, Date.now());
  const isNew = !(await env.DB.prepare('SELECT id FROM subs WHERE id = ?').bind(id).first());
  const now = Date.now();
  await env.DB.prepare(`INSERT INTO subs (id, endpoint, p256dh, auth, lat, lng, method, madhab, tz, city, lang, prayers, next_at, next_prayer, created, updated, fails)
    VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8, ?9, ?10, ?11, ?12, ?13, ?14, ?15, ?15, 0)
    ON CONFLICT(id) DO UPDATE SET endpoint = ?2, p256dh = ?3, auth = ?4, lat = ?5, lng = ?6, method = ?7, madhab = ?8, tz = ?9, city = ?10,
      lang = ?11, prayers = ?12, next_at = ?13, next_prayer = ?14, updated = ?15, fails = 0`)
    .bind(id, s.endpoint, s.keys.p256dh, s.keys.auth, city.lat, city.lng, city.method, city.madhab, city.tz, city.name,
      b.lang === 'en' ? 'en' : 'ar', prayers.join(','), nx ? nx.at : null, nx ? nx.prayer : null, now).run();
  if (isNew) {
    // A first alert so the visitor knows it works.
    const en = b.lang === 'en';
    const msg = { t: en ? 'Prayer alerts are on' : 'تم تفعيل تنبيهات الصلاة', b: en ? 'You will be alerted at the prayers you chose.' : 'سيصلك تنبيه عند موعد كل صلاة اخترتها.', tag: 'prayer-on', lang: en ? 'en' : 'ar', dir: en ? 'ltr' : 'rtl' };
    try { await sendPush({ endpoint: s.endpoint, p256dh: s.keys.p256dh, auth: s.keys.auth }, JSON.stringify(msg), await vapid(env), { ttl: 300 }); } catch (e) {}
  }
  return { ok: true, next: nx };
}

// Sends a batch of due alerts (called by the cron trigger through the SELF binding, or directly in tests).
async function dispatch(rows, env) {
  const v = await vapid(env);
  const gone = [], failed = [];
  await Promise.all(rows.map(async r => {
    let st = 0;
    try { st = await sendPush(r, JSON.stringify(message(r)), v, { topic: 'prayer' }); } catch (e) { st = 0; }
    if (st === 404 || st === 410) gone.push(r.id);
    else if (st < 200 || st >= 300) failed.push(r.id);
  }));
  const q = [];
  for (const id of gone) q.push(env.DB.prepare('DELETE FROM subs WHERE id = ?').bind(id));
  for (const id of failed) q.push(env.DB.prepare('UPDATE subs SET fails = fails + 1 WHERE id = ?').bind(id));
  if (q.length) await env.DB.batch(q);
  return { sent: rows.length - gone.length - failed.length, gone: gone.length, failed: failed.length };
}

async function tick(env, ctx, now) {
  const { results } = await env.DB.prepare('SELECT * FROM subs WHERE next_at IS NOT NULL AND next_at <= ? ORDER BY next_at LIMIT 500').bind(now + 20e3).all();
  if (!results.length) return { due: 0 };
  const send = [], upd = [];
  for (const r of results) {
    if (now - r.next_at <= LATE) send.push(r);
    const nx = nextPrayer(r, r.prayers.split(','), Math.max(r.next_at, now - 60e3) + 1000);
    upd.push(env.DB.prepare('UPDATE subs SET next_at = ?, next_prayer = ? WHERE id = ?').bind(nx ? nx.at : null, nx ? nx.prayer : null, r.id));
  }
  // Drop phones that failed 30 times in a row (about six days of alerts).
  upd.push(env.DB.prepare('DELETE FROM subs WHERE fails >= 30'));
  await env.DB.batch(upd);
  const jobs = [];
  for (let i = 0; i < send.length; i += BATCH) {
    const chunk = send.slice(i, i + BATCH);
    jobs.push(env.SELF
      ? env.SELF.fetch('https://self/dispatch', { method: 'POST', headers: { 'X-Key': await dispatchKey(env) }, body: JSON.stringify(chunk) })
          .then(r => r.ok ? r.json() : dispatch(chunk, env)).catch(() => dispatch(chunk, env))
      : dispatch(chunk, env));
  }
  const out = await Promise.all(jobs);
  return { due: send.length, skippedLate: results.length - send.length, results: out };
}

async function dispatchKey(env) {
  const v = await vapid(env);
  return (await idFor('dispatch:' + v.jwk.d)).slice(0, 24);
}

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const h = cors(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
    try {
      if (url.pathname === '/vapid' && req.method === 'GET') return json({ key: (await vapid(env)).publicKey }, 200, { ...h, 'Cache-Control': 'public, max-age=3600' });
      if (url.pathname === '/subscribe' && req.method === 'POST') {
        const r = await subscribe(req, env);
        return json(r.error ? { error: r.error } : r, r.status || 200, h);
      }
      if (url.pathname === '/unsubscribe' && req.method === 'POST') {
        const b = await req.json().catch(() => null);
        if (b && b.endpoint) await env.DB.prepare('DELETE FROM subs WHERE id = ?').bind(await idFor(String(b.endpoint))).run();
        return json({ ok: true }, 200, h);
      }
      if (url.pathname === '/dispatch' && req.method === 'POST') {
        if (req.headers.get('X-Key') !== await dispatchKey(env)) return json({ error: 'forbidden' }, 403, {});
        return json(await dispatch(await req.json(), env), 200, {});
      }
      if (url.pathname === '/' && req.method === 'GET') {
        const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM subs').first();
        return json({ service: 'Cairo Quran prayer alerts', phones: c.n }, 200, h);
      }
      return json({ error: 'not found' }, 404, h);
    } catch (e) {
      return json({ error: 'server error' }, 500, h);
    }
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(tick(env, ctx, event.scheduledTime || Date.now()));
  },
};

export { tick, dispatch, message, cleanCity };
