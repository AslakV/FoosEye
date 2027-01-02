import {feed, painter} from './feed.js'
import {isLoading, loadingBox, marks, pointer, sel} from './picture.js'

const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)]
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]))
const pc = v => v == null ? '-' : Math.round(v) + '%', dash = (v, u = '') => v == null || v === '' ? '-' : v + u
const clock = t => {t = Math.max(0, Math.floor(t)); const h = Math.floor(t / 3600), m = Math.floor(t % 3600 / 60), s = String(t % 60).padStart(2, '0'); return h ? `${h}:${String(m).padStart(2, '0')}:${s}` : `${m}:${s}`}
const SPOT = ['near post', 'near half', 'centre', 'far half', 'far post'], HIT = ['straight', 'squared', 'spray', 'brush', 'chip', 'side']
let S = {state: 'idle'}, A = null, N = {}, view = '', off = [], scope = 'match', tab = 'now', G = null, people = null

const get = p => fetch('/api/' + p).then(r => r.json())
async function ask(what, o = {}) {
  let r
  try {r = await (await fetch('/api/do/' + what, {method: 'POST', headers: {'X-FoosEye': '1', 'Content-Type': 'application/json'}, body: JSON.stringify(o)})).json()} catch (e) {r = {error: 'FoosEye is not running any more. Start it again.'}}
  if (r.error) {toast(r.error, true); throw Error(r.error)}
  refresh()
  return r.answer
}
let tt
function toast(s, bad) {const t = $('#toast'); t.textContent = s; t.className = bad ? 'bad' : ''; t.hidden = false; clearTimeout(tt); tt = setTimeout(() => t.hidden = true, bad ? 7000 : 4000)}
const team = c => esc(A?.settings.names[c] || (c === 'red' ? 'Red' : 'Blue'))
const chip = c => `<span class="chip team-${c}"></span>`

// ------------------------------------------------------------ frame
const VIEWS = [['live', 'Live'], ['analytics', 'Analytics'], ['practice', 'Practice'], ['games', 'Games'], ['settings', 'Settings']]
$('#nav').innerHTML = VIEWS.map(([k, n]) => `<button data-v="${k}">${n}</button>`).join('')
$('#nav').onclick = e => {const b = e.target.closest('button'); if (b) go(b.dataset.v)}
function go(v, ...more) {
  off.forEach(f => f()); off = []; view = v; sel.hover = null
  $$('#nav button').forEach(b => b.dataset.v === v || v === 'review' && b.dataset.v === 'games' ? b.setAttribute('aria-current', 'page') : b.removeAttribute('aria-current'))
  $('#main').innerHTML = '<section></section>'
  PAGES[v]($('#main section'), ...more)
  update()
  $('#main').scrollTop = 0
}
const busy = () => ['opening', 'searching', 'running'].includes(S.state)
async function refresh() {
  try {S = await get('status')} catch (e) {S = {state: 'error', note: 'FoosEye is not running any more. Start it again.'}}
  const name = S.title || S.source || ''
  $('#dot').className = 'dot ' + S.state
  $('#src').textContent = S.state === 'idle' && !name ? 'No video chosen' : name.split(/[\\/]/).pop()
  $('#note').textContent = S.note || ''; $('#note').title = S.note || ''
  $('#speed').textContent = S.state === 'running' ? `${S.rate < .97 ? `plays at ${Math.round(100 * S.rate)}%, ` : ''}${Math.round(S.speed)} of ${Math.round(S.camera)} pictures/s` : ''
  $('#speed').title = 'How many pictures are measured in a second, and how many the video has. The ones in between are filled in. If the computer cannot keep up, a video plays a little slower.'
  $('#pause').hidden = !(S.state === 'running' && !S.live); $('#pause').textContent = S.paused ? 'Go on' : 'Pause'
  $('#close').hidden = !busy() && S.state !== 'ended'
  update()
}
$('#pause').onclick = () => ask('pause')
$('#close').onclick = async () => {toast('Finishing and saving'); await ask('close')}
$('#choose').onclick = () => {inputs($('#input'), true); $('#input').showModal()}
let update = () => {}

// ------------------------------------------------------------ choosing a video
function inputs(box, dialog) {
  const R = A.settings.recent
  box.innerHTML = `<div class="stack">${dialog ? '<div class="row"><h1 id="it" class="grow">Where do the pictures come from?</h1><button data-x>Cancel</button></div>' : '<h1>Where do the pictures come from?</h1>'}
  <div class="pick">
  <div class="panel"><h2>Camera and video</h2><p class="soft">A webcam, a capture card, or the virtual camera of another program.</p><div class="recent" data-cams></div><button data-scan>Look for cameras</button></div>
  <div class="panel"><h2>Video file</h2><p class="soft">Any format: mp4, mkv, mov, avi, webm ...</p><button class="go" data-file>Choose a file</button><label class="soft">or its path<input type="text" data-path placeholder="C:\\Videos\\final.mp4"></label><button data-openpath>Open</button></div>
  <div class="panel"><h2>Link</h2><p class="soft">YouTube, Facebook, Twitch, live or recorded, or a network camera (rtsp, m3u8). Only your own videos, or with permission.${A.links ? '' : ' <b>Needs more packages: pip install -r requirements-extra.txt</b>'}</p><input type="text" data-url aria-label="Link" placeholder="https://www.youtube.com/watch?v=..."><button data-openurl>Open the link</button></div>
  </div>
  <div class="row"><label class="row">Start at <input type="text" data-start value="0:00" style="width:84px" class="num"></label><label class="sw" style="padding:0"><input type="checkbox" data-fast><span>As fast as possible<small>For files: work through it without playing it at its own pace</small></span></label></div>
  ${R.length ? `<div><h3>Last used</h3><div class="recent" style="margin-top:8px">${R.map(s => `<button data-src="${esc(s)}">${esc(/^\d+$/.test(s) ? 'Camera ' + s : s)}</button>`).join('')}</div></div>` : ''}</div>`
  const open = async s => {
    const o = {source: s, start: $('[data-start]', box).value.split(':').reduce((a, v) => a * 60 + (+v || 0), 0), fast: $('[data-fast]', box).checked}
    if (!s.trim()) return toast('Choose a camera, a file or a link first.', true)
    if (dialog) box.close()                                    // show at once that something happens
    S = {...S, state: 'opening', loading: null, title: '', source: s, pos: null}
    if (!['live', 'analytics', 'practice'].includes(view)) go('live'); else if (!dialog) go(view); else update()
    await ask('open', o)
    A = await get('about')
  }
  box.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return
    const d = b.dataset
    if ('x' in d) box.close()
    if ('src' in d) open(d.src)
    if ('openpath' in d) open($('[data-path]', box).value)
    if ('openurl' in d) open($('[data-url]', box).value)
    if ('file' in d) {b.disabled = true; try {const f = await ask('choose_file'); if (f) await open(f)} finally {b.disabled = false}}
    if ('scan' in d) {
      b.disabled = true; b.textContent = 'Looking ...'
      try {const L = await ask('cameras'); $('[data-cams]', box).innerHTML = L.length ? L.map(c => `<button data-src="${c.no}">Camera ${c.no} <small>${c.width} x ${c.height}</small></button>`).join('') : '<p class="soft">No camera was found. Is another program using it?</p>'} catch (e) {}
      b.disabled = false; b.textContent = 'Look again'
    }
  }
  box.onkeydown = e => {if (e.key === 'Enter' && e.target.matches('[data-path],[data-url]')) {e.preventDefault(); if (e.target.value) open(e.target.value)}}
}

// ------------------------------------------------------------ the picture
const over = () => S.state === 'idle' ? `<h2>No video yet</h2><p>Choose a camera, a video file or a link. The program finds the table by itself.</p><button class="go" data-choose>Choose video</button>`
  : `<h2>That did not work</h2><p>${esc(S.note)}</p><button class="go" data-choose>Choose another video</button>`
