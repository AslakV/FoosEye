// Pictures with numbers from the program: [length of the numbers][length of the picture][numbers][picture], again and again
export function feed(name, show) {
  let stop = false, ctl
  async function run() {
    while (!stop) {
      ctl = new AbortController()
      try {
        const r = (await fetch('/feed/' + name, {signal: ctl.signal})).body.getReader()
        let have = [], size = 0
        const take = async n => {
          while (size < n) {
            const {done, value} = await r.read()
            if (done) throw 0
            have.push(value); size += value.length
          }
          const out = new Uint8Array(n)
          let at = 0
          while (at < n) {
            const a = have[0], k = Math.min(a.length, n - at)
            out.set(a.subarray(0, k), at)
            at += k
            if (k === a.length) have.shift(); else have[0] = a.subarray(k)
          }
          size -= n
          return out
        }
        while (!stop) {
          const h = new DataView((await take(8)).buffer), a = h.getUint32(0), b = h.getUint32(4)
          if (!a && !b) continue
          const o = JSON.parse(new TextDecoder().decode(await take(a)))
          show(o, await take(b))
        }
      } catch (e) {}
      if (!stop) await new Promise(f => setTimeout(f, 700))
    }
  }
  run()
  return () => {stop = true; ctl && ctl.abort()}
}

// Draws the newest picture. While one is being unpacked, the ones in between are left out.
export function painter(canvas, draw) {
  const x = canvas.getContext('2d')
  let busy = false, next = null
  async function go() {
    busy = true
    while (next) {
      const [o, b] = next
      next = null
      try {
        const im = await createImageBitmap(new Blob([b], {type: 'image/jpeg'}))
        if (canvas.width !== im.width || canvas.height !== im.height) {canvas.width = im.width; canvas.height = im.height}
        draw(x, o, im)
        im.close()
      } catch (e) {}
    }
    busy = false
  }
  return (o, b) => {next = [o, b]; if (!busy) go()}
}
