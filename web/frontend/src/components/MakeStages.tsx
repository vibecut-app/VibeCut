import { Spinner, cx } from '../ui'
import { foundLine, type Found } from '../firstRun'

/** The steps a Make really goes through, in the order make.py runs them.
 *  Only what the server reports is shown: no timer pretends to know more. */
const STEPS: [string, string][] = [
  ['choosing', 'Choosing the moments'],
  ['music', 'Finding music and its drop'],
  ['words', 'Writing the captions'],
  ['checking', 'Checking its own edit'],
  ['landing', 'Putting it on your timeline'],
]


export function MakeStages({ job }: { job: { stage: string; line?: string; done: number; total: number; elapsed: number; found?: Found } }) {
  const at = STEPS.findIndex(([k]) => k === job.stage)
  const now = at < 0 ? 0 : at
  // the AI's own check only happens on an AI-planned Make: list it once it is reached
  const steps = STEPS.filter(([k], i) => k !== 'checking' || i <= now)
  return (
    <ol className="space-y-2" aria-label="Making your video">
      {steps.map(([k, label]) => {
        const i = STEPS.findIndex(([x]) => x === k)
        const state = job.stage === 'done' || i < now ? 'done' : i === now && job.stage !== 'queued' ? 'now' : 'next'
        return (
          <li key={k} className="flex items-center gap-2.5 text-[13px]">
            <span className="grid size-5 place-items-center">
              {state === 'done' ? (
                <svg width="16" height="16" viewBox="0 0 16 16" aria-label="done" className="text-accent"><path d="M3.5 8.5l3 3 6-7" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" /></svg>
              ) : state === 'now' ? <Spinner /> : <span className="size-1.5 rounded-full bg-zinc-600" aria-hidden />}
            </span>
            <span className={cx(state === 'now' ? 'font-medium text-zinc-100' : state === 'done' ? 'text-zinc-300' : 'text-zinc-400')}>
              {label}
              {state === 'now' && job.total > 0 && <span className="ml-1.5 tabular-nums text-zinc-400">{job.done} of {job.total}</span>}
              {state === 'done' && foundLine(k, job.found) && <span className="ml-1.5 text-zinc-100">· {foundLine(k, job.found)}</span>}
            </span>
          </li>
        )
      })}
      <li className="pl-[30px] text-[12px] tabular-nums text-zinc-400">{Math.round(job.elapsed)} s so far</li>
    </ol>
  )
}