const FEED = {live: 'program', practice: 'program', analytics: 'analytics'}
const popped = {}, link = new BroadcastChannel('fooseye')      // views that are open in a window of their own: when it was last heard of
const isOut = v => performance.now() - (popped[v] ?? -1e9) < 2500
let onPick = () => {}, onPop = () => {}
link.onmessage = ({data: d}) => {
  if (d.pop) {const was = isOut(d.pop); popped[d.pop] = d.open ? performance.now() : -1e9; if (was !== isOut(d.pop)) onPop()}
  if ('hover' in d) {sel.hover = d.hover; sel.pinned = d.pinned; onPick()}
}
const tellPick = () => link.postMessage({hover: sel.hover, pinned: sel.pinned})
// The picture of a view. text: what stands under it. numbers(o): called for every moment, also when the picture is not shown
function screen(v, text, draw, numbers) {
  setTimeout(() => {
    const c = $('#pic'), box = $('.screen'), none = $('.none', box), badge = $('.badge', box), bar = $('.below'); if (!c) return
    let stop = null, is = null, first = true
    const wanted = () => v === 'practice' || A.settings.preview[v] && !isOut(v)
    const paint = painter(c, (x, o, im) => {x.drawImage(im, 0, 0); draw && draw(x, o, im.width, im.height); numbers && numbers(o); if (first) {first = false; upd()}})
    const run = () => {                                        // a picture that is not shown is not sent, so it costs nothing
      const on = wanted(); if (on === is) return
      is = on; first = true; stop && stop()
      stop = on ? feed(FEED[v], paint) : numbers ? feed('numbers', o => numbers(o)) : null
    }
    const upd = () => {
      run()
      const load = isLoading(S, !first), hide = is && !load && !['idle', 'error'].includes(S.state)
      if (S.state === 'opening') first = true                  // the next picture is from another video
      box.classList.toggle('off', !is); none.hidden = hide
      const h = hide ? '' : load ? loadingBox(S) : ['running', 'ended', 'searching'].includes(S.state) ? (isOut(v) ? `<h2>In its own window</h2><p>Double-click there for the full screen. Close it, and the picture is back here.</p><button data-pop>Bring it to the front</button>`
        : `<h2>Preview is off</h2><p>${v === 'live' ? 'The picture still goes out, to OBS and into the recording.' : 'The numbers keep running.'}</p><button data-pv>Show the picture</button>`) : over()
      if (none.h !== h) none.innerHTML = none.h = h
      badge.hidden = !(is && S.state === 'searching' && !first); badge.textContent = S.note
      if (bar) {$('[data-pv]', bar).textContent = A.settings.preview[v] ? 'Preview off' : 'Preview on'; $('[data-pv]', bar).hidden = isOut(v); $('[data-pop]', bar).hidden = isOut(v)}
    }
    const press = e => {
      const b = e.target.closest('button'); if (!b) return
      const d = b.dataset
      if ('choose' in d) $('#choose').click()
      if ('pv' in d) {A.settings.preview[v] = !A.settings.preview[v]; upd(); ask('preview', {view: v, on: A.settings.preview[v]})}
      if ('pop' in d) {
        const w = window.open(isOut(v) ? '' : '/pop?v=' + v, 'fooseye-' + v, 'popup,width=1280,height=720')
        if (w) w.focus(); else toast('The browser did not allow a new window. Allow pop-ups for this page.', true)
      }
    }
    none.onclick = press; if (bar) bar.onclick = press
    off.push(() => stop && stop()); onPop = upd; off.push(() => onPop = () => {})
    const old = update; update = () => {old(); upd()}
    upd()
  })
  return `<div class="screen"><canvas id="pic" width="1280" height="720"></canvas><div class="none"></div><span class="badge" hidden></span></div>${text ? `<div class="row below"><p class="soft grow">${text}</p><button data-pv></button><button data-pop>Pop out</button></div>` : ''}`
}
const sw = (k, n, t, on, tip) => `<label class="sw" ${tip ? `title="${tip}"` : ''}><input type="checkbox" data-k="${k}" ${on ? 'checked' : ''}><span>${n}${t ? `<small>${t}</small>` : ''}</span></label>`

// The switches for what is drawn on the picture: the same ones for the live view and the analytics view, each remembers its own
const LOOK = {live: ['look', 'breaks'], analytics: ['look_analytics', 'breaks_analytics']}
const switches = v => {
  const [look, br] = LOOK[v], L = [...A.layers, {id: 'breaks', name: 'Statistics between games', text: 'Shown by itself in every break of a match'}], on = l => l.id === 'breaks' ? A.settings[br] : A.settings[look][l.id]
  return `<div class="panel"><h2>On the picture</h2><div class="${v === 'live' ? '' : 'many'}">${L.map(l => sw(l.id, l.name, v === 'live' ? l.text : '', on(l), v === 'live' ? '' : l.text)).join('')}</div></div>`
}
const switched = (v, e) => {
  const k = e.target.dataset.k, on = e.target.checked, [look, br] = LOOK[v]; if (!k) return
  if (k === 'breaks') {A.settings[br] = on; return ask('settings', {[br]: on})}
  A.settings[look][k] = on
  return ask('look', {view: v, [k]: on})
}

const PAGES = {}
PAGES.live = el => {
  update = () => {
    const live = busy() || S.state === 'ended'
    $$('[data-do]', el).forEach(b => b.disabled = !live)
    $('[data-do=replaystop]', el).hidden = !S.replay
    $$('[data-card]', el).forEach(b => b.classList.toggle('on', S.card === b.dataset.card))
    const m = S.more || {}, s = S.score
    for (const c of ['red', 'blue']) $(`[data-pt=${c}]`, el).textContent = s ? Math.max(0, s[c] + (m[c] || 0)) : '-'
    const r = $('[data-do=record]', el)
    r.textContent = S.recording ? `Stop recording  ${clock(S.recording.seconds)}` : 'Record this picture'; r.className = S.recording ? 'stop' : ''
    const v = $('[data-do=virtual]', el)
    v.textContent = S.virtual ? 'Turn the virtual camera off' : 'Start the virtual camera'; v.classList.toggle('on', !!S.virtual)
    $('#vc', el).textContent = S.virtual ? `Choose "${S.virtual}" in OBS, Teams or Zoom.` : A.virtual ? 'For Teams, Zoom or OBS. OBS must be installed.' : 'Needs more packages: pip install -r requirements-extra.txt'
  }
  const n = A.settings.names, url = location.origin + '/live'
  el.innerHTML = `<div class="two"><div class="stack">${screen('live', `This is the picture that goes out. It is ${A.settings.delay} s behind, so that shots and goals are known in time.`)}
  <div class="row"><button data-do="replay" class="go">Replay the last shot</button><button data-do="replay8">Replay the last 8 seconds</button><button data-do="replaystop" hidden>Back to the game</button><span class="grow"></span><button data-do="card" data-card="stats">Statistics</button><button data-do="card" data-card="goals">Goal map</button></div>
  <div class="pick">
  <div class="panel"><h2>Score</h2>${['red', 'blue'].map(c => `<div class="row no" style="margin-top:10px">${chip(c)}<input type="text" data-name="${c}" value="${esc(n[c])}" placeholder="${c === 'red' ? 'Red' : 'Blue'} team" aria-label="Name of the ${c} team"><button class="icon" data-by="-1" data-c="${c}" aria-label="One point less for ${c}">−</button><b class="big num" data-pt="${c}" style="font-size:22px;width:28px;text-align:center">-</b><button class="icon" data-by="1" data-c="${c}" aria-label="One point more for ${c}">+</button></div>`).join('')}
  <input type="text" data-title value="${esc(A.settings.title)}" placeholder="Title, for example Club final" aria-label="Title" style="margin-top:10px"></div>
  <div class="panel stack"><h2>Send it out</h2><div><b>OBS</b><p class="soft">Add a browser source (1920 x 1080) with this address:</p><div class="row no" style="margin-top:6px"><input type="text" readonly value="${url}" aria-label="Address for OBS" id="obs"><button data-copy>Copy</button></div></div>
  <div><b>Virtual camera</b><p class="soft" id="vc"></p><button data-do="virtual" style="margin-top:6px"></button></div>
  <div><b>Video file</b><p class="soft">Saves this picture, with everything on it, in the games folder.</p><button data-do="record" style="margin-top:6px"></button></div></div>
  </div></div>
  <div class="stack">
  ${switches('live')}
  </div></div>`
  el.onclick = e => {
    const b = e.target.closest('button'); if (!b) return
    const d = b.dataset
    if (d.by) ask('score', {team: d.c, by: +d.by})
    if ('copy' in d) navigator.clipboard.writeText(url).then(() => toast('Address copied'), () => $('#obs').select())
    if (d.do === 'replay') ask('replay')
    if (d.do === 'replay8') ask('replay', {seconds: 8})
    if (d.do === 'replaystop') ask('stop_replay')
    if (d.do === 'card') ask('card', {kind: S.card === d.card ? null : d.card})
    if (d.do === 'virtual') ask('virtual', {on: !S.virtual})
    if (d.do === 'record') ask('record', {on: !S.recording})
  }
  el.onchange = async e => {
    const d = e.target.dataset
    if (d.k) await switched('live', e)
    if (d.name) {A.settings.names[d.name] = e.target.value; await ask('names', {[d.name]: e.target.value})}
    if ('title' in d) {A.settings.title = e.target.value; await ask('settings', {title: e.target.value})}
  }
}

