import { useRef, useState } from 'react'
import { api } from '../api'
import type { Session } from '../types'
import { uid } from '../format'

// A clip whose file has moved since it was read (renamed, a drive unplugged):
// said once, on every page of the video, with a way to point at the file
// again. Before this the shot was black in the preview and nothing said why.

export type Missing = { id: string; name: string; path: string; in_edit: boolean }

export function MissingClips({ missing, onSession, hosted }: {
  missing: Missing[]
  onSession: (s: Session) => void
  hosted: boolean
}) {
  const input = useRef<HTMLInputElement>(null)
  const [which, setWhich] = useState<Missing | null>(null)
  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)
  if (!missing.length) return null
  const first = missing.find((m) => m.in_edit) ?? missing[0]
  const more = missing.length - 1
  const pick = (m: Missing) => { setWhich(m); setErr(null); input.current?.click() }
  const picked = async (file: File | undefined) => {
    if (!file || !which) return
    setBusy(true); setErr(null)
    try {
      let path = ''
      if (!hosted) {
        const loc = await api.locate([{ name: file.name, size: file.size, mtime: file.lastModified, relpath: file.name }])
        path = loc.resolved[file.name] ?? ''
      }
      if (!path) path = (await api.upload(file, file.name, uid())).path
      onSession(await api.relink(which.id, path))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
      if (input.current) input.current.value = ''
    }
  }
  return (
    <div role="alert" className="flex flex-wrap items-center gap-x-3 gap-y-1 border-b border-amber-500/30 bg-amber-500/10 px-4 py-2 text-[13px] text-amber-100">
      <span>
        <span className="font-medium">Can’t find {first.name}</span>
        {first.in_edit ? ', so its shot shows black and can’t be exported.' : '. It isn’t in the video, but it can’t be used until it’s back.'}
        {more > 0 && ` ${more} more clip${more === 1 ? ' is' : 's are'} missing too.`}
        {' '}It was at <span className="mono text-amber-200/90">{first.path}</span>.
      </span>
      <div className="flex-1" />
      {err && <span className="text-red-300">{err}</span>}
      {missing.slice(0, 3).map((m) => (
        <button key={m.id} type="button" disabled={busy} onClick={() => pick(m)}
                className="h-7 rounded-md border border-amber-300/40 px-2.5 text-[12.5px] font-medium text-amber-50 hover:bg-amber-500/20 disabled:opacity-60">
          {busy && which?.id === m.id ? 'Checking…' : missing.length === 1 ? 'Find it' : `Find ${m.name}`}
        </button>
      ))}
      <input ref={input} type="file" accept="video/*,image/*,.mov,.mp4,.m4v,.heic" className="hidden"
             onChange={(e) => picked(e.target.files?.[0])} />
    </div>
  )
}
