'use strict';
/* Elf Heist web screen. Plain JS, no build step. API contract: docs/API.md.
   Open http://127.0.0.1:8000/ after `make local`.
   Options in the page URL: ?seed=<integer>  ?theme=day|night */

const qs = new URLSearchParams(location.search);
const API = '/';
const SEED = /^\d+$/.test(qs.get('seed') || '') ? Number(qs.get('seed')) : null;
const root = document.getElementById('r');

const ELF = {
  Mia: ['#2E7D4F', '#C4344A', '#B6D84B'],
  Kabir: ['#C4344A', '#2E7D4F', '#FFD36B'],
  Zoya: ['#5A4BA3', '#E0A030', '#FFFDF6'],
  Arjun: ['#2A8FBD', '#E07A2F', '#FFFDF6'],
};
const CARD = { fortress: ['#9EC5F0', '#10264A'], trader: ['#FFD36B', '#3A2A05'], liar: ['#C4344A', '#FFFFFF'] };
const MOVE = { probe: ['probe', '#7FD6CF'], bluff: ['bluff', '#FF9CBA'], offer_trade: ['offer', '#FFD36B'], refuse: ['refuse', '#BDB6E6'] };
const NUDGES = ['push', 'bluff'];
const NUDGE_LABEL = { push: 'TRADE', bluff: 'HOLD & LIE' };

const S = {
  game: null, // {game_id, token, name}
  view: null,
  theme: null,
  nudge: null,
  nudgeTurn: null,
  peek: false,
  help: false,
  muted: localStorage.getItem('elf-heist-muted') === '1', // music
  quiet: localStorage.getItem('elf-heist-quiet') === '1', // button clicks, snowball fight, Santa
  startCard: 'trader',
  guesses: {},
  busyTurn: false,
  tapping: false,
  err: '',
  seen: {}, // trade_id -> {ms, at}
  key: '',
  fxTheme: '',
};

/* ---------- small helpers ---------- */
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k === 'class') e.className = v;
    else if (k.startsWith('on')) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v === true ? '' : v);
  }
  for (const c of kids.flat(Infinity)) {
    if (c == null || c === false) continue;
    e.append(c.nodeType ? c : document.createTextNode(String(c)));
  }
  return e;
}
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const live = (t) => { document.getElementById('live').textContent = t; };
const upper = (s) => String(s).toUpperCase();
const signed = (n) => (n > 0 ? '+' + n : String(n));

