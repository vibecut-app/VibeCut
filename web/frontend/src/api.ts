import type { SetupData } from './components/Setup'
import type { FaceArea } from './overlayDraw'
import type { MakeShow } from './makeShow'
import type { Peaks } from './waves'
import type { MotionCatalogue, MotionSuggest, FamilyFull, VersionCompare, VersionMoment, VersionScene, CaptionVoice, Habit, Capabilities, GraphicPiece, ProfileStart, StickerKind, Resource, ResourceFolder, ResourceKind, StartPicks, CutData, CutReport, ExportJob, ShipCheckState, ShipTold, ReelTechniques, Job, LengthSlider, LookFit, PrefClass, Project, ProjectMeta, RefCard, RefJob, RefSummary, Session, StyleAnswers, StyleQuestion, TalkState } from './types'

// songs to swap between (songs.py), transition sounds (sfx.py), a trending sound as a guide (trend.py)
export type Song = { id: string; title: string; duration: number; bpm: number; in: number; credit: string | null; why: string; audio: string; in_use: boolean; score: number | null }
export type TrendJob = { id: string; stage: 'fetching' | 'reading' | 'done' | 'error'; error: string | null; title: string | null; bpm: number | null; elapsed: number }
export type SongOptions = {
  status: 'none' | 'looking' | 'ready'; songs: Song[]; why: string | null; rebuilds: boolean; sfx: number
  sounds: { id: string; title: string; dur: number }[]; trend: TrendJob | null; can_link: boolean
  // a song dropped in from YouTube's Audio Library (ytlib.py): where it is, how many so far
  library?: { url: string; tracks: number }
}
export type LibraryLicence = 'standard' | 'cc-by'

// The Director (backend director.py): a talk about the footage before it is cut
export type DirectorAsk = {
  id: string; kind: 'highlight' | 'laugh' | 'unclear' | 'about' | 'ending'; scene: string; title: string; time: string; place: string | null
  question: string; why: string; hints: string[]; chips: { id: string; label: string }[]
  shot: string; clip: string; t0: number; t1: number; thumb: string; video: string
  state: 'open' | 'answered' | 'skipped'; fact: string | null
  follow: string | null     // with AI: one more thing it asked about her answer, waiting for her
}
// Every scene as something to look at and talk about (director.moments): the talk's own questions and any scene
// she picks herself, with what it is for in the video and who said so
export type DirectorMoment = DirectorAsk & {
  n: number; seconds: number; labels: string[]; clips: number
  recommended: boolean                 // one of the few the talk would ask about by itself
  emphasis: 'highlight' | 'leave_out' | 'quiet' | 'say' | null
  purpose: string; by: 'you' | 'read' | 'vibecut'   // confirmed by her / read from her free words / only suggested from the footage
  said: string; line: string; voice: boolean; share: number
}
export type DirectorVoice = { seconds: number; use: boolean; audio: string }
export type DirectorFact = {
  id: string; ask: string | null; scene: string; title: string; time: string; text: string; chip: string | null
  said: 'typed' | 'spoken' | 'chip'; means: { highlight?: boolean; leave_out?: boolean; ending?: 'quiet' | 'say' }
  read: 'chip' | 'rules' | 'ai' | 'you' | null; voice: DirectorVoice | null
  kind: string | null       // 'story': found by AI in the story she told, not asked about
  line: string              // with AI: the words of hers it picked for the screen
  more: { q: string; text: string }[]   // what it asked next, and what she said
  does: string | null       // what this answer does to the cut, said back under it (or that it changes nothing)
  want: string | null       // it was only about the whole video (wants): not read again as about its scene
}
/** something she said about the whole video ("keep it in the order I filmed it"), with what it does */
export type DirectorWant = { what: 'order'; value: 'time' | 'free'; text: string; fact: string | null; says: string }
export type DirectorData = {
  opening: string; mode: 'tell' | 'talk' | 'surprise' | null; done: boolean
  scenes: { id: string; n: number; title: string; place: string | null; time: string; seconds: number; labels: string[]; thumb: string; clips: number }[]
  asks: DirectorAsk[]; moments: DirectorMoment[]; facts: DirectorFact[]
  story: { text: string; said: 'typed' | 'spoken'; voice: DirectorVoice | null } | null
  wants: DirectorWant[]   // what she said about the whole video
  will: string[]          // what Make will do with it, in plain words
  can_hear: boolean; ai: boolean; made: boolean
  // with the AI switch on: what a talk read by AI costs (dollars an answer, and at most), and where an agreed one stands
  talk_ai: { per: number; most: number; calls: number; model: string; agreed: boolean; ok: number | null; spent: number; left: boolean } | null
  note?: string | null    // why AI didn't read the last answer (used up, switched off, unreachable)
}

// Match my clips (backend match.py): what it would change, shot by shot, before anything changes
export type MatchRead = { m: number; grey: number; rg: number | null; bg: number | null }
export type MatchRow = {
  key: string; n: number; scene: string; at: number; thumb: string; why: string
  tone: { p: number; r: number; b: number }; before: MatchRead; after: MatchRead; cast_read: boolean
}
export type MatchPreview = {
  shots: MatchRow[]; same: number; unread: number; alone: number; strength: number; matched: number; would: string
  scenes: { title: string; shots: number; spread: [number, number] }[]
}

// The review pass (backend review.py): notes taken while the video plays, each tied to its shot
export type ReviewNote = {
  id: string; text: string; said: 'typed' | 'spoken'; t0: number; label: string; scope: 'shot' | 'scene' | 'video'; why: string
  unsure: 'previous' | null; state: 'queued' | 'applied' | 'skipped' | 'kept' | 'failed'; turn: number | null; reply: string; reason: string
  at: number | null       // where its shot is in the edit now (null once dealt with, or when its shot is gone)
  at0: number             // where what it is about began, when it was noted
  gone: boolean; by: 'rules' | 'ai' | null
}
export type ReviewData = {
  review: { id: string; rev: string; notes: ReviewNote[]; queued: number
            job: { state: 'running' | 'done'; done: number; total: number; spent: number } | null } | null
  // what applying the queue would cost: `free` notes a rule does, `ai` notes read by the chat's model (dollars, low to high)
  price: { provider: string | null; model?: string; ai: number; free: number; usd: [number, number]; per: [number, number] }
  can_hear: boolean; heard?: string
}

