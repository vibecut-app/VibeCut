export type Shot = {
  id: string
  index: number
  start: number
  end: number
  best_t: number
  quality: number
  aesthetic: number | null
  labels: [string, number][]
  faces: number
  utility: boolean | null
  thumb: string
}

export type Clip = {
  id: string
  name: string
  duration: number
  width: number
  height: number
  capture_time: string | null
  gps: [number, number] | null
  sampling: string
  index_seconds: number
  video: string
  shots: Shot[]
  samples?: { times: number[]; base: string }   // ~1 frame a second, for hover previews
  cut: { rejected: boolean; auto_rejected: boolean; zh: string; en: string; override: string | null
         flags: { code: string; zh: string; en: string }[]; windows: Record<string, [number, number]> } | null
}

export type Project = { clips: Clip[]; vision: string; project: ProjectMeta | null }

// One row on the dashboard (backend/projects.py). `stage` is where the
// creator would pick it up: footage · brief · cut · story · exported.
export type ProjectMeta = {
  id: string; name: string; created: number; updated: number
  clips: number; duration: number | null; cover: string | null
  stage: 'footage' | 'brief' | 'cut' | 'story' | 'exported'
  edits: number; exports: number; board: { name: string; parts: number } | null; last_export: ExportRecord | null
  // the made video before it's exported: its first shot and its length
  poster?: string | null; seconds?: number | null
  // the exported video Home shows and shares (backend recent.py); null when none is left on disk
  video?: RecentVideo | null
  // the card's picture: the edit at its clearest, a full-size frame of its clip (recent.pick_still)
  picture?: string | null
  // versions of one video (backend versions.py): the family it belongs to, this one's name,
  // whether it is the first of the line and the one Home shows; how many the family has
  family?: string; version?: string; original?: boolean; main?: boolean; versions?: number
}
// One version of the open video, and the family on the session
export type VersionRow = { id: string; name: string; original: boolean; main: boolean; open: boolean
  seconds: number | null; parts: number | null; poster: string | null; updated: number; exports: number
  from: string | null; before: boolean }
export type Family = { id: string; name: string; original: boolean; versions: VersionRow[] }
export type FamilyFull = Family & { suggest: string; steps: { id: number; text: string; at: number }[] }
export type VersionSide = { id: string; name: string; seconds: number; scenes: number; shots: number; opening: string | null
  parts: { id: string; title: string; thumb: string | null }[] }
export type VersionMoment = { t: number; how: 'moment' | 'shot' | 'clip' | 'scene' | 'share'; words: string }
export type VersionCompare = { a: VersionSide; b: VersionSide; differences: { what: string; text: string }[]; same: boolean
  moment: VersionMoment }
export type VersionScene = { id: string; title: string; shots: number; seconds: number; thumb: string | null
  replaces: string | null; same: boolean; can: boolean; why: string | null }
export type RecentVideo = { n: number; file: string; seconds: number | null; size: { w: number; h: number } | null
  at: number | null; alt: boolean; poster: string
  chosen?: boolean }   // the creator chose this cover to post with: the card shows it
export type ExportRecord = { job: string; file: string; path: string; at: number; seconds: number; size: { w: number; h: number }
  music: boolean; overlays: number; bytes: number | null
  // launch tracking (backend/launchlog.py): the one question after an export, and what it cost
  verdict?: { post: boolean | null; answer?: 'yes' | 'changes' | 'no'; note: string; at: number }; elapsed?: number; default_path?: boolean; undone?: number }
export type Brief = { message: string; style: StyleAnswers; said: string; at: number; tempo?: string }
// What this machine can do -- shown, so nothing is offered that then fails.
export type Capabilities = { cloud?: boolean; llm: boolean; speech: boolean; vision: string; links: boolean; music_folder: string | null; platform: string
  chat?: 'openai' | 'claude' | null
  // a copy on a server (backend hosted.py): clips are uploaded in pieces, what needs this computer's own
  // files and apps is hidden, and the limits are said before they are hit
  hosted?: boolean
  limits?: { upload_mb: number; upload_files: number; user_gb: number; keep_days: number; links: boolean } | null }
export type ImportError = { path: string | null; error: string }

export type Job = {
  id: string
  known: number
  stage: 'queued' | 'indexing' | 'looking' | 'done' | 'error'
  done: number
  total: number
  errors: { path: string | null; error: string }[]
  vision: string | null
  elapsed: number
}