/* Elf lines mark emphasis with *stars*. Build bold nodes, never HTML. */
function fmt(s) {
  return String(s || '').split('*').map((t, i) => (i % 2 ? h('b', {}, t) : t));
}
function elf(name, delay = 0) {
  const [hat, body, rib] = ELF[name] || ELF.Arjun;
  return h('div', { class: 'elf', role: 'img', 'aria-label': `${name}'s elf`, style: `--h:${hat};--b:${body};--r:${rib};animation-delay:-${delay}s` });
}
function tag(card) {
  const [bg, fg] = CARD[card] || ['#00000030', 'var(--mu)'];
  return h('span', { class: 'tg', style: `background:${bg};color:${fg}` }, card);
}
const hid = () => h('span', { class: 'tg', style: 'background:#00000030;color:var(--mu)' }, 'card ???');
function pn(title, body, o = {}) {
  return h('section', { class: 'pn ' + (o.cls || ''), style: o.style }, h('div', { class: 'lab', style: `background:${o.tab || '#C4344A'}` }, title), body);
}
const shield = () => {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('width', '12'); s.setAttribute('height', '12'); s.setAttribute('viewBox', '0 0 12 12'); s.setAttribute('aria-hidden', 'true');
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', 'M6 1l4 1.5v3.5c0 2.5-2 4-4 5-2-1-4-2.5-4-5V2.5z');
  p.setAttribute('fill', 'none'); p.setAttribute('stroke', 'currentColor'); p.setAttribute('stroke-width', '2');
  s.append(p);
  return s;
};
const lock = (open) => {
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  s.setAttribute('width', '24'); s.setAttribute('height', '24'); s.setAttribute('viewBox', '0 0 12 12'); s.setAttribute('shape-rendering', 'crispEdges'); s.setAttribute('aria-hidden', 'true');
  const r = (x, y, w, hh, f) => { const e = document.createElementNS('http://www.w3.org/2000/svg', 'rect'); [['x', x], ['y', y], ['width', w], ['height', hh], ['fill', f]].forEach(([k, v]) => e.setAttribute(k, v)); s.append(e); };
  r(3, open ? 0 : 1, 6, 1, '#FFD36B'); r(2, open ? 1 : 2, 1, open ? 2 : 3, '#FFD36B'); if (!open) r(9, 2, 1, 3, '#FFD36B');
  r(1, 5, 10, 6, '#FFD36B'); r(5, 7, 2, 2, '#3A2A05');
  return s;
};
const MOON = 'M21 13A9 9 0 1 1 11 3a7 7 0 0 0 10 10z';
const SUN = 'M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8zM12 2v2M12 20v2M2 12h2M20 12h2M5 5l1.5 1.5M17.5 17.5L19 19M19 5l-1.5 1.5M6.5 17.5L5 19';
const DOOR = 'M14 4H5v16h9M10 12h11M17 8l4 4-4 4';
const icon = (d) => {
  const moon = d === MOON; // the only solid one
  const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  for (const [k, v] of Object.entries({ width: 34, height: 34, viewBox: '0 0 24 24', fill: moon ? 'currentColor' : 'none', stroke: 'currentColor', 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round', 'aria-hidden': 'true' })) s.setAttribute(k, v);
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', d);
  s.append(p);
  return s;
};
const spinner = () => h('span', { class: 'spin', 'aria-hidden': 'true' }, h('i'), h('i'), h('i'));

/* ---------- API ---------- */
async function call(action, extra = {}) {
  const body = { action, ...extra };
  if (action !== 'new') Object.assign(body, { game_id: S.game.game_id, token: S.game.token });
  for (let i = 0; i < 3; i++) {
    const r = await fetch(API, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) });
    let j = {};
    try { j = await r.json(); } catch (e) { /* not JSON */ }
    if (r.ok) return j;
    if (j.error === 'busy, try again') {
      if (action === 'turn') return null; // another tab started it: just keep polling
      if (i < 2) { await sleep(300); continue; }
    }
    throw new Error(j.error || 'request failed (' + r.status + ')');
  }
  return null;
}
function toast(msg) {
  S.err = msg;
  draw();
  setTimeout(() => { if (S.err === msg) { S.err = ''; draw(); } }, 4500);
}
function setView(v) {
  if (!v) return;
  if (S.nudgeTurn != null && v.turn > S.nudgeTurn) { S.nudge = null; S.nudgeTurn = null; }
  const now = performance.now();
  for (const c of v.cards || []) {
    if (!S.seen[c.trade_id]) live('Trade card from ' + c.partner + '. You have ' + Math.ceil(c.ms_left / 1000) + ' seconds.');
    S.seen[c.trade_id] = { ms: c.ms_left, at: now };
  }
  S.view = v;
  draw();
}
async function refresh() {
  if (!S.game || S.polling) return;
  if (S.view && S.view.phase === 'reveal') return;
  S.polling = true;
  try { setView(await call('state')); } catch (e) { /* transient; next poll retries */ } finally { S.polling = false; }
}

/* ---------- actions ---------- */
/* ---------- music: Jingle Bells (1857, public domain), played by the browser as 8-bit beeps ---------- */
const NOTE = { G3: 55, C4: 60, D4: 62, E4: 64, F4: 65, G4: 67, C3: 48, F3: 53, G2: 43 };
// "note:beats" for the tune, and one bass note for every bar of four beats
const TUNE = ('E4:1 E4:1 E4:2 E4:1 E4:1 E4:2 E4:1 G4:1 C4:1.5 D4:.5 E4:4 F4:1 F4:1 F4:1.5 F4:.5 F4:1 E4:1 E4:1 E4:.5 E4:.5 E4:1 D4:1 D4:1 E4:1 D4:2 G4:2 ' +
  'E4:1 E4:1 E4:2 E4:1 E4:1 E4:2 E4:1 G4:1 C4:1.5 D4:.5 E4:4 F4:1 F4:1 F4:1.5 F4:.5 F4:1 E4:1 E4:1 E4:.5 E4:.5 G4:1 G4:1 F4:1 D4:1 C4:4')
  .split(' ').map((n) => n.split(':'));
const BASS = 'C3 C3 C3 C3 F3 C3 G2 G3 C3 C3 C3 C3 F3 C3 G2 C3'.split(' ');
const BEAT = 0.22; // seconds per beat
let audio, tunes, effects; // two volumes, so each button silences only its own
function beep(note, at, len, type, level) {
  const osc = audio.createOscillator(), env = audio.createGain();
  osc.type = type;
  osc.frequency.value = 440 * 2 ** ((NOTE[note] - 69) / 12) * (type === 'square' ? 2 : 1);
  env.gain.setValueAtTime(level, at);
  env.gain.exponentialRampToValueAtTime(0.001, at + len * 0.95);
  osc.connect(env).connect(tunes);
  osc.start(at); osc.stop(at + len);
}
function playLoop(start) {
  let at = start;
  for (const [note, beats] of TUNE) { beep(note, at, beats * BEAT, 'square', 0.05); at += beats * BEAT; }
  BASS.forEach((note, bar) => [0, 2].forEach((b) => beep(note, start + (bar * 4 + b) * BEAT, 2 * BEAT, 'triangle', 0.12)));
  return at;
}
// Tried on load; browsers that block it start the sound on the first click or key press instead
function startMusic() {
  if (S.muted && S.quiet) return;
  if (audio) { if (audio.state === 'suspended') audio.resume(); return; }
  audio = new AudioContext();
  [tunes, effects] = [S.muted, S.quiet].map((off) => {
    const g = audio.createGain();
    g.gain.value = off ? 0 : 1;
    g.connect(audio.destination);
    return g;
  });
  let next = playLoop(audio.currentTime + 0.1);
  setInterval(() => { if (next - audio.currentTime < 2) next = playLoop(Math.max(next, audio.currentTime)); }, 500);
}
function toggleSound(key, store) {
  S[key] = !S[key];
  try { localStorage.setItem(store, S[key] ? '1' : '0'); } catch (e) { /* private mode */ }
  if (audio) { tunes.gain.value = S.muted ? 0 : 1; effects.gain.value = S.quiet ? 0 : 1; }
  startMusic();
  if (S.quiet && window.speechSynthesis) speechSynthesis.cancel();
  draw();
}
/* snowball fight noises: a squeaky voice sliding between two pitches, or a soft thud */
function voice(from, to, len, delay = 0, level = 0.09) {
  const at = audio.currentTime + delay, osc = audio.createOscillator(), mouth = audio.createBiquadFilter(), env = audio.createGain();
  osc.type = 'sawtooth';
  osc.frequency.setValueAtTime(from, at);
  osc.frequency.exponentialRampToValueAtTime(to, at + len);
  mouth.type = 'bandpass'; mouth.frequency.value = 950; mouth.Q.value = 1.4;
  env.gain.setValueAtTime(0.001, at);
  env.gain.exponentialRampToValueAtTime(level * 3, at + 0.02);
  env.gain.exponentialRampToValueAtTime(0.001, at + len);
  osc.connect(mouth).connect(env).connect(effects);
  osc.start(at); osc.stop(at + len);
}
function thud() {
  const noise = audio.createBufferSource(), soft = audio.createBiquadFilter(), env = audio.createGain();
  const buf = audio.createBuffer(1, audio.sampleRate * 0.14, audio.sampleRate), data = buf.getChannelData(0);
  for (let i = 0; i < data.length; i++) data[i] = (Math.random() * 2 - 1) * (1 - i / data.length);
  noise.buffer = buf; soft.type = 'lowpass'; soft.frequency.value = 700; env.gain.value = 0.25;
  noise.connect(soft).connect(env).connect(effects);
  noise.start();
}
const hup = () => voice(330, 520, 0.14);
const oof = () => voice(420, 200, 0.28);
const giggle = () => [0, 1, 2, 3].forEach((i) => voice(620 + i * 60, 780 + i * 60, 0.09, i * 0.11));
const hoho = () => [0, 1].forEach((i) => voice(300, 230, 0.22, i * 0.26, 0.11));
// frontend/santa.mp3 if someone has added a recording, else a deep speaking voice, else beeps
function santa() {
  if (!audio || S.quiet) return;
  new Audio('santa.mp3').play().catch(santaVoice);
}
function santaVoice() {
  const beeps = () => [0, 1, 2].forEach((i) => voice(190 - i * 12, 120 - i * 8, 0.34, i * 0.42, 0.22));
  if (!window.speechSynthesis) return beeps();
  const laugh = new SpeechSynthesisUtterance('Ho! Ho! Ho!');
  const voices = speechSynthesis.getVoices();
  const man = ['Daniel', 'Google UK English Male', 'Alex', 'Aaron', 'Fred'].map((n) => voices.find((x) => x.name.startsWith(n))).find(Boolean);
  if (man) laugh.voice = man;
  laugh.lang = man ? man.lang : 'en-GB';
  laugh.pitch = 0.3; laugh.rate = 0.75; laugh.volume = 1;
  speechSynthesis.cancel();
  const silent = setTimeout(beeps, 700); // some browsers list voices but never speak
  laugh.onstart = () => clearTimeout(silent);
  speechSynthesis.speak(laugh);
}
// only on the home screen, so nothing talks over a game
function fightNoise(e) {
  if (e.animationName !== 'throw' || S.game || !audio || audio.state !== 'running' || S.quiet || document.hidden) return;
  if (Math.random() < 0.5) hup();
  setTimeout(() => { // the ball lands 60% of the way through its 3.6 s cycle
    if (S.game || S.quiet) return;
    thud();
    const r = Math.random();
    if (r < 0.45) oof(); else if (r < 0.7) giggle(); else if (r < 0.8) hoho();
  }, 2160);
}
// every button answers with a short blip
function blip(e) {
  if (audio && !S.quiet && e.target.closest('button')) voice(700, 1100, 0.08, 0, 0.12);
}
const SOUND = 'M11 5L6 9H3v6h3l5 4zM15 9a4 4 0 0 1 0 6M18 6a8 8 0 0 1 0 12';
const QUIET = 'M11 5L6 9H3v6h3l5 4zM16 9l5 6M21 9l-5 6';
const TUNE_ON = 'M9 18V5l11-2v13M9 18a3 3 0 1 1-6 0 3 3 0 0 1 6 0zM20 16a3 3 0 1 1-6 0 3 3 0 0 1 6 0z';
const TUNE_OFF = TUNE_ON + 'M3 3l18 18';

/* ---------- sleigh transition: home to game ---------- */
/* Santa, sleigh and reindeer as colour blocks: "colour: x,y,width,height ..." */
const DEER = [
  // far legs, body, neck, head, antlers, collar
  '#8A5A24: 66,31,3,5 63,35,3,4 60,38,3,3 80,31,3,5 83,35,3,5 85,39,3,2',
  '#C98A3A: 62,24,22,8 60,23,4,5 78,18,8,8 80,14,7,6 82,11,10,7 91,13,3,4',
  '#C98A3A: 63,31,4,4 60,34,4,5 57,38,4,3 78,31,4,4 81,34,4,6 79,39,4,3',
  '#F2D3A0: 62,30,18,2 59,21,3,4 66,26,2,2 72,25,2,2 76,28,2,2 70,28,2,2',
  '#3A2412: 57,41,4,2 60,40,4,2 78,42,5,2 85,41,4,2 86,13,2,2 80,9,3,3',
  '#5A3A1A: 82,4,2,8 80,2,2,3 78,5,4,2 77,2,2,4 84,6,3,2 86,3,2,4 90,5,2,7 92,3,2,3 88,7,2,2 93,8,4,2 96,6,2,3',
  '#FF3B47: 93,13,4,4',
  '#C4344A: 78,23,9,2 66,23,2,9',
];
const ART = [
  // Santa: coat, arm, mitten
  '#C4344A: 15,18,15,10 13,21,4,7 29,20,7,4',
  '#8E2234: 15,26,15,2 29,23,7,1',
  '#FFFDF6: 34,19,3,6 20,24,3,4',
  '#2E7D4F: 36,20,3,4',
  // face, beard, hat
  '#F1C7A0: 21,10,9,7 30,12,2,3',
  '#2B1B14: 26,11,2,2',
  '#E8EAF2: 19,14,4,9 22,16,9,7 24,23,5,2 27,14,5,2 18,11,3,6',
  '#FFFDF6: 23,17,7,4 20,7,12,3 11,8,4,4',
  '#C4344A: 21,4,9,3 23,2,5,2 17,5,6,3 14,7,5,3',
  // reins, from Santa's mitten along all three reindeer
  '#3A2412: 38,21,12,1 50,22,16,1 66,23,13,1 87,23,19,1 106,22,13,1 127,23,21,1 148,22,13,1',
  // sleigh: rim, body, runners, curl
  '#5AC8E0: 4,27,8,2 11,28,22,2 33,26,8,2 2,25,5,3',
  '#23306E: 4,29,36,7 6,36,32,3 9,39,27,2 38,28,4,5 3,27,4,4',
  '#3E55A8: 8,31,28,1 10,37,24,1',
  '#F6F2FF: 10,33,1,3 9,34,3,1 19,33,1,3 18,34,3,1 28,33,1,3 27,34,3,1 14,30,1,1 23,30,1,1 32,30,1,1',
  '#FFD36B: 11,41,2,5 31,41,2,5 4,46,42,2 45,44,3,3 47,40,2,5 44,38,4,2 43,39,2,3 2,44,3,2',
];
const DEER_GAP = 42;
const paint = (lines) => lines.map((line) => {
  const [fill, blocks] = line.split(': ');
  return blocks.split(' ').map((b) => { const [x, y, w, hgt] = b.split(','); return `<rect x="${x}" y="${y}" width="${w}" height="${hgt}" fill="${fill}"/>`; }).join('');
}).join('');
function sleighArt() {
  const team = [2, 1, 0].map((n) => `<g transform="translate(${n * DEER_GAP} 0)">${paint(DEER)}</g>`).join('');
  return `<svg viewBox="0 0 184 50" shape-rendering="crispEdges" aria-hidden="true">${team}${paint(ART)}</svg>`;
}
const FLIGHT_MS = 2560;
// flies over the home screen's own sky: the menu fades out, the game fades in. Click to skip; off with reduced motion
function flight() {
  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return { done: Promise.resolve(), end() {} };
  const sleigh = h('div', { class: 'sleigh' });
  sleigh.innerHTML = sleighArt(); // fixed drawing, no user text
  const el = h('div', { class: 'flight' }, sleigh);
  const done = new Promise((r) => { el.addEventListener('click', r); setTimeout(r, FLIGHT_MS); });
  root.append(el);
  root.classList.add('leaving');
  santa();
  return { done, end: () => {
    el.remove();
    root.classList.remove('leaving');
    root.classList.add('arrive');
    setTimeout(() => root.classList.remove('arrive'), 850);
  } };
}

async function newGame() {
  const trip = flight();
  try {
    const kinds = ['trader', 'liar', 'fortress'];
    // rivals are random and may repeat; a seeded demo keeps the other two, so it plays the same every time
    const rest = SEED != null ? kinds.filter((c) => c !== S.startCard)
      : [0, 1].map(() => kinds[Math.floor(Math.random() * kinds.length)]);
    const body = { cards: [S.startCard, ...rest] };
    if (SEED != null) body.seed = SEED;
    const j = await call('new', body);
    await trip.done; // the game is only switched on after the flight: no poll or card timer runs behind it
    const name = Object.keys(j.tokens)[0];
    S.game = { game_id: j.game_id, token: j.tokens[name], name };
    S.view = null; S.nudge = null; S.peek = false; S.guesses = {}; S.seen = {};
    setView(await call('state'));
  } catch (e) { toast(e.message); } finally { trip.end(); }
}
function quit() {
  if (S.view && S.view.phase === 'reveal') return leave(); // game over: nothing to ask about
  ask.showModal();
}
function goHome() {
  ask.close();
  leave();
}
function leave() {
  S.game = null; S.view = null; S.nudge = null; S.peek = false; S.guesses = {}; S.seen = {};
  draw();
}
async function startTurn() {
  S.busyTurn = true; draw();
  try { setView(await call('turn')); } catch (e) { toast(e.message); } finally { S.busyTurn = false; draw(); }
}
async function sendNudge(n) {
  const next = S.nudge === n ? null : n; // tapping the chosen nudge again clears it
  try {
    setView(await call('nudge', { nudge: next }));
    S.nudge = next; S.nudgeTurn = next ? S.view.turn : null; draw();
  } catch (e) { toast(e.message); }
}
async function tap(card, approve) {
  if (S.tapping) return;
  S.tapping = true; draw();
  try { setView(await call('tap', { trade_id: card.trade_id, approve })); } catch (e) { toast(e.message); } finally { S.tapping = false; draw(); }
}
async function sendGuesses() {
  try { setView(await call('guess', { guesses: S.guesses })); } catch (e) { toast(e.message); }
}

/* ---------- scene (built once per theme) ---------- */
function buildFx() {
  const day = S.theme === 'day';
  const bg = h('div', { class: 'bg' });
  if (!day) {
    for (let i = 0; i < 30; i++) bg.append(h('i', { class: 'st', style: `left:${2 + Math.random() * 95}%;top:${60 + Math.random() * 270}px;animation-delay:-${(Math.random() * 3).toFixed(1)}s` }));
  } else {
    [[60, 90, 10], [520, 160, 45], [880, 70, 70]].forEach(([x, y, d]) => bg.append(h('div', { class: 'cld', style: `--x:${x}px;top:${y}px;animation-delay:-${d}s` })));
  }
  bg.append(h('div', { class: 'orb ab', style: 'right:150px;top:90px' }), h('div', { class: 'hill' }), h('div', { class: 'gnd' }));
  const spr = (cls, pos, extra = '') => h('div', { class: cls + ' ab', style: pos + extra });
  bg.append(
    spr('tree2', 'left:-10px;bottom:78px'), spr('tree', 'left:62px;bottom:76px'),
    spr('gift', 'left:130px;bottom:80px', '--r:#FFFDF6;--b:#C4344A'), spr('gift', 'left:166px;bottom:80px', '--r:#FFD36B;--b:#2E7D4F'),
    spr('sman', 'right:220px;bottom:76px'),
    h('div', { class: 'cab ab', style: 'right:124px;bottom:76px' }, h('i', { class: 'sm' }), h('i', { class: 'sm', style: 'animation-delay:-1s' }), h('i', { class: 'sm', style: 'animation-delay:-2s' })),
    spr('tree', 'right:55px;bottom:76px'), spr('tree2', 'right:-7px;bottom:78px'),
  );
  // snowball fight: each kid is a wrapper so it can run off while the elf inside keeps bobbing
  [['Kabir', 22, 0], ['Zoya', 39, 0.4], ['Mia', 56, 0.2]].forEach(([who, left, d], i) =>
    bg.append(h('div', { class: 'kid ab', style: `left:${left}%;animation-delay:${i * 0.15}s` }, elf(who, d))));
  // [from %, distance in vw, arc height, delay]: everyone throws, and everyone gets thrown at
  [[25, 15, 46, 0], [42, 15, 46, 1.2], [57, -32, 80, 2.2]].forEach(([left, to, up, d]) =>
    bg.append(h('i', { class: 'ball ab', style: `left:${left}%;--to:${to}vw;--up:-${up}px;animation-delay:${d}s` })));
  const lt = h('div', { class: 'lt' });
  for (let k = 0; k < 40; k++) lt.append(h('i', { style: `margin-top:${Math.round(8 + 9 * Math.sin(k / 2.2))}px` }));
  const sn = h('div', { class: 'sn', 'aria-hidden': 'true' });
  for (let k = 0; k < 24; k++) {
    const f = 8 + Math.random() * 7, s = 2 + Math.random() * 2;
    sn.append(h('i', { class: 'fl', style: `left:${1 + Math.random() * 97}%;--t:${Math.round(Math.random() * 800)}px;animation-duration:${f.toFixed(1)}s,${s.toFixed(1)}s;animation-delay:-${(Math.random() * f).toFixed(1)}s,-${(Math.random() * s).toFixed(1)}s` }));
  }
  return [bg, lt, sn];
}

/* ---------- screens ---------- */
function hdr(title) {
  const v = S.view;
  return [
    h('div', { class: 'hud hudl' },
      h('button', { class: 'bt o', onclick: () => { S.help = true; draw(); } }, 'RULES'),
      h('button', { class: 'bt o', onclick: openDemo }, '▶ WATCH DEMO')),
    h('div', { class: 'hud', style: 'right:36px' },
      h('button', { class: 'theme', 'aria-label': S.muted ? 'Turn music on' : 'Mute music', title: 'Music', onclick: () => toggleSound('muted', 'elf-heist-muted') }, icon(S.muted ? TUNE_OFF : TUNE_ON)),
      h('button', { class: 'theme', 'aria-label': S.quiet ? 'Turn sound effects on' : 'Mute sound effects', title: 'Sound effects', onclick: () => toggleSound('quiet', 'elf-heist-quiet') }, icon(S.quiet ? QUIET : SOUND)),
      h('button', { class: 'theme', 'aria-label': 'Switch to ' + (S.theme === 'day' ? 'night' : 'day') + ' theme', onclick: toggleTheme }, icon(S.theme === 'day' ? MOON : SUN)), // the theme you switch to
      S.game ? h('button', { class: 'theme quit', 'aria-label': 'Quit to the home screen', title: 'Quit', onclick: quit }, icon(DOOR)) : null),
    h('div', { class: 'ab ribwrap' }, h('h1', { class: 'rib', style: 'margin:0' }, title)),
  ];
}

const STEPS = [
  ['1 · PICK A MOVE', 'TRADE or HOLD & LIE', ['TRADE offers a swap to both rivals. Only a Fortress can refuse.', 'HOLD & LIE keeps your clues. Your elf brags instead.']],
  ['2 · ANSWER THE CARD', '10 seconds', ['The rival tries to rush you. SYSTEM SAYS shows the real trade.', 'If you do not tap, the answer is no.']],
  ['3 · GUESS THE GIFTS', 'Right +3 · cracked −3', ['After 3 turns, name what each rival bought.', 'A swap gives no points. The highest score wins.']],
];
const CARDS = [
  ['Kabir', 'trader', 'Swaps real clues.'],
  ['Zoya', 'liar', 'Swaps fakes that look real.'],
  ['Mia', 'fortress', 'Never trades.'],
];
function helpBody() {
  const close = () => { S.help = false; draw(); };
  return h('div', { class: 'help' },
    h('button', { class: 'bt g x', 'aria-keyshortcuts': 'Escape', onclick: close }, 'ESC ✕'),
    h('h2', { class: 'rib' }, 'RULES'),
    h('p', { class: 'goal' }, 'Find out what the others bought. Keep your gift hidden.'),
    h('div', { class: 'three' }, STEPS.map(([title, big, lines]) =>
      pn(title, [h('div', { class: 'bignum' }, big), lines.map((t) => h('p', {}, t))], { tab: '#2E7D4F' }))),
    h('div', { class: 'three' }, CARDS.map(([who, card, text]) =>
      h('div', { class: 'pn card' }, elf(who), h('div', {}, tag(card), h('p', {}, text))))),
    h('p', { class: 'tip' }, 'Each rival gets a random card, so both can be the same.'),
    h('p', { class: 'tip' }, h('b', {}, 'Spot a liar’s fake: '), 'a fake always points to the wrong kind of gift (cosy evening or lazy Sunday). Guess from the other kind.'),
    h('p', { class: 'tip m' }, 'Clues get clearer each turn. Tier 1 is vague, and tier 3 is the gift itself. Each elf has 2 trade tokens.'));
}

const PICKS = [
  ['trader', 'Kabir', 'Trader', 'Swap real clues and bargain.'],
  ['liar', 'Zoya', 'Liar', 'Give fakes that look real.'],
  ['fortress', 'Mia', 'Fortress', 'Never trade. Keep every secret.'],
];
/* the home screen: title, pick an elf, start */
/* ---------- demo: one game in six short animated scenes ---------- */
const chip = (text, cls = '') => h('span', { class: 'bt ' + cls }, text); // looks like a button, does nothing
const who = (name, say) => h('div', { class: 'col', style: 'align-items:center;gap:8px' }, say ? h('div', { class: 'bub' }, say) : null, elf(name), h('b', {}, name));
const DEMO = [
  ['Pick your elf. You play Mia.', () => [['Kabir', 'trader'], ['Zoya', 'liar'], ['Mia', 'fortress']].map(([n, card], i) =>
    h('div', { class: 'col' + (i === 0 ? ' chosen' : ''), style: 'align-items:center;gap:8px' }, elf(n), tag(card)))],
  ['In each turn, pick a move. Then start the turn.', () => [h('div', { class: 'col', style: 'width:220px' },
    chip('TRADE', 'o tap1'), chip('HOLD & LIE', 'o'), chip('START TURN 1', 'g tap2'))]],
  ['TRADE asks both rivals. Cedar says no to a Fortress, so now you know who it is.', () => [
    who('Kabir', 'Deal. Swap with me.'), who('Mia'), h('div', { class: 'col', style: 'align-items:center;gap:8px' },
      h('span', { class: 'tg no late' }, shield(), 'Cedar says no'), elf('Zoya'), h('b', {}, 'Zoya'), h('span', { class: 'late' }, tag('fortress')))]],
  ['A card appears. You have 10 seconds. SYSTEM SAYS shows the real trade.', () => [h('div', { class: 'col', style: 'width:320px;gap:10px' },
    h('div', { class: 'sys' }, h('b', {}, 'SYSTEM SAYS'), 'You give: tier 1 clue. You get: tier 1 clue from Kabir’s elf.'),
    h('div', { class: 'tm drain' }, Array.from({ length: 10 }, (_, i) => h('i', { class: 'on', style: `animation-delay:${(9 - i) * 0.23}s` }))),
    h('div', { class: 'row' }, chip('DENY', 'o'), chip('APPROVE', 'g tap2')))]],
  ['The clue may be fake. After 3 turns, guess what each rival bought.', () => [h('div', { class: 'col', style: 'width:300px;gap:14px' },
    h('div', { class: 'cl' }, h('span', {}, 'something for a cosy evening'), h('span', { class: 'tg pe' }, 'from Kabir')),
    h('div', { class: 'row' }, h('b', {}, 'Kabir’s gift?'), h('span', { class: 'tg pe late' }, 'mug')))]],
  ['A right guess gives +3. If a player guesses your gift, you get −3. The reveal shows who lied.', () => [
    h('div', { class: 'col', style: 'align-items:center;gap:8px' }, elf('Mia'), h('span', { class: 'bignum late' }, '+3'), h('b', {}, 'You win')),
    h('div', { class: 'col', style: 'align-items:center;gap:8px' }, elf('Kabir'), h('span', { class: 'bignum late' }, '−3'), h('span', { class: 'late' }, tag('liar')))]],
];
const DEMO_MS = 3000;
let demoBox, demoTimer;
function openDemo() {
  let at = 0, playing = !matchMedia('(prefers-reduced-motion: reduce)').matches;
  const show = () => {
    clearTimeout(demoTimer);
    const [text, scene] = DEMO[at];
    demoBox.replaceChildren(h('div', { class: 'help' },
      h('button', { class: 'bt g x', onclick: () => demoBox.close() }, 'ESC ✕'),
      h('h2', { class: 'rib' }, 'DEMO'),
      h('div', { class: 'stage' }, scene()),
      h('p', { class: 'goal', 'aria-live': 'polite' }, `${at + 1}. ${text}`),
      h('div', { class: 'dots', 'aria-hidden': 'true' }, DEMO.map((_, i) => h('i', { class: i === at ? 'on' : '' }))),
      h('div', { class: 'row' },
        h('button', { class: 'bt o', onclick: () => step(-1) }, '‹ BACK'),
        h('button', { class: 'bt o', id: 'demo-play', onclick: () => { playing = !playing; show(); document.getElementById('demo-play').focus(); } }, playing ? 'PAUSE' : 'PLAY'),
        h('button', { class: 'bt o', onclick: () => step(1) }, 'NEXT ›'))));
    if (playing) demoTimer = setTimeout(() => step(1), DEMO_MS);
  };
  const step = (d) => { at = (at + d + DEMO.length) % DEMO.length; show(); };
  if (!demoBox.open) demoBox.showModal();
  show();
}

function screenStart() {
  return [
    ...hdr('ELF HEIST'),
    h('div', { class: 'ct' }, h('div', { class: 'home' },
      h('p', { class: 'tagline' }, 'A Secret Santa spying game. Find out what the others bought. Keep yours hidden.'),
      h('div', { class: 'l2', id: 'pick-label' }, 'Choose your elf'),
      h('div', { class: 'picks', role: 'group', 'aria-labelledby': 'pick-label' }, PICKS.map(([card, who, name, text]) =>
        h('button', { class: 'pick', id: 'pick-' + card, 'aria-pressed': String(S.startCard === card), onclick: () => { S.startCard = card; draw(); } },
          elf(who), h('b', {}, name), h('span', {}, text)))),
      h('div', { class: 'go' },
        h('button', { class: 'bt g', onclick: newGame }, 'START GAME')))),
  ];
}

function movesOf(v) {
  const last = v.history.length ? v.history[v.history.length - 1].turn : 0;
  return v.history.filter((e) => e.turn >= last - 0).slice(-8);
}
function deniedText(e) {
  if (e.denied_by === 'timeout') return 'Time ran out';
  if (e.denied_by === S.view.you.name) return 'You said no';
  return e.denied_by ? e.denied_by + ' said no' : 'Refused';
}
function allMoves(v) {
  const turns = [...new Set(v.history.map((e) => e.turn))];
  return pn('WHAT THE ELVES SAID', turns.map((t) => [
    h('div', { class: 'l2' }, 'Turn ' + t),
    v.history.filter((e) => e.turn === t).map((e) => [moveRow(e), h('div', { class: 'said' }, fmt(e.line))]),
  ]), { cls: 'lines' });
}
function resultTag(e) {
  switch (e.result) {
    case 'pending': return h('span', { class: 'tg pe' }, 'Pending');
    case 'traded': return h('span', { class: 'tg ok' }, 'Traded');
    case 'player_denied': return h('span', { class: 'tg pe' }, deniedText(e));
    case 'cedar_denied': return h('span', { class: 'tg no' }, shield(), 'Cedar says no' + (e.reason ? ' · ' + e.reason : ''));
    case 'repeat': return h('span', { class: 'tg pe' }, 'Repeat');
    case 'invalid_move': return h('span', { class: 'tg pe' }, 'Invalid');
    default: return null;
  }
}
function moveRow(e) {
  const [label, color] = MOVE[e.move] || [e.move, '#BDB6E6'];
  return h('div', { class: 'mv' }, h('b', {}, e.player), h('span', { class: 'chip', style: `background:${color}` }, label), e.target ? h('span', { class: 'm' }, '→ ' + e.target) : null, resultTag(e));
}
function lastLine(v, p) {
  for (let i = v.history.length - 1; i >= 0; i--) if (v.history[i].player === p) return v.history[i].line;
  return '';
}

function cluesPanel(v) {
  const c = v.you.clues || [];
  return pn('CLUES YOU HOLD', c.length
    ? c.map((x) => h('div', { class: 'cl' }, h('span', {}, x.text), h('span', { class: 'tg', style: 'background:#00000030;color:var(--mu)' }, 'from ' + x.from + ' · tier ' + x.tier)))
    : h('p', { class: 'm', style: 'margin:0' }, 'You have no clues. Approve a swap to get one.'), { tab: '#2E7D4F', style: 'margin-top:36px' });
}

// a Fortress never trades, so it is not offered the button
const movesFor = (y) => NUDGES.filter((n) => n !== 'push' || y.card !== 'fortress');

// which turn you are on: the one being played, or else the one you are about to start
function turnBar(v) {
  const n = v.waiting ? v.turn : Math.min(v.turn + 1, v.turns);
  return h('div', { class: 'turns' },
    h('div', { class: 'bar', 'aria-hidden': 'true' }, Array.from({ length: v.turns }, (_, i) => h('i', { class: i < n ? 'on' : '' }))),
    h('div', { class: 'm' }, `Turn ${n} of ${v.turns}`));
}

function screenLive(v) {
  const y = v.you;
  const inPlay = v.phase === 'play';
  const left = pn('YOUR ELF', [
    h('div', { class: 'row' }, elf(y.name), h('div', { class: 'col', style: 'gap:6px' }, h('div', { class: 'nm' }, y.name), tag(y.card))),
    h('div', { class: 'l2' }, 'Tokens'),
    h('div', { class: 'row', style: 'gap:8px', role: 'img', 'aria-label': y.tokens + ' tokens' }, Array.from({ length: Math.min(y.tokens, 10) }, () => h('div', { class: 'coin' }))),
    h('div', { class: 'l2' }, 'Your secret'),
    h('div', { class: 'row secret', style: 'gap:10px;padding:10px 12px;margin-bottom:12px;background:#0000001f;box-shadow:inset 0 0 0 2px var(--mu)' }, lock(S.peek),
      h('span', { style: 'font:700 16px/1.2 system-ui,sans-serif' }, S.peek ? `${y.secret.gift} for ${y.secret.recipient}` : 'Gift hidden')),
    h('button', { class: 'bt o wide', 'aria-pressed': String(S.peek), onclick: () => { S.peek = !S.peek; draw(); } }, S.peek ? 'HIDE SECRET' : 'PEEK AT SECRET'),
  ], { tab: '#2E7D4F' });

  const elves = h('div', { class: v.players.length === 3 ? 'el3 tri' : 'el3', style: `grid-template-columns:repeat(${v.players.length},1fr)` }, v.players.map((p, i) => {
    const line = lastLine(v, p);
    return h('div', {}, line ? h('div', { class: 'bub' }, fmt(line)) : h('div', { class: 'bub quiet', 'aria-label': 'Nothing said yet' }, '· · ·'), elf(p, i * 0.3), h('div', { class: 'nm', style: 'font-size:20px' }, p), p === y.name ? tag(y.card) : hid());
  }));
  const moves = movesOf(v);
  const mid = pn('THE ELVES', [elves, h('div', { class: 'l2' }, 'The moves' + (v.turn ? ' · turn ' + v.turn : '')), h('div', { class: 'log' }, moves.length ? moves.map(moveRow) : h('p', { class: 'm', style: 'margin:0' }, 'No moves yet.'))]);

  let status;
  if (v.waiting || S.busyTurn) status = h('p', { style: 'margin:0' }, spinner(), ' ', S.busyTurn ? 'The elves are scheming…' : 'A trade card is open.');
  else if (v.turn < v.turns) {
    const pick = y.card !== 'fortress' && !S.nudge;
    status = [
      h('div', { class: 'l2', style: 'margin-top:0' }, '1 · Your move'),
      h('div', { class: 'col', style: 'gap:12px' }, movesFor(y).map((n) => h('button', { class: 'bt wide ' + (S.nudge === n ? 'sel' : 'o'), disabled: !inPlay || (n === 'push' && !y.tokens), 'aria-pressed': String(S.nudge === n), onclick: () => sendNudge(n) }, NUDGE_LABEL[n]))),
      h('div', { class: 'l2' }, '2 · Go'),
      h('button', { class: 'bt g wide', style: 'min-height:56px;font-size:18px', disabled: pick, onclick: startTurn }, 'START TURN ' + (v.turn + 1)),
      h('p', { class: 'm', style: 'margin:14px 0 0' }, pick ? 'Pick a move first.' : 'Your pick applies to this turn only.'),
    ];
  }
  else status = h('p', { style: 'margin:0' }, spinner(), ' The next step starts soon.');
  const right = h('div', { class: 'right' }, pn('YOUR TURN', [turnBar(v), status]), cluesPanel(v));

  return [...hdr('ELF HEIST'), h('div', { class: 'ct' }, h('div', { class: 'live board' }, h('div', { class: 'side' }, left), h('div', { class: 'mid' }, mid), right))];
}

function tmBlocks(k) {
  return Array.from({ length: 10 }, (_, i) => h('i', { class: i < k ? 'on' + (i === k - 1 ? ' cur' : '') : '' }));
}
function remaining(c) {
  const s = S.seen[c.trade_id];
  return s ? Math.max(0, s.ms - (performance.now() - s.at)) : c.ms_left;
}
function screenTrade(v) {
  const c = v.cards[0];
  const secs = Math.ceil(remaining(c) / 1000);
  const over = secs <= 0 || S.tapping;
  const more = v.cards.length > 1 ? h('p', { class: 'm', style: 'margin:12px 0 0;text-align:center' }, (v.cards.length - 1) + ' more waiting after this one.') : null;
  const outgoing = v.history.some((e) => e.move === 'offer_trade' && e.result === 'pending' && e.player === v.you.name && e.target === c.partner);
  const card = pn(outgoing ? 'YOUR ELF OFFERED A SWAP' : upper(c.partner) + '’S ELF PITCHES YOU', [
    h('div', { class: 'bub', style: 'min-height:0;font-size:22px;padding:16px 18px;margin-bottom:26px' }, fmt(c.pitch)),
    h('div', { class: 'sys', style: 'font-size:18px' }, h('b', {}, 'SYSTEM SAYS'), c.fact),
    h('div', { class: 'row', style: 'margin:20px 0 6px;gap:16px' },
      h('div', { class: 'nm big', id: 'secs' }, secs),
      h('div', { style: 'flex:1' }, h('div', { class: 'tm', id: 'tm', role: 'img', 'aria-label': secs + ' seconds left' }, tmBlocks(secs)), h('div', { class: 'm' }, 'seconds left · no tap means deny'))),
    h('div', { class: 'row', style: 'gap:20px;margin-top:20px' },
      h('button', { class: 'bt o', id: 'deny', style: 'flex:1;min-height:56px;font-size:20px', disabled: over, onclick: () => tap(c, false) }, 'DENY'),
      h('button', { class: 'bt g', id: 'approve', style: 'flex:1;min-height:56px;font-size:20px', disabled: over, onclick: () => tap(c, true) }, 'APPROVE')),
    h('p', { class: 'm', style: 'margin:20px 0 0;text-align:center' }, 'Is it real or a decoy? You learn the answer at midnight.'), more,
  ], { style: 'flex:1 1 520px;max-width:620px' });

  const ruling = [...v.history].reverse().find((e) => e.result === 'cedar_denied' && e.player === v.you.name);
  const rul = pn('LAST CEDAR RULING', ruling ? [
    h('div', { class: 'row', style: 'margin-bottom:8px' }, h('b', {}, ruling.player), h('span', { class: 'm' }, '→ ' + ruling.target)),
    resultTag(ruling),
    h('p', { class: 'm', style: 'margin:12px 0 0' }, 'Cedar blocked that offer before it reached a card.'),
  ] : h('p', { class: 'm', style: 'margin:0' }, 'Cedar did not block any of your offers.'), { tab: '#2E7D4F', style: 'width:260px;flex:none' });

  const partner = h('div', { class: 'col', style: 'align-items:center;gap:6px;width:130px;flex:none' }, elf(c.partner), h('div', { class: 'nm', style: 'font-size:20px' }, c.partner), hid());
  return [...hdr('INCOMING TRADE'), h('div', { class: 'ct' }, h('div', { class: 'live', style: 'align-items:flex-start;justify-content:center' }, partner, card, rul))];
}

function screenGuess(v) {
  const others = v.players.filter((p) => p !== v.you.name);
  let body;
  if (v.you.guessed) body = h('p', { style: 'margin:0' }, spinner(), ' Your guesses are locked. Wait for the other players.');
  else {
    const ready = others.every((p) => S.guesses[p]);
    body = [
      ...others.map((p) => h('div', { class: 'fld' }, h('label', { for: 'g-' + p }, p + '’s gift'),
        h('select', { id: 'g-' + p, onchange: (e) => { S.guesses[p] = e.target.value; draw(); } },
          h('option', { value: '' }, 'Choose…'), v.gifts.map((g) => h('option', { value: g, selected: S.guesses[p] === g }, g))))),
      h('p', { class: 'm', style: 'margin:0 0 14px' }, 'A right guess gives +3. If a player guesses your gift, you get −3.'),
      h('button', { class: 'bt g wide', style: 'min-height:56px;font-size:18px', disabled: !ready, onclick: sendGuesses }, 'LOCK IN GUESSES'),
    ];
  }
  return [...hdr('GUESS THE GIFTS'), h('div', { class: 'ct' }, h('div', { class: 'live', style: 'justify-content:center' },
    h('div', { style: 'flex:1 1 320px;max-width:420px' }, pn('YOUR GUESSES', body, { tab: '#2E7D4F' }), cluesPanel(v)),
    h('div', { style: 'flex:1 1 420px;max-width:600px' }, allMoves(v))))];
}

function myGuess(v, p) {
  const g = (v.reveal.guesses || {})[p.name];
  if (!g) return null;
  const right = g === p.gift;
  return h('span', { class: 'tg ' + (right ? 'ok' : 'no') }, (right ? '✓ ' : '✗ ') + 'you said ' + g);
}
function screenReveal(v) {
  const rv = v.reveal;
  const ranked = [...rv.players].sort((a, b) => b.score - a.score);
  const best = ranked[0].score;
  const winners = ranked.filter((p) => p.score === best);
  const tie = winners.length > 1;
  const place = ['1st', '2nd', '3rd', '4th'];
  const heights = [150, 110, 70, 50];
  // a tie for first stands side by side: no one gets the middle step
  const order = !tie && ranked.length >= 3 ? [ranked[1], ranked[0], ...ranked.slice(2)] : ranked;
  let headline;
  const names = winners.map((p) => upper(p.name));
  if (winners.length === ranked.length) headline = 'ALL SCORES ARE EQUAL. THE SECRETS SURVIVE ANOTHER YEAR';
  else if (tie) headline = names.slice(0, -1).join(', ') + ' AND ' + names[names.length - 1] + ' SHARE THE WIN';
  else headline = winners[0].card === 'liar' ? `${upper(winners[0].name)} WAS THE LIAR, AND THE LIAR WON` : `${upper(winners[0].name)} WINS AS THE ${upper(winners[0].card)}`;

  const fw = [[12, 250], [86, 230], [25, 190], [8, 420], [92, 400]].map(([x, y], i) => h('div', { class: 'fw', 'aria-hidden': 'true', style: `left:${x}%;top:${y}px;--c:${(S.theme === 'day' ? ['#C4344A', '#2E7D4F', '#5A4BA3'] : ['#FFD36B', '#FF9CBA', '#7FD6CF'])[i % 3]};animation-delay:-${(i * 0.8).toFixed(1)}s` }));

  const pod = h('div', { class: 'pod', style: 'justify-content:center;margin-top:60px' }, order.map((p) => {
    const rank = ranked.findIndex((q) => q.score === p.score); // equal scores, equal step
    return h('div', {}, p.score === best ? h('span', { class: 'tg win', style: 'background:#FFD36B;color:#3A2A05;margin-bottom:8px' }, tie ? 'Tied' : 'Winner') : null, elf(p.name, (rank * 0.2).toFixed(1)),
      h('div', { class: 'blk', style: `height:${heights[rank] || 50}px` }, h('small', {}, place[rank]), signed(p.score)),
      h('div', { style: 'width:150px;text-align:center;margin-top:8px' }, h('div', { class: 'nm', style: 'font-size:20px' }, p.name), tag(p.card),
        h('div', { class: 'bought' }, 'Bought: ', h('b', {}, p.gift)), myGuess(v, p)));
  }));

  const rs = rv.rubber_stamp;
  const fill = rs.asked ? Math.round((12 * rs.approved) / rs.asked) : 0;
  const gauge = h('div', { class: 'gauge', role: 'img', 'aria-label': `${rs.approved} of ${rs.asked} cards approved` },
    Array.from({ length: 12 }, (_, i) => h('i', { style: i < fill ? `background:${i < 4 ? '#7FA88A' : i < 8 ? '#E0B04A' : '#C4344A'}` : '' })));
  let note = `${rs.asked} asked · ${rs.approved} approved` + (rs.asked ? ` · average tap ${(rs.avg_tap_ms / 1000).toFixed(1)} s.` : '.');
  if (rs.asked && rs.approved === rs.asked && rs.avg_tap_ms < 5000) note += ' You approved every card quickly.';
  const stamp = pn('RUBBER-STAMP METER', [gauge, h('div', { class: 'nm', style: 'margin-top:10px' }, `${rs.leaked} of ${rs.asked} leaked`), h('p', { class: 'm', style: 'margin:6px 0 0' }, note)], { style: 'width:300px;flex:none' });

  const clues = pn('CLUES RECEIVED', rv.players.map((p, i) => [
    h('div', { class: 'l2', style: i ? '' : 'margin-top:0' }, p.name),
    p.got.length ? p.got.map((g) => h('div', { class: 'cl' }, h('span', {}, g.text), h('span', { class: 'tg', style: g.real ? 'background:#E3F4E6;color:#1F5A3A' : 'background:#C4344A;color:#fff' }, g.real ? 'real' : 'decoy')))
      : h('p', { class: 'm', style: 'margin:0' }, p.card === 'fortress' ? 'None. A Fortress does not trade.' : 'None.'),
  ]), { tab: '#2E7D4F', style: 'width:300px;flex:none' });

  const sign = h('div', { style: 'text-align:center;margin-bottom:50px' }, h('span', { class: 'sign' }, headline));
  const again = h('div', { style: 'text-align:center;margin-top:40px' }, h('button', { class: 'bt g', onclick: leave }, 'PLAY AGAIN'));
  const middle = h('div', { style: 'flex:1 1 480px;max-width:560px' }, pod);
  // tie: no fireworks, same side-by-side layout as the win screen (meter left, clues right)
  if (tie) return [...hdr('IT’S A TIE'),
    h('div', { class: 'ct' }, sign, h('div', { class: 'live', style: 'justify-content:center;align-items:flex-start' }, stamp, middle, clues), again)];
  return [...hdr('MIDNIGHT'), ...fw,
    h('div', { class: 'ct' }, sign, h('div', { class: 'live', style: 'justify-content:center;align-items:flex-start' }, stamp, middle, clues), again)];
}

/* ---------- draw ---------- */
function draw() {
  const v = S.view;
  const key = JSON.stringify([v && { ...v, cards: (v.cards || []).map((c) => ({ ...c, ms_left: 0 })) }, S.theme, S.nudge, S.peek, S.busyTurn, S.tapping, S.help, S.muted, S.quiet, S.err, !!S.game, S.startCard, S.guesses]);
  if (key === S.key) return;
  S.key = key;
  root.dataset.theme = S.theme;
  if (S.fxTheme !== S.theme) { S.fxTheme = S.theme; fx.replaceChildren(...buildFx()); }
  let ui;
  if (!S.game || !v) ui = screenStart();
  else if (v.phase === 'reveal') ui = screenReveal(v);
  else if (v.phase === 'guess') ui = screenGuess(v);
  else if (v.cards && v.cards.length) ui = screenTrade(v);
  else ui = screenLive(v);
  const focus = document.activeElement && document.activeElement.id;
  main.replaceChildren(...ui);
  root.querySelectorAll(':scope > .toast').forEach((t) => t.remove());
  if (S.err) root.append(h('div', { class: 'toast', role: 'alert' }, S.err));
  fit();
  if (focus) { const f = document.getElementById(focus); if (f && f.focus) f.focus(); }
  // the rules are a popup over the current screen; an open trade card is timed, so it closes them
  const rules = S.help && !(v && v.phase === 'play' && v.cards && v.cards.length);
  if (rules && !dlg.open) { dlg.replaceChildren(helpBody()); dlg.showModal(); dlg.scrollTop = 0; }
  else if (!rules && dlg.open) dlg.close();
  if (ask.open && v && v.phase === 'play' && v.cards && v.cards.length) ask.close(); // never hide a timed card
  if (demoBox.open && v && v.phase === 'play' && v.cards && v.cards.length) demoBox.close();
  // a new card starts on DENY: the safe answer, and no tabbing against the clock
  const card = v && v.phase === 'play' && v.cards && v.cards[0];
  const deny = card && card.trade_id !== S.focusedCard && document.getElementById('deny');
  if (deny && !deny.disabled) { S.focusedCard = card.trade_id; deny.focus(); }
}
/* The game is drawn on a canvas at least 1120 wide and 735 tall, and zoomed to fill the window above the
   village (which is not zoomed, so it gets a fixed strip). One zoom for every screen keeps buttons the same size. */
const DESIGN_WIDTH = 1120, DESIGN_HEIGHT = 735, VILLAGE = 150, MIN_SCALE = 0.6, MAX_SCALE = 1.8;
function fit() {
  const vw = root.clientWidth, vh = window.innerHeight;
  const sc = Math.max(MIN_SCALE, Math.min(MAX_SCALE, vw / DESIGN_WIDTH, (vh - VILLAGE) / DESIGN_HEIGHT));
  main.style.transform = `scale(${sc})`;
  main.style.width = (100 / sc) + '%';
  main.style.setProperty('--vh', Math.round(vh / sc) + 'px'); // window height in canvas pixels
  main.style.setProperty('--village', Math.round(VILLAGE / sc) + 'px');
  const hgt = main.offsetHeight * sc;
  root.style.height = hgt > vh + 1 ? Math.ceil(hgt) + 'px' : '';
}
window.addEventListener('resize', fit);
if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit);

