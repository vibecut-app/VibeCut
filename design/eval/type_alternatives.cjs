// The browser half of type_alternatives.py: the real app in a headless Chrome
// over its own debugging port (no packages). For each project: the player at
// each moment, as a picture, then Export, "Export video", and the job's id.
const { spawn } = require('child_process')
const fs = require('fs')
const path = require('path')
const jobs = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'))
const sleep = (ms) => new Promise((r) => setTimeout(r, ms))
const SIZE = { wide: [1920, 1080], tall: [1080, 1920], short: [1080, 1920] }
;(async () => {
  const dir = path.join(jobs.out, 'chrome')
  const chrome = spawn(jobs.chrome, ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${dir}`, '--no-first-run',
    ...(process.platform === 'linux' ? ['--no-sandbox'] : []), 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] })
  const ws = await new Promise((ok, no) => {
    let s = ''
    chrome.stderr.on('data', (d) => { s += d; const m = s.match(/ws:\/\/\S+/); if (m) ok(m[0]) })
    setTimeout(() => no(new Error('no browser: ' + s)), 30000)
  })
  const sock = new WebSocket(ws)
  await new Promise((r) => { sock.onopen = r })
  let n = 0
  const waits = new Map()
  sock.onmessage = (e) => { const m = JSON.parse(e.data); if (waits.has(m.id)) { waits.get(m.id)(m); waits.delete(m.id) } }
  let session
  const send = (method, params = {}) => new Promise((ok, no) => {
    waits.set(++n, (m) => m.error ? no(new Error(method + ': ' + m.error.message)) : ok(m.result))
    sock.send(JSON.stringify({ id: n, method, params, ...(session ? { sessionId: session } : {}) }))
  })
  const { targetId } = await send('Target.createTarget', { url: 'about:blank' })
  session = (await send('Target.attachToTarget', { targetId, flatten: true })).sessionId
  await send('Page.enable')
  const js = async (expression) => {
    const r = await send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true })
    if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 400))
    return r.result.value
  }
  const until = async (expr, ms = 60000) => {
    for (const t0 = Date.now(); Date.now() - t0 < ms; await sleep(200)) { const v = await js(expr); if (v) return v }
    await shot('stuck'); throw new Error('waited for ' + expr)
  }
  const shot = async (name, clip) => fs.writeFileSync(path.join(jobs.out, name + '.png'),
    Buffer.from((await send('Page.captureScreenshot', { format: 'png', ...(clip ? { clip } : {}) })).data, 'base64'))
  await send('Page.addScriptToEvaluateOnNewDocument', { source: `
    const f = window.fetch; window.fetch = async (...a) => { const r = await f(...a);
      if (String(a[0]?.url ?? a[0]).endsWith('/api/export') && (a[1]?.method === 'POST')) r.clone().json().then((j) => { window.__job = j.id }); return r }` })
  const out = []
  try {
    for (const m of jobs.made) {
      await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1000, deviceScaleFactor: 1, mobile: false })
      await js(`fetch('${jobs.base}/api/projects/${m.pid}/open', { method: 'POST' }).catch(() => 0)`).catch(() => 0)
      await send('Page.navigate', { url: 'about:blank' })
      await send('Page.navigate', { url: `${jobs.base}/#/p/${m.pid}/frames` })
      // as many pixels as the file has: small text is hinted differently on a small canvas
      const range = `document.querySelector('input[aria-label="Where in the video"]')`
      await until(`!!${range}`)
      const [W] = SIZE[m.fmt]
      const canvas = `[...document.querySelectorAll('canvas')].find((c) => c.className.includes('z-[5]'))`
      const wide = await js(`${canvas}.getBoundingClientRect().width`)
      const dpr = W / wide
      await send('Emulation.setDeviceMetricsOverride', { width: 1600, height: 1000, deviceScaleFactor: dpr, mobile: false })
      await send('Page.reload')
      await sleep(1000)
      await until(`!!${range}`)
      await sleep(2500)
      for (const t of jobs.look) {
        await js(`(() => { const r = ${range}; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set.call(r, ${t});
          r.dispatchEvent(new Event('input', { bubbles: true })) })()`)
        await sleep(2200)
        const b = JSON.parse(await js(`(() => { const c = ${canvas};
          const r = c.getBoundingClientRect(); return JSON.stringify({ x: r.x, y: r.y, width: r.width, height: r.height }) })()`))
        await shot(`${m.face}-${m.fmt}-${t}-preview`, { ...b, scale: W / b.width / dpr })
      }
      const press = (re, where) => js(`(() => { const b = [...${where}.querySelectorAll('button')].find((b) => ${re}.test(b.textContent.trim()) && !b.disabled); b?.click(); return !!b })()`)
      if (!await press('/^Export/', 'document')) throw new Error('no Export')
      await until(`!!document.querySelector('[role=dialog]')`)
      await sleep(800)
      if (!await press('/^Export video/', 'document.querySelector("[role=dialog]")')) { await shot('stuck'); throw new Error('no Export video') }
      const job = await until('window.__job')
      let s
      for (;;) { s = JSON.parse(await js(`fetch('/api/export/${job}').then((r) => r.text())`)); if (['done', 'error', 'cancelled'].includes(s.stage)) break; await sleep(1000) }
      if (s.stage !== 'done') throw new Error(JSON.stringify(s).slice(0, 400))
      out.push({ ...m, job })
      console.log(m.face, m.fmt, 'exported')
    }
    fs.writeFileSync(path.join(jobs.out, 'made.json'), JSON.stringify(out))
  } finally { chrome.kill() }
  process.exit(0)
})().catch((e) => { console.error(e); process.exit(1) })