export type BeatShot = { id: string; clip_id: string; start: number; end: number; thumb: string; lean: boolean; gap?: boolean; why?: string }
export type Beat = { title: string; detail: string; lean: boolean; shots: BeatShot[] }
export type Option = {
  key: 'time' | 'place' | 'subject' | 'voice'
  name: string
  axis: string
  summary: string
  notes: string[]
  degraded: boolean
  same_order_as_time: number | null
  beats: Beat[]
  // the voiceover proposal only
  timing?: 'measured' | 'estimated' | 'text_only'
  gaps?: { line: number; text: string; at: number; dur: number; reason: string }[]
}
export type Proposals = {
  direction: string
  understood: { themes: string[]; used: string[]; ignored: string[]; matched_shots: number }
  notes: string[]
  options: Option[]
  // the story to start from, read from the shoot (tempo.pick_story), and why
  recommended?: string
  why?: string
}

// The working storyboard -- edited by operations, never regenerated.
export type BoardShot = {
  id: string; key: string; clip_id: string | null; start: number; end: number; src_start: number; src_end: number
  thumb: string; lean: boolean; gap?: boolean
  mood?: MoodLevels     // this shot's own lean of the look (backend moods.py)
}
// The video's one look leaned a little: steps from -2 to 2 along three directions (backend moods.py).
// The whole video, a part and a shot each have their own; they add up.
export type MoodLevels = { warm?: number; light?: number; punch?: number }
export type BoardBeat = { id: string; title: string; detail: string; shots: BoardShot[]; mood?: MoodLevels }
export type Board = { option: string; name: string; structure: string; beats: BoardBeat[]; style?: BoardStyle | null; mood?: MoodLevels | null
  locked?: string[] }   // parts the creator locked (board.lock_scene): only her own hand changes them

// The board read as scenes a person would name (backend scenes.py): one card per part.
export type SceneCard = {
  id: string; n: number; title: string; suggest: string | null; scene: string | null; time: string; place: string | null
  from: string | null; start: number; end: number; seconds: number
  shots: { key: string; thumb: string; seconds: number; gap: boolean }[]; clips: string[]
  lines: string[]; more_lines: number; voice: boolean; locked: boolean
  // what its lock holds: 'all' = the whole scene as approved (shots, voice, sound, colour, words, graphics, effects),
  // or the parts it was narrowed to (board.LOCK_PARTS); null when it isn't locked
  holds?: 'all' | string[] | null
  // what it is for, only from what she said in the talk: her words and / or the answer she tapped
  purpose: { text: string; tag: string | null; fact: string; said: string | null; read: string | null } | null
}
export type Storyboard = { cards: SceneCard[]; story: string | null; talked: boolean }

// A borrowed style (restyle.py): timing is already in the beats; the rest is rendered at export.
export type TransitionPolicy = { between: string; within: string; dur: number; open: boolean; close: boolean }
export type BoardStyle = {
  ref: string; name: string; traits: string[]; transitions: TransitionPolicy | null
  look: { lut: string; strength: number; words: string[]; pending?: boolean } | null; letterbox: number | null
  report: { shots: number; median_before: number | null; median_after: number | null; target_median: number | null
            filmed_too_short: number; on_beat: number; held_by_voice: number } | null
}
export type RefSummary = { rid: string; title: string; uploader: string | null; url: string | null; downloaded: boolean
  duration: number; learnt_from_s: number; learnt_at: number; summary: string[] }
export type RefJob = { id: string; stage: 'queued' | 'fetching' | 'reading' | 'learning' | 'done' | 'error'; progress: number
  error: string | null; rid: string; elapsed: number; reference: RefSummary | null }
export type RefTrait = { key: 'pace' | 'beat' | 'transitions' | 'look' | 'frame' | 'music'; title: string; words: string[]
  how: string | null; available: boolean; why_not: string | null; on: boolean; evidence: string[]
  numbers?: Record<string, unknown>; counts?: Record<string, number> }
export type RefCard = { reference: RefSummary; traits: RefTrait[]; has_story: boolean; music_folder: boolean
  music: { id: string; title: string; bpm: number | null; score: number; reason: string; audio: string }[] }