// ------------------------------------------------------------ analytics
const spots = (v, text, show, flip) => {const o = flip ? [0, 1, 2, 3, 4] : [4, 3, 2, 1, 0]; return `<div class="spots">${o.map(i => `<div style="${show(v[i], i)}">${text(v[i], i)}</div>`).join('')}</div><div class="spots under">${o.map(i => `<div>${SPOT[i]}</div>`).join('')}</div>`}
const WAY = [...SPOT, 'chip from the far side into the centre', 'chip from the near side into the centre']
// The goal as it lies in the picture: five bars for the straight shots, and in front of them, where the shooter is, two leaning ones for the chips back into the centre
const five = v => 5 * Math.round(20 * v)                       // in steps of 5%: more exact it is not, and the numbers stay calm
function goalGraph(g) {
  const right = g.rod === 5 ? 1 : -1, up = g.rod === 2, W = 76, H = 66, C = 215, D = g.diagonal?.soon, no = 24, gap = 8      // right: 1 if the far post is on the right
  const foot = up ? no + H : 2 * H + gap, front = up ? foot + gap + H : H
  const box = (x, y, lean, v, name) => {                       // x: left corner at the bottom. lean: how far the top is moved to the side
    const P = f => `${x},${y} ${x + W},${y} ${x + W + lean * f},${y - H * f} ${x + lean * f},${y - H * f}`
    return `<polygon points="${P(1)}" class="t"><title>${name}</title></polygon><polygon points="${P(Math.max(v, .03))}" class="${v >= .75 ? 'g' : 's'}"/><text x="${x + (W + lean) / 2}" y="${y - H / 2 + 8}" class="p">${five(v)}%</text>`
  }
  const side = (q, i) => {const far = q * 1.5 * (W + 5), mid = q * (W / 2 + 3); return box(C + (up ? far : mid) - W / 2, front, up ? mid - far : far - mid, D[i], WAY[5 + i])}      // q: the side it comes from
  return `<svg class="goal" viewBox="0 0 ${2 * C} ${2 * H + gap + no}" role="img" aria-label="How likely each spot of the goal is open">${g.soon.map((v, i) => {const x = C + right * (i - 2) * (W + 5); return box(x - W / 2, foot, 0, v, SPOT[i]) + `<text x="${x}" y="${up ? no - 8 : foot + no - 6}" class="n">${SPOT[i]}</text>`}).join('')}${D ? side(right, 0) + side(-right, 1) : ''}</svg>`
}
// The 5-rods from above: the side wall, and the three ways past the outer man. Fuller = more likely open when a pass gets there
const WAYS = ['wall', 'lane', 'inside'], WAY_AT = [306, 234, 160]      // mm from the middle of the table
function wayGraph(g) {
  const left = (g.rod === 3 ? 1 : -1) * g.side > 0, up = g.rod === 4, x = v => left ? 20 + (348 - v) * 1.55 : 410 - (348 - v) * 1.55, H = 116, y0 = up ? H + 24 : 24, e = up ? -1 : 1
  return `<svg class="goal" viewBox="0 0 430 ${H + 48}" role="img" aria-label="How likely each way is open"><rect x="${left ? 12 : 410}" y="18" width="8" height="${H + 12}" rx="3" class="t"/>${g.soon.map((v, i) => {const c = x(WAY_AT[i]), h = Math.max(v, .03) * H
    return `<rect x="${c - 26}" y="24" width="52" height="${H}" class="t"/><rect x="${c - 26}" y="${up ? y0 - h : y0}" width="52" height="${h}" class="${v >= .75 ? 'g' : 's'}"/><text x="${c}" y="${24 + H / 2 + 6}" class="p" style="font-size:19px">${five(v)}%</text><text x="${c}" y="${up ? 14 : H + 42}" class="n">${WAYS[i]}</text>`}).join('')}</svg>`
}
const heat = f => `background:color-mix(in oklab,var(--g) ${Math.round(100 * Math.min(1, f))}%,var(--track));color:${f > .5 ? '#fff' : 'inherit'}`