export type MomentInfo = { header: string; key: string; llm: boolean; provider: ChatProvider
  estimate: { tokens_in: number; usd: [number, number] } }
// A stretch of the edit dragged on the timeline: its seconds, and the state of the edit (session.version.rev) they name.
export type StretchOf = { a: number; b: number; rev: string }
export type MomentAnswer = { reply: string; choices: string[]; ops: Record<string, unknown>[]
  preview: { lines: string[]; skipped: string[] } | null; header: string; cost: number | null; spent: number }
// Who answers the chat: OpenAI on the course key (AI switch on), Claude (its own key), or nobody.
export type ChatProvider = 'openai' | 'claude' | null
export type SharePlatform = { id: 'tiktok' | 'youtube' | 'instagram'; name: string; url: string; where: string; ok: boolean; why: string | null; note: string | null }
export type ShareCover = { t: number; file: string; url: string }
export type PostWords = { line: string; hashtags: string[]; caption: string; chapters: { t: number; name: string }[]; youtube: { title: string; description: string } }
export type OtherVersion = { frame: 'tall' | 'wide'; label: string; for: string }
export type ShareTargets = { shape: 'tall' | 'wide' | 'square' | 'unknown'; seconds: number; platforms: SharePlatform[]; mac: boolean
  other: OtherVersion | null
  post: PostWords; credit: string | null; covers: { t: number; url: string }[]; cover: ShareCover | null }
export type ShareHow = 'download' | 'sheet' | 'caption' | SharePlatform['id']
// posting to the creator's own YouTube channel (backend youtube.py)
export type YouTubeChannel = { id: string; title: string; thumb: string | null }
export type YouTubeState = { configured: boolean; connected: boolean; channel: YouTubeChannel | null; signing_in: boolean; error: string | null; keychain: boolean }
export type YouTubePrep = { confirm: string; channel: YouTubeChannel; title: string; description: string; fit: SharePlatform; seconds: number; file: string
  cover: (ShareCover & { sent: boolean }) | null }
export type YouTubePost = { id: string; stage: 'uploading' | 'done' | 'error' | 'stopped'; sent: number; total: number; progress: number
  title: string; asked: string; privacy: string | null; video: string | null; url: string | null; studio: string | null; error: string | null
  cover: string | null; elapsed: number }
// What one chat message would cost before it's sent, and what AI has cost on this video.
// per_char: what each typed character adds (the estimate already counts base_chars of them).
export type ChatEstimate = { on: boolean; provider: ChatProvider; model: string | null; tokens_in: number
  usd: [number, number]; spent: number; per_char?: number; base_chars?: number }
// A chat answer: the session, or (after Stop) the session unchanged and what the dropped answer cost.
// stretch: where the stretch the message was about sits now (a new speed makes it longer or shorter)
export type ChatResult = Session & { stopped?: boolean; stop_cost?: number | null; stretch?: [number, number] }

export type ProjectList = { projects: ProjectMeta[]; open: string | null; capabilities: Capabilities
  filling?: number }   // older videos whose picture and length are being filled in
export type Opened = { project: ProjectMeta; session: Session }

export type AIState = { available: boolean; on: boolean; model: string }
// frames > 0: the AI editor reads every clip whole (backend editorial.py); else the chapter planner's moments
// directed / directed_frames: the price and the frames sent when a creative direction is picked (another call, cutplan.py)
export type AIEstimate = AIState & { moments: number; frames?: number; dollars: number; plan?: number; check?: number; directed?: number; directed_frames?: number }
// One look at the whole cut by the AI (selfcheck.py), priced before it's asked.
export type CheckEstimate = { on: boolean; available: boolean; model: string; shots: number; dollars: number; spent: number }
// A saved recipe (backend recipes.py): an edit the creator liked, offered under "Cut it like"
export type Recipe = {
  id: string; name: string; kind: 'recipe'; line: string; words: string[]
  dress: { format: string | null; look: string | null; music: boolean }
  from: string | null; saved_at: number
}
// Your style (backend dna.py): what VibeCut knows about the creator, one trait at a time
export type StyleTrait = {
  id: string; group: string; kind: string; text: string; status: 'seen_once' | 'tentative' | 'yours'
  acts: 'itself' | 'chosen'     // already at work until refused / does nothing until said yes to
  source: { kind: string; key: string; name: string; line: string; evidence?: string[] }
  strengths: number[] | null; strength: number | null; swatch: string[] | null; frame: string | null
  approved: boolean; refused: boolean; in_use: boolean; instead: string | null; scope: 'always' | 'video' | null; fixed: boolean
}
export type StyleLimits = { words: 'none' | 'few' | null; plain: boolean }
export type NamedStyle = {
  id: string; name: string; line: string; traits: number; kind: 'current' | 'named'
  dress: { look: string | null; music: boolean | null }; limits: StyleLimits; groups: Record<string, string[]>
}
// Teach the taste model (taste/review.py): the network's highest rated vlogs, for her to mark
export type TasteReviewItem = {
  id: string; group: 'long' | 'short' | string; title: string; creator: string
  url: string | null; thumb: string | null; score: number; rank: number; of: number
  why: 'top' | 'unsure'; set_says: string; judge: string; round: number | null
}
export type TasteReviewPage = {
  items: TasteReviewItem[]; marked: number; built: string | null
  agreement: Record<string, { net: number | null; pairs: number | null; round: number; date: string } | null>
}