export type LookFit = { lut: string; strength: number; previews: { before: string; after: string }[]; look_words: string[]
  numbers: Record<'yours' | 'after' | 'reference', { warmth: number; black: number; sat: number }> }

export type DiffLine = {
  kind: 'removed' | 'added' | 'moved' | 'trimmed' | 'retitled' | 'swapped' | 'replaced' | 'style' | 'sound' | 'none'
  text: string; beat?: string; shot?: string; thumb?: string
}
export type Diff = {
  beats: { removed: { id: string; title: string }[]; added: { id: string }[]; moved: { id: string }[]; retitled: { id: string }[] }
  shots: { removed: { id: string }[]; added: { id: string }[]; moved: { id: string }[]; trimmed: { id: string }[] }
  replaced: boolean
}
export type Turn = {
  id: number; kind: 'chat' | 'direct' | 'check'; text: string; reply: string   // check: the AI checking its own edit
  question: string | null; choices: string[]; lines: DiffLine[]; skipped: string[]
  undone: boolean; at: number; has_ops: boolean; direction: { themes: string[] } | null
  cost?: number | null    // dollars, when an AI answered this turn
  sheets?: string[]       // the contact sheets a check looked at (/api/check/sheet/<name>)
}
import type { SeqItem } from './sequence'
import type { Trans } from './joinView'
import type { Target } from './snap'
export type TimelineData = { fps: number; total: number; items: SeqItem[]; targets: Target[]; grid: { bpm: number; phase: number } | null
  /** the creator's markers (board add_marker): edit seconds, a name */
  markers?: { id: string; at: number; name: string }[]
  frame?: { w: number; h: number }
  // Sound taken off shots onto its own strips (backend board.extract_audio): where each
  // sits in the edit, its level, and which shots now play silent.
  audio?: { strips: SoundStrip[]; off: string[]; voice?: SoundStrip[] } }
/** a shot's sound taken off onto its own strip, or (voice) a take recorded with the Record button */
export type SoundStrip = { id: string; at: number; dur: number; gain: number; mute: boolean
  // taken off a shot (clip_id, shot, n), the creator's own file (name; role 'voice' = the music ducks under it),
  // or (voice) a take recorded with the Record button
  clip_id?: string | null; shot?: string | null; src_start?: number; n: number | null; fade_in: number; fade_out: number
  voice?: boolean; name?: string | null; role?: string | null
  // how far each end can be dragged back out (seconds of the edit): to the sound it was taken from
  room_in?: number; room_out?: number }

// Words on screen. Anchored to the edit, its end, a part or a shot; the
// server resolves each to sequence time (start/end) for drawing.
export type OverlayKind = 'title' | 'part' | 'name' | 'caption' | 'date' | 'end' | 'chapters' | 'heading'
/** a chapter title's own look (overlays.HEADING_LOOKS), independent of the captions' style */
export type HeadingLook = 'script' | 'spaced' | 'bold' | 'serif'
export type OverlayPos = 'top-left' | 'top' | 'top-right' | 'left' | 'center' | 'right' | 'bottom-left' | 'bottom' | 'bottom-right'
export type OverlayAnim = 'fade' | 'rise' | 'slide' | 'type'
export type Overlay = {
  id: string; kind: OverlayKind; text: string; sub: string; pos: OverlayPos; size: 'S' | 'M' | 'L'; anim: OverlayAnim
  dur: number | null; anchor: { to: 'edit' | 'end' | 'beat' | 'shot'; id?: string }; at: number
  start: number; end: number; shown_end: number
  // picked against the picture behind it (backend ink.py): main / accent colour, and a halo when nothing contrasts enough
  ink?: string; ink2?: string; halo?: string
  // dragged on the picture by hand: block centre (0..1 of the frame) and size multiplier
  place?: OverlayPlace | null
  look?: HeadingLook
  /** one line of the group tuned on its own (main = the title or words, sub = the line under or the place name above) */
  lines?: Partial<Record<LineRole, LineLook>>
  /** a subtitle of what's said, heard on this Mac (subtitles.py) */
  heard?: boolean
  /** the words the recogniser wasn't sure of, for the creator to check; gone once retyped or checked */
  unsure?: string[]
}
export type LineRole = 'main' | 'sub'
/** the Captions panel's fields for one line, plus its size and a nudge (shares of the frame's short side) */
export type LineLook = Pick<OverlayStyle, 'text_color' | 'typeface' | 'outline' | 'shadow' | 'backdrop' | 'thick'>
  & { scale?: number | null; dx?: number | null; dy?: number | null }