function rodCard(n, i, m, L) {                                // everything about one rod
  const r = (n.rods || []).find(r => r.rod === i); if (!r) return '<p class="soft">Point at a rod to see its numbers. Click to keep it.</p>'
  const now = m && m.pos && m.pos[0] === i, F = [], add = (a, b) => F.push(`<div><b class="num">${b}</b><small>${a}</small></div>`)
  const w = (n.worth || {})[r.name], e = (n.earned?.[r.team] || []).find(e => e.unit === unitOf(r.name))
  if (r.name === 'goalkeeper' || r.name === '2-rod') {
    const o = r.team === 'red' ? 'blue' : 'red', t = (n.teams || {})[r.team]
    add('shots stopped', r.shots_stopped); if (t) add('of all shots on goal stopped by the team', pc(t.save_success))
  }
  if (r.name !== 'goalkeeper' || r.shots) {add('goals', r.goals); add('shots', r.shots); add('of the shots were goals', pc(r.shot_success))}
  add('passes arrived', r.passes ? `${r.passes_ok}/${r.passes}` : '-')
  add('with the ball', clock(r.possession_s)); add('wait before a shot', dash(r.wait_before_shot, ' s')); add('fastest shot', dash(r.top_speed_kmh, ' km/h'))
  add('passes caught', r.passes_caught); add('loose balls caught, easy and hard', `${r.easy_catches} + ${r.hard_catches}`); add('balls lost', r.balls_lost)
  if (e && e.balls + e.faced) add(`goals better than an average ${unitOf(r.name)} (luck ±${e.luck.toFixed(2)})`, plus(e.points))
  if (w) add(`worth of the ball here. ${(100 * w.next).toFixed(1)}% to make the next goal`, plus(w.value, 3))
  const ty = HIT.filter(h => r.shot_types[h]).map(h => `${h} ${r.goals_by_type[h]}/${r.shot_types[h]}`), st = Object.entries(r.styles || {}).filter(([, v]) => v[1]).map(([k, v]) => `${k} ${v[0]}/${v[1]}`)
  const lanes = Object.entries(r.lanes || {}).filter(([, v]) => v[1]).map(([k, v]) => `${k} ${v[0]}/${v[1]}`), to = Object.entries(r.passes_to || {}).map(([k, v]) => `${k} ${v}`)
  const near = L && L.find(q => q.rod === i)
  return `<div class="row"><h2 class="team-${r.team}">${chip(r.team)}<span style="color:var(--ink)">${team(r.team)} ${r.name}</span></h2>${now ? `<span class="soft num">has the ball, ${m.pos[1].toFixed(1)} s</span>` : ''}</div>
  <div class="facts" style="margin-top:12px">${F.join('')}</div>
  ${r.shots ? `<h3 style="margin:16px 0 7px">Where the shots went (goals / shots)</h3>${spots(r.aimed_at.map((a, k) => [r.goals_in[k], Math.max(a, r.goals_in[k])]), v => v[1] ? `${v[0]}/${v[1]}` : '', v => heat(v[1] ? .15 + .75 * v[0] / v[1] : 0))}` : ''}
  ${ty.length ? `<p style="margin-top:12px"><b>Hits</b> <span class="soft">goals/shots: ${ty.join(', ')}</span></p>` : ''}${st.length ? `<p><b>Styles</b> <span class="soft">${st.join(', ')}</span></p>` : ''}${lanes.length ? `<p><b>Passes</b> <span class="soft">arrived/tried: ${lanes.join(', ')}${to.length ? '; to ' + to.join(', ') : ''}</span></p>` : ''}`
}
// Both teams side by side, each on the side where its players stand in the picture
const inPlay = t => t?.seconds ? `<p class="soft num" title="${esc(Object.entries(t.why || {}).map(([k, [n, s]]) => `${PAUSE[k]}: ${n}x, ${clock(s)}`).join('\n'))}">In play ${clock(t.in_play)} of ${clock(t.seconds)} (${Math.round(100 * t.in_play / t.seconds)}%). Pauses are not counted here.${t.seen == null ? '' : ` The ball was seen in ${Math.round(t.seen)}% of the pictures in play.`}</p>` : ''
const compare = (c, o) => (c || []).map(([n, a, b, ta, tb]) => {const t = Math.max(a || 0, b || 0, 1e-9), v = {red: [a, ta], blue: [b, tb]}, bar = c => `<u><s class="${c}" style="width:${100 * (v[c][0] || 0) / t}%"></s></u>`; return `<div class="cmp"><b>${esc(v[o[0]][1])}</b><span>${n}</span><b>${esc(v[o[1]][1])}</b><i>${bar(o[0])}${bar(o[1])}</i></div>`}).join('')
const teamsBox = n => {
  const o = n.sides || S.sides || ['red', 'blue']
  return `<div class="row" style="justify-content:space-between;margin-bottom:10px">${o.map(c => `<h3 class="team-${c}">${team(c)}</h3>`).join('')}</div>${compare(n.compare, o)}${(n.games || []).length ? `<p class="soft">Games, ${o.map(team).join(' - ')}: ${n.games.map(g => g.score ? `${g.score[o[0]] ?? '?'}-${g.score[o[1]] ?? '?'}` : 'running').join(', ')}</p>` : ''}${inPlay(n.time)}`
}
const rodsTable = (n, now) => `<div class="scroll"><table><thead><tr><th>Rod</th><th>Ball</th><th>Goals</th><th>Shots</th><th>Passes</th><th>Stopped</th><th>Lost</th><th>Top</th></tr></thead><tbody>${[...(n.rods || [])].sort((a, b) => (a.team === 'blue') - (b.team === 'blue')).map(r => `<tr data-rod="${r.rod}" tabindex="0" class="${r.rod === now ? 'now' : ''}"><td>${chip(r.team)}${r.name}</td><td>${clock(r.possession_s)}</td><td>${r.goals}</td><td>${r.shots}</td><td>${r.passes ? r.passes_ok + '/' + r.passes : '-'}</td><td>${r.shots_stopped}</td><td>${r.balls_lost}</td><td>${dash(r.top_speed_kmh)}</td></tr>`).join('')}</tbody></table></div><p class="soft" style="margin-top:8px">Top: fastest shot in km/h. Press a row to see everything about that rod.</p>`
const plus = (v, d = 2) => v == null ? '-' : (v < -.5 * 10 ** -d ? '−' : '+') + Math.abs(v).toFixed(d), unitOf = n => n === 'goalkeeper' || n === '2-rod' ? 'defence' : n
const earnedBox = n => {                                       // which rod won or lost the goals?
  const E = n.earned; if (!E) return '<p class="soft">This game was saved before FoosEye could count this.</p>'
  const all = [...E.red, ...E.blue], m = Math.max(2, ...all.map(r => Math.abs(r.points) + r.luck)), x = v => 50 + 50 * v / m
  return ['red', 'blue'].map(c => `<h3 class="team-${c}" style="margin:4px 0 6px">${team(c)}</h3>${E[c].map(r => `<div class="earn" data-rod="${[...ROD.keys()].find(i => ROD[i] === (r.unit === 'defence' ? '2-rod' : r.unit) && (n.lines || S.lines)?.[i]?.team === c) ?? ''}" tabindex="0"><div class="row"><b>${r.name}</b><span class="grow"></span><b class="big num ${r.points < 0 ? 'minus' : ''}" style="font-size:20px">${plus(r.points)}</b></div>
    <u title="Luck alone usually stays inside the light part"><em style="left:${x(-r.luck)}%;width:${x(r.luck) - x(-r.luck)}%"></em><s class="${r.points < 0 ? 'minus' : ''}" style="left:${Math.min(50, x(r.points))}%;width:${Math.abs(x(r.points) - 50)}%"></s><i></i></u>
    <small>${plus(r.with_ball)} with the ball, ${plus(r.without_ball)} at stopping. ${r.balls ? `${r.balls} ball${r.balls === 1 ? '' : 's'}, each worth ${plus(r.made, 3)} (average ${plus(r.normal, 3)})` : 'No ball yet'}</small></div>`).join('')}`).join('') +
    `<p class="soft" style="margin-top:10px">In goals: how much better than an average rod in ${all[0].players || 'doubles'} with the same balls. The light part is what luck alone usually does. Worth of a ball: 0 is even, +1 a goal, −1 a goal for the other team.</p>`
}
const goalsBox = n => ['red', 'blue'].map(c => {const g = (n.goals || []).filter(e => e.team === c), k = [1, 2, 3, 4, 5].map(i => g.filter(e => e.section === i).length), m = Math.max(...k, 1); return `<h3 class="team-${c}" style="margin:4px 0 7px">${team(c)}: ${g.length} goal${g.length === 1 ? '' : 's'}</h3>${spots(k, v => v || '', v => heat(v / m * .9))}<p class="soft" style="margin:6px 0 18px">${g.length ? g.map(e => `${clock(e.t)} ${e.rod == null ? '' : ROD[e.rod]}${e.speed_kmh ? ' ' + Math.round(e.speed_kmh) + ' km/h' : ''}`).join(', ') : 'No goals yet'}</p>`}).join('') + '<p class="soft">Near post: the post on the side of the shooting player.</p>'
const ROD = ['goalkeeper', '2-rod', '3-rod', '5-rod', '5-rod', '3-rod', '2-rod', 'goalkeeper']
const scoreOf = h => h && h.score != null ? `<b class="big num" style="font-size:20px">${h.score}</b> <small>(${h.low} to ${h.high})</small>` : '<small>too few</small>'
const three = (names, v, text, show) => `<div class="spots plain" style="grid-template-columns:repeat(${v.length},1fr)">${v.map(q => `<div style="${show(q)}">${text(q)}</div>`).join('')}</div><div class="spots under" style="grid-template-columns:repeat(${v.length},1fr)">${names.map(n => `<div>${n}</div>`).join('')}</div>`
const peopleBox = P => !P ? '<p class="soft">Working it out ...</p>' : sheets(P) || `<p class="soft">${P.goalies.length + P.shooters.length + (P.passers || []).length ? 'Too little to say anything yet. A sheet needs at least three times with the ball.' : 'Nothing yet. A sheet starts with the first time a 3-rod or a 5-rod has the ball.'}</p>`
const sheets = P =>
  P.goalies.filter(h => h.open).map(h => `<div class="panel" style="margin-bottom:12px"><h3>Goalie: ${esc(h.name)}</h3><p class="soft">${h.possessions} times the 3-rod had the ball${h.enough ? '' : ', a first guess'}</p><p style="margin:9px 0 5px">How often each spot is open</p>${spots(h.open, q => Math.round(100 * q.share) + '%', q => heat((q.share - .2) / .75))}${h.reads?.length ? `<p style="margin-top:10px"><b>What to look for</b></p>${h.reads.map(r => `<p class="soft">${esc(r.signs)}: ${SPOT[r.spot - 1]} open ${Math.round(100 * r.open)}%</p>`).join('')}` : ''}${h.scores ? `<div class="facts" style="margin-top:10px">${[['cover', 'goal coverage'], ['random', 'hard to read'], ['race', 'race'], ['total', 'total']].map(([k, n]) => `<div>${scoreOf(h.scores[k])}<small>${n}</small></div>`).join('')}</div>` : ''}</div>`).join('') +
  P.shooters.filter(h => h.spots).map(h => `<div class="panel" style="margin-bottom:12px"><h3>Shooter: ${esc(h.name)}</h3><p class="soft">${h.shots} shots, ${h.goals} goals</p><p style="margin:9px 0 5px">Goals / shots</p>${spots(h.spots, q => q.shots ? `${q.goals}/${q.shots}` : '', q => heat(q.shots ? .15 + .75 * q.goals / q.shots : 0))}<p class="soft" style="margin-top:9px">Shoots after ${h.when.p50} s. Reads the goalie: ${h.reading?.score ?? 'too few shots'}. Quick run-up: ${h.quick?.score ?? 'too few shots'}.</p></div>`).join('') +
  (P.blockers || []).filter(h => h.open).map(h => `<div class="panel" style="margin-bottom:12px"><h3>5-rod defence: ${esc(h.name)}</h3><p class="soft">${h.holds} times the other 5-rod had the ball${h.enough ? '' : ', a first guess'}. Stopped ${h.stopped.stopped} of ${h.stopped.passes} passes (usual ${Math.round(100 * h.stopped.usual)}%).</p><p style="margin:9px 0 5px">How often each way is open</p>${three(h.open.map(q => q.way), h.open, q => Math.round(100 * q.share) + '%', q => heat((q.share - .2) / .75))}<p style="margin:12px 0 5px">Where the outer man stands</p>${three(h.stands.map(q => q.zone), h.stands, q => Math.round(100 * q.share) + '%', q => heat(1.4 * q.share))}${h.reads?.length ? `<p style="margin-top:10px"><b>What to look for</b></p>${h.reads.map(r => `<p class="soft">${esc(r.signs)}: ${WAYS[r.spot - 1]} open ${Math.round(100 * r.open)}%</p>`).join('')}` : ''}${h.scores ? `<div class="facts" style="margin-top:10px">${[['cover', 'coverage'], ['random', 'hard to read'], ['total', 'total']].map(([k, n]) => `<div>${scoreOf(h.scores[k])}<small>${n}</small></div>`).join('')}</div>` : ''}</div>`).join('') +
  (P.passers || []).filter(h => h.ways).map(h => `<div class="panel" style="margin-bottom:12px"><h3>5-rod offence: ${esc(h.name)}</h3><p class="soft">${h.passes} passes, ${h.shots.shots} shots at goal, ${h.shots.goals} of them went in${h.enough ? '' : '. A first guess'}</p><p style="margin:9px 0 5px">Caught / tried</p>${three(h.ways.map(q => q.way), h.ways, q => q.passes ? `${q.caught}/${q.passes}` : '', q => heat(q.passes ? .15 + .75 * q.caught / q.passes : 0))}<p class="soft" style="margin-top:9px">${h.ends.map(e => `${{caught: 'Caught', '5-rod': 'stopped by the 5-rod', 'lost later': 'past it but not caught'}[e.end]} ${Math.round(100 * e.share)}% (usual ${Math.round(100 * e.usual)}%)`).join(', ')}. Passes after ${h.when.p50} s.</p></div>`).join('')