export type StylePage = {
  groups: { id: string; name: string; traits: StyleTrait[] }[]
  refused: { id: string; group: string | null; text: string; line: string; back: boolean }[]
  status_names: Record<string, string>; styles: NamedStyle[]; in_use: number; can_save: boolean; limits: StyleLimits
  learnt: { reels: number; vibes: number; habits: number; phrases: number; captions: number; lines: number; songs: number; picks: number
            answers: number; kept: { recipes: number; styles: number; rules: number } }
  project: string | null; video: string | null
}
export type RecipeDraft = { name: string; words: string[]; names: string[] }
export type VibeJob = { id: string; stage: 'learning' | 'done' | 'error'; lines: string[]; error: string | null; done: number; total: number; vibe: string | null; elapsed: number }

// templates.py: a video followed shot for shot with the creator's clips
export type Template = { id: string; name: string; seconds: number; shots: number; flashes: number; framed: number
  frame: 'wide' | 'tall'; song: boolean; allowed: boolean }
export type TemplateJob = { id: string; template: string; stage: 'filling' | 'rendering' | 'done' | 'error'; done: number
  error: string | null; elapsed: number
  result: { path: string; seconds: number; shots: number; song: boolean; framed: number; template: string } | null }

export type MakeJob = { id: string; stage: string; line: string; done: number; total: number; error: string | null; elapsed: number
  failed_at?: string | null      // the step it was on when it failed (make.Job.failed_at)
  // what each finished step really found (make.Job.found): moments picked, from how many clips, the song, the captions
  found?: { moments?: number; clips?: number; song?: string; captions?: number }
  // hosted: the AI was asked to plan this edit and couldn't; nothing landed (try again, or make it without AI)
  ai_failed?: { error: string; cost: number } | null
  // who planned it: a model ("ai", with what it cost and whether it was a real one) or the rules
  planner?: 'ai' | 'rules' | null
  ai?: { model?: string; cost?: number; chapters?: number; live?: boolean; error?: string } | null }
// Try with sample footage (backend sample.py): is there a prepared set on this copy, and whose footage it is
export type SampleInfo = { ready: boolean; name: string | null; line: string; clips: number; credits: string[] }
// One tap on what's wrong with the video (backend quick.py): what it did, in words; `ask` is what the chat could
// try when the rules had nothing to change; `wait` = it is looking (a song search)
export type QuickAction = 'too_slow' | 'too_chaotic' | 'slideshow' | 'personality' | 'talking' | 'less_text' | 'music' | 'direction'
export type QuickSaid = { action: QuickAction; label: string; changed: boolean; said: string; wait: boolean; ask: string | null; confirm?: boolean }
export type PostAnswer = 'yes' | 'changes' | 'no'
// "What are we making?" (backend brief.MAKING); 'skipped' = asked and passed over
export type Making = 'day' | 'travel' | 'cinematic' | 'talking' | 'reel' | 'surprise' | 'skipped'

export type RemixJob = {
  id: string
  stage: 'queued' | 'references' | 'choosing' | 'music' | 'rendering' | 'done' | 'error'
  progress: number
  error: string | null
  lines: string[]
  elapsed: number
  file: string | null
  seconds: number | null
  music: { title: string; bpm: number; credit: string } | null
  fingerprint: string | null
  shots: number | null
}

async function j<T>(res: Promise<Response>): Promise<T> {
  const r = await res
  if (!r.ok) {
    let detail = r.statusText
    let out = false
    try { const body = await r.json(); detail = body.detail ?? detail; out = !!body.signed_out } catch { /* not json */ }
    // the hosted beta's session ran out: the page asks for the invite code again
    if (r.status === 401 && out) window.location.reload()
    throw Object.assign(new Error(detail), { status: r.status })
  }
  return r.json()
}

// A copy on a server (capabilities.hosted): set from the first answer that carries capabilities.
let hostedCopy = false
const seen = <T extends { capabilities?: Capabilities }>(x: T): T => { if (x.capabilities) hostedCopy = !!x.capabilities.hosted; return x }
export const isHosted = () => hostedCopy

// A clip sent in pieces (hosted): no request is large, and a dropped connection costs one
// piece, not the file. The server says where the file stands, so a retry carries on from there.
const PIECE = 8 * 1024 * 1024
async function uploadInPieces(file: File, relpath: string, batch: string): Promise<{ path: string }> {
  const id = Array.from(crypto.getRandomValues(new Uint8Array(12)), (b) => b.toString(16).padStart(2, '0')).join('')
  let offset = 0
  let tries = 0
  for (;;) {
    let r: Response
    try {
      r = await fetch('/api/upload/chunk', {
        method: 'POST', body: file.slice(offset, offset + PIECE),
        headers: { 'x-upload': id, 'x-offset': String(offset), 'x-total': String(file.size),
                   'x-relpath': encodeURIComponent(relpath), 'x-batch': batch },
      })
    } catch (e) {
      if (++tries > 4) throw e
      await new Promise((ok) => window.setTimeout(ok, 800 * tries))
      continue
    }
    if (r.status === 409) {
      const have = (await r.json().catch(() => ({}))).have
      if (typeof have === 'number' && ++tries <= 6) { offset = have; continue }
    }
    if (r.status >= 500 && ++tries <= 4) { await new Promise((ok) => window.setTimeout(ok, 800 * tries)); continue }
    const got = await j<{ path?: string; have: number }>(Promise.resolve(r))
    if (got.path) return { path: got.path }
    offset = got.have
    tries = 0
  }
}