export type OverlayPlace = { x: number; y: number; scale: number }
export type OverlayStyle = { font: 'Clean' | 'Editorial' | 'Rounded' | 'Mono' | 'Condensed'; color: string; accent: string; captions: 'bottom' | 'center'; backing: 'shadow' | 'box' | 'none'
  look?: string; motion?: Motion | null
  /** the caption template and entrance the creator picked (overlays.TEMPLATES / ENTERS); null = the look's own */
  template?: CaptionTemplate | null; enter?: CaptionEnter | null
  /** the captions' colour picked by hand (the Captions tab); null = automatic, read against the footage */
  text_color?: string | null
  /** the captions' font picked by hand (captionFonts.ts id); null = the template's or the look's own */
  typeface?: string | null
  /** set by hand with sliders (overlays.DRESS); null = the template's own, width / opacity 0 = none */
  outline?: CaptionOutline | null; shadow?: CaptionShadow | null; backdrop?: CaptionBackdrop | null; thick?: number | null }
export type CaptionOutline = { color: string; width: number }
export type CaptionShadow = { color: string; opacity: number; blur: number; dist: number }
export type CaptionBackdrop = { color: string; opacity: number; round: number }
export type CaptionTemplate = 'outlined' | 'bold' | 'label' | 'highlight' | 'handwritten' | 'tape' | 'pop' | 'quiet'
  | 'neon' | 'glow' | 'gradient' | 'extrude' | 'retro'
export type CaptionEnter = 'fade' | 'pop' | 'slide' | 'stamp' | 'type' | 'word'
// How a look moves words (backend looks/*.json): one curve and timing for the whole video.
export type Motion = { curve: [number, number, number, number]; in_s: number; step_fps: number; stagger_s: number
  enter: 'card' | 'slam' | null; case: 'sentence' | 'lower' | 'upper'; track: number; beat_lock: boolean
  /** a caption's own entrance, picked in the Animation tab (overlayDraw.motionFor) */
  caption_enter?: CaptionEnter }
export type LookInfo = { id: string; name: string; line: string; font: OverlayStyle['font']; palette: string[]; status: string; review_by: string }
export type OverlayFinding = { overlay: string; rule: string; value: number; verdict: 'ok' | 'warn' | 'bad' | 'pending'; basis: string; message: string }
export type CaptionsMode = 'off' | 'describe' | 'subtitles'
export type Overlays = { items: Overlay[]; style: OverlayStyle; findings: OverlayFinding[]
  /** which kind is on, read from the board (app._captions_mode) */
  mode?: CaptionsMode
  look?: { id: string | null; overrides: string[]; all: LookInfo[] } }