const events = L => L.length ? L.map(e => `<div class="ev ${e.kind}"><time>${clock(e.t)}</time><span>${e.team ? chip(e.team) : ''}${esc(e.text)}</span></div>`).join('') : '<p class="soft">Nothing has happened yet.</p>'

PAGES.analytics = el => {
  let m = null, last = 0, seen = ''
  const TABS = [['now', 'Teams'], ['rods', 'Rods'], ['earned', 'Earned'], ['goals', 'Goals'], ['people', 'Players']]
  el.innerHTML = `<div class="two half"><div class="stack">${screen('analytics', 'Only you see this picture. Point at a rod for its numbers, click to keep it.', marks(() => S.lines), o => {if (!o.replay) m = o; if (performance.now() - last > 180) {last = performance.now(); card()}})}
  <div class="panel" id="goalie"><p class="soft">The goal is shown here as soon as a 3-rod has the ball, and the ways for a pass when a 5-rod has it.</p></div>${switches('analytics')}<div class="panel"><h2>What happened</h2><div id="ev" style="margin-top:6px"></div></div></div>
  <div class="stack"><div class="panel" id="rod"></div>
  <div class="panel"><div class="row" style="margin-bottom:10px"><label class="row">Count <select id="scope"><option value="game">this game</option><option value="match">this match</option><option value="all">everything since the start</option></select></label></div>
  <div class="tabs" role="tablist">${TABS.map(([k, n]) => `<button role="tab" data-t="${k}" aria-selected="${k === tab}">${n}</button>`).join('')}</div><div id="box"></div></div></div></div>`
  $('#scope').value = scope
  const card = () => {
    const i = sel.hover ?? sel.pinned ?? m?.pos?.[0], h = rodCard(N, i, m, S.lines)
    if (h !== seen) {$('#rod').innerHTML = h; seen = h}
    const g = m?.goalie?.soon ? m.goalie : null, w = !g && m?.ways?.soon ? m.ways : null, b = $('#goalie')      // a ball that only rolls by has no forecast
    b.classList.toggle('old', !g && !w)                              // the last one stays, so that nothing below it jumps
    if (g) {
      b.innerHTML = `<h3>Goalie against the ${S.lines?.[g.rod]?.team || ''} 3-rod</h3>${goalGraph(g)}<p class="soft">How often it was open by the time a ball could get there: ${g.known ? `from ${g.known} time${g.known > 1 ? 's' : ''} against this goalie and ` : ''}from what goalies usually do. Leaning: chipped from the outside back into the centre.</p>`
    }
    if (w) {
      b.innerHTML = `<h3>Ways past the ${S.lines?.[7 - w.rod]?.team || ''} 5-rod</h3>${wayGraph(w)}<p class="soft">How often it was open by the time a pass could get there: ${w.known ? `from ${w.known} time${w.known > 1 ? 's' : ''} against this player and ` : ''}from what players usually do. A way changes in about 0.2 s: use it as a hint.</p>`
    }
  }
  const box = () => {
    const now = m?.pos?.[0]
    const h = {now: () => teamsBox(N), rods: () => rodsTable(N, now), earned: () => earnedBox(N), goals: () => goalsBox(N), people: () => peopleBox(people)}[tab]()
    if (box.h !== h) {$('#box').innerHTML = h; box.h = h}
  }
  const load = async () => {people = await get('people'); el.isConnected && box()}
  const tick = async () => {N = await get('numbers'); if (el.isConnected) {box(); card()}}
  const t = setInterval(tick, 1000), u = setInterval(() => tab === 'people' && load(), 15000)
  off.push(() => {clearInterval(t); clearInterval(u)})
  tick(); if (tab === 'people') load()
  pointer($('#pic'), () => S.lines, () => {card(); tellPick()})
  onPick = card; off.push(() => onPick = () => {})
  el.onclick = e => {
    const b = e.target.closest('[data-t],[data-rod]'); if (!b) return
    const d = b.dataset
    if (d.t) {tab = d.t; $$('[data-t]', el).forEach(q => q.setAttribute('aria-selected', q === b)); box(); if (tab === 'people') load()}
    if (d.rod) {sel.pinned = sel.pinned === +d.rod ? null : +d.rod; card(); tellPick()}
  }
  el.onkeydown = e => {if (e.key === 'Enter' && e.target.dataset.rod) e.target.click()}
  el.onchange = e => {if (e.target.dataset.k) switched('analytics', e)}
  $('#scope').onchange = async e => {scope = e.target.value; await ask('scope', {scope}); tick()}
  update = () => {
    const h = events((S.events || []).slice(0, 12)); if (box.e !== h) {$('#ev').innerHTML = h; box.e = h}
    if (S.state === 'opening' && m) {m = null; card()}          // nothing of the last video
  }
}

// ------------------------------------------------------------ practice
PAGES.practice = async el => {
  let list = '', known = null, K = {}
  el.innerHTML = `<div class="two"><div class="stack"><div id="task"></div>${screen('practice')}</div><div class="stack"><div class="panel" id="live"></div><div class="panel"><h2>To review</h2><div id="last" style="margin-top:8px"></div></div></div></div>`
  const load = async () => {const G = (await get('games')).filter(g => ['practice', 'shooting', 'clip', 'match'].includes(g.kind)).slice(0, 8); if (!el.isConnected) return; $('#last').innerHTML = G.length ? G.map(g => `<button class="note" data-file="${esc(g.file)}"><time>${when(g.created).split(' ')[1]}</time><span><b>${title(g)}</b><small>${when(g.created).split(' ')[0]}, ${clock(g.seconds)}${result(g) ? ', ' + result(g) : ''}</small></span><span class="soft">Review</span></button>`).join('') : '<p class="soft">Nothing yet. A practice game appears here as soon as it is over.</p>'}
  const tick = async () => {K = await get('numbers'); if (!el.isConnected) return; $('#live').innerHTML = `<h2>${S.practice?.kind === 'shooting' ? 'Shots so far' : 'So far'}</h2><div style="margin-top:12px">${S.practice?.kind === 'shooting' ? shots(K, S.pos - S.practice.seconds) : teamsBox(K)}</div>`}
  const shots = (n, from) => ['red', 'blue'].map(c => {const L = (n.shots || []).filter(e => e.team === c && e.t >= from - 1), g = L.filter(e => e.result === 'goal'); if (!L.length) return ''; const s = [1, 2, 3, 4, 5].map(i => [g.filter(e => e.section === i).length, L.filter(e => e.section === i).length]); return `<h3 class="team-${c}">${team(c)}</h3><div class="facts" style="margin:8px 0 12px"><div><b>${L.length}</b><small>shots</small></div><div><b>${g.length}</b><small>goals</small></div><div><b>${pc(100 * g.length / L.length)}</b><small>were goals</small></div><div><b>${dash(Math.round(Math.max(0, ...L.map(e => e.speed_kmh || 0))) || null)}</b><small>km/h at most</small></div></div>${spots(s, v => v[1] ? `${v[0]}/${v[1]}` : '', v => heat(v[1] ? .15 + .75 * v[0] / v[1] : 0))}<br>`}).join('') || '<p class="soft">Shoot. Every shot is counted, with its type, speed and spot.</p>'
  update = () => {
    const p = S.practice, on = S.state === 'running', n = (S.saved || []).length + (S.saving ? .5 : 0)
    const h = !p ? `<div class="pick"><div class="panel"><h2>Practice match</h2><p class="soft">The next match is recorded from the kick-off to the last goal. Afterwards you see clips of what stood out, for both teams.</p><button class="go" data-p="match" ${on ? '' : 'disabled'}>Record the next match</button></div>
      <div class="panel"><h2>Shooting at the goal</h2><p class="soft">No match, only shots. It counts goals, spots, speed and type of every shot until you stop.</p><button class="go" data-p="shooting" ${on ? '' : 'disabled'}>Start shooting</button></div></div>${on ? '' : '<p class="soft" style="margin-top:10px">Choose a camera or video first. As soon as the table is found, you can start.</p>'}`
      : p.state === 'waiting' ? `<div class="panel row"><span class="dot searching"></span><div class="grow"><h2>Waiting for the match</h2><p class="soft">It begins by itself: ball at the middle man of a 5-rod, hands on the rods, kick-off. It is certain at the first goal, nothing before that is lost.</p></div><button data-q="now">Start now</button><button data-q="cancel">Cancel</button></div>`
      : `<div class="panel row"><span class="dot error"></span><div class="grow"><h2>${p.kind === 'shooting' ? 'Shooting practice' : 'Practice match'} is recorded</h2><p class="soft num">${clock(p.seconds)}${p.kind === 'match' ? ', ends by itself after the last goal' : ''}</p></div><button class="stop" data-q="stop">Stop and review</button></div>`
    if (h !== list) {$('#task').innerHTML = h; list = h}
    if (n !== known) {if (known != null && Math.floor(n) > Math.floor(known) && el.want) {el.want = false; const f = S.saved.at(-1).file; known = n; return go('review', f)} known = n; load()}
  }
  el.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return
    const d = b.dataset
    if (d.p) {el.want = true; await ask('practice', {kind: d.p})}
    if (d.q === 'now') ask('practice_now')
    if (d.q === 'cancel') {el.want = false; ask('practice_stop')}
    if (d.q === 'stop') {el.want = true; b.disabled = true; toast('Saving, this takes a few seconds'); ask('practice_stop')}
    if (d.file) go('review', d.file)
  }
  const t = setInterval(tick, 1000); off.push(() => clearInterval(t)); tick()
}

