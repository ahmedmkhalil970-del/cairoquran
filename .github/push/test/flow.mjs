// End-to-end test against a local `wrangler dev --test-scheduled` (TEST_PUSH_ORIGIN=http://localhost:8932):
// subscribe -> welcome alert arrives and decrypts; make the alert due -> the cron sends it; a 410 removes the phone.
import http from 'node:http';
import nodeCrypto from 'node:crypto';
import { execFileSync } from 'node:child_process';
import ece from 'http_ece';

const W = 'http://127.0.0.1:8787';
const CFG = process.argv[2], PERSIST = process.argv[3];
let bad = 0;
const check = (ok, m) => { if (!ok) bad++; console.log((ok ? 'PASS ' : 'FAIL ') + m); };
const b64u = b => Buffer.from(b).toString('base64url');

const ua = nodeCrypto.createECDH('prime256v1'); ua.generateKeys();
const auth = nodeCrypto.randomBytes(16);
const got = []; let reply = 201;
const srv = http.createServer((q, r) => { const c = []; q.on('data', x => c.push(x)); q.on('end', () => {
  try { got.push(JSON.parse(ece.decrypt(Buffer.concat(c), { version: 'aes128gcm', privateKey: ua, authSecret: auth }).toString())); } catch (e) { got.push({ error: e.message }); }
  r.writeHead(reply); r.end(); }); });
await new Promise(ok => srv.listen(8932, ok));
const sql = s => { const o = execFileSync('npx', ['wrangler', 'd1', 'execute', 'cairoquran-push', '--local', '--config', CFG, '--persist-to', PERSIST, '--json', '--command', s], { encoding: 'utf8' }); return o.slice(o.indexOf('[')); };
const wait = ms => new Promise(r => setTimeout(r, ms));

const sub = { endpoint: 'http://localhost:8932/push/' + nodeCrypto.randomBytes(6).toString('hex'), keys: { p256dh: b64u(ua.getPublicKey()), auth: b64u(auth) } };
const city = { lat: 29.3759, lng: 47.9774, method: 'Kuwait', madhab: 'Shafi', tz: 'Asia/Kuwait', name: 'الكويت' };
const post = (p, body) => fetch(W + p, { method: 'POST', headers: { 'Content-Type': 'application/json', Origin: 'http://localhost:8803' }, body: JSON.stringify(body) });

sql('DELETE FROM subs');
const v = await (await fetch(W + '/vapid')).json();
check(typeof v.key === 'string' && Buffer.from(v.key, 'base64url').length === 65, 'GET /vapid returns a 65-byte public key');
const v2 = await (await fetch(W + '/vapid')).json();
check(v2.key === v.key, 'the VAPID key stays the same');

let r = await post('/subscribe', { sub, prayers: ['fajr', 'maghrib', 'isha'], city, lang: 'ar' });
let j = await r.json();
check(r.status === 200 && j.next && ['fajr', 'maghrib', 'isha'].includes(j.next.prayer), 'subscribe returns the next chosen prayer: ' + JSON.stringify(j.next));
check(r.headers.get('access-control-allow-origin') === 'http://localhost:8803', 'CORS allows the site origin');
await wait(500);
check(got.length === 1 && got[0].t === 'تم تفعيل تنبيهات الصلاة', 'welcome alert arrives and decrypts: ' + JSON.stringify(got[0]));

r = await post('/subscribe', { sub, prayers: ['fajr'], city, lang: 'ar' });
j = await r.json();
await wait(300);
check(j.next.prayer === 'fajr' && got.length === 1, 'changing the prayers updates the row and sends no second welcome');

const bad1 = await post('/subscribe', { sub: { ...sub, endpoint: 'https://evil.example.com/x' }, prayers: ['fajr'], city, lang: 'ar' });
check(bad1.status === 400, 'a push address outside the known push services is refused');

// Make the alert due one minute ago and run the cron.
sql("UPDATE subs SET next_at = " + (Date.now() - 60000) + ", next_prayer = 'maghrib'");
await fetch(W + '/__scheduled?cron=*+*+*+*+*');
await wait(1500);
check(got.length === 2 && got[1].t === 'حان الآن موعد صلاة المغرب' && got[1].tag === 'prayer-maghrib', 'cron sends the due alert: ' + JSON.stringify(got[1]));
const row = JSON.parse(sql('SELECT next_at, next_prayer FROM subs'))[0].results[0];
check(row.next_prayer === 'fajr' && row.next_at > Date.now(), 'the next alert is scheduled after sending: ' + row.next_prayer + ' at ' + new Date(row.next_at).toISOString());

// An alert 20 minutes late is skipped but rescheduled.
sql('UPDATE subs SET next_at = ' + (Date.now() - 20 * 60000));
await fetch(W + '/__scheduled?cron=*+*+*+*+*'); await wait(1000);
const row2 = JSON.parse(sql('SELECT next_at FROM subs'))[0].results[0];
check(got.length === 2 && row2.next_at > Date.now(), 'a stale alert is not sent, and the phone gets its next time');

// A 410 from the push service removes the phone.
reply = 410;
sql('UPDATE subs SET next_at = ' + (Date.now() - 30000));
await fetch(W + '/__scheduled?cron=*+*+*+*+*'); await wait(1500);
const n = JSON.parse(sql('SELECT COUNT(*) AS n FROM subs'))[0].results[0].n;
check(got.length === 3 && n === 0, 'a phone the push service reports gone (410) is deleted');

// Unsubscribe.
reply = 201;
await post('/subscribe', { sub, prayers: ['isha'], city, lang: 'en' }); await wait(300);
check(got[got.length - 1].t === 'Prayer alerts are on', 'English welcome alert');
await post('/unsubscribe', { endpoint: sub.endpoint });
check(JSON.parse(sql('SELECT COUNT(*) AS n FROM subs'))[0].results[0].n === 0, 'unsubscribe deletes the phone');
srv.close();
process.exit(bad ? 1 : 0);