// Graphic animations (backend graphics.py, drawn by graphicDraw.ts): pieces
// drawn over the footage, anchored like captions. What a piece shows is read
// from the edit per request: the beat, the camcorder's clock as filmed, the
// clock's time, the route's stops.
export type GraphicPiece = 'title' | 'chapter' | 'route' | 'pin' | 'camcorder' | 'clock' | 'stickers' | 'sparkles' | 'circle' | 'progress' | 'asset' | 'motion'
// A motion design's composition (backend motion.py): data, never code. Layers
// in units of the frame's short side, from an anchor point on the frame.
export type MotionLayer = {
  t: 'text' | 'line' | 'stroke' | 'dot' | 'rect' | 'photo'
  in?: { move: 'fade' | 'rise' | 'wipe' | 'type' | 'stamp' | 'draw' | 'drop' | 'none'; at: number; dur: number }
  ink?: string; x?: number; y?: number
  text?: string; face?: string; size?: number; track?: number; case?: 'upper' | 'lower'; align?: 'left' | 'center' | 'right'
  rotate?: number; shade?: boolean
  x1?: number; y1?: number; x2?: number; y2?: number; w?: number; h?: number
  pts?: [number, number][]; head?: boolean; r?: number
  fill?: string; stroke?: string; sw?: number; op?: number; tex?: 'tape' | 'paper'
  still?: { clip: string; t: number }; src?: string; border?: number; foot?: number; paper?: string
}
export type MotionComp = { v: number; design: string; at: { x: number; y: number }; align: 'left' | 'center' | 'right' | 'point'; out: number; layers: MotionLayer[] }
export type MotionParam = { key: string; kind: 'text' | 'colour' | 'choice' | 'point' | 'stills'; label: string; default: unknown; options?: string[]; fresh?: boolean; max?: number }
export type MotionDesign = { id: string; label: string; line: string; cap: string; cap_label: string; dur: number; hang: string; params: MotionParam[]; sample: MotionComp | null }
export type MotionCatalogue = {
  designs: MotionDesign[]; can: Record<string, string | null>; inks: Record<string, string>
  faces: Record<string, { family: string; weight: number; style: string; label: string }>
  engine: { ready: boolean; why: string | null }
  ai: { on: boolean; most?: number; model?: string }
}
export type MotionPick = { design: string; start: number; dur: number; why: string; params: Record<string, unknown> }
export type MotionSuggest = { picks: MotionPick[]; held: MotionPick[]; why: string; budget?: number; ai: { on: boolean; most?: number } }
export type StickerKind = 'heart' | 'star' | 'smile' | 'sun' | 'flower' | 'bolt' | 'note' | 'sparkle'
export type Graphic = {
  id: string; piece: GraphicPiece; text: string; sub: string; tint: string
  dur: number | null; anchor: { to: 'edit' | 'end' | 'beat' | 'shot'; id?: string }; at: number
  start: number; end: number; shown_end: number
  place?: OverlayPlace | null
  /** how big, 1 = as it comes (dragging a corner on the picture, or the Size slider) */
  size?: number
  sticker?: StickerKind
  /** stickers: the music's beat in edit time; null = a steady pulse */
  beat?: { bpm: number; phase: number } | null
  /** camcorder: [start, end, seconds of the day at start, speed] per shot, as filmed */
  times?: [number, number, number, number][]
  /** clock: minutes since midnight when the moment was filmed */
  clock?: number | null
  /** route: the day's stops on a little map (0..1), the one it's at, the map's width / height */
  stops?: { x: number; y: number; name: string | null }[]; here?: number; aspect?: number
  /** switched off: kept with all it is, drawn nowhere */
  off?: boolean
  /** piece 'asset': which creative asset (creative/registry.json) */
  asset?: string
  /** an asset's words and the point it aims at, or a motion design's editable parameters */
  params?: Record<string, unknown>
  /** a motion design (motion.py): which, its composition, its name */
  design?: string; comp?: MotionComp; name?: string
}
export type Graphics = { items: Graphic[]; can: Record<GraphicPiece, string | null> }
export type MusicTrack = {
  id: string; title: string; duration: number; bpm: number | null; audio: string; credit?: string | null
  volume?: number   // the Volume slider: 1 = as placed, up to 2
  fade_in?: number; fade_out?: number   // seconds: the fade handles on the music strip
  // a trending sound read as a guide (trend.py): plays here, never exported; add it in the app from start_at
  guide?: boolean; start_at?: number | null
  sfx?: number   // transition sounds on the bed (sfx.py)
  start?: number   // seconds into the song at the edit's first second (slid on its strip)
  yt_only?: boolean   // a YouTube Audio Library song on its standard licence: YouTube only (ytlib.py)
}
// My resources: a caption look, animation, transition, effect, shot settings
// or song the creator saved off a video to use again (web/backend/resources.py)
/** Your profile's start (backend /api/profile/start): asked once after an export,
 *  where every next video starts. Logged out, only `signed_in`, `ask`, `made`. */
export type ProfileStart = {
  signed_in: boolean; ask: boolean; made: boolean
  makes?: 'vlog' | 'lesson' | null; pace?: 'fast' | 'balanced' | 'calm' | null
  transition?: string | null; captions?: boolean; template?: CaptionTemplate | null
}
export type StartPicks = Partial<Pick<ProfileStart, 'makes' | 'pace' | 'transition' | 'captions' | 'template'>>
export type ResourceKind = 'caption' | 'animation' | 'transition' | 'effect' | 'shot' | 'song' | 'graphic'
export type Resource = { id: string; kind: ResourceKind; name: string; value: Record<string, unknown>; at: number }
export type ResourceFolder = { signed_in: boolean; as?: string; signin_url: string | null; signup_url?: string | null
  kinds: { id: ResourceKind; title: string }[]; items: Resource[] }
