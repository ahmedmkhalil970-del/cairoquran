// Unit tests for the prayer alerts worker: payload encryption (decrypted with http_ece, an independent
// implementation), the VAPID signature, and the prayer schedule. Run: npm test
import http from 'node:http';
import nodeCrypto from 'node:crypto';
import ece from 'http_ece';
import { encrypt, newVapidKeys, sendPush, unb64u, b64u } from '../src/webpush.js';
import { nextPrayer, dayTimes, cityDate } from '../src/times.js';
import { message, cleanCity } from '../src/index.js';

let bad = 0;
const check = (ok, m) => { if (!ok) bad++; console.log((ok ? 'PASS ' : 'FAIL ') + m); };

// A "browser" subscription key pair.
const ua = nodeCrypto.createECDH('prime256v1'); ua.generateKeys();
const p256dh = b64u(ua.getPublicKey());
const auth = b64u(nodeCrypto.randomBytes(16));

// 1. aes128gcm payload decrypts with http_ece
{
  const text = JSON.stringify({ t: 'حان الآن موعد صلاة الظهر', b: 'الكويت · ١١:٣٥' });
  const body = await encrypt(text, p256dh, auth);
  const out = ece.decrypt(Buffer.from(body), { version: 'aes128gcm', privateKey: ua, authSecret: Buffer.from(unb64u(auth)) });
  check(out.toString('utf8') === text, 'payload decrypts with http_ece to the same Arabic text');
}

// 2. VAPID header verifies with the public key, and the request carries the right headers
{
  const vapid = await newVapidKeys();
  let got = null;
  const srv = http.createServer((q, r) => { const chunks = []; q.on('data', c => chunks.push(c)); q.on('end', () => { got = { h: q.headers, body: Buffer.concat(chunks) }; r.writeHead(201); r.end(); }); });
  await new Promise(ok => srv.listen(8931, ok));
  const st = await sendPush({ endpoint: 'http://localhost:8931/push/abc', p256dh, auth }, '{"t":"x"}', vapid, { topic: 'prayer' });
  srv.close();
  const m = /^vapid t=([^.]+)\.([^.]+)\.([^,]+), k=(.+)$/.exec(got.h.authorization || '');
  const pub = nodeCrypto.createPublicKey({ key: { kty: 'EC', crv: 'P-256', x: b64u(unb64u(m[4]).slice(1, 33)), y: b64u(unb64u(m[4]).slice(33, 65)) }, format: 'jwk' });
  const okSig = nodeCrypto.verify('sha256', Buffer.from(m[1] + '.' + m[2]), { key: pub, dsaEncoding: 'ieee-p1363' }, Buffer.from(unb64u(m[3])));
  const claims = JSON.parse(Buffer.from(unb64u(m[2])).toString());
  check(st === 201 && okSig, 'VAPID JWT signature verifies (status ' + st + ')');
  check(claims.aud === 'http://localhost:8931' && claims.exp > Date.now() / 1000, 'JWT audience is the push service origin and not expired');
  check(got.h['content-encoding'] === 'aes128gcm' && got.h.ttl === '900' && got.h.urgency === 'high' && got.h.topic === 'prayer', 'push headers: aes128gcm, TTL 900, Urgency high, Topic');
  const dec = ece.decrypt(got.body, { version: 'aes128gcm', privateKey: ua, authSecret: Buffer.from(unb64u(auth)) });
  check(dec.toString() === '{"t":"x"}', 'sent body decrypts');
}