// ------------------------------------------------------------ games
const KIND = {match: 'Match', practice: 'Practice match', shooting: 'Shooting practice', clip: 'Recording'}
const when = s => (s || '').replace('T', ' ').slice(0, 16), title = g => esc(g.title || (g.names?.red || g.names?.blue ? `${g.names.red || 'Red'} - ${g.names.blue || 'Blue'}` : KIND[g.kind] || g.file))
const result = g => g.kind === 'shooting' ? `${(g.goals?.red || 0) + (g.goals?.blue || 0)} goals` : (g.games || []).filter(q => q.score).map(q => `${q.score.red ?? '?'}-${q.score.blue ?? '?'}`).join(', ') || (g.goals ? `${g.goals.red}-${g.goals.blue}` : '')
PAGES.games = async el => {
  el.innerHTML = `<div class="stack"><div class="row"><h1 class="grow">Saved games</h1><button data-folder>Open the folder</button></div><p class="soft">Every match is kept as one file: the video, the place of the ball and every rod in each picture, all events and statistics.</p><div id="again"></div><div id="list"></div></div>`
  let L = [], shown = ''
  const part = g => g.pictures ? Math.round(100 * g.measured / g.pictures) : 0, few = g => !g.broken && g.measured < .97 * g.pictures
  const again = () => {
    const q = S.again, wait = q?.waiting || [], n = L.filter(few).filter(g => g.file !== q?.file && !wait.includes(g.file)).length, name = f => {const g = L.find(g => g.file === f); return g ? `${title(g)}, ${when(g.created)}` : esc(f || '')}
    const h = q?.file || wait.length ? `<div class="panel row"><div class="grow"><b>${q.held ? 'Waiting until no camera and no video is running' : `Measuring again: ${name(q.file || wait[0])}`}</b><div class="bar"><i style="width:${Math.round(100 * (q.part || 0))}%"></i></div><small class="soft num">${q.part ? Math.round(100 * q.part) + '%' : q.held ? '' : 'Looking at the video'}${q.left && !q.held ? `, about ${q.left > 90 ? Math.round(q.left / 60) + ' minutes' : q.left + ' seconds'} left` : ''}${wait.length ? `, then ${wait.length} more` : ''}</small></div><button data-measurestop>Stop</button></div>`
      : `${q?.last?.error ? `<p class="soft">${name(q.last.file)} could not be measured again: ${esc(q.last.error)}</p>` : ''}${n ? `<div class="panel row"><p class="grow soft">${n === 1 ? 'In one game' : `In ${n} games`} pictures were skipped. Measured again they get all of them, and also what FoosEye has learned since.</p><button data-measureall>Measure ${n === 1 ? 'it' : 'them'} again</button></div>` : ''}`
    if (h !== shown && $('#again')) {$('#again').innerHTML = h; shown = h}
  }
  const load = async () => {
    L = await get('games')
    if (!el.isConnected) return
    again()
    $('#list').innerHTML = L.length ? `<div class="scroll"><table><thead><tr><th>Game</th><th>Day</th><th>Result (red-blue)</th><th>Length</th><th title="How many of its pictures were measured">Measured</th><th>Size</th><th></th></tr></thead><tbody>${L.map(g => g.broken ? `<tr><td>${esc(g.file)}</td><td colspan="5" class="soft">cannot be read</td><td><button data-del="${esc(g.file)}">Delete</button></td></tr>` : `<tr tabindex="0" data-file="${esc(g.file)}"><td><b>${title(g)}</b> <small>${[title(g) === KIND[g.kind] ? '' : KIND[g.kind], g.complete ? '' : 'not finished'].filter(Boolean).join(', ')}</small></td><td>${when(g.created)}</td><td>${result(g)}</td><td>${clock(g.seconds)}</td><td class="num">${part(g)}%</td><td>${Math.round(g.megabytes)} MB</td><td><button data-file="${esc(g.file)}">Open</button> <button data-measure="${esc(g.file)}" title="Measure every picture again. Notes, title and names stay.">Measure again</button> <button data-del="${esc(g.file)}">Delete</button></td></tr>`).join('')}</tbody></table></div>` : '<div class="panel"><h2>No games yet</h2><p class="soft">They appear here by themselves as soon as a match is over.</p></div>'
  }
  load()
  let n = null
  update = () => {const k = [(S.saved || []).length + S.saving, S.again?.file, S.again?.last?.file].join(); if (n != null && n !== k) load(); n = k; again()}
  el.onclick = async e => {
    const b = e.target.closest('button,[data-file]'); if (!b) return
    if ('folder' in b.dataset) return ask('folder')
    if ('measureall' in b.dataset) return ask('measure', {files: L.filter(few).map(g => g.file)})
    if ('measurestop' in b.dataset) return ask('measure_stop')
    if (b.dataset.measure) {toast(S.state === 'running' ? 'It is measured as soon as nothing is running' : 'Measuring again'); return ask('measure', {files: [b.dataset.measure]})}
    if (b.dataset.del) {if (b.dataset.sure) {await ask('delete', {file: b.dataset.del}); load()} else {b.dataset.sure = 1; b.textContent = 'Really delete?'; b.className = 'stop'; setTimeout(() => {if (b.isConnected) {delete b.dataset.sure; b.textContent = 'Delete'; b.className = ''}}, 4000)} return}
    if (b.dataset.file) go('review', b.dataset.file)
  }
  el.onkeydown = e => {if (e.key === 'Enter' && e.target.matches('tr')) go('review', e.target.dataset.file)}
}

