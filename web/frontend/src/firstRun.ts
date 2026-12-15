// The beta's first run, the parts that are only words and numbers (so they can be tested without a page):
// the one question's answers, the quick edits, the three answers to "would you actually post this?",
// when that question may be asked, and what a finished Make step is said to have found.
import type { Making, PostAnswer, QuickAction } from './api'

export const MAKING: { id: Exclude<Making, 'skipped'>; label: string; line: string }[] = [
  { id: 'day', label: 'A day in my life', line: 'The day as it went, warm and unhurried' },
  { id: 'travel', label: 'Travel diary', line: 'Place by place, with a film look' },
  { id: 'cinematic', label: 'Cinematic recap', line: 'Slower, with speed ramps' },
  { id: 'talking', label: 'Talking vlog', line: 'What you say leads, calm cuts' },
  { id: 'reel', label: 'Instagram Reel', line: 'Vertical, under 90 seconds' },
  { id: 'surprise', label: 'Surprise me', line: 'Read it all from the clips' },
]

/** the step a Make was on when it stopped, in the words MakeStages uses */
export const STEP_WORDS: Record<string, string> = {
  queued: 'getting started', choosing: 'choosing the moments', music: 'finding music', words: 'writing the captions',
  checking: 'checking its own edit', landing: 'putting it on your timeline',
}

export const QUICK: { id: QuickAction; label: string }[] = [
  { id: 'too_slow', label: 'Too slow' },
  { id: 'too_chaotic', label: 'Too chaotic' },
  { id: 'slideshow', label: 'Feels like a slideshow' },
  { id: 'personality', label: 'More personality' },
  { id: 'talking', label: 'More talking' },
  { id: 'less_text', label: 'Less text' },
  { id: 'music', label: 'Change the music' },
  { id: 'direction', label: 'Try another direction' },
]

export const POST_ANSWERS: { id: PostAnswer; label: string }[] = [
  { id: 'yes', label: 'Yes, right now' },
  { id: 'changes', label: 'With a few changes' },
  { id: 'no', label: 'Probably not' },
]

/** how much of the video has to have played before the question is asked */
export const WATCHED_S = 8
export const watchedEnough = (played: number, total: number) => total > 0 && played >= Math.min(WATCHED_S, total * 0.6)

export type Found = { moments?: number; clips?: number; song?: string; captions?: number }
const n = (k: number, word: string) => `${k} ${word}${k === 1 ? '' : 's'}`
/** What a finished step found, in a few words, from the numbers the server reports (nothing when it reported none). */
export function foundLine(step: string, f: Found | undefined): string {
  if (!f) return ''
  if (step === 'choosing' && f.moments != null) return f.clips ? `${n(f.moments, 'moment')} from ${n(f.clips, 'clip')}` : n(f.moments, 'moment')
  if (step === 'music' && f.song != null) return f.song ? `“${f.song}”` : 'none this time'
  if (step === 'words' && f.captions != null) return f.captions ? n(f.captions, 'caption') : 'no captions'
  return ''
}

/** how long the song search may run before the dialog offers the video without one */
export const SLOW_MUSIC_S = 8
export const musicIsSlow = (stage: string, since: number | null, elapsed: number) =>
  stage === 'music' && since != null && elapsed - since >= SLOW_MUSIC_S