// Every change is a POST, and the server saves the project after each one:
// while none is in flight the draft is saved (the top bar says so).
let inFlight = 0
const savers = new Set<() => void>()
export const saving = {
  get: () => inFlight > 0,
  subscribe: (f: () => void) => { savers.add(f); return () => { savers.delete(f) } },
}
const post = (url: string, body: unknown) => {
  inFlight++
  savers.forEach((f) => f())
  return fetch(url, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
    .finally(() => { inFlight--; savers.forEach((f) => f()) })
}

// "?visitor" in the address: see My resources as someone without an account
// (resources.who reads the header; it can only take rights away, never give them)
const asVisitor = (): Record<string, string> => {
  try { return new URLSearchParams(window.location.search).has('visitor') ? { 'x-vibecut-visitor': '1' } : {} } catch { return {} }
}
const sendAs = (method: string, url: string, body?: unknown) => {
  inFlight++
  savers.forEach((f) => f())
  return fetch(url, { method, headers: { 'content-type': 'application/json', ...asVisitor() }, body: body === undefined ? undefined : JSON.stringify(body) })
    .finally(() => { inFlight--; savers.forEach((f) => f()) })
}

export const api = {
  // projects: the dashboard's list, and which one is open
  projects: () => j<ProjectList>(fetch('/api/projects')).then(seen),
  // hosted beta: a made-up shoot to try the app with (backend sample.py), and leaving
  sampleClips: () => j<{ project: ProjectMeta; paths: string[] }>(post('/api/sample', {})),
  signOut: () => fetch('/auth/leave', { method: 'POST' }).then(() => window.location.reload()),
  createProject: (name: string) => j<Opened>(post('/api/projects', { name })),
  openProject: (id: string) => j<Opened>(post(`/api/projects/${id}/open`, {})),
  // its exported video, ready for the Share box (opens the project)
  shareProject: (id: string) => j<ExportJob>(post(`/api/projects/${id}/share`, {})),
  closeProject: () => j<{ projects: ProjectMeta[]; open: null }>(post('/api/projects/close', {})),
  renameProject: (id: string, name: string) =>
    j<{ project: ProjectMeta }>(fetch(`/api/projects/${id}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name }) })),
  // `family`: every version of that video (Home's card is the whole family)
  deleteProject: (id: string, family = false) => j<{ projects: ProjectMeta[]; open: string | null }>(fetch(`/api/projects/${id}${family ? '?family=true' : ''}`, { method: 'DELETE' })),
  // versions of the open video (backend versions.py): branch, switch, compare, bring a scene across
  versions: () => j<FamilyFull>(fetch('/api/versions')),
  versionCreate: (name: string, before: number | null = null) =>
    j<{ id: string; versions: FamilyFull; session: Session }>(post('/api/versions', { name, before })),
  versionRename: (id: string, name: string) => j<FamilyFull>(sendAs('PATCH', `/api/versions/${id}`, { name })),
  versionMain: (id: string) => j<FamilyFull>(post(`/api/versions/${id}/main`, {})),
  // the Original is only deleted with `confirm` (the server answers 428 without it)
  versionDelete: (id: string, confirm = false) =>
    j<{ open: string; versions: FamilyFull; session: Session }>(sendAs('DELETE', `/api/versions/${id}${confirm ? '?confirm=true' : ''}`)),
  versionCompare: (other: string, t = 0) => j<VersionCompare>(fetch(`/api/versions/compare?other=${other}&t=${t.toFixed(3)}`)),
  versionMoment: (other: string, t: number) => j<VersionMoment>(fetch(`/api/versions/moment?other=${other}&t=${t.toFixed(3)}`)),
  versionScenes: (id: string) => j<{ from: string; scenes: VersionScene[] }>(fetch(`/api/versions/${id}/scenes`)),
  versionScene: (id: string, beat: string) => j<Session>(post(`/api/versions/${id}/scene`, { beat })),
  brief: (message: string | null, style?: StyleAnswers, said?: string) =>
    j<Session>(post('/api/project/brief', { message, style: style ?? null, said: said ?? '' })),
  project: () => j<Project>(fetch('/api/project')),
  // the sound waves the timeline draws (peaks.py), in edit time
  peaks: () => j<Peaks>(fetch('/api/peaks')),
  clear: () => j<Project>(fetch('/api/project', { method: 'DELETE' })),
  locate: (files: { name: string; size: number; mtime: number; relpath: string }[]) =>
    j<{ resolved: Record<string, string>; missing: string[] }>(post('/api/locate', { files })),
  upload: (file: File, relpath: string, batch: string) =>
    hostedCopy ? uploadInPieces(file, relpath, batch) : j<{ path: string }>(fetch('/api/upload', {
      method: 'POST', body: file,
      headers: { 'x-relpath': encodeURIComponent(relpath), 'x-batch': batch },
    })),
  import: (paths: string[]) => j<Job>(post('/api/import', { paths })),
  job: (id: string) => j<Job>(fetch(`/api/jobs/${id}`)),
  relink: (clip: string, path: string) => j<Session>(post(`/api/clips/${clip}/relink`, { path })),
  session: () => j<Session>(fetch('/api/session')).then(seen),
  cut: () => j<CutData>(fetch('/api/cut')),
  override: (target: string, action: string, range?: [number, number]) =>
    j<CutData>(post('/api/cut/override', { target, action, start: range?.[0] ?? null, end: range?.[1] ?? null })),
  approve: () => j<Session>(post('/api/cut/approve', {})),
  // ai_ok: the cost the box showed for this message; on the course key nothing is sent without it
  // t: the moment it's about (edit seconds); rid: names the request so Stop can drop its answer
  // stretch: the seconds dragged on the timeline the message is about, with the state of the edit they were dragged on
  chat: (message: string, style?: StyleAnswers, ai_ok?: number | null, t?: number | null, rid?: string, stretch?: StretchOf | null) =>
    j<ChatResult>(post('/api/chat', { message, style: style ?? null, ai_ok: ai_ok ?? null, t: t ?? null, rid: rid ?? null,
      range: stretch ? [stretch.a, stretch.b] : null, version: stretch?.rev ?? null })),
  // a change on a stretch from the app's own controls (no AI): cut at its two ends, change only what's between, one turn
  // overLock: her own yes to changing a scene she locked (asked for where the change was refused)
  range: (stretch: StretchOf, change: Record<string, unknown>, label: string, overLock = false) =>
    j<Session & { stretch?: [number, number] }>(post('/api/range', { range: [stretch.a, stretch.b], version: stretch.rev, change, label, over_lock: overLock })),
  chatStop: (rid: string) => j<{ ok: boolean }>(post('/api/chat/stop', { rid })),
  chatEstimate: (t?: number | null) => j<ChatEstimate>(fetch(t == null ? '/api/chat/estimate' : `/api/chat/estimate?t=${t.toFixed(3)}`)),
  autoBrief: (picks?: { format: string; look: string }) => j<Session>(post('/api/brief/auto', picks ?? {})),
  setup: () => j<SetupData>(fetch('/api/brief/setup')),
  templates: () => j<Template[]>(fetch('/api/templates')),
  templateLearn: (req: { source: string; name: string; allowed: boolean }) => j<Template>(post('/api/templates/learn', req)),
  templateMake: (id: string) => j<TemplateJob>(post(`/api/templates/${id}/make`, {})),
  templateJob: (id: string) => j<TemplateJob>(fetch(`/api/templates/jobs/${id}`)),
  matchPreview: (strength = 1) => j<MatchPreview>(post('/api/match/preview', { strength })),
  match: (strength = 1) => j<Session>(post('/api/match', { strength })),
  matchClear: () => j<Session>(post('/api/match/clear', {})),
  review: () => j<ReviewData>(fetch('/api/review')),
  reviewStart: () => j<ReviewData>(post('/api/review/start', {})),
  // t0: the edit second she began to type; the note is about what was on screen then
  reviewNote: (req: { text: string; t0: number; t1?: number }) => j<ReviewData>(post('/api/review/note', req)),
  reviewVoice: (take: Blob, t0: number, t1: number, locale: string) =>
    j<ReviewData>(fetch('/api/review/voice', {
      method: 'POST', body: take, headers: { 'x-type': take.type || 'audio/webm', 'x-locale': locale, 'x-t0': String(t0), 'x-t1': String(t1) },
    })),
  reviewEdit: (id: string, req: { text?: string; scope?: string }) => j<ReviewData>(post(`/api/review/notes/${id}`, req)),
  reviewDrop: (id: string) => j<ReviewData>(fetch(`/api/review/notes/${id}`, { method: 'DELETE' })),
  // ai_ok: the most the AI-read notes may cost, as the button showed; null = only what a rule can do
  reviewApply: (ai_ok: number | null) => j<ReviewData>(post('/api/review/apply', { ai_ok })),
  reviewDone: () => j<ReviewData>(post('/api/review/done', {})),
  director: () => j<DirectorData>(fetch('/api/director')),
  // ai_ok: the most this talk may cost for AI to read it, as the price shown; left out = read by the rules, free
  directorMode: (req: { mode?: 'tell' | 'talk' | 'surprise'; done?: boolean; ai_ok?: number | null }) => j<DirectorData>(post('/api/director/mode', req)),
  // what she said to the one more thing AI asked ('' = passed on it)
  directorFollow: (ask: string, text: string) => j<DirectorData>(post('/api/director/follow', { ask, text })),
  // ask: the question answered; null = the story of the whole video. audio: a recording just read back and confirmed
  directorAnswer: (req: { ask: string | null; text?: string; chip?: string | null; audio?: string | null }) => j<DirectorData>(post('/api/director/answer', req)),
  directorScene: (scene: string, req: { emphasis?: 'highlight' | 'leave_out' | 'quiet' | 'say' | 'usual'; line?: string }) =>
    j<DirectorData>(post(`/api/director/scenes/${scene}`, req)),
  directorSkip: (ask: string) => j<DirectorData>(post('/api/director/skip', { ask })),
  directorFact: (id: string, req: { text?: string; means?: Record<string, unknown>; use_voice?: boolean; line?: string }) => j<DirectorData>(post(`/api/director/facts/${id}`, req)),
  directorDrop: (id: string) => j<DirectorData>(fetch(`/api/director/facts/${id}`, { method: 'DELETE' })),
  directorUnwant: (what: string) => j<DirectorData>(post('/api/director/unwant', { what })),
  directorForget: () => j<DirectorData>(fetch('/api/director', { method: 'DELETE' })),
  // a spoken answer: heard on this Mac and handed back as words to confirm; not an answer until confirmed
  directorVoice: (take: Blob, locale: string) =>
    j<{ audio: string; text: string; seconds: number }>(fetch('/api/director/voice', {
      method: 'POST', body: take, headers: { 'x-type': take.type || 'audio/webm', 'x-locale': locale },
    })),
  vibeStart: (req: { niche: string; name?: string; links: string[] }) => j<VibeJob>(post('/api/vibes', req)),
  vibeStatus: (id: string) => j<VibeJob>(fetch(`/api/vibes/jobs/${id}`)),
  recipeDraft: () => j<RecipeDraft>(fetch('/api/recipes/draft')),
  saveRecipe: (name: string) => j<{ recipe: Recipe; replaced: boolean }>(post('/api/recipes', { name })),
  renameRecipe: (id: string, name: string) =>
    j<{ recipe: Recipe }>(fetch(`/api/recipes/${encodeURIComponent(id)}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name }) })),
  deleteRecipe: (id: string) => j<{ recipes: Recipe[] }>(fetch(`/api/recipes/${encodeURIComponent(id)}`, { method: 'DELETE' })),
  profileGet: () => j<{ profile: Record<string, unknown> | null; at: number | null; cloud: { on: boolean } }>(fetch('/api/profile')),
  profilePut: (profile: Record<string, unknown>) => j<{ profile: Record<string, unknown>; at: number }>(post('/api/profile', { profile })),
  make: (picks: { format?: string; look?: string; music?: boolean; vibe?: string | null; dna?: string | null; ai_ok?: number | null; trend?: string; making?: Making }) => j<MakeJob>(post('/api/make', picks)),
  // the beta's first run (sample.py, quick.py, analytics.py)
  sample: () => j<SampleInfo>(fetch('/api/sample')),
  sampleOpen: () => j<Opened & { fresh: boolean }>(post('/api/sample/open', {})),
  quick: (action: QuickAction, sure = false) => j<Session & { quick: QuickSaid }>(post('/api/quick', { action, sure })),
  postVerdict: (answer: PostAnswer, note: string) => j<Session>(post('/api/verdict', { answer, note })),
  // Your style (dna.py)
  style: () => j<StylePage>(fetch('/api/dna')),
  // Teach the taste model (taste_review_api.py): free, nothing leaves the computer
  tasteReview: () => j<TasteReviewPage>(fetch('/api/taste/review')),
  tasteMark: (id: string, mark: 'good' | 'not' | 'skip') => j<TasteReviewPage>(sendAs('POST', '/api/taste/review/mark', { id, mark })),
  tasteReviewBuild: () => j<TasteReviewPage>(sendAs('POST', '/api/taste/review/build', {})),
  styleTrait: (body: { id: string; verdict?: 'approved' | 'rejected' | 'clear'; scope?: 'always' | 'video'; strength?: number }) =>
    j<StylePage>(post('/api/dna/trait', body)),
  styleSave: (name: string) => j<StylePage & { saved: string; replaced: boolean }>(post('/api/dna/styles', { name })),
  styleRename: (id: string, name: string) =>
    j<StylePage>(fetch(`/api/dna/styles/${encodeURIComponent(id)}`, { method: 'PATCH', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ name }) })),
  styleDelete: (id: string) => j<StylePage>(fetch(`/api/dna/styles/${encodeURIComponent(id)}`, { method: 'DELETE' })),
  styleReset: () => j<StylePage & { reset: number }>(post('/api/dna/reset', {})),
  styleForget: () => j<StylePage>(post('/api/dna/forget', { sure: true })),
  ai: () => j<AIState>(fetch('/api/ai')),
  setAI: (on: boolean) => j<AIState>(post('/api/ai', { on })),
  makeEstimate: () => j<AIEstimate>(fetch('/api/make/estimate')),
  checkEstimate: () => j<CheckEstimate>(fetch('/api/check/estimate')),
  check: (ai_ok: number, rid: string) => j<ChatResult>(post('/api/check', { ai_ok, rid })),
  makeStatus: (id: string) => j<MakeJob>(fetch(`/api/make/${id}`)),
  // the song search is taking a while: make the video now, with no song (make.Job.skip_music)
  makeSkipMusic: (id: string) => j<MakeJob>(post(`/api/make/${id}/skip-music`, {})),
  // Watch it edit (backend show.py): the moves the last Make made, one at a time
  makeShow: () => j<MakeShow>(fetch('/api/make/show')),
  format: (format: string) => j<Session>(post('/api/format', { format })),
  pile: (clip: string, into: boolean) => j<Session>(post('/api/pile', { clip, into })),
  captions: (on: boolean, mode?: 'describe' | 'subtitles') => j<Session>(post('/api/captions', mode ? { on, mode } : { on })),
  bed: (on: boolean) => j<Session>(post('/api/bed', { on })),
  songs: () => j<SongOptions>(fetch('/api/music/options')),
  swapSong: (trackId: string) => j<Session>(post('/api/music/swap', { track_id: trackId })),
  sfx: (on: boolean) => j<Session>(post('/api/sfx', { on })),
  trend: (source: string) => j<TrendJob>(post('/api/music/trend', { source })),
  trendStatus: (id: string) => j<TrendJob & { session: Session | null }>(fetch(`/api/music/trend/${id}`)),
  musicVolume: (volume: number) => j<Session>(post('/api/music/volume', { volume })),   // 1 = as placed
  captionsFromSrt: (text: string, name: string) => j<Session>(post('/api/captions/srt', { text, name })),   // a subtitle file in as captions
  musicStart: (at: number) => j<Session>(post('/api/music/start', { at })),   // seconds into the song
  musicFades: (f: { fade_in?: number; fade_out?: number }) => j<Session>(post('/api/music/fades', f)),   // seconds
  // a song the creator downloaded from YouTube's Audio Library, with the licence the library showed
  musicLibrary: (file: File, title: string, creator: string, licence: LibraryLicence) =>
    j<Session>(fetch('/api/music/library', {
      method: 'POST', body: file,
      headers: { 'x-relpath': encodeURIComponent(file.name), 'x-title': encodeURIComponent(title),
                 'x-creator': encodeURIComponent(creator), 'x-licence': licence },
    })),
  pace: (pace: string) => j<Session>(post('/api/pace', { pace })),
  guess: () => j<{ about: string }>(fetch('/api/brief/guess')),
  suggestions: () => j<{ suggestions: string[]; source: string }>(fetch('/api/brief/suggestions')),
  questions: (message: string) => j<{ questions: StyleQuestion[]; tailored: boolean }>(post('/api/brief/questions', { message })),
  // over_lock: the creator's yes to changing a scene they locked (asked first; see Session.locked_ask)
  ops: (ops: Record<string, unknown>[], label: string, over_lock = false) => j<Session>(post('/api/ops', { ops, label, over_lock })),
  /** a voiceover take from the Record button: on its own strip where recording started, one undoable turn */
  recordVoice: (take: Blob, at: number) => {
    inFlight++
    savers.forEach((f) => f())
    return j<Session>(fetch(`/api/voice?at=${at.toFixed(3)}`, { method: 'POST', headers: { 'content-type': take.type || 'audio/webm' }, body: take })
      .finally(() => { inFlight--; savers.forEach((f) => f()) }))
  },
  length: () => j<LengthSlider & { current: number }>(fetch('/api/length')),
  setLength: (seconds: number) => j<Session & { length_note: string }>(post('/api/length', { seconds })),
  smooth: (order: boolean, nudge: boolean) => j<Session>(post('/api/smooth', { order, nudge })),
  cutNotes: () => j<CutReport>(post('/api/cutnotes', {})),
  // chat on pause: what the paused moment is (free), then one message about it (calls the model)
  moment: (t: number) => j<MomentInfo>(post('/api/moment', { t })),
  momentChat: (t: number, message: string, history: { who: 'you' | 'ai'; text: string }[], ai_ok?: number | null) =>
    j<MomentAnswer>(post('/api/moment/chat', { t, message, history, ai_ok: ai_ok ?? null })),
  toggle: (turn: number) => j<Session>(post(`/api/turns/${turn}/toggle`, {})),
  // a recording on this Mac (path, from voiceoverUpload), or the subtitles / script (text)
  voiceover: (req: { text?: string; path?: string; locale?: string }) => j<Session>(post('/api/voiceover', req)),
  // one hold of the record button: the take, from the playhead second it started at
  voiceoverRecord: (take: Blob, at: number, locale: string) =>
    j<Session>(fetch('/api/voiceover/record', {
      method: 'POST', body: take,
      headers: { 'x-at': String(at), 'x-type': take.type || 'audio/webm', 'x-locale': locale },
    })),
  voiceoverUpload: (file: File) =>
    j<{ path: string; duration: number; name: string }>(fetch('/api/voiceover/upload', {
      method: 'POST', body: file, headers: { 'x-relpath': encodeURIComponent(file.name) },
    })),
  suggest: (req: { id: string; klass: PrefClass | 'rejected'; rule?: string; scope?: string; counter?: string }) => j<Session>(post('/api/preferences/suggest', req)),
  classify: (req: { turn: number; klass: PrefClass; rule?: string; scope?: string; counter?: string; reason?: string }) =>
    j<Session>(post('/api/preferences/classify', req)),
  rule: (id: string, action: 'forget' | 'narrow') => j<Session>(post(`/api/preferences/${id}/${action}`, {})),
  suggestOverlays: (req: { profile: Record<string, unknown>; title?: string; kinds?: string[] }) =>
    j<Session>(post('/api/overlays/suggest', req)),
  // frame: the same edit in the other frame ('tall' / 'wide'), cropped to fill it
  exportCreate: (music: boolean, frame?: 'tall' | 'wide', name?: string) => j<ExportJob>(post('/api/export', { music, frame: frame ?? null, name: name || null })),
  exportName: () => j<{ name: string }>(fetch('/api/export/name')),
  exportFrame: (id: string, n: number, png: Blob) =>
    j<{ ok: boolean }>(fetch(`/api/export/${id}/frames/${n}`, { method: 'POST', body: png })),
  // `told`: what was drawn and where, for the check of the finished file (backend shipcheck.py)
  exportStart: (id: string, schedule: { frame: number | null; start: number; end: number }[], moved = 0, told: ShipTold = {}) =>
    j<ExportJob>(post(`/api/export/${id}/start`, { schedule, moved, ...told })),
  // the check of the file this export wrote: starts it (once), then says how far it is
  exportCheck: (id: string, after?: string | null) => j<ShipCheckState>(post(`/api/export/${id}/check`, { after: after ?? null })),
  exportChecked: (id: string) => j<ShipCheckState>(fetch(`/api/export/${id}/check`)),
  exportFaces: (id: string) => j<{ faces: FaceArea[] }>(fetch(`/api/export/${id}/faces`)),
  exportStatus: (id: string) => j<ExportJob>(fetch(`/api/export/${id}`)),
  exportCancel: (id: string) => j<ExportJob>(post(`/api/export/${id}/cancel`, {})),
  talkStart: (req: { locale: string; script: string }) => j<TalkState>(post('/api/talk', req)),
  talkState: () => j<TalkState>(fetch('/api/talk')),
  talkToggle: (id: string) => j<TalkState>(post('/api/talk/toggle', { id })),
  talkApply: (captions: boolean, profile: Record<string, unknown>) => j<Session>(post('/api/talk/apply', { captions, profile })),
  exportReveal: (id: string) => fetch(`/api/export/${id}/reveal`, { method: 'POST' }),
  exportPhotos: (id: string) => j<{ ok: boolean }>(post(`/api/export/${id}/photos`, {})),
  // where a finished file can go next, each platform checked against it (backend share.py)
  exportShare: (id: string) => j<ShareTargets>(fetch(`/api/export/${id}/share`)),
  exportCover: (id: string, t: number) => j<ShareCover>(post(`/api/export/${id}/cover`, { t })),
  exportShared: (id: string, how: ShareHow) => j<{ ok: boolean }>(post(`/api/export/${id}/shared`, { how })),
  youtube: () => j<YouTubeState>(fetch('/api/youtube')),
  youtubeConnect: () => j<{ url: string }>(post('/api/youtube/connect', {})),
  youtubeDisconnect: () => j<YouTubeState>(post('/api/youtube/disconnect', {})),
  youtubePrepare: (id: string) => j<YouTubePrep>(post(`/api/export/${id}/youtube/prepare`, {})),
  youtubePost: (id: string, req: { confirm: string; title: string; description: string; privacy: string; made_for_kids: boolean | null; cover_t: number | null }) =>
    j<YouTubePost>(post(`/api/export/${id}/youtube`, req)),
  youtubePostStatus: (pid: string) => j<YouTubePost>(fetch(`/api/youtube/posts/${pid}`)),
  youtubePostStop: (pid: string) => j<YouTubePost>(post(`/api/youtube/posts/${pid}/stop`, {})),
  // where the creator posts (the profile's "Where you share"): it sets the default frame (brief.frame_for)
  postTo: (platforms: string[]) => j<{ post_to: string[]; format: string | null; why: string | null }>(post('/api/post-to', { platforms })),
  captionVoice: () => j<CaptionVoice>(fetch('/api/captions/voice')),
  captionLine: (text: string, remove = false) => j<CaptionVoice>(post('/api/captions/lines', { text, remove })),
  captionRule: (id: string, on: boolean) => j<CaptionVoice>(post(`/api/captions/rules/${encodeURIComponent(id)}`, { on })),
  habits: () => j<{ habits: Habit[]; phrases: string[]; last: { id: string; text: string }[] }>(fetch('/api/habits')),
  habitSwitch: (id: string, off: boolean, remake = false) => j<MakeJob & { habit?: Habit }>(post(`/api/habits/${encodeURIComponent(id)}`, { off, remake })),
  // "Which do you like better?" after Make (backend prefer.py)
  prefer: () => j<{ card: import('./types').PreferCard | null; frame: { w: number; h: number } | null }>(fetch('/api/prefer')),
  preferPick: (card: number, pick: number | null) =>
    j<Session & { prefer_said: string; prefer_landed: boolean }>(post(`/api/prefer/${card}`, { pick })),
  exportVerdict: (n: number, answer: PostAnswer, note: string) => j<Session>(post(`/api/exports/${n}/verdict`, { answer, note })),
  // Remix: reference reels + the shelf -> one finished short, then the board
  remixStart: (req: { refs: string[]; title?: string; sub?: string; length?: number }) =>
    j<RemixJob>(post('/api/remix', req)),
  remixStatus: (id: string) => j<RemixJob>(fetch(`/api/remix/${id}`)),
  // Borrow a feeling: a reference video's style, learnt and applied as one turn
  refLibrary: () => j<{ references: RefSummary[]; links: boolean }>(fetch('/api/references')),
  refLearn: (source: string) => j<RefJob>(post('/api/references', { source })),
  refJob: (id: string) => j<RefJob>(fetch(`/api/references/jobs/${id}`)),
  refCard: (rid: string) => j<RefCard>(fetch(`/api/references/${rid}`)),
  // how a reel is cut: its techniques, what VibeCut can do about each, where each would go in the open edit
  refTechniques: (rid: string) => j<ReelTechniques>(fetch(`/api/references/${rid}/techniques`)),
  refTechniquesRead: (rid: string) => j<ReelTechniques>(post(`/api/references/${rid}/techniques/read`, {})),
  refTechniquesApply: (rid: string, ids: string[]) => j<Session>(post(`/api/references/${rid}/techniques/apply`, { ids })),
  refLook: (rid: string, strength: 'subtle' | 'full') => j<LookFit>(post(`/api/references/${rid}/look`, { strength })),
  refApply: (rid: string, traits: string[], strength: 'subtle' | 'full') =>
    j<Session>(post(`/api/references/${rid}/apply`, { traits, strength })),
  refForget: (rid: string) => j<{ references: RefSummary[]; links: boolean }>(fetch(`/api/references/${rid}`, { method: 'DELETE' })),
  // My resources: logged out, the folder is empty and saving or using one answers 401.
  // ?visitor in the address shows the folder as someone without an account sees it.
  resources: () => j<ResourceFolder>(fetch('/api/resources', { headers: asVisitor() })),
  saveResource: (kind: ResourceKind, where: { shot?: string | null; after?: string | null; graphic?: string | null } = {}) =>
    j<{ item: Resource; items: Resource[] }>(sendAs('POST', '/api/resources', { kind, shot: where.shot ?? null, after: where.after ?? null, graphic: where.graphic ?? null })),
  useResource: (id: string, where: { shot?: string | null; after?: string | null; t?: number } = {}) =>
    j<Session>(sendAs('POST', `/api/resources/${encodeURIComponent(id)}/use`, { shot: where.shot ?? null, after: where.after ?? null, t: where.t ?? null })),
  // a piece from the Graphic animations tab at the playhead (backend graphics.py)
  addGraphic: (piece: GraphicPiece, t: number, picked: { tint?: string | null; sticker?: StickerKind | null; asset?: string | null } = {}) =>
    j<Session & { added: string }>(post('/api/graphics', { piece, t, ...picked })),
  // motion designs over the footage (backend motion.py, motion_api.py)
  motion: (t: number) => j<MotionCatalogue>(fetch(`/api/motion?t=${t.toFixed(3)}`)),
  motionAdd: (design: string, t: number) => j<Session & { added: string }>(post('/api/motion', { design, t })),
  motionSuggest: () => j<MotionSuggest>(fetch('/api/motion/suggest')),
  motionDirect: (aiOk: number | null) => j<Session & { said?: string; note?: string | null }>(post('/api/motion/direct', { ai_ok: aiOk })),
  motionSay: (id: string, text: string, aiOk: number | null) =>
    j<Session & { read: string }>(post(`/api/motion/${encodeURIComponent(id)}/say`, { text, ai_ok: aiOk })),
  renameResource: (id: string, name: string) => j<{ items: Resource[] }>(sendAs('PATCH', `/api/resources/${encodeURIComponent(id)}`, { name })),
  deleteResource: (id: string) => j<{ items: Resource[] }>(sendAs('DELETE', `/api/resources/${encodeURIComponent(id)}`)),
  // your profile's start: asked once after an export, where every next video starts
  profileStart: () => j<ProfileStart>(fetch('/api/profile/start', { headers: asVisitor() })),
  profileStartSave: (picks: StartPicks) => j<ProfileStart>(sendAs('POST', '/api/profile/start', picks)),
  profileSkip: () => j<ProfileStart>(sendAs('POST', '/api/profile/skip', {})),
  useTrack: (trackId: string | null) => j<Session>(post('/api/music/use', { track_id: trackId })),
}
