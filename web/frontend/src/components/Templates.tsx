import { useEffect, useState } from 'react'
import { api, type Template, type TemplateJob } from '../api'
import { Button, inputCls } from '../ui'

// The templates folder (templates.py; sarah, 2026-11-30: "make this template 1 in template folder
// in vibecut that is allowed to learn"): a video she loves, followed shot for shot with her clips,
// its cuts on its song's hits, its framed pictures over a scene that keeps playing.
// One click makes the video; it lands with the project's exports.
export function Templates() {
  const [list, setList] = useState<Template[] | null>(null)
  const [job, setJob] = useState<TemplateJob | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [adding, setAdding] = useState<{ source: string; name: string; allowed: boolean; busy: boolean } | null>(null)
  const load = () => api.templates().then(setList, () => setList([]))
  useEffect(() => { load() }, [])

  const make = async (t: Template) => {
    setErr(null)
    try {
      let j = await api.templateMake(t.id)
      setJob(j)
      while (j.stage === 'filling' || j.stage === 'rendering') {
        await new Promise((r) => window.setTimeout(r, 1200))
        j = await api.templateJob(j.id)
        setJob(j)
      }
      if (j.stage === 'error') throw new Error(j.error ?? 'Could not make it')
    } catch (e) { setErr((e as Error).message); setJob(null) }
  }
  const add = async () => {
    if (!adding) return
    setAdding({ ...adding, busy: true }); setErr(null)
    try {
      await api.templateLearn({ source: adding.source.trim(), name: adding.name.trim(), allowed: adding.allowed })
      setAdding(null); await load()
    } catch (e) { setErr((e as Error).message); setAdding((a) => a && { ...a, busy: false }) }
  }

  if (!list) return null
  const running = job && (job.stage === 'filling' || job.stage === 'rendering')
  return (
    <div>
      <div className="mb-1.5 text-[11px] font-semibold uppercase tracking-wider text-muted">Or follow a template</div>
      <div className="flex flex-col gap-1.5">
        {list.map((t) => (
          <div key={t.id} className="flex flex-wrap items-center gap-2 rounded-lg border border-line px-2.5 py-1.5">
            <span className="font-serif text-[14px] text-zinc-100">{t.name}</span>
            <span className="text-[11px] text-muted">
              {Math.round(t.seconds)} s · {t.shots} shots · {t.flashes} quick · {t.framed} framed · {t.frame === 'wide' ? 'wide' : 'vertical'}
            </span>
            <span className="flex-1" />
            <Button size="sm" variant="primary" disabled={!!running} onClick={() => make(t)}>Make it like this</Button>
            {!t.song && (
              <p className="w-full font-serif text-[12px] text-amber-300">
                Its song isn't on this computer yet: add the template's video once (below, same name) to bring it. Until then it's made without music.
              </p>
            )}
          </div>
        ))}
      </div>
      {running && (
        <p className="mt-1 text-[11px] text-muted">
          {job!.stage === 'filling' ? 'Choosing a clip for each shot…' : `Putting it together… ${Math.round(job!.done * 100)}%`} · {Math.round(job!.elapsed)} s
        </p>
      )}
      {job?.stage === 'done' && job.result && (
        <div className="mt-2">
          <video src={`/api/templates/jobs/${job.id}/file`} controls autoPlay playsInline className="max-h-72 w-full rounded-lg bg-black" />
          <p className="mt-1 font-serif text-[13px] text-zinc-300">
            {job.result.shots} shots in {job.result.seconds.toFixed(1)} s, cut on the song's hits{job.result.song ? '' : ' (no music: add the template video to bring its song)'}. Saved with your videos.
            {' '}<a className="text-accent hover:underline" href={`/api/templates/jobs/${job.id}/file`} download>Download</a>
          </p>
        </div>
      )}
      {!adding ? (
        <button type="button" className="mt-1.5 text-[12px] text-accent hover:underline"
                onClick={() => setAdding({ source: '', name: list.find((t) => !t.song)?.name ?? '', allowed: false, busy: false })}>
          + Add a template from a video…
        </button>
      ) : (
        <div className="mt-1.5 rounded-lg border border-line p-2">
          <input value={adding.name} onChange={(e) => setAdding({ ...adding, name: e.target.value })} placeholder="Its name, e.g. Template 2"
                 className={`w-full py-1 text-[12px] ${inputCls}`} />
          <input value={adding.source} onChange={(e) => setAdding({ ...adding, source: e.target.value })} spellCheck={false}
                 placeholder="The video on this Mac, e.g. ~/Desktop/template.mov"
                 className={`mt-1 w-full py-1 font-mono text-[11px] ${inputCls}`} />
          <label className="mt-1 flex items-center gap-2 text-[12px] text-zinc-300">
            <input type="checkbox" checked={adding.allowed} onChange={(e) => setAdding({ ...adding, allowed: e.target.checked })} />
            Its song is free for me to use (keep it for my videos)
          </label>
          <div className="mt-1.5 flex items-center gap-2">
            <Button size="sm" variant="primary" onClick={add} disabled={adding.busy || !adding.name.trim() || !adding.source.trim()}>
              {adding.busy ? 'Learning it…' : 'Learn it'}
            </Button>
            <Button size="sm" variant="ghost" onClick={() => setAdding(null)}>Cancel</Button>
            <span className="text-[10px] text-muted">Only its cuts and layout are kept, never its pictures.</span>
          </div>
        </div>
      )}
      {err && <p className="mt-1 text-[11px] text-rose-300">{err}</p>}
    </div>
  )
}