// 3. Prayer times
const kuwait = { lat: 29.3759, lng: 47.9774, tz: 'Asia/Kuwait', method: 'Kuwait', madhab: 'Shafi' };
const cairo = { lat: 30.0444, lng: 31.2357, tz: 'Africa/Cairo', method: 'Egyptian', madhab: 'Shafi' };
const riyadh = { lat: 24.7136, lng: 46.6753, tz: 'Asia/Riyadh', method: 'UmmAlQura', madhab: 'Shafi' };
const fmt = (ms, tz) => new Intl.DateTimeFormat('en-GB', { timeZone: tz, hour: '2-digit', minute: '2-digit', hour12: false }).format(new Date(ms));
{
  const t = dayTimes(kuwait, 2026, 12, 5);
  const s = Object.fromEntries(Object.entries(t).map(([k, v]) => [k, fmt(v, kuwait.tz)]));
  console.log('     Kuwait 5 Dec 2026:', JSON.stringify(s));
  check(s.fajr >= '04:45' && s.fajr <= '05:05' && s.maghrib >= '16:40' && s.maghrib <= '16:55', 'Kuwait times are plausible for early December');
  check(Object.values(t).every(v => v % 60000 === 0), 'all times fall on a whole minute');
}
{
  // Just after Kuwait isha, the next chosen prayer is tomorrow's fajr
  const t = dayTimes(kuwait, 2026, 12, 5);
  const nx = nextPrayer(kuwait, ['fajr', 'maghrib'], t.isha + 60e3);
  const tm = dayTimes(kuwait, 2026, 12, 6);
  check(nx && nx.prayer === 'fajr' && nx.at === tm.fajr, 'after isha the next chosen prayer is the next day\'s fajr');
  const nx2 = nextPrayer(kuwait, ['asr'], t.dhuhr);
  check(nx2.prayer === 'asr' && nx2.at === t.asr, 'only the chosen prayers are scheduled');
  const nx3 = nextPrayer(kuwait, ['dhuhr'], t.dhuhr);
  check(nx3.at === dayTimes(kuwait, 2026, 12, 6).dhuhr, 'an alert exactly at its time moves to the next day');
}
{
  // Umm al-Qura: isha two hours after maghrib in Ramadan (Ramadan 1448 ≈ Feb 2027)
  let rd = null;
  for (let d = 1; d <= 28 && !rd; d++) {
    const f = new Intl.DateTimeFormat('en-u-ca-islamic-umalqura', { month: 'numeric', timeZone: 'UTC' }).format(new Date(Date.UTC(2027, 1, d, 12)));
    if (parseInt(f, 10) === 9) rd = d;
  }
  const t = dayTimes(riyadh, 2027, 2, rd + 2);
  check(rd && t.isha - t.maghrib === 120 * 60000, 'Umm al-Qura Ramadan: isha = maghrib + 2 hours (Feb ' + (rd + 2) + ', 2027)');
  const n = dayTimes(riyadh, 2026, 12, 5);
  check(n.isha - n.maghrib === 90 * 60000, 'Umm al-Qura outside Ramadan: isha = maghrib + 90 minutes');
}
{
  const d = cityDate(Date.UTC(2026, 11, 5, 22, 30), 'Asia/Kuwait');
  check(d.y === 2026 && d.mo === 12 && d.d === 6, 'city date uses the city time zone (22:30 UTC is the next day in Kuwait)');
  const london = { lat: 51.5074, lng: -0.1278, tz: 'Europe/London', method: 'MoonsightingCommittee', madhab: 'Shafi' };
  const j = dayTimes(london, 2026, 6, 21);
  check(Object.values(j).every(Number.isFinite), 'high latitude in June gives valid times (London)');
  const c = dayTimes(cairo, 2026, 12, 5);
  console.log('     Cairo 5 Dec 2026:', JSON.stringify(Object.fromEntries(Object.entries(c).map(([k, v]) => [k, fmt(v, cairo.tz)]))));
}
{
  const m = message({ lang: 'ar', next_prayer: 'maghrib', tz: 'Asia/Kuwait', next_at: dayTimes(kuwait, 2026, 12, 5).maghrib, city: 'الكويت' });
  check(m.t === 'حان الآن موعد صلاة المغرب' && m.b.startsWith('الكويت · ') && m.dir === 'rtl', 'Arabic message: ' + m.t + ' / ' + m.b);
  const e = message({ lang: 'en', next_prayer: 'fajr', tz: 'Africa/Cairo', next_at: dayTimes(cairo, 2026, 12, 5).fajr, city: 'Cairo' });
  check(e.t === 'It is time for Fajr prayer' && e.dir === 'ltr', 'English message: ' + e.t + ' / ' + e.b);
  check(cleanCity({ lat: 29, lng: 47, method: 'Evil', tz: 'Asia/Kuwait' }) === null && cleanCity({ lat: 29, lng: 47, method: 'Kuwait', tz: 'Not/AZone' }) === null, 'unknown methods and time zones are refused');
}
process.exit(bad ? 1 : 0);
