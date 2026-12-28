// Pointing at rods, and marking them on the picture. Used by the window and by the pop-out.
export const sel = {hover: null, pinned: null}                // the rod under the pointer, and the one that was clicked
const RGB = {red: '#ff8078', blue: '#74b6ff'}
function rodAt(L, x, y) {                                     // which rod is under the pointer?
  let best = null, near = 380
  for (const r of L || []) {
    const [[ax, ay], [bx, by]] = r.line, dx = bx - ax, dy = by - ay, f = Math.max(-.12, Math.min(1.12, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    const d = Math.hypot(x - ax - f * dx, (y - ay - f * dy))
    if (d < near) {near = d; best = r.rod}
  }
  return best
}
export function pointer(c, lines, change) {
  const at = e => {const r = c.getBoundingClientRect(), k = Math.min(r.width / c.width, r.height / c.height), w = c.width * k, h = c.height * k; return rodAt(lines(), (e.clientX - r.left - (r.width - w) / 2) / w * 1e4, (e.clientY - r.top - (r.height - h) / 2) / h * 1e4)}
  c.onpointermove = e => {const r = at(e); if (r !== sel.hover) {sel.hover = r; c.style.cursor = r == null ? '' : 'pointer'; change()}}
  c.onpointerleave = () => {sel.hover = null; c.style.cursor = ''; change()}
  c.onclick = e => {const r = at(e); sel.pinned = r === sel.pinned ? null : r; change()}
}
// Loading: what is being done and how far it is, in the middle of the picture. Needs load.css
const text = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]))
export const isLoading = (S, shown) => S.state === 'opening' || S.state === 'searching' && !(S.live && shown) || S.state === 'running' && S.pos == null
export function loadingBox(S) {
  const L = S.loading || {text: 'Opening the video'}, p = L.part, step = S.state === 'opening' ? 1 : S.state === 'searching' ? 2 : 3
  const name = S.title || (/^\d+$/.test(S.source || '') ? 'Camera ' + S.source : /^https?:.*youtu/.test(S.source || '') ? 'YouTube video' : (S.source || '').split(/[\\/]/).pop())
  return `<div class="load" role="status"><h2>${text(L.text)}</h2>${p == null ? '' : `<b class="pc">${Math.floor(100 * p)}%</b>`}<div class="bar ${p == null ? 'wait' : ''}"><i${p == null ? '' : ` style="width:${100 * p}%"`}></i></div>
    <p>${text(L.more || (step === 2 ? 'This takes about half a minute.' : ''))}</p><p class="name">${text(name)}</p><small>Step ${step} of 3: ${['get the video', 'find the table', 'start'][step - 1]}</small></div>`
}

// Returns the function that draws the chosen rod on the picture. look: for a saved game, where the window itself draws the ball and all figures
export function marks(lines, look) {
  return (x, m, w, h) => {
    const X = v => v / 1e4 * w, Y = v => v / 1e4 * h, k = h / 1080, R = sel.hover ?? sel.pinned
    if (!m.figures) return
    x.lineCap = 'round'; x.lineJoin = 'round'
    for (const r of lines() || []) {
      if (r.rod === R) {
        x.beginPath(); r.field.forEach(([a, b], i) => i ? x.lineTo(X(a), Y(b)) : x.moveTo(X(a), Y(b))); x.closePath()
        x.fillStyle = '#d39a4e73'; x.fill()
      }
      const f = m.figures[r.rod]
      if (!f || r.rod !== R && !look?.figures) continue
      x.strokeStyle = RGB[r.team]; x.lineWidth = 4 * k
      f[0].forEach((p, i) => {x.beginPath(); x.moveTo(X(p[0]), Y(p[1])); x.lineTo(X(f[1][i][0]), Y(f[1][i][1])); x.stroke()})
      x.fillStyle = '#fff'; f[0].forEach(p => {x.beginPath(); x.arc(X(p[0]), Y(p[1]), 5 * k, 0, 7); x.fill()})
    }
    if (look && m.ball) {x.strokeStyle = '#78e65a'; x.lineWidth = 3 * k; x.beginPath(); x.arc(X(m.ball[0]), Y(m.ball[1]), 20 * k, 0, 7); x.stroke()}
  }
}