export type Habit = { id: string; kind: 'avoid' | 'prefer' | 'music_off'; label: string | null; weight: number; n: number; evidence: string[]; text: string; used: number; off: boolean }

export type CutSummary = { clips: number; kept: number; rejected: number; raw: number; cut: number; ratio: number | null; line_en: string }
export type Workflow = { state: string; gate: string; decision: string | null; revision: number; history: { action: string; actor: string; note: string; at: number }[] }
export type CutShot = { id: string; full: [number, number]; auto: [number, number]; window: [number, number]; use: [number, number]
  target: number; whole: boolean; reason_zh: string; reason_en: string; notes: string[]; seconds: number[]; override: string | null }
export type CutClip = { id: string; name: string; duration: number; auto_rejected: boolean; rejected: boolean; override: string | null
  code: string; zh: string; en: string; flags: { code: string; zh: string; en: string }[]; talking: boolean; shots: Record<string, CutShot>
  evidence: string[]; unverified: string[] }
export type CutData = { workflow: Workflow; summary: CutSummary | null; clips: CutClip[] }

export type Session = {
  workflow: Workflow
  cut: CutSummary | null
  timeline: TimelineData
  music: MusicTrack | null
  // Music by default (backend/bed.py): the pick runs in the background and lands as a turn.
  // what the creator's habits did to the last Make (habits.py), for the one line and its Undo
  habits?: { id: string; text: string }[]
  // "Which do you like better?" after Make (backend prefer.py): which card of how many, while any are left
  prefer?: { at: number; of: number; deck: number; on: number | null } | null
  bed: { stage: 'looking' | 'done' | 'nothing' | 'error'; why: string; source: string; done: number; total: number; elapsed: number } | null
  // The edit's sound as one track (backend/audiomix.py) -- what preview plays and export writes.
  mix: { key: string; audio: string; joins: JoinInfo[]; transitions: Trans[]; bars: number } | null
  board: Board | null
  structure_note: string | null
  last: { turn: number; diff: Diff | null; ghosts: { index: number; title: string; thumbs: string[] }[]; review: Review[] } | null
  // Every cut, checked (backend cutgrammar/joins.py) -- report only.
  seams: Seam[]
  turns: Turn[]
  proposals: Proposals | null
  llm: boolean
  ai_spent?: number       // dollars AI has cost on this video (chat answers + AI-planned Makes)
  preferences: Preferences
  // The voiceover the edit follows (backend voiceover.py): where its timing came from, the
  // lines nothing filmed shows (gaps), its sound strip and how many empty spaces are left now.
  voiceover: { source: string; timing: 'measured' | 'estimated' | 'text_only'; lines: number; total: number
    name: string | null; following: boolean; gaps: { line: number; text: string; at: number; dur: number; reason: string }[]
    strip: string | null; empty_now: number
    // recorded in the app, hold by hold: how many takes, and how many nothing could be heard in
    takes: number; recorded: boolean; unheard: number } | null
  // the talk about the footage before it is cut (backend director.py): how far it got
  director?: { mode: 'tell' | 'talk' | 'surprise' | null; done: boolean; facts: number; story: boolean; voices: number } | null
  // the review pass (backend review.py): whether one is open and how many notes wait in it
  review?: { open: boolean; queued: number } | null
  // the board as scenes (backend scenes.py), read from the board on every request
  storyboard?: Storyboard | null
  // a hand edit that would change a locked scene: nothing landed, these are the scenes to ask about
  locked_ask?: string[]
  // made from the sample footage (backend sample.py), not the creator's own clips
  sample?: boolean
  // "Would you actually post this?", answered after watching the cut that is on the board now (null = not yet)
  verdict?: { answer: 'yes' | 'changes' | 'no'; note: boolean; at: number } | null
  // which state of the project this is: the turn log's ids and which are undone
  version?: { turn: number; turns: number; rev: string }
  // the versions of this video (backend versions.py): which one this is, and the others
  family?: Family | null
  overlays: Overlays
  graphics?: Graphics
  project: ProjectMeta | null
  brief: Brief | null
  exports: ExportRecord[]
  import_errors: ImportError[]
  missing?: { id: string; name: string; path: string; in_edit: boolean }[]   // clips whose file has moved since it was read
  reading?: Job | null          // an import still being read on the server (so a reload can pick it up)
  capabilities: Capabilities
}