const PAUSE = {goal: 'after a goal', waiting: 'the ball is ready, but not played yet', break: 'off the table or stopped', 'no hands': 'nobody at the rods', 'ball away': 'the ball is away'}
PAGES.review = async (el, file) => {
  el.innerHTML = '<p class="soft">Opening ...</p>'
  update = () => {}
  let D
  try {D = await ask('review', {file})} catch (e) {return go('games')}
  if (view !== 'review') return
  let m = null, cur = -1, F = {team: '', kind: ''}, t = 0, mode = 'notes', seen = ''
  const a = D.about, C = {goal: 'Goals', shot: 'Shots', chance: 'Missed chances', pass: 'Lost passes', catch: 'Hard balls', time: 'Too long', mine: 'My notes'}
  const nm = c => esc(a.names?.[c] || (c === 'red' ? 'Red' : 'Blue')), n = {...D, match: true}
  const look = {figures: false}, draw = marks(() => D.lines, look)
  el.innerHTML = `<div class="stack"><div class="row"><button data-back>All games</button><h1 class="grow" id="nm">${title(a)}</h1><button data-ren>Rename</button><span class="soft">${KIND[a.kind]}, ${when(a.created)}${result(a) ? ', ' + result(a) : ''}</span><button data-exp>Take apart</button></div>
  <div class="two half"><div class="stack"><div class="screen"><canvas id="pic" width="${a.width}" height="${a.height}"></canvas></div>
  <div id="line" role="slider" tabindex="0" aria-label="Time" aria-valuemin="0" aria-valuemax="${Math.round(D.end)}">${(a.games || []).map((g, i, G) => `<span class="game" style="left:${100 * g.t0 / D.end}%;width:${100 * ((G[i + 1]?.t0 ?? D.end) - g.t0) / D.end}%">Game ${g.no}${g.score ? ` ${g.score.red ?? '?'}-${g.score.blue ?? '?'}` : ''}</span>`).join('')}${(D.pauses || []).map(([a, b, w]) => `<span class="pause" style="left:${100 * a / D.end}%;width:${100 * (b - a) / D.end}%" title="Not in play: ${PAUSE[w]}, ${Math.round(b - a)} s"></span>`).join('')}<span class="clip" hidden></span>${D.events.filter(e => e.kind === 'GOAL' || e.kind === 'shot').map(e => `<i class="${e.kind === 'GOAL' ? 'goal' : 'shot'} ${e.team}" style="left:${100 * e.t / D.end}%" title="${esc(clock(e.t) + ' ' + e.text)}"></i>`).join('')}<span class="at"></span></div>
  <div class="row"><button class="icon" data-s="-1" aria-label="One picture back">‹</button><button class="go" data-play style="width:84px">Play</button><button class="icon" data-s="1" aria-label="One picture forward">›</button><select id="rate" aria-label="Speed"><option value=".1">0.1x</option><option value=".25">0.25x</option><option value=".5">0.5x</option><option value="1" selected>1x</option><option value="2">2x</option><option value="4">4x</option></select><b class="num" id="time"></b><span class="grow"></span><button data-gr class="on" aria-pressed="true">Graphics</button><button data-fig aria-pressed="false">Figures</button></div>
  <div class="panel" id="rod"></div></div>
  <div class="panel"><div class="tabs" role="tablist">${[['notes', 'Clips'], ['sum', 'What stood out'], ['now', 'Teams'], ['rods', 'Rods'], ['earned', 'Earned'], ['goals', 'Goals']].map(([k, v]) => `<button role="tab" data-t="${k}" aria-selected="${k === mode}">${v}</button>`).join('')}</div><div id="box"></div></div></div></div>
  <dialog id="exp"><div class="stack"><h1>Take this game apart</h1><p class="soft">The files are put in a folder beside the game. For your own analysis, or to train something with them.</p>
  ${sw('tables', 'Tables', 'track.csv and .npz (ball and every rod in each picture), events.csv, statistics, camera, report', true)}${sw('video', 'Video', 'The whole match without graphics', false)}${sw('clips', 'Clips of the goals and my notes', 'Short videos with the graphics', false)}
  <label class="f"><b>Pictures with labels</b><input type="number" data-n value="0" min="0" max="5000" step="50"><small>Pictures with the place of the ball and every figure (YOLO format and json). The labels come from FoosEye itself, so look through them first.</small></label>
  <div class="row"><button class="go" data-doexp>Take apart</button><button data-xexp>Cancel</button><a href="/api/file?file=${encodeURIComponent(D.file)}" download>Save the whole game file</a></div></div></dialog>`
  const card = () => {const i = sel.hover ?? sel.pinned ?? m?.pos?.[0], h = rodCard(n, i, m, D.lines); if (h !== seen) {$('#rod').innerHTML = h; seen = h}}
  const good = q => F.team ? q[F.team] : q.red + q.blue === 0 ? 0 : null
  const kindOf = q => q.mine ? 'mine' : q.kind
  const list = () => D.notes.map((q, i) => [q, i]).filter(([q]) => (!F.team || q[F.team] || q.mine) && (!F.kind || kindOf(q) === F.kind))
  const bullets = c => {const q = D.summary[c]; return `<div class="sum" style="margin-bottom:18px"><h2 class="team-${c}">${nm(c)}</h2>${q.good.length ? `<h3 style="margin-top:10px">Went well</h3><ul>${q.good.map(v => `<li>${esc(v)}</li>`).join('')}</ul>` : ''}${q.work.length ? `<h3 style="margin-top:10px">To work on</h3><ul>${q.work.map(v => `<li>${esc(v)}</li>`).join('')}</ul>` : ''}${q.good.length + q.work.length ? '' : '<p class="soft">Too little happened to say anything.</p>'}</div>`}
  const box = () => {
    const ks = [...new Set(D.notes.map(kindOf))]
    $('#box').innerHTML = {notes: () => `<div class="row" style="margin-bottom:8px"><select id="ft" aria-label="Team"><option value="">Both teams</option><option value="red">For ${nm('red')}</option><option value="blue">For ${nm('blue')}</option></select><select id="fk" aria-label="Kind"><option value="">Everything</option>${ks.map(k => `<option value="${k}">${C[k] || k}</option>`).join('')}</select><button data-add>Add a note here</button></div>
      <div class="list">${list().map(([q, i]) => {const g = good(q); return `<button class="note ${i === cur ? 'on' : ''}" data-i="${i}"><time>${clock(q.t)}</time><span><b>${q.team ? chip(q.team) : ''}${esc(q.title)}</b><small>${esc(q.text)}</small></span>${q.mine ? `<em data-delnote="${i}">delete</em>` : g > 0 ? '<em class="g">good</em>' : g < 0 ? '<em class="w">work on</em>' : '<span></span>'}</button>`}).join('') || '<p class="soft" style="padding:8px">Nothing of this kind.</p>'}</div>`,
      sum: () => bullets('red') + bullets('blue') + '<p class="soft">Only what happened often enough to mean something.</p>', now: () => teamsBox({...n, games: a.games}), rods: () => rodsTable(n, m?.pos?.[0]), earned: () => earnedBox(n), goals: () => goalsBox(n)}[mode]()
    if (mode === 'notes') {$('#ft').value = F.team; $('#fk').value = F.kind}
  }
  const play = o => ask('play', o)
  const clipAt = i => {cur = i; const q = D.notes[i]; play({clip: [q.t0, q.t1], rate: .5}); $('#rate').value = '.5'; $$('.note', el).forEach(b => b.classList.toggle('on', +b.dataset.i === i))}
  off.push(feed('review', painter($('#pic'), (x, o, im) => {
    x.drawImage(im, 0, 0); m = o; t = o.t; draw(x, o, im.width, im.height)
    $('#time').textContent = `${clock(t)} / ${clock(D.end)}`; $('.at', el).style.left = 100 * t / D.end + '%'; $('#line').setAttribute('aria-valuenow', Math.round(t)); $('#line').setAttribute('aria-valuetext', clock(t))
    $('[data-play]', el).textContent = o.playing ? 'Pause' : 'Play'
    const c = $('.clip', el); c.hidden = !o.clip; if (o.clip) {c.style.left = 100 * o.clip[0] / D.end + '%'; c.style.width = 100 * (o.clip[1] - o.clip[0]) / D.end + '%'}
    card()
  })), () => ask('review', {}))
  pointer($('#pic'), () => D.lines, () => {card(); play({})})
  box(); card(); play({t: a.play?.[0] > 0 ? a.play[0] : 0})
  const L = $('#line'), seek = e => {const r = L.getBoundingClientRect(); play({t: Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * D.end})}
  L.onpointerdown = e => {L.setPointerCapture(e.pointerId); seek(e); L.onpointermove = seek}
  L.onpointerup = () => L.onpointermove = null
  const keys = e => {
    if (e.target.matches('input,select,textarea') || $('dialog[open]')) return
    const k = {ArrowLeft: () => play({t: t - 2}), ArrowRight: () => play({t: t + 2}), ',': () => play({step: -1}), '.': () => play({step: 1})}[e.key]
    if (e.key === ' ' && !e.target.matches('button')) {e.preventDefault(); play({play: !m?.playing})} else if (k) {e.preventDefault(); k()}
  }
  addEventListener('keydown', keys); off.push(() => removeEventListener('keydown', keys))
  el.onchange = e => {
    if (e.target.id === 'ft') {F.team = e.target.value; box()}
    if (e.target.id === 'fk') {F.kind = e.target.value; box()}
    if (e.target.id === 'rate') play({rate: +e.target.value})
  }
  el.onclick = async e => {
    const b = e.target.closest('[data-delnote],button,[data-rod]'); if (!b) return
    const d = b.dataset
    if ('back' in d) return go('games')
    if (d.delnote) {const N2 = D.notes.filter((_, i) => i !== +d.delnote); await ask('notes', {notes: N2}); D.notes = N2; cur = -1; return box()}
    if (d.i) clipAt(+d.i)
    if (d.t) {mode = d.t; $$('[data-t]', el).forEach(q => q.setAttribute('aria-selected', q === b)); box()}
    if ('play' in d) play({play: !m?.playing})
    if (d.s) play({step: +d.s})
    if (d.rod) {sel.pinned = sel.pinned === +d.rod ? null : +d.rod; card()}
    if ('gr' in d) {const on = !b.classList.contains('on'); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); play({graphics: on})}
    if ('fig' in d) {look.figures = !look.figures; b.classList.toggle('on', look.figures); b.setAttribute('aria-pressed', look.figures); play({})}
    if ('add' in d) {
      play({play: false})
      const box2 = document.createElement('div'); box2.className = 'stack panel'; box2.style.margin = '0 0 10px'
      box2.innerHTML = `<b>Note at ${clock(t)}</b><input type="text" aria-label="Title" placeholder="What did you see?"><textarea rows="2" aria-label="Text" placeholder="More, if you like"></textarea><div class="row"><button class="go">Save</button><button>Cancel</button></div>`
      b.closest('.row').after(box2); $('input', box2).focus()
      const at = t
      box2.onclick = async e => {
        e.stopPropagation(); const q = e.target.closest('button'); if (!q) return
        if (q.className === 'go') {const v = $('input', box2).value.trim(); if (!v) return $('input', box2).focus(); const N2 = [...D.notes, {t: at, t0: Math.max(0, at - 3), t1: Math.min(D.end, at + 2), kind: 'mine', mine: true, title: v, text: $('textarea', box2).value, red: 0, blue: 0}].sort((a, b) => a.t - b.t); toast('Saving the note'); await ask('notes', {notes: N2}); D.notes = N2; box()} else box2.remove()
      }
    }
    if ('ren' in d) {
      const h = $('#nm'), i = document.createElement('input'); i.type = 'text'; i.maxLength = 80; i.value = a.title || ''; i.placeholder = 'Name of this game'; i.setAttribute('aria-label', 'Name of this game'); i.className = 'grow'
      h.replaceWith(i); b.hidden = true; i.focus()
      let over = false; const end = async save => {if (over) return; over = true; const v = i.value.trim(); i.replaceWith(h); b.hidden = false; if (save && v !== (a.title || '')) {a.title = v; h.innerHTML = title(a); await ask('rename', {title: v})}}
      i.onkeydown = e => {if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false)}; i.onblur = () => end(true)
    }
    if ('exp' in d) $('#exp').showModal()
    if ('xexp' in d) $('#exp').close()
    if ('doexp' in d) {const v = k => $(`#exp [data-k=${k}]`).checked; b.disabled = true; toast('Taking it apart'); try {await ask('export', {file: D.file, tables: v('tables'), video: v('video'), clips: v('clips'), pictures: +$('#exp [data-n]').value}); $('#exp').close(); toast('Done'); ask('folder', {file: D.file})} finally {b.disabled = false}}
  }
}