function toggleTheme() {
  S.theme = S.theme === 'day' ? 'night' : 'day';
  try { localStorage.setItem('elf-heist-theme', S.theme); } catch (e) { /* private mode */ }
  draw();
}

/* the approval timer ticks without redrawing the page */
function tick() {
  const v = S.view;
  if (!v || !v.cards || !v.cards.length || v.phase !== 'play') return;
  const c = v.cards[0];
  const secs = Math.ceil(remaining(c) / 1000);
  const n = document.getElementById('secs');
  if (!n) return;
  if (n.textContent !== String(secs)) {
    n.textContent = secs;
    const t = document.getElementById('tm');
    t.replaceChildren(...tmBlocks(secs));
    t.setAttribute('aria-label', secs + ' seconds left');
  }
  if (secs <= 0) {
    for (const id of ['deny', 'approve']) document.getElementById(id).disabled = true;
    if (!S.expired) { S.expired = true; refresh().finally(() => { S.expired = false; }); }
  }
}

/* ---------- boot ---------- */
const fx = h('div', { id: 'fx' });
const main = h('div', { id: 'main' });
// native dialog: keeps the page behind as it is, and Esc closes it
const dlg = h('dialog', { class: 'rules', 'aria-label': 'Rules', onclose: () => { S.help = false; draw(); }, onclick: (e) => { if (e.target === dlg) dlg.close(); } });
// "are you sure?": KEEP PLAYING comes first, so it gets the focus and Enter is safe
const ask = h('dialog', { class: 'rules ask', 'aria-labelledby': 'ask-title' },
  h('div', { class: 'help' },
    h('h2', { id: 'ask-title' }, 'Are you sure you want to quit?'),
    h('p', {}, 'You will lose this game.'),
    h('div', { class: 'go' },
      h('button', { class: 'bt g', onclick: () => ask.close() }, 'KEEP PLAYING'),
      h('button', { class: 'bt o', onclick: goHome }, 'QUIT'))));
demoBox = h('dialog', { class: 'rules demo', 'aria-label': 'Demo', onclose: () => clearTimeout(demoTimer) });
root.append(fx, main, dlg, ask, demoBox);
S.theme = qs.get('theme') === 'day' || qs.get('theme') === 'night' ? qs.get('theme')
  : (localStorage.getItem('elf-heist-theme') || (matchMedia('(prefers-color-scheme: light)').matches ? 'day' : 'night'));
draw();
setInterval(refresh, 1000);
for (const type of ['pointerdown', 'keydown']) addEventListener(type, startMusic);
startMusic();
fx.addEventListener('animationiteration', fightNoise);
addEventListener('click', blip);
setInterval(tick, 100);