export type ExportJob = {
  id: string; stage: 'waiting' | 'shots' | 'joining' | 'finishing' | 'done' | 'error' | 'cancelled'
  done: number; of: number; progress: number; error: string | null; file: string | null; path: string | null
  size: { w: number; h: number }; total: number; overlays: number; music: boolean; elapsed: number
  style?: string | null; notes?: string[]; alt?: boolean   // a version in the other frame
}

/** One technique a reel uses (backend techniques.py): where it shows in the reel, whether VibeCut can do it
 *  (`can`), comes close (`near`: `instead`) or can't (`cannot`: `missing`), and where it would go in the open edit. */
export type TechniqueRow = { id: string; name: string; purpose: string; group: string; does: 'can' | 'near' | 'cannot'; when: 'edit' | 'make'
  how?: string; instead?: string; missing?: string; needs?: string | null
  note: string; n: number; at: { t: number; d: number; shots: number[] }[]; sure: boolean; agree: number | null
  where: string | null; yours: string | null; places: number[]; why?: string | null; can_place: boolean }
export type ReelTechniques = { state: 'read' | 'unread' | 'reading' | 'error'; error?: string; rows: TechniqueRow[]
  not_read?: { id: string; name: string; why: string }[]; readings?: string[]; has_story?: boolean }

/** What the browser tells the export it drew, so the finished file can be checked against it. */
export type ShipTold = {
  drawn?: { id: string; what: 'words' | 'art'; kind: string; name?: string; text: string; start: number; end: number
    box: number[] | null; speech?: boolean; placed?: boolean }[]
  left?: { words?: number; art?: number; music?: boolean }
  safe?: { l: number; t: number; r: number; b: number }
}
/** One thing the check of an exported file found (backend shipcheck.py). `whose`: the file's own fault
 *  (exporting again may put it right) or the edit's (a note with what usually helps). */
export type ShipNote = { t: number; at: string; kind: 'picture' | 'sound' | 'words' | 'missing'; check: string
  verdict: 'warn' | 'bad'; title: string; lines: string[]; helps: string[]; whose: 'file' | 'edit' | 'unknown'
  value: number | null; unit: string }
export type ShipReport = { headline: string; verdict: 'ok' | 'warn' | 'bad'; notes: ShipNote[]
  checked: { key: string; label: string }[]; unchecked: { key: string; label: string }[]; left: string[]
  repair: { can: boolean; why: string | null }; again?: { fixed: boolean; line: string }; priors: string }
export type ShipCheckState = { job: string; stage: 'checking' | 'done' | 'error'; report: ShipReport | null; error: string | null }

// What edits teach -- only once the creator has sorted them.
export type PrefClass = 'long_term' | 'project' | 'single_edit' | 'compliance_fix' | 'rejected'
export type PrefCandidate = {
  turn: number; said: string; kind: 'chat' | 'direct'; lines: string[]; suggested: PrefClass
  readable: boolean; status: 'candidate' | 'confirmed' | 'rejected'; klass: PrefClass | null; rule: string | null
}
export type PrefRule = {
  id: string; klass: 'long_term' | 'project'; rule: string; scope: string; counter: string; reason: string
  active: boolean; evidence: { said: string; changed: string[] }; history: { at: number; action: string; klass: string; actor: string }[]
}
export type PrefSuggestion = { id: string; source: 'undo' | 'verdict'; said: string; rule: string; suggested: PrefClass }
export type Preferences = { candidates: PrefCandidate[]; rules: PrefRule[]; suggestions?: PrefSuggestion[] }

export type TimelineItem = { uid: string; shotId: string; clipId: string; start: number; end: number; thumb: string; beatId: string; beatTitle: string; mark?: Mark }
export type Mark = 'added' | 'moved' | 'trimmed'

export type Msg = { id: string; role: 'user' | 'app'; text: string; busy?: boolean; at: number
  retry?: string }   // a message that didn't go through: Try again sends this

// What the player is showing: one span of one file.
export type Segment = { key: string; clipId: string; start: number; end: number; autoplay: boolean }

// Talking-head mode: the transcript, what would be cut and why.
export type TalkPart = { kind: 'words'; id: string | null; text: string; removed: boolean; code: string | null; zh: string; en: string }
  | { kind: 'pause'; id: string; len: number; cut: boolean }