// ------------------------------------------------------------ settings
const EVERY = {after: 'If the computer cannot keep up, pictures are skipped. The saved game is measured again with every picture, as soon as no camera and no video is running.',
  all: 'A video file is played slower instead. A camera cannot wait: its saved games are measured again afterwards.',
  skip: 'Up to four pictures are skipped for every one that is measured, and it stays like that.'}
PAGES.settings = el => {
  const s = A.settings, num = (k, n, t, v, a, b, st) => `<label class="f"><b>${n}</b><input type="number" data-set="${k}" value="${v}" min="${a}" max="${b}" step="${st}">${t ? `<small>${t}</small>` : ''}</label>`
  const pick = (k, n, t, v, L) => `<label class="f"><b>${n}</b><select data-set="${k}">${L.map(([a, b]) => `<option value="${a}" ${String(a) === String(v) ? 'selected' : ''}>${b}</option>`).join('')}</select>${t ? `<small>${t}</small>` : ''}</label>`
  el.innerHTML = `<h1 style="margin-bottom:14px">Settings</h1><div class="set">
  <div class="panel"><h2>Saved games</h2>${sw('save', 'Keep every match', 'As one file with video, positions, events and statistics', s.save)}${pick('quality', 'Video quality', 'Normal is about 0.5 GB for an hour of 720p. Best is made for training later.', s.quality, [[0, 'Small'], [1, 'Normal'], [2, 'Best']])}
  ${pick('every', 'Skipped pictures', EVERY[s.every], s.every, [['after', 'Measure after the match'], ['all', 'Never skip'], ['skip', 'Leave them out']])}
  <div class="f"><b>Folder</b><button data-folder>Change</button><small>${esc(s.games)}</small></div><p class="soft">${A.encoder ? `Video is written with ${esc(A.encoder)}${/264$/.test(A.encoder) && A.encoder.startsWith('lib') ? ' (processor)' : ' (graphics card)'}.` : '<b>ffmpeg is missing, so nothing can be saved: pip install imageio-ffmpeg</b>'}</p></div>
  <div class="panel"><h2>Picture that goes out</h2>${pick('height', 'Size', '', s.height, [[720, '1280 x 720'], [1080, '1920 x 1080']])}${pick('fps', 'Pictures per second', '', s.fps, [[25, '25'], [30, '30'], [50, '50'], [60, '60']])}${num('delay', 'Delay in seconds', 'Shots and goals are known about one second after they happen. With less delay the graphics come late.', s.delay, 0, 5, .1)}
  ${pick('place', 'Scoreboard', '', s.place, [['left', 'Top left'], ['middle', 'Top middle'], ['right', 'Top right']])}${num('limit', 'Possession clock is full after', 'Seconds', s.limit, 5, 60, 1)}</div>
  <div class="panel"><h2>Replay after a goal</h2>${num('replay.rate', 'Speed', '0.4 = 40% of the real speed', s.replay.rate, .1, 1, .05)}${num('replay.before', 'Starts before the shot', 'Seconds', s.replay.before, .5, 8, .1)}${num('replay.after', 'Ends after it', 'Seconds', s.replay.after, .2, 4, .1)}</div>
  <div class="panel"><h2>Camera and video</h2>${pick('size', 'Picture size', 'Used the next time a camera is opened', s.size, [['', 'As big as possible'], ['1920x1080', '1920 x 1080'], ['1280x720', '1280 x 720']])}${num('exposure', 'Exposure', 'Shorter makes a hard shot sharper. On Windows for example -7 (1/128 s). Empty: the camera decides.', s.exposure ?? '', -13, 10000, 1)}${num('focus', 'Focus', 'Empty: the camera decides', s.focus ?? '', 0, 255, 1)}
  <div class="f"><b>Table was moved</b><button data-find>Find it again</button><small>Normally noticed by itself</small></div></div>
  <div class="panel"><h2>Program</h2>${pick('theme', 'Colours', '', s.theme, [['auto', 'Like the computer'], ['light', 'Light'], ['dark', 'Dark']])}<div class="f"><b>End FoosEye</b><button data-quit>End</button><small>A match that is running is saved first</small></div><p class="soft">FoosEye ${esc(A.version)}</p></div></div>`
  update = () => {}
  el.onchange = async e => {
    const k = e.target.dataset.set || e.target.dataset.k; if (!k) return
    let v = e.target.type === 'checkbox' ? e.target.checked : e.target.type === 'number' ? (e.target.value === '' ? null : +e.target.value) : /^-?\d+$/.test(e.target.value) ? +e.target.value : e.target.value
    if (k.startsWith('replay.')) {if (v == null) return; s.replay[k.slice(7)] = v; await ask('settings', {replay: s.replay})} else {if (v == null && !['exposure', 'focus'].includes(k)) return; s[k] = v; await ask('settings', {[k]: v})}
    if (k === 'theme') theme()
    if (k === 'every') $('small', e.target.closest('label')).textContent = EVERY[v]
  }
  el.onclick = async e => {
    const b = e.target.closest('button'); if (!b) return
    if ('folder' in b.dataset) {const d = await ask('games_folder'); if (d) {A = await get('about'); go('settings')}}
    if ('find' in b.dataset) {await ask('find_table'); toast('Looking for the table again')}
    if ('quit' in b.dataset) {await ask('stop_program'); document.body.innerHTML = '<p style="padding:40px">FoosEye has ended. You can close this window.</p>'}
  }
}
function theme() {const t = A.settings.theme; if (t === 'auto') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = t}

A = await get('about'); theme()
await refresh()
setInterval(refresh, 700)
go('live')
