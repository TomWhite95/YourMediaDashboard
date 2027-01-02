// The show: what it finds in a library, and that every line it can say comes out right. Nothing is drawn here.
import assert from 'node:assert/strict';
import { facts, write, periods, KIND } from '../dashboard/static/show/story.js';
import { rnd, KINDS, SCENES } from '../dashboard/static/show/scenes.js';
import '../dashboard/static/show/scenes-more.js';

const pick = (a, n) => a[Math.floor(rnd(n) * a.length)], T = ['games', 'books', 'movies', 'shows'], two = n => String(n).padStart(2, '0');
function library(seed, n) {
  return [...Array(n)].map((_, i) => { const k = seed * 131 + i * 7, t = pick(T, k), m = 1 + Math.floor(rnd(k + 1) * 12), d = 1 + Math.floor(rnd(k + 2) * 28), rough = rnd(k + 3); const date = rough < .06 ? '2024' : rough < .12 ? `2024-${two(m)}` : `2024-${two(m)}-${two(d)}`;
    return { id: seed * 1000 + i, t, title: `${pick(['Paper', 'Iron', 'Salt', 'Amber', 'Low'], k + 4)} ${pick(['Harbour', 'Comets', 'Ledger', 'Moon', 'Street'], k + 5)}`, by: rnd(k + 6) < .8 ? pick(['A. Lunt', 'Northlight', 'P. Grieve'], k + 7) : '', genre: rnd(k + 8) < .8 ? pick(['Horror', 'Racing', 'Fantasy, Comedy', 'Crime', 'History', 'Puzzle'], k + 9) : '', series: rnd(k + 10) < .3 ? pick(['Lantern Row', 'The Salt Road'], k + 11) : '', len: rnd(k + 12) < .2 ? 0 : t === 'books' ? 320 : Math.round(rnd(k + 13) * 400) / 10, unit: t === 'books' ? 'pages' : 'hours', rating: rnd(k + 14) < .3 ? 0 : Math.ceil(rnd(k + 15) * 10) / 2, year: rnd(k + 16) < .2 ? 0 : 1960 + Math.floor(rnd(k + 17) * 64), start: rnd(k + 18) < .3 ? '' : rnd(k + 19) < .2 ? '2023-02-01' : date.length === 10 ? date : '', date: rnd(k + 20) < .1 ? '' : date, done: true, stopped: '', quote: rnd(k + 21) < .2 ? 'A door is only as good as its hinges.' : '', cover: '' }; }).map(i => i.date ? i : { ...i, done: false, stopped: '2024-06-01' });
}
const kinds = new Set(), ach = [...Array(40)].map((_, i) => ({ at: `2024-${two(1 + i % 12)}-11T0${i % 7}:${two(i)}:00.000Z`, title: `Deed ${i}`, pts: 5 + i, game: pick(['Iron Comets', 'Salt Moon'], i) }));
for (let s = 1; s < 260; s++) for (const period of ['2024', '2024-05']) {
  const L = library(s, 1 + Math.floor(rnd(s) * 70)), F = facts(L, s % 2 ? ach : [], period, s % 3 ? '2025-02-02' : '2024-06-15'), S = write(F, { said: {}, short: s % 4 === 0, quotes: s % 5 === 0, seed: s });
  const words = S.flatMap(x => [x.title, ...x.beats]).join('\n'); assert.ok(!/undefined|NaN|null|\[object|  |\bInfinity/.test(words), words);
  assert.equal(S[0].scene, 'parade'); assert.ok(S.at(-1).last); for (const x of S) { assert.ok(SCENES[x.scene], x.scene); x.kind && kinds.add(x.kind); }
  for (let i = 1; i < S.length; i++) if (KIND[S[i].kind]) assert.notEqual(S[i].kind + S[i].title, S[i - 1].kind + S[i - 1].title);
  const scenes = S.filter(x => KIND[x.kind]).map(x => x.scene); assert.equal(new Set(scenes).size, scenes.length, 'a scene came twice: ' + scenes);
  if (F.partial) assert.match(words, /so far/);
}
assert.deepEqual(Object.keys(KIND).filter(k => !kinds.has(k) && k !== 'own'), [], 'some stories were never told');
// It doesn't say the same thing in the same way until it has used them all.
{ const said = {}, seen = new Set(), L = library(3, 60), F = facts(L, [], '2024', '2025-02-02'); for (let n = 0; n < KIND.judge.say.length; n++) { const x = write(F, { said, seed: n + 1 }).find(x => x.kind === 'judge'); if (x) { assert.ok(!seen.has(x.title), x.title); seen.add(x.title); } } }
// Somebody's own library counts too, and an empty month is no show at all.
KINDS.types = [...T, 'own-1']; KINDS.noun['own-1'] = ['board game', 'board games']; { const L = [1, 2, 3].map(i => ({ id: i, t: 'own-1', title: 'Game ' + i, by: '', genre: '', series: '', len: 0, unit: 'plays', rating: 0, year: 0, start: '', date: `2024-03-0${i}`, done: true, stopped: '', quote: '', cover: '' })); const S = write(facts(L, [], '2024', '2025-01-01')); assert.match(S.flatMap(x => x.beats).join(' '), /3 board games/); assert.deepEqual(periods(L, '2025-01-01'), [{ y: '2024', n: 3, months: [{ m: '2024-03', n: 3 }] }]); }
console.log('The show tells its stories right.');