export type TalkItem =
  | { kind: 'pause'; id: string; len: number; cut: boolean; keeps: number }
  | { kind: 'sentence'; id: string; clip: string; clip_name: string; start: number; end: number; text: string; removed: boolean
      auto: boolean; override: boolean; code: string | null; zh: string; en: string; why: string; flag: string | null
      script_line: number | null; parts: TalkPart[] }
export type TalkPlan = {
  locale: string; source: 'rules' | 'agent'; agent_note: string; clips: { id: string; name: string }[]
  items: TalkItem[]; script: string[]; unsaid: { line: number; text: string }[]
  summary: { raw: number; cut: number; sentences: number; line_en: string
    removed: Record<'pause' | 'retake' | 'stumble' | 'filler' | 'other', { n: number; seconds: number }> }
}
export type TalkJob = { stage: 'transcribing' | 'reviewing' | 'done' | 'error'; done: number; total: number; current: string
  error: string | null; silent: string[] }
export type TalkState = { job: TalkJob | null; plan: TalkPlan | null; llm: boolean }

// The style questions asked once, after the first description (brief.py).
export type StyleChoice = { key: string; label: string; hint?: string; seconds?: number }
// The length slider (brief.length_marks): 15 s up to everything the rough cut kept,
// with Short / Medium / Long marks read from the footage and the kind of video.
export type LengthMark = { key: string; label: string; seconds: number }
export type LengthSlider = { min: number; max: number; marks: LengthMark[]; suggest: string; seconds: number; why: string; kind: string }
export type StyleQuestion = { id: string; question: string; multi: boolean; hint?: string; choices: StyleChoice[]
  slider?: LengthSlider
  /** asked only when an earlier answer is one of these: { captions: ['describe', 'transcribe'] } */
  when?: Record<string, string[]> }
export type StyleAnswers = { length?: string; seconds?: number; pace?: string; opening?: string; captions?: string; caption_look?: string
  format?: 'short' | 'tall' | 'wide'; look?: string }

// How the sound crosses a cut: carried out (L cut), carried in (J cut), or a clean break.
export type JoinSound = 'cut' | 'carry_out' | 'carry_in' | 'default'
export type JoinInfo = { after: string; at: number; sound: Exclude<JoinSound, 'default'>; set: boolean; fits: boolean
  /** the picture at this cut: what plays, and what the creator picked (transitions.py), here or for every cut */
  picture: string; picked: string | null; picked_dur: number | null; picked_all: boolean }

export type SeamFinding = { key: string; label: string; value: number | null; unit: string; verdict: 'ok' | 'warn' | 'bad' | 'pending'; detail: string }
export type Seam = { after: string; before: string; at: number; verdict: 'ok' | 'warn' | 'bad'; findings: SeamFinding[] }
// What a turn did to the cuts: a second look, shown under it.
export type Review = { kind: 'worse' | 'better'; text: string; after?: string; at?: number; verdict?: string }
// Check my cut (backend cutnotes.py): timestamped notes on the edit, report only.
export type CutNote = { t: number; at: string; kind: 'cut' | 'caption'; verdict: 'warn' | 'bad'; title: string
  lines: string[]; helps: string[]; after?: string; overlay?: string; checks: string[] }
export type CutReport = { headline: string; notes: CutNote[]; checked: { cuts: number; captions: number }
  unchecked: string[]; priors: string; turn: number | null }

// A card after Make (backend prefer.py): two versions of the video one change
// apart, each as the shots that play in its window and the sound they play with.
export type PreferSide = { items: SeqItemLike[]; start: number; end: number; audio: string | null; poster: string | null }
export type SeqItemLike = {
  key: string; kind: 'shot' | 'gap'; shot_id: string | null; clip_id: string | null
  src_start: number; src_end: number; seq_start: number; seq_end: number
  beat_id: string; beat_title: string; n: number | null; speed?: number; rotate?: number; fill?: boolean
  mirror?: boolean; punch?: number
}
export type PreferCard = { id: number; ask: string; at: number; of: number; sides: PreferSide[] }

/** Her caption voice, learnt from her own edits (captionmem.py). */
export interface CaptionVoice {
  rules: { id: string; says: string; on: boolean; n: number; value: string | boolean; describes?: boolean }[]
  lines: { text: string; mine: boolean }[]
  edits: number
  trend: { before: number; after: number; n: number } | null
}
