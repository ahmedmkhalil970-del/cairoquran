// One helper for the two photo tasks (adding and auditing), so their sessions never clash and never lose work.
// Run it from the root of a clone of the repository, on the branch claude/photos-10k:
//   node .github/photos/tool.mjs claim add|audit             GO if no other session of that task is alive, else BUSY (exit 3)
//   node .github/photos/tool.mjs beat add|audit "text"       "still alive" (edits one comment on issue #4); TAKEN (exit 3) if replaced
//   node .github/photos/tool.mjs end add|audit "text"        releases the task, so the next session can start at once
//   node .github/photos/tool.mjs status                      count, last ideas request and its run, photos not audited yet, next countries
//   node .github/photos/tool.mjs wait add|audit <run id>     waits up to 9 minutes (beating); prints DONE success|failure, or RUNNING: call again
//   node .github/photos/tool.mjs idle audit                  waits up to 9 minutes for photos not audited yet (beating)
//   node .github/photos/tool.mjs run <workflow.yml> <sha>    the run id a pushed commit started
//   node .github/photos/tool.mjs fetch candidates|audit <run id> <dir>   downloads the results; refuses those of another run
//   node .github/photos/tool.mjs apply <ops.json> "message"  applies the changes to the newest branch and pushes ({total} = photo count)
// ops.json (every part optional):
//   add: [{file, w, k, c, by, lic, ar:[name,where,fact], en:[...]}]   file = Commons file name, w = its width (p is worked out here)
//   remove: [p]   edit: [{p, k?, c?, ar?, en?}]   sameK: [k]          sameK = keys allowed twice (two photos of a famous place)
//   seen: [Q ids]   exhausted: [codes]   audited: [p]   auditRequest: [p]
//   lesson: "one line for the next batches" (kept in lessons.txt)
//   ideas: ["XX 18"]  with  after: "<first 7 of the last ideas commit>"  (refused if another session has asked since)
import { execFileSync } from 'node:child_process';
import { createHash, randomBytes } from 'node:crypto';
import { appendFileSync, existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const REPO = 'ahmedmkhalil970-del/cairoquran', BRANCH = 'claude/photos-10k', DIR = '.github/photos/';
const BEAT = { add: 8096718771, audit: 8096718968 }, NAME = { add: 'الإضافة', audit: 'التدقيق' };
const ALIVE = 30 * 60e3;   // a session that has not beaten for 30 minutes is taken as stopped
const sleep = ms => new Promise(r => setTimeout(r, ms));
const sh = (cmd, args, opt = {}) => execFileSync(cmd, args, { encoding: 'utf8', maxBuffer: 1 << 28, stdio: ['ignore', 'pipe', 'pipe'], ...opt });
const git = (...a) => sh('git', a).trim();
const refresh = (...bs) => {   // works in a shallow or single-branch clone too
  if (git('rev-parse', '--is-shallow-repository') === 'true') git('fetch', '-q', '--unshallow', 'origin');
  git('fetch', '-q', 'origin', ...bs.map(b => `+refs/heads/${b}:refs/remotes/origin/${b}`));
};
async function gh(...a) {
  for (let t = 0; ; t++) {
    try { return sh('gh', ['api', ...a]); } catch (e) { if (t >= 3) throw e; await sleep(5000 * (t + 1)); }
  }
}
const die = (msg, code = 1) => { console.log(msg); process.exit(code); };

// ---- heartbeat: one comment per task on issue #4, edited in place
const idFile = role => `/tmp/photo-session-${role}`;
const mine = role => existsSync(idFile(role)) ? readFileSync(idFile(role), 'utf8') : '';
async function pulse(role) {
  if (!BEAT[role]) die('role must be add or audit');
  const c = JSON.parse(await gh(`repos/${REPO}/issues/comments/${BEAT[role]}`));
  const id = (c.body.match(/<!-- session ([0-9a-f]+) -->/) || [])[1] || '';
  return { id, fresh: !!id && Date.now() - Date.parse(c.updated_at) < ALIVE, at: c.updated_at };
}
async function write(role, text, id) {
  const now = new Date(Date.now() + 3 * 3600e3).toISOString().slice(0, 16).replace('T', ' ');
  const body = `**نبض مهمة ${NAME[role]} (مكتبة الصور):** ${text}\n\nآخر تحديث: ${now} بتوقيت الكويت. يتحدث هذا التعليق آليًا، ولا يحتاج إلى أي إجراء.` + (id ? `\n<!-- session ${id} -->` : '');
  await gh('-X', 'PATCH', `repos/${REPO}/issues/comments/${BEAT[role]}`, '-f', `body=${body}`, '--jq', '.id');
}
async function beat(role, text) {
  const p = await pulse(role);
  if (p.fresh && p.id !== mine(role)) die('TAKEN: another session has this task now. Stop here, change nothing more.', 3);
  await write(role, text, mine(role));
}

// ---- the library
const lines = () => readFileSync('data/places.js', 'utf8').split('\n');
const isEntry = l => l.startsWith('{"k":');
const parse = l => JSON.parse(l.replace(/,\s*$/, ''));
function thumbPath(file, w) {
  const n = file.replace(/^File:/, '').trim().replace(/ /g, '_');
  const h = createHash('md5').update(n).digest('hex');
  const e = encodeURIComponent(n).replace(/[!'()*]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
  if (!(w >= 1280)) throw new Error(`width missing or under 1280: ${file}`);
  const last = Buffer.byteLength(n) > 160 ? 'thumbnail.jpg' : e;   // Wikimedia shortens the end of very long names
  return `${h[0]}/${h.slice(0, 2)}/${e}/${w > 1920 ? 1920 : 1280}px-${last}`;
}
const fileOf = p => decodeURIComponent(p.startsWith('http') ? p.split('/').pop() : p.split('/')[2]);   // the photo itself, however its path is written
const codes = f => existsSync(DIR + f) ? readFileSync(DIR + f, 'utf8').split('\n').filter(l => l && !l.startsWith('#')).map(l => l.split(/[\s#]/)[0]) : [];

function change(ops) {
  let ls = lines();
  const countries = new Set([...ls.join('\n').split('window.PLACE_COUNTRIES')[1].matchAll(/^([A-Z]{2}):\{/gm)].map(m => m[1]));
  const start = ls.findIndex(isEntry), end = ls.findIndex((l, i) => i > start && l.startsWith('];'));
  if (start < 0 || end < 0) throw new Error('data/places.js: list not found');
  let list = ls.slice(start, end).filter(l => l.trim()).map(parse);
  const problems = [], byP = new Map(list.map(e => [e.p, e]));
  const texts = (e, id) => {
    for (const L of ['ar', 'en']) if (!Array.isArray(e[L]) || e[L].length !== 3 || e[L].some(t => typeof t !== 'string' || !t.trim())) problems.push(`${id}: "${L}" needs three texts`);
    if (!countries.has(e.c)) problems.push(`${id}: unknown country ${e.c}`);
  };
  for (const d of ops.edit || []) {
    const e = byP.get(d.p);
    if (!e) { console.log('edit skipped, not in the file:', d.p); continue; }
    for (const f of ['k', 'c', 'ar', 'en']) if (d[f]) e[f] = d[f];
    texts(e, e.k);
  }
  const gone = new Set(ops.remove || []);
  for (const p of gone) if (!byP.has(p)) console.log('remove skipped, not in the file:', p);
  list = list.filter(e => !gone.has(e.p));
  const ks = new Set(list.map(e => e.k)), ps = new Set(list.map(e => fileOf(e.p))), same = new Set(ops.sameK || []);
  const refused = new Set(existsSync(DIR + 'audited.txt') ? readFileSync(DIR + 'audited.txt', 'utf8').split('\n').filter(Boolean).map(fileOf) : []);
  for (const a of ops.add || []) {
    let p; try { p = thumbPath(a.file || '', +a.w); } catch (x) { problems.push(`${a.k}: ${x.message}`); continue; }
    if (!a.k || !a.by || !a.lic) problems.push(`${a.k || a.file}: k, by and lic are needed`);
    if (!/^(PD|Public domain|CC0|CC BY(-SA)?)( |$)/i.test(a.lic || '')) problems.push(`${a.k}: licence ${a.lic}`);
    if (ps.has(fileOf(p))) problems.push(`${a.k}: this photo is already in the library`);
    else if (refused.has(fileOf(p))) problems.push(`${a.k}: the auditor has already removed this photo (choose another or leave the place out)`);
    if (ks.has(a.k) && !same.has(a.k)) problems.push(`${a.k}: this place is already in the library (sameK allows a second photo)`);
    const e = { k: a.k, c: a.c, p, by: a.by, lic: /^public domain$/i.test(a.lic) ? 'PD' : a.lic, ar: a.ar, en: a.en };
    texts(e, a.k); ks.add(a.k); ps.add(fileOf(p)); list.push(e);
  }
  if (problems.length) die('NOT APPLIED, fix these first:\n' + problems.join('\n'));
  const out = list.map((e, i) => JSON.stringify(e) + (i < list.length - 1 ? ',' : ''));
  writeFileSync('data/places.js', [...ls.slice(0, start), ...out, ...ls.slice(end)].join('\n'));
  sh('node', ['-e', 'global.window={};eval(require("fs").readFileSync("data/places.js","utf8"));if(!window.PLACES_DATA.length||!window.PLACE_COUNTRIES)process.exit(1)']);
  const append = (f, items) => {
    if (!items?.length) return;
    const had = new Set(existsSync(DIR + f) ? readFileSync(DIR + f, 'utf8').split('\n') : []);
    const add = [...new Set(items)].filter(x => !had.has(x));
    const nl = existsSync(DIR + f) && !readFileSync(DIR + f, 'utf8').endsWith('\n') ? '\n' : '';
    if (add.length) appendFileSync(DIR + f, nl + add.join('\n') + '\n');
  };
  append('seen.txt', ops.seen); append('exhausted.txt', ops.exhausted); append('audited.txt', ops.audited);
  if (ops.lesson) append('lessons.txt', ['- ' + String(ops.lesson).replace(/\s+/g, ' ').trim()]);
  if (ops.ideas?.length) writeFileSync(DIR + 'ideas.txt', ops.ideas.join('\n') + '\n');
  if (ops.auditRequest?.length) writeFileSync(DIR + 'audit.txt', ops.auditRequest.join('\n') + '\n');
  return list.length;
}

const lastIdeas = () => git('log', '-1', '--format=%H', '--grep=^Photo ideas', `origin/${BRANCH}`);
async function apply(file, message) {
  if (!message) die('a commit message is needed');
  const ops = JSON.parse(readFileSync(file, 'utf8'));
  if (ops.ideas && !/^Photo ideas/.test(message)) die('an ideas request needs a message starting with "Photo ideas"');
  for (let t = 0; t < 8; t++) {
    refresh(BRANCH);
    git('checkout', '-q', '-f', '-B', BRANCH, `origin/${BRANCH}`);   // always start from the newest branch, then apply the changes again
    if (ops.ideas && !lastIdeas().startsWith(ops.after || '-')) die('TAKEN: another session has already asked for the next batch.', 3);
    const total = change(ops);
    git('add', 'data/places.js', DIR);
    if (!git('status', '--porcelain', '--untracked-files=no')) die('nothing to change');
    git('-c', 'user.name=Claude', '-c', 'user.email=noreply@anthropic.com', 'commit', '-qm', message.replace('{total}', total));
    try { git('push', '-q', 'origin', `HEAD:refs/heads/${BRANCH}`); console.log('PUSHED', git('rev-parse', 'HEAD'), 'total', total); return; }
    catch (e) { console.log('push refused, trying again on the newest branch'); await sleep(3000 * (t + 1)); }
  }
  die('push failed eight times');
}

// ---- the next countries: the ones asked longest ago, mostly rich ones and the Muslim world
const RICH = ('TR IR ID MA DZ PK EG SA MY UZ US CA RU AU CN JP IN DE FR IT ES GB CH AT NO SE FI PL CZ RO GR PT BR AR CL PE MX CO ZA KE TZ ET NZ IS ' +
  'IQ SY JO LB PS OM YE AE TN LY SD BD KZ KG TJ TM AZ GE AM AL BA BG HR RS UA VN TH PH NP LK KR TW MN IE NL BE DK HU SK SI NG SN ML').split(' ');
function nextCountries() {
  const last = new Map();
  git('log', '-60', '--format=%h', `origin/${BRANCH}`, '--', DIR + 'ideas.txt').split('\n').filter(Boolean).forEach((h, i) => {
    for (const l of sh('git', ['show', `${h}:${DIR}ideas.txt`]).split('\n')) { const c = l.split(' ')[0]; if (/^[A-Z]{2}$/.test(c) && !last.has(c)) last.set(c, i); }
  });
  const all = [...lines().join('\n').split('window.PLACE_COUNTRIES')[1].matchAll(/^([A-Z]{2}):\{/gm)].map(m => m[1]);
  const out = new Set(codes('exhausted.txt'));
  const pick = (list, n) => list.filter(c => all.includes(c) && !out.has(c) && (last.get(c) ?? 99) > 1)
    .map((c, i) => [c, last.get(c) ?? 99, i]).sort((a, b) => b[1] - a[1] || a[2] - b[2]).slice(0, n).map(x => x[0]);
  const a = pick(RICH, 12);
  return [...a.map(c => c + ' 24'), ...pick(all.filter(c => !RICH.includes(c)), 15 - a.length).map(c => c + ' 10')];
}

async function runOf(workflow, sha) {
  for (let t = 0; t < 6; t++) {
    const r = JSON.parse(await gh(`repos/${REPO}/actions/workflows/${workflow}/runs?branch=${encodeURIComponent(BRANCH)}&per_page=20`)).workflow_runs.find(x => x.head_sha.startsWith(sha));
    if (r) return r;
    await sleep(5000);
  }
}
function pending() {
  refresh(BRANCH, 'main');
  git('checkout', '-q', '-f', '-B', BRANCH, `origin/${BRANCH}`);
  const list = lines().filter(isEntry).map(parse);
  const old = new Set([...sh('git', ['show', 'origin/main:data/places.js']).matchAll(/"p":"([^"]+)"/g)].map(m => m[1]));
  const done = new Set(readFileSync(DIR + 'audited.txt', 'utf8').split('\n'));
  const todo = list.filter(e => !old.has(e.p) && !done.has(e.p)).map(e => e.p);
  writeFileSync('/tmp/not-audited.json', JSON.stringify(todo));
  return { list, todo };
}
async function idle(role) {
  await beat(role, 'راجعت كل الصور، وتنتظر صورًا جديدة.');
  for (let t = 0; t < 17; t++) {
    const { list, todo } = pending();
    if (todo.length) return console.log('NEW', todo.length, 'total', list.length);
    await sleep(30e3);
  }
  console.log('NOTHING NEW: call idle again');
}
async function status() {
  const { list, todo } = pending();
  const sha = lastIdeas(), run = await runOf('photo-ideas.yml', sha);
  console.log(JSON.stringify({ total: list.length, approved: list.length - todo.length, goalReached: list.length - todo.length >= 10000, countries: new Set(list.map(e => e.c)).size,
    ideas: { commit: sha.slice(0, 7), message: git('log', '-1', '--format=%s', sha).slice(0, 90), run: run?.id, status: run?.status, conclusion: run?.conclusion },
    notAudited: todo.length, notAuditedList: '/tmp/not-audited.json', nextIdeas: nextCountries() }, null, 1));
}
async function wait(role, id) {
  await beat(role, `تنتظر الجمع الآلي (التشغيل ${id}).`);
  for (let t = 0; t < 17; t++) {
    const r = JSON.parse(await gh(`repos/${REPO}/actions/runs/${id}`));
    if (r.status === 'completed') return console.log('DONE', r.conclusion);
    await sleep(30e3);
  }
  console.log('RUNNING: call wait again');
}
async function fetchResults(kind, run, dir) {
  const tag = { candidates: 'photo-candidates', audit: 'photo-audit' }[kind] || die('candidates or audit');
  const rel = JSON.parse(await gh(`repos/${REPO}/releases/tags/${tag}`));
  if (!rel.body.includes(String(run))) die(`the release holds another run: ${rel.body.slice(0, 160)}`);
  mkdirSync(dir, { recursive: true });
  for (let page = 1; ; page++) {
    const as = JSON.parse(await gh(`repos/${REPO}/releases/${rel.id}/assets?per_page=100&page=${page}`));
    for (const a of as) {
      const name = a.name.replace(/[^\w.-]/g, '_');
      for (let t = 0; ; t++) {
        const buf = execFileSync('gh', ['api', '-H', 'Accept: application/octet-stream', `repos/${REPO}/releases/assets/${a.id}`], { maxBuffer: 1 << 28 });
        if (buf.length === a.size) { writeFileSync(`${dir}/${name}`, buf); break; }
        if (t >= 3) die(`download incomplete: ${name}`);
        await sleep(3000);
      }
      console.log(name, a.size);
    }
    if (as.length < 100) break;
  }
}

const [cmd, ...a] = process.argv.slice(2);
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  if (cmd === 'claim') {
    const p = await pulse(a[0]);
    if (p.fresh && p.id !== mine(a[0])) die(`BUSY: a session of this task was alive at ${p.at}. End now, change nothing.`, 3);
    if (!mine(a[0])) writeFileSync(idFile(a[0]), randomBytes(4).toString('hex'));
    await write(a[0], 'بدأت جلسة جديدة.', mine(a[0]));
    await sleep(4000);
    if ((await pulse(a[0])).id !== mine(a[0])) die('BUSY: another session started at the same moment. End now, change nothing.', 3);
    console.log('GO');
  } else if (cmd === 'beat') { await beat(a[0], a[1] || 'تعمل.'); console.log('OK'); }
  else if (cmd === 'end') { await beat(a[0], a[1] || 'انتهت.'); await write(a[0], a[1] || 'انتهت.', ''); console.log('OK'); }
  else if (cmd === 'status') await status();
  else if (cmd === 'idle') await idle(a[0]);
  else if (cmd === 'wait') await wait(a[0], a[1]);
  else if (cmd === 'run') { const r = await runOf(a[0], a[1]); console.log(r ? r.id : 'none'); }
  else if (cmd === 'fetch') await fetchResults(a[0], a[1], a[2]);
  else if (cmd === 'apply') await apply(a[0], a[1]);
  else die('commands: claim, beat, end, status, idle, wait, run, fetch, apply');
}
export { thumbPath, change, nextCountries };
