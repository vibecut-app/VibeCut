// The one place the page reports what happened (backend analytics.py is the
// adapter; PostHog only ever hears from the server, and only with a key).
// What may be said is a short list of events with numbers, yes / no and
// short codes: never a file name, a typed word, a caption or a picture.
// Nothing is captured by itself: no clicks, no screen recording.

export type PageEvent = 'home_viewed' | 'start_chosen' | 'feedback_asked' | 'export_opened' | 'action_failed'
type Value = string | number | boolean

/** the properties each event may carry (the server drops anything else too) */
export const ALLOWED: Record<PageEvent, readonly string[]> = {
  home_viewed: ['films', 'sample_ready', 'signed_in'],
  start_chosen: ['way'],          // clips | sample | folder | drop
  feedback_asked: ['where'],
  export_opened: [],              // the server adds whether it is the sample
  action_failed: ['what', 'status'],
}

const CODE = /^[A-Za-z0-9_.:-]{1,40}$/

/** Only what the table lists, and only numbers, yes / no or a short code (no spaces, so never a sentence or a path). */
export function clean(event: PageEvent, props: Record<string, unknown> = {}): Record<string, Value> {
  const out: Record<string, Value> = {}
  for (const k of ALLOWED[event] ?? []) {
    const v = props[k]
    if (typeof v === 'boolean' || (typeof v === 'number' && Number.isFinite(v))) out[k] = v
    else if (typeof v === 'string' && CODE.test(v)) out[k] = v
  }
  return out
}

/** Fire and forget: reporting never slows the page down and never shows an error. */
export function track(event: PageEvent, props: Record<string, unknown> = {}): void {
  try {
    fetch('/api/analytics', { method: 'POST', headers: { 'content-type': 'application/json' }, keepalive: true,
                              body: JSON.stringify({ event, props: clean(event, props) }) }).catch(() => {})
  } catch { /* never the page's problem */ }
}
