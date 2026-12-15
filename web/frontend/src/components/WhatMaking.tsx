import { useRef, useState } from 'react'
import type { MakeJob, Making } from '../api'
import { Button, Dialog, Notice } from '../ui'
import { MakeStages } from './MakeStages'
import { MAKING, musicIsSlow, STEP_WORDS } from '../firstRun'

// The one question before the first video (the beta's first run): what are we
// making? One tap, or skip it. Each answer is only picks that already exist
// (backend brief.MAKING: a frame, a look, a vibe, a pace); everything else is
// read from the clips, as it always was. While the video is made the dialog
// shows the steps the server reports, nothing else; when making fails it
// says which step, that the clips are untouched, and offers the same again.



export type FirstMake = {
  busy: boolean; job: MakeJob | null
  failed: { message: string; at: string | null; making: Making } | null
}

export function WhatMaking({ state, clips, onPick, onTalk, onMore, onClose, onSkipMusic }: {
  onSkipMusic: (job: MakeJob) => Promise<void>   // the song search is slow: make the video now, with no song
  state: FirstMake; clips: number
  onPick: (m: Making) => void     // an answer, or 'skipped'
  onTalk: () => void              // the Story workspace: talk the footage through first
  onMore: () => void              // the picks dialog: frame, look, vibe, music
  onClose: () => void
}) {
  const { busy, job, failed } = state
  // when the song search began, on the job's own clock: after a while the dialog offers the video without one
  const musicSince = useRef<number | null>(null)
  const [skipping, setSkipping] = useState(false)
  if (busy && job?.stage === 'music') { if (musicSince.current == null) musicSince.current = job.elapsed }
  else { musicSince.current = null; if (skipping) setSkipping(false) }
  const slow = !!job && busy && musicIsSlow(job.stage, musicSince.current, job.elapsed)
  if (busy) {
    return (
      <Dialog title="Making your video" sub={`From your ${clips} clip${clips === 1 ? '' : 's'}. They stay exactly as they are.`} onClose={onClose} busy width={460}>
        {job ? <div className="rounded-lg border border-line bg-zinc-950 px-4 py-3"><MakeStages job={job} /></div>
          : <p className="text-[14px] text-zinc-200">Starting…</p>}
        {slow && job && (
          <div className="mt-3 flex flex-wrap items-center gap-3">
            <p className="min-w-0 flex-1 text-[13px] leading-snug text-zinc-200">Finding a song can take a few minutes the first time. You can add one later.</p>
            <Button variant="secondary" disabled={skipping}
                    onClick={async () => { setSkipping(true); try { await onSkipMusic(job) } catch { setSkipping(false) } }}>
              {skipping ? 'Making it without music…' : 'Make it without music'}
            </Button>
          </div>
        )}
      </Dialog>
    )
  }
  if (failed) {
    return (
      <Dialog title="That didn’t make a video" onClose={onClose} width={480}
              footer={<>
                <Button variant="secondary" onClick={onMore}>Change the picks</Button>
                <Button variant="primary" onClick={() => onPick(failed.making)}>Try again</Button>
              </>}>
        <Notice tone="bad">
          It stopped{failed.at && STEP_WORDS[failed.at] ? ` while ${STEP_WORDS[failed.at]}` : ''}: {failed.message}
        </Notice>
        <p className="mt-3 text-[14px] leading-relaxed text-zinc-200">
          Your {clips} clip{clips === 1 ? ' is' : 's are'} still here and nothing was changed. Try again, or change the frame and the look first.
        </p>
      </Dialog>
    )
  }
  return (
    <Dialog title="What are we making?" sub="One tap, or skip it. Everything else is read from your clips, and all of it can be changed after." onClose={onClose} width={520}
            footer={<>
              <button type="button" onClick={onTalk} className="mr-auto text-[13px] text-accent hover:underline">Talk it through first</button>
              <Button variant="ghost" onClick={onMore}>More choices</Button>
              <Button variant="secondary" onClick={() => onPick('skipped')}>Skip, just make it</Button>
            </>}>
      <div className="grid grid-cols-2 gap-2" role="group" aria-label="What are we making?">
        {MAKING.map((m) => (
          <button key={m.id} type="button" onClick={() => onPick(m.id)}
                  className="flex min-h-[64px] flex-col items-start justify-center gap-1 rounded-lg border border-line bg-zinc-950 px-3.5 py-3 text-left transition-colors hover:border-accent hover:bg-raised focus-visible:border-accent">
            <span className="text-[14px] font-medium text-zinc-50">{m.label}</span>
            <span className="text-[13px] leading-snug text-zinc-300">{m.line}</span>
          </button>
        ))}
      </div>
    </Dialog>
  )
}
