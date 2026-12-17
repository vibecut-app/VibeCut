import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react'
import { api, isHosted, type AIEstimate, type AIState, type ChatProvider, type MakeJob, type Making, saving } from './api'
import { AISwitch } from './components/AISwitch'
import { Chat, type ChatItem, type ChatStretch, type SendExtra } from './components/Chat'
import { KIND_META, partsOf } from './overlayDraw'
import { askedHere, loadProfile } from './profile'
import { StyleQuestions } from './components/StyleQuestions'
import { composeBrief, sayPicks, type Picks } from './brief'
import { Export } from './components/Export'
import { Remix } from './components/Remix'
import { BorrowStyle } from './components/BorrowStyle'
import { Overlays } from './components/Overlays'
import { TalkCut } from './components/TalkCut'
import { VoiceoverDialog, VoiceoverRow } from './components/Voiceover'
import { Keys } from './components/Keys'
import { Player } from './components/Player'
import { PauseChat } from './components/PauseChat'
import { PaceButton } from './components/PaceButton'
import { Setup, type SetupData } from './components/Setup'
import { SaveRecipe } from './components/SaveRecipe'
import { CompareBar, Versions, VersionSwitcher, type NewVersion, type VersionsView } from './components/Versions'
import { otherFrame, versionHandOff } from './versionStore'
import { LengthButton } from './components/LengthButton'
import { PreferCards } from './components/PreferCards'
import type { OverlayEdit } from './components/OverlayCanvas'
import { Menu, SwapPicker, type MenuItem } from './components/Menus'
import { Music } from './components/Music'
import { SongPicker } from './components/SongPicker'
import { StoryStudio } from './components/StoryStudio'
import { YourStyle } from './components/YourStyle'
import { Review } from './components/Review'
import { MatchClips, ToneDefs } from './components/MatchClips'
import { moodsOf, tonesOf } from './toneView'
import { Mood } from './components/Mood'
import type { ClassifyReq } from './components/Remember'
import { Resources, type SaveWhy } from './components/Resources'
import { ProfileAsk, type Picks as ProfilePicks } from './components/ProfileAsk'
import { Shelf } from './components/Shelf'
import { Scenes } from './components/Scenes'
import { SmoothButton, Story, type PlayItem, type Selection } from './components/Story'
import { CutNotes } from './components/CutNotes'
import { Timeline, type Marks } from './components/Timeline'
import { ShowBar } from './components/ShowBar'
import { compact, dwell, panelOf, scoreAt, showFit, toolOf, viewOf, type MakeShow } from './makeShow'
import { flyClip } from './showFly'
import { TONES, toneOf } from './tone'
import { Inspector, Slider, type InspectorTab, type JoinPick } from './components/Inspector'
import { EFFECTS } from './effectView'
import { PreviewBar, type FrameChoice } from './components/PreviewBar'
import { Handle, useLayout } from './components/Split'
import { GraphicAnimations, type GraphicPatch, type MotionHandlers } from './components/Graphics'
import { pieceName } from './graphicDraw'
import type { Graphic, GraphicPiece, CaptionsMode, MotionCatalogue } from './types'
import { Icon, type IconName } from './components/icons'
import { lineName } from './overlayDraw'
import type { LineRole } from './types'
import { Footage, type Importing } from './components/Footage'
import { fromDataTransfer, fromInput, takeHandoff, takeHandoffPaths, takeRefs, type Picked } from './drop'
import { track } from './analytics'
import { WhatMaking, type FirstMake } from './components/WhatMaking'
import { QuickEdits, WouldPost } from './components/AfterMake'
import { watchedEnough } from './firstRun'
import { bytes, cents, uid } from './format'
import { clock, locate, toSource, type SeqItem } from './sequence'
import { cutWhilePlaying, step } from './snap'
import { byKey } from './joinView'
import { go } from './router'
import { deriveStage, reached, type Stage } from './stage'
import { dress, phStore, snapStore, transport, transportStore, useStore } from './transport'
import { Button, Confirm, cx, Spinner } from './ui'
import { Mark } from './components/Landing'
import { MissingClips } from './components/MissingClips'
import type { Capabilities, Clip, Job, Msg, Option, Overlay, OverlayKind, Overlays as OverlayData, ProfileStart, Resource, ResourceFolder, ResourceKind, Segment, Session, StyleAnswers, StyleQuestion, TimelineData } from './types'

const hello: Msg = {
  id: 'hello', role: 'app', at: 0,
  text: 'Your edit is ready. Tell me what to change: “the opening is too slow”, “take out the market”, “end on the sunset”. Everything can be undone.',
}
const EMPTY_TL: TimelineData = { fps: 30, total: 0, items: [], targets: [], grid: null }
const CHECK_ASK = 'Check my whole edit'

const EMPTY_OVERLAYS: OverlayData = {
  items: [], findings: [], style: { font: 'Clean', color: '#ffffff', accent: '#b9d9eb', captions: 'bottom', backing: 'shadow' },
}
const NO_ART: Graphic[] = []
const NO_CAPS: Capabilities = { llm: false, speech: false, vision: 'unavailable', links: false, music_folder: null, platform: '' }
const shortDate = (iso: string | null | undefined) => {
  const m = iso?.match(/^(\d{4})-(\d\d)-(\d\d)/)
  if (!m) return null
  const d = new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]))
  return d.toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' }).replace(/,/g, '').toUpperCase()
}
const r3 = (x: number) => Math.round(x * 1000) / 1000
// a shot's own settings (backend board.SHOT_FX) and their defaults, for Copy / Paste settings
const FX_PLAIN = { speed: 1, gain: 1, mute: false, rotate: 0, fill: false, mirror: false, fade_in: 0, fade_out: 0,
  punch: 0, effect: null, effect_amount: 1, reverse: false, brightness: 0, contrast: 0, saturation: 0, stabilize: 0 } as const
const FX_KEYS = Object.keys(FX_PLAIN) as (keyof typeof FX_PLAIN)[]
// anything off its default is worth saving to My resources (the effect's strength alone isn't)
const SHOT_SETTINGS = FX_KEYS.filter((k) => k !== 'effect_amount').map((k) => [k, FX_PLAIN[k]] as const)
const SEEN_FX = ['rotate', 'fill', 'mirror', 'effect', 'effect_amount', 'brightness', 'contrast', 'saturation']   // what a held frame can take
const pick = (o: Record<string, unknown>, keys: string[]) => Object.fromEntries(Object.entries(o).filter(([k]) => keys.includes(k)))

type Queue = { source: string; items: PlayItem[]; index: number }
/** a voiceover being recorded: the microphone, its recorder once the countdown ends, what it heard */
type Take = { stream: MediaStream; recorder: MediaRecorder | null; chunks: Blob[]; timer: number }

function useNarrow(px = 1100): boolean {
  const [n, setN] = useState(() => window.innerWidth < px)
  useEffect(() => {
    const mq = window.matchMedia(`(max-width: ${px - 1}px)`)
    const f = () => setN(mq.matches)
    mq.addEventListener('change', f)
    return () => mq.removeEventListener('change', f)
  }, [px])
  return n
}

// One project's workspace. The stage in the middle (Footage · Brief ·
// Rough cut · Story) is derived from the project's state, never set by
// hand; the stepper only lets you look back at an earlier one.

export default function App({ id, view }: { id: string; view: 'story' | 'frames' }) {
  const level = view
  const setLevel = (k: 'story' | 'frames') => go({ kind: 'project', id, view: k })
  const narrow = useNarrow()
  const [opened, setOpened] = useState<'loading' | 'ok' | string>('loading')
  const [clips, setClips] = useState<Clip[]>([])
  const [session, setSession] = useState<Session | null>(null)
  const [local, setLocal] = useState<Msg[]>([hello])
  const [importing, setImporting] = useState<Importing>(null)
  const [dragging, setDragging] = useState(false)
  const [pending, setPending] = useState<string | null>(null)
  const [selected, setSelected] = useState<string | null>(null)   // Frames: timeline entry
  // the other shots picked with it (⌘-click, ⇧-click, ⌘A): Delete, Copy, Cut act on all of them
  const [picked, setPicked] = useState<string[]>([])
  useEffect(() => { if (!selected) setPicked([]) }, [selected])
  // ⌘C / ⌘X: the shots on the clipboard, in the order they play; `cut` = they move on ⌘V
  const clip = useRef<{ keys: string[]; cut: boolean } | null>(null)
  const [copiedFx, setCopiedFx] = useState<{ n: number | null; fx: Record<string, unknown> } | null>(null)   // Copy settings
  const [storySel, setStorySel] = useState<Selection>(null)
  const [menu, setMenu] = useState<{ kind: 'story-shot' | 'frames-shot' | 'gap'; key: string; anchor: DOMRect } | null>(null)
  const [selAudio, setSelAudio] = useState<string | null>(null)   // Frames: a sound strip (extract audio)
  const [selJoin, setSelJoin] = useState<string | null>(null)     // Frames: the cut after this entry (its transition)
  const [insTab, setInsTab] = useState<InspectorTab>('edit')      // Frames: the inspector on the right
  const [motionCat, setMotionCat] = useState<MotionCatalogue | null>(null)   // motion designs (motion.py)
  const [motionBusy, setMotionBusy] = useState(false)
  const [swap, setSwap] = useState<{ key: string; thumb: string; id: string } | null>(null)
  const [undoable, setUndoable] = useState<{ turn: number; text: string } | null>(null)
  // The rough cut and its gate.
  const [approving, setApproving] = useState(false)
  const [segment, setSegment] = useState<Segment | null>(null)
  const [queue, setQueue] = useState<Queue | null>(null)
  const [marks, setMarks] = useState<Marks>({ in: null, out: null })
  const [flash, setFlash] = useState<string | null>(null)
  const [alt, setAlt] = useState(false)
  // Snapping switched off (S or the magnet button), remembered in this browser
  const [snapOff, setSnapOff] = useState(() => { try { return localStorage.getItem('vibecut.snapOff') === '1' } catch { return false } })
  const toggleSnap = () => setSnapOff((v) => {
    try { localStorage.setItem('vibecut.snapOff', v ? '0' : '1') } catch { /* private mode */ }
    note(v ? 'Snapping on' : 'Snapping off: hold ⌥ to snap for one drag')
    return !v
  })
  const [help, setHelp] = useState(false)
  const [selOverlay, setSelOverlay] = useState<string | null>(null)
  // one line of the picked group (a title and the line under it), tuned on its own; null = the whole group
  const [selLine, setSelLine] = useState<LineRole | null>(null)
  useEffect(() => { setSelLine(null) }, [selOverlay])
  // Frames: the panel beside the rail on the left (closed by clicking its item again)
  const [side, setSide] = useState<'media' | 'text' | 'graphics' | 'music' | 'chat' | 'resources' | null>(() => (window.innerWidth < 1100 ? null : 'media'))
  // the motion designs' gallery: what each needs at the playhead, read when the tab or the rail's panel opens or the edit changes
  const motionKey = (insTab === 'graphics' || side === 'graphics') && session?.board ? `${session.graphics?.items.length ?? 0}:${session.board.beats?.length ?? 0}` : ''
  useEffect(() => {
    if (!motionKey) return
    let alive = true
    api.motion(phStore.get()).then((c) => { if (alive) setMotionCat(c) }).catch(() => {})
    return () => { alive = false }
  }, [motionKey])
  // My resources: the creator's saved looks, effects, songs... (null until the folder is first opened)
  const [folder, setFolder] = useState<ResourceFolder | null>(null)
  const [folderError, setFolderError] = useState<string | null>(null)
  const [layout, setSize] = useLayout()
  const stageRef = useRef<HTMLDivElement>(null)
  const isSaving = useSyncExternalStore(saving.subscribe, saving.get)
  const [exporting, setExporting] = useState(false)
  // your profile, asked once a video has come out (ProfileAsk.tsx)
  const exported = useRef(false)
  const [askProfile, setAskProfile] = useState<ProfileStart | null>(null)
  const [remixing, setRemixing] = useState(false)
  const [referencing, setReferencing] = useState(false)
  const [talkOpen, setTalkOpen] = useState(false)
  const [voOpen, setVoOpen] = useState(false)   // Add a voiceover… (Voiceover.tsx)
  const [more, setMore] = useState(false)
  const [chatOpen, setChatOpen] = useState(false)     // narrow screens: the chat as a drawer
  const [restart, setRestart] = useState(false)
  const [renaming, setRenaming] = useState(false)
  // Looking back at an earlier stage without leaving the story.
  const [peek, setPeek] = useState<Stage | null>(null)
  // The style questions after the first description.
  const [asking, setAsking] = useState<{ text: string; questions: StyleQuestion[] | null; tailored: boolean } | null>(null)
  const dragDepth = useRef(0)
  const videoRef = useRef<HTMLVideoElement>(null)
  const backRef = useRef<HTMLVideoElement>(null)
  const veilRef = useRef<HTMLDivElement>(null)
  const musicRef = useRef<HTMLAudioElement>(null)
  const mixRef = useRef<HTMLAudioElement>(null)
  const [boardPlay, setBoardPlay] = useState(false)
  const [boardShot, setBoardShot] = useState<string | null>(null)
  const tr = useStore(transportStore)
  const tl = session?.timeline ?? EMPTY_TL
  const fr = 1 / tl.fps
  // ---- a stretch of time: the seconds marked (I / O) or dragged (Shift on the ruler) ----
  // It names seconds of one state of the edit, so it carries that state's version; a dragged
  // stretch is let go when the edit moves on under it (those seconds may hold another picture).
  const rev = session?.version?.rev ?? ''
  const marksRev = useRef('')
  const markStretch = (m: Marks, at = rev) => { marksRev.current = at; setMarks(m) }
  useEffect(() => {
    if (marks.drag && marksRev.current !== rev) setMarks({ in: null, out: null })
  }, [rev]) // eslint-disable-line react-hooks/exhaustive-deps
  const stretch: ChatStretch | null = useMemo(() => {
    if (marks.in == null || marks.out == null || marks.out - marks.in <= fr || !tl.items.length) return null
    const a = Math.max(0, marks.in), b = Math.min(tl.total, marks.out)
    // the scenes under it, by the names the timeline shows
    const names: string[] = []
    for (const it of tl.items) if (it.seq_end > a + fr / 2 && it.seq_start < b - fr / 2 && names.at(-1) !== it.beat_title) names.push(it.beat_title)
    return { a, b, rev: marks.drag ? marksRev.current || rev : rev,
             title: names.length > 1 ? `${names[0]} to ${names.at(-1)}` : names[0] ?? '' }
  }, [marks, tl, rev, fr])
  const ovData = session?.overlays ?? EMPTY_OVERLAYS
  const art = session?.graphics?.items ?? NO_ART      // the graphic animations, drawn under the captions
  const caps = session?.capabilities ?? NO_CAPS
  const brief = session?.brief ?? null
  const parts = useMemo(() => partsOf(tl.items), [tl.items])
  const inEdit = useMemo(() => new Set(tl.items.flatMap((x) => (x.clip_id ? [x.clip_id] : []))), [tl.items])
  const overlayView = useMemo(() => ({ items: ovData.items, style: ovData.style, parts, graphics: art }), [ovData, parts, art])
  const profileInitial = useMemo(() => {
    try { return loadProfile(window.localStorage).profile.name.trim().charAt(0).toUpperCase() || '☺' } catch { return '☺' }
  }, [])


  const refresh = useCallback(async () => {
    const [p, s] = await Promise.all([api.project(), api.session()])
    setClips(p.clips)
    setSession(s)
  }, [])

  useEffect(() => {
    let live = true
    api.openProject(id)
      .then(async (r) => { if (!live) return; setSession(r.session); const p = await api.project(); if (live) { setClips(p.clips); setOpened('ok') } })
      .catch((e) => { if (live) setOpened((e as Error).message || 'This project could not be opened.') })
    transport.attach(videoRef.current, backRef.current, veilRef.current)
    return () => { live = false; transport.stop() }
  }, [id])
  // the new edit carries what an Adjust slider was showing by hand
  useEffect(() => { transport.setItems(tl.items, tl.total); transport.setToneLive(null, null) }, [tl])
  // Music by default is picked in the background (online it can take a
  // minute); poll until it lands as a turn, then offer Undo for it.
  const bedStage = session?.bed?.stage
  useEffect(() => {
    if (bedStage !== 'looking') return
    let stop = false
    const timer = window.setInterval(async () => {
      try {
        const s = await api.session()
        if (stop) return
        setSession(s)
        if (s.bed?.stage !== 'looking') {
          window.clearInterval(timer)
          if (s.bed?.stage === 'done') offerUndo(s)
          else if (s.bed?.why) note(s.bed.why)
        }
      } catch { /* the next tick tries again */ }
    }, 1500)
    return () => { stop = true; window.clearInterval(timer) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [bedStage])
  useEffect(() => {
    const byId = new Map(clips.map((c) => [c.id, c.samples]))
    transport.setSamples((id, t) => {
      const s = byId.get(id)
      if (!s?.times.length) return null
      let k = 0
      s.times.forEach((x, i) => { if (Math.abs(x - t) < Math.abs(s.times[k] - t)) k = i })
      return `${s.base}${k}`
    })
  }, [clips])
  const wfState = session?.workflow?.state
  const atGate = wfState === 'cut-review'

  // ---- where we are ----------------------------------------------------------
  const stage: Stage = deriveStage({
    clips: clips.length, workflow: wfState ?? 'intake', brief: !!brief,
    proposals: !!session?.proposals, board: !!session?.board,
  })
  const done = reached({ clips: clips.length, workflow: wfState ?? 'intake', brief: !!brief, proposals: !!session?.proposals, board: !!session?.board })
  // "Edit it myself": the editor with an empty timeline, before anything is made
  const [byHand, setByHand] = useState(false)
  const shown: Stage = byHand && !session?.board ? 'story' : peek && done.includes(peek) ? peek : stage
  // The style step has no page of its own (sarah, 2026-10-07: "delete this
  // entire page"): its questions open over the stacks, and once answered the
  // rough cut is next. What the video is comes from the clips (pitch.guess).
  const screen: Stage = shown === 'brief' ? (brief ? 'cut' : 'footage') : shown
  useEffect(() => { if (peek && !done.includes(peek)) setPeek(null) }, [peek, done])
  useEffect(() => { if (shown !== 'story' && level === 'frames') setLevel('story') }, [shown]) // eslint-disable-line react-hooks/exhaustive-deps
  // Once a story is chosen the edit lives in Frames (sarah, 2026-10-04), and
  // since 2026-10-07 only there: the other stories open from More and close
  // back into Frames. No Story / Frames switch.
  const [othersOpen, setOthersOpen] = useState(false)
  useEffect(() => {
    if (session?.board && shown === 'story' && !talkOpen && level === 'story' && !othersOpen) setLevel('frames')
  }, [session?.board, shown, talkOpen, level, othersOpen])
  const showStep = (s: Stage) => { setPeek(s === stage ? null : s); setMenu(null); stopQueue(); setSegment(null); if (s !== 'story') transport.stop() }

  const cutOverride = async (target: string, action: string, range?: [number, number]) => {
    await api.override(target, action, range)
    await refresh()
  }
  const approveCut = async () => {
    setApproving(true)
    try {
      const s = await api.approve()
      setSession(s)
      setPeek(null)
      // The creator already said what the video is and how it should feel.
      if (s.brief && !s.proposals && !s.board) await send(s.brief.message, s.brief.style)
    } catch (e) { note((e as Error).message) } finally { setApproving(false) }
  }
  // The rough trim has no page any more (sarah, 2026-10-07): once the style
  // questions are answered it's approved as it stands and the story is built.
  // Every trim stays changeable in Frames by dragging a shot's ends.
  const autoApproved = useRef(false)
  useEffect(() => {
    // after the clips load: building the story needs them
    if (atGate && brief && clips.length && !approving && !autoApproved.current) { autoApproved.current = true; approveCut() }
    if (!atGate) autoApproved.current = false
  }, [atGate, !!brief, clips.length > 0]) // eslint-disable-line react-hooks/exhaustive-deps
  // Past the gate with the questions answered but no story yet (the build was
  // interrupted, or the page reloaded mid-way): build it, once.
  const built = useRef(false)
  const waiting = !!wfState && !['intake', 'indexing', 'rough-cut', 'cut-review'].includes(wfState)
    && !!brief && !session?.proposals && !session?.board
  useEffect(() => {
    if (waiting && clips.length && !pending && !approving && !built.current) { built.current = true; send(brief!.message, brief!.style) }
    if (!waiting) built.current = false
  }, [waiting, clips.length > 0, !!pending, approving]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    transport.attach(videoRef.current, backRef.current, veilRef.current)
    if (level === 'frames') transport.seek(phStore.get())
    else transport.stop()
    setMenu(null)
  }, [level, shown])
  // Watch, the editor and Story each draw their own player, so the picture
  // is a new element after Fine-tune: the transport follows it there, or the
  // editor stayed black (sarah, 2026-10-20).
  const attached = useRef<HTMLVideoElement | null>(null)
  useEffect(() => {
    const v = videoRef.current
    if (!v || v === attached.current) return
    attached.current = v
    transport.attach(v, backRef.current, veilRef.current)
    if (level === 'frames' && !segment) transport.seek(phStore.get())
  })
  useEffect(() => { transport.audio = session?.music ? musicRef.current : null }, [session?.music])
  const mixKey = session?.mix?.key
  const transList = session?.mix?.transitions
  useEffect(() => { transport.setTransitions(byKey(transList), tl.fps) }, [transList, tl.fps])
  useEffect(() => { transport.mix = mixKey ? mixRef.current : null; transport.mixBroken = false }, [mixKey])
  useEffect(() => { if (!tr.playing) setBoardPlay(false) }, [tr.playing])
  useEffect(() => {
    if (!boardPlay) { setBoardShot(null); return }
    const show = () => {
      const k = locate(tl.items, phStore.get())
      const it = k < 0 ? null : tl.items[k]
      setBoardShot(it && it.kind === 'shot' ? it.key : null)
    }
    show()
    return phStore.subscribe(show)
  }, [boardPlay, tl.items])

  const say = useCallback((text: string, busy = false) => {
    const id = uid()
    setLocal((ms) => [...ms, { id, role: 'app', text, busy, at: Date.now() }])
    return (next: string, stillBusy = false) =>
      setLocal((ms) => ms.map((m) => (m.id === id ? { ...m, text: next, busy: stillBusy } : m)))
  }, [])

  const flashTimer = useRef<number | undefined>(undefined)
  const undoTimer = useRef<number | undefined>(undefined)
  const note = (text: string) => {
    setFlash(text)
    window.clearTimeout(flashTimer.current)
    flashTimer.current = window.setTimeout(() => setFlash(null), 2800)
  }

  // ---- chat ------------------------------------------------------------------
  const chatItems: ChatItem[] = useMemo(() => {
    const out: (ChatItem & { at: number })[] = [
      ...local.map((m) => ({ type: 'local' as const, msg: m, at: m.at })),
      ...(session?.turns ?? []).map((t) => ({ type: 'turn' as const, turn: t, at: t.at * 1000 })),
    ]
    return out.sort((a, b) => a.at - b.at)
  }, [local, session])

  // extra comes only from the chat box: the moment a message is about and the
  // cost Send showed. The app's own sends (the first story) carry neither, so
  // on the course key they're built by the free rules, never the AI.
  const chatRid = useRef<string | null>(null)
  const stopped = useRef<Set<string>>(new Set())
  const send = async (text: string, style?: StyleAnswers, extra?: SendExtra) => {
    if (!clips.length) {
      setLocal((ms) => [...ms, { id: uid(), role: 'user', text, at: Date.now() }])
      say('Add some clips first — then there’s something to arrange.')
      return
    }
    // The first description: ask a few style questions before anything is built.
    if (!style && !session?.board && !session?.proposals && !brief) { askStyle(text); return }
    const rid = uid()
    chatRid.current = rid
    setPending(text)
    const mine = { id: uid(), role: 'user' as const, text, at: Date.now() }
    try {
      const r = await api.chat(text, style, extra?.ai_ok ?? null, extra?.t ?? null, rid, extra?.stretch ?? null)
      setSession(r)
      // the stretch it was about, where it sits now (slowed, it is longer): still selected, on the new state
      if (r.stretch && !r.stopped) markStretch({ in: r.stretch[0], out: r.stretch[1], drag: true }, r.version?.rev ?? '')
      if (stopped.current.has(rid)) {
        stopped.current.delete(rid)
        // Stop came too late: the answer had already changed the edit
        if (!r.stopped) say('It had already made that change when you pressed Stop. Its Undo is right above.')
        else if (r.stop_cost) say(`The stopped answer cost ${cents(r.stop_cost)}.`)
      } else {
        setPeek(null)
      }
    } catch (e) {
      const err = e as Error & { status?: number }
      if (stopped.current.delete(rid)) { if (extra) api.session().then(setSession, () => {}); return }
      setLocal((ms) => [...ms, mine, {
        id: uid(), role: 'app', at: Date.now(),
        text: extra ? `That didn’t work: ${err.message} Nothing in your edit changed.` : err.message,
        // the AI was out of reach or its answer was unusable: worth one more go (409s aren't)
        retry: extra && (err.status == null || err.status >= 500) ? text : undefined,
      }])
      // a failed answer can still have been paid for: the total moves
      if (extra) api.session().then(setSession, () => {})
    } finally {
      if (chatRid.current === rid) { chatRid.current = null; setPending(null) }
    }
  }
  // Check my edit: the AI looks over every shot of the cut at once and fixes
  // what's clearly wrong, as one undoable turn. aiOk is the price the button showed.
  const [checking, setChecking] = useState(false)
  const checkEdit = async (aiOk: number) => {
    const rid = uid()
    chatRid.current = rid
    setPending(CHECK_ASK)
    setChecking(true)
    try {
      const r = await api.check(aiOk, rid)
      setSession(r)
      if (stopped.current.delete(rid)) {
        if (!r.stopped) say('It had already made its changes when you pressed Stop. Their Undo is right above.')
        else if (r.stop_cost) say(`The stopped check cost ${cents(r.stop_cost)}.`)
      }
    } catch (e) {
      if (stopped.current.delete(rid)) { api.session().then(setSession, () => {}); return }
      setLocal((ms) => [...ms, { id: uid(), role: 'user', text: CHECK_ASK, at: Date.now() },
        { id: uid(), role: 'app', at: Date.now(), text: `That didn’t work: ${(e as Error).message} Nothing in your edit changed.` }])
      api.session().then(setSession, () => {})
    } finally {
      setChecking(false)
      if (chatRid.current === rid) { chatRid.current = null; setPending(null) }
    }
  }
  // Stop: the box is free again at once; the answer, when it lands, changes nothing.
  const stopChat = () => {
    const rid = chatRid.current
    if (!rid || !pending) return
    stopped.current.add(rid)
    chatRid.current = null
    setLocal((ms) => [...ms, { id: uid(), role: 'user', text: pending, at: Date.now() },
      { id: uid(), role: 'app', text: 'Stopped. Nothing in your edit changed.', at: Date.now() }])
    setPending(null)
    api.chatStop(rid).catch(() => {})
  }

  const askStyle = (text: string) => {
    setAsking({ text, questions: null, tailored: false })
    api.questions(text)
      .then((r) => setAsking((a) => a && a.text === text ? { ...a, questions: r.questions, tailored: r.tailored } : a))
      .catch(() => setAsking((a) => a && a.text === text ? { ...a, questions: [] } : a))
  }
  // No "what's this video about?" any more (sarah, 2026-10-06): the clips
  // say it (day / trip, what's in them), and the questions open straight away.
  // No questions either (sarah, 2026-10-07): the suggested length, captions
  // on, straight to the stories. Length and Captions are in Frames.
  // Two picks remain (2026-10-10): the frame and the look, in one popup
  // with the footage's own defaults; "Make my video" builds the rest.
  const autoBrief = useRef(false)
  const [setup, setSetup] = useState<{ data: SetupData | null; busy: boolean; progress?: MakeJob | null } | null>(null)
  const playOnLand = useRef(false)   // the first thing after Make my video is the video, playing
  // Watch: the video full-size with four chips and Download; the editor
  // (rail, inspector, timeline) waits behind one Fine-tune link. A made
  // video opens here; a hand-cut one opens in the editor.
  const [watching, setWatching] = useState<boolean | null>(null)
  const [savingRecipe, setSavingRecipe] = useState(false)    // Save as my recipe (recipes.py)
  // words a quick edit hands to AI Edit's box (never sent from there by itself)
  const [chatDraft, setChatDraft] = useState<{ text: string; n: number } | null>(null)
  useEffect(() => {
    if (watching === null && session?.board) setWatching(session.board.option === 'made' || session.board.option === 'remix')
  }, [session?.board, watching])
  // The Director first (Director.tsx; the brief of 2026-11-30): a talk about
  // the footage before the two picks. Once it is done (or "Surprise me" was
  // picked) the picks open straight away; the name menu reopens the talk.
  const [directing, setDirecting] = useState(false)
  // The studio's modes (the redesign of 2026-11-30): Story (StoryStudio, the talk and the story proposal), Style
  // (YourStyle), Edit (the editor) and Review (the made video, watched). One workspace, one project state: Story and
  // Style lie over the editor, which stays as it was underneath, so switching loses nothing.
  const [styling, setStyling] = useState(false)
  // Watch and tell me (Review.tsx; the brief's Live Director, its part that needs no live model):
  // the video plays, notes are taken about what is on screen, the queue is applied at the end
  const [reviewing, setReviewing] = useState(false)
  const startReview = () => {
    timelineOwns(); snapStore.set(null)
    if (tl.total && phStore.get() > tl.total - 1) transport.seek(0)
    setReviewing(true)
    transport.play(1)
  }
  const openSetup = () => {
    setSetup({ data: null, busy: false })
    api.setup().then((d) => setSetup((x) => x && { ...x, data: d }), (e) => { note((e as Error).message); setSetup(null) })
  }
  // Versions of this video (Versions.tsx, backend versions.py): the same clips cut another way,
  // each its own edit. Switching swaps the workspace (App is keyed by id), so the moment to land
  // on and the pair being compared ride across in versionHandOff.
  const [versionsView, setVersionsView] = useState<VersionsView | null>(null)
  const [comparing, setComparing] = useState<{ a: string; b: string } | null>(null)
  const versionFor = useRef<{ name: string; frame?: string | null } | null>(null)   // the Make in the two-picks dialog is for a new version
  const switchVersion = async (to: string, pair: { a: string; b: string } | null = comparing) => {
    const t = phStore.get(), playing = transportStore.get().playing
    transport.stop()
    let at: number | undefined
    try { if (session?.board) at = (await api.versionMoment(to, t)).t } catch { /* it opens at its start */ }
    versionHandOff.set(to, { t: at, play: playing, compare: pair })
    setVersionsView(null)
    go({ kind: 'project', id: to, view: 'frames' })
  }
  const startVersion = async (n: NewVersion) => {
    transport.stop()
    if (n.start === 'same') {
      const t = phStore.get()
      const r = await api.versionCreate(n.name, n.before)
      versionHandOff.set(r.id, { t: n.before == null ? t : 0, note: `You’re on “${n.name}” now. “${session?.family?.name ?? 'Original'}” is as you left it.` })
      setVersionsView(null)
      go({ kind: 'project', id: r.id, view: 'frames' })
      return
    }
    // made again: the two picks first; the version is made when Make is pressed, not before
    versionFor.current = { name: n.name, frame: n.start === 'frame' ? otherFrame(session?.brief?.style?.format, tl.total) : null }
    setVersionsView(null)
    openSetup()
  }
  const landed = useRef(false)
  useEffect(() => {
    if (landed.current || opened !== 'ok' || !session?.board || !tl.total) return
    landed.current = true
    const h = versionHandOff.take(id)
    if (!h) return
    if (h.compare) { setComparing(h.compare); setWatching(true) }
    if (h.note) note(h.note)
    if (h.t == null && !h.play) return
    window.setTimeout(() => { snapStore.set(null); transport.seek(Math.min(h.t ?? 0, tl.total)); if (h.play) transport.play(1) }, 400)
  }, [opened, session?.board, tl.total]) // eslint-disable-line react-hooks/exhaustive-deps
  // The first video (the beta's first run): one optional question, "What are we making?", then it is made,
  // with the steps the server reports and a retry if it fails (WhatMaking.tsx). The Story workspace's talk is
  // one click away from it, and is where "Make it again" still goes once there is a video.
  const [firstMake, setFirstMake] = useState<FirstMake | null>(null)
  const startQuestions = (talk = false) => {
    if (asking || autoBrief.current || setup || directing || frontDoor.current || remixing || firstMake) return
    transport.stop()
    setStyling(false)
    if (!talk && !session?.board) { setFirstMake({ busy: false, job: null, failed: null }); return }
    setDirecting(true)       // the Story workspace: the talk, the proposal, and Make from there
  }
  const firstVideo = (making: Making) => {
    setFirstMake({ busy: true, job: null, failed: null })
    makeIt(undefined, undefined, true, null, null, null, (job) => setFirstMake((x) => x && { ...x, job }), undefined, {
      making, onFail: (message, job) => setFirstMake({ busy: false, job: null, failed: { message, at: job?.failed_at ?? null, making } }),
    })
  }
  // Make my video (2026-10-17): the one pipeline runs as a job; the dialog
  // shows where it is; when it lands the edit opens in Frames and plays.
  // The AI switch: off by default; on, Make shows this edit's cost first and
  // only a Make carrying that estimate lets the AI plan it (backend oai.py).
  const [ai, setAI] = useState<AIState | null>(null)
  const [estimate, setEstimate] = useState<AIEstimate | null>(null)
  useEffect(() => {
    // read again when the window comes back: the switch may have changed elsewhere
    const read = () => { api.ai().then(setAI, () => setAI(null)) }
    read()
    window.addEventListener('focus', read)
    return () => window.removeEventListener('focus', read)
  }, [])
  const toggleAI = async (on: boolean) => {
    try { setAI(await api.setAI(on)) } catch (e) { note((e as Error).message) }
  }
  // Who answers the chat (backend llm.chat_provider): OpenAI on the course
  // key while the switch is on, else Claude if its key is set. The chat box
  // reads what one message costs before anything is sent, again whenever the
  // edit changes (the prompt carries the edit).
  const chatWho: ChatProvider = ai?.available && ai.on ? 'openai' : caps.llm ? 'claude' : null
  const turnsKey = `${session?.turns.length ?? 0}/${session?.turns.filter((x) => x.undone).length ?? 0}`
  useEffect(() => {
    setEstimate(null)
    if (!setup || !ai?.on || setup.busy) return
    let live = true
    api.makeEstimate().then((e) => live && setEstimate(e), (e) => live && note((e as Error).message))
    return () => { live = false }
  }, [!!setup, ai?.on]) // eslint-disable-line react-hooks/exhaustive-deps
  const makeIt = async (format: string | undefined, look: string | undefined, music: boolean = true, vibe: string | null = null, aiCost: number | null = null,
                        dna: string | null = null, tell?: (job: MakeJob) => void, trend?: string,
                        first?: { making: Making; onFail: (message: string, job: MakeJob | null) => void }) => {
    if (autoBrief.current) return
    autoBrief.current = true
    setSetup((x) => x && { ...x, busy: true })
    // Try another version…: the version is made first (a copy of this edit), then made again in it,
    // so the video that was open is never touched
    const forVersion = versionFor.current
    let madeIn: string | null = null
    let last: MakeJob | null = null
    try {
      if (forVersion) madeIn = (await api.versionCreate(forVersion.name)).id
      // the price the button showed goes with it; without one the rules make the edit, free
      // the one question's answer rides along (the music switch then stays as last time)
      let job = await api.make(first ? { making: first.making, vibe, dna, ai_ok: aiCost } : { format, look, music, vibe, dna, ai_ok: aiCost, trend })
      last = job
      setSetup((x) => x && { ...x, progress: job })
      tell?.(job)
      while (job.stage !== 'done' && job.stage !== 'error') {
        await new Promise((r) => window.setTimeout(r, 700))
        job = await api.makeStatus(job.id)
        last = job
        setSetup((x) => x && { ...x, progress: job })
        tell?.(job)
      }
      if (job.stage === 'error') throw new Error(job.error ?? 'Making the video failed')
      if (madeIn) {
        versionFor.current = null
        versionHandOff.set(madeIn, { t: 0, play: true, note: `“${forVersion!.name}” is made. “${session?.family?.name ?? 'Original'}” is as you left it.` })
        setSetup(null)
        go({ kind: 'project', id: madeIn, view: 'frames' })
        return
      }
      const real = await api.session()
      // Watch it edit: the moves play in the editor first, then the video opens as before
      const got = await api.makeShow().catch(() => null)
      const plan = got && { ...got, steps: compact(got.steps) }
      setSetup(null)
      setFirstMake(null)
      watchedS.current = 0; setWatchedIt(false)     // a new cut: it hasn't been watched yet
      setDirecting(false)      // made: on to Review, where the video plays (after its moves, when there are some)
      setStyling(false)
      setLevel('frames')
      if (plan?.steps.length) {
        transport.stop()
        setWatching(false)
        setSession(viewOf(real, plan, 0))
        setShow({ plan, k: 0, real, side, fit: showFit(plan) })
      } else {
        playOnLand.current = true
        setSession(real)
        setWatching(true)
      }
    } catch (e) {
      if (madeIn) {
        // the version exists (the same edit as before); say so instead of leaving her on the wrong video
        versionFor.current = null
        versionHandOff.set(madeIn, { note: `“${forVersion!.name}” is the same edit for now: making it again didn’t work (${(e as Error).message}).` })
        setSetup(null)
        go({ kind: 'project', id: madeIn, view: 'frames' })
        return
      }
      // the first video's dialog says what stopped and offers the same again; the picks dialog says it in a line
      if (first) first.onFail((e as Error).message, last)
      else note((e as Error).message)
      if (!last || last.stage !== 'error') track('action_failed', { what: 'make', status: (e as { status?: number }).status ?? 0 })
      setSetup((x) => x && { ...x, busy: false, progress: null })
    } finally {
      autoBrief.current = false
    }
  }
  useEffect(() => {
    if (!playOnLand.current || level !== 'frames' || !session?.board || !tl.total) return
    playOnLand.current = false
    const t = window.setTimeout(() => { snapStore.set(null); transport.seek(0); transport.play(1) }, 400)
    return () => window.clearTimeout(t)
  }, [level, session?.board, tl.total])
  // Watch it edit (makeShow.ts): after Make, the editor plays back the moves
  // it made, one step at a time, then opens the video as before. The edit has
  // already landed; `real` is it, and nothing can be touched until it's back.
  const [show, setShow] = useState<{ plan: MakeShow; k: number; real: Session; side: typeof side; fit: { total: number; count: number } } | null>(null)
  const showRef = useRef(show)
  showRef.current = show
  // "Would you actually post this?" waits until enough of this cut has really played on the Watch screen
  const watchedS = useRef(0)
  const [watchedIt, setWatchedIt] = useState(false)
  useEffect(() => {
    if (!tr.playing || !watching || show || watchedIt) return
    const t = window.setInterval(() => { watchedS.current += 0.5; if (watchedEnough(watchedS.current, tl.total)) setWatchedIt(true) }, 500)
    return () => window.clearInterval(t)
  }, [tr.playing, watching, !!show, watchedIt, tl.total])
  const endShow = () => {
    const x = showRef.current
    if (!x) return
    setShow(null)
    setSelected(null); setSelOverlay(null); setSelJoin(null); setSelAudio(null)
    if (!narrow) setSide(x.side)
    setInsTab('edit')
    setSession(x.real)
    api.session().then(setSession, () => {})
    playOnLand.current = true
    setWatching(true)
  }
  useEffect(() => {
    if (!show) return
    const { plan, k } = show
    const s = plan.steps[k]
    if (!s) { endShow(); return }
    setSession(viewOf(show.real, plan, k))
    const p = panelOf(s.kind)
    if (p.side && !narrow) setSide(p.side)
    setInsTab(p.tab)
    setSelected(s.shot ?? null)
    setSelOverlay(s.overlay ?? null)
    setSelJoin(s.join ?? null)
    setSelAudio(null)
    // a clip landing is carried in from Media, once the timeline has drawn it
    const fly = s.kind === 'lay' && s.shot ? window.setTimeout(() => flyClip(s.shot!, Math.min(420, dwell(s, plan.steps) + 120)), 30) : 0
    const t = window.setTimeout(() => setShow((x) => (x && x.k === k ? { ...x, k: k + 1 } : x)), dwell(s, plan.steps))
    return () => { window.clearTimeout(t); window.clearTimeout(fly) }
  }, [show?.k, show?.plan]) // eslint-disable-line react-hooks/exhaustive-deps
  // the playhead on what just changed, once the transport has the step's shots
  const showAt = show?.plan.steps[show.k]?.at
  useEffect(() => { if (showAt != null) transport.seek(showAt) }, [tl, showAt])
  useEffect(() => {
    if (!show) return
    // nothing reaches the editor while the moves play; Escape skips to the end
    const key = (e: KeyboardEvent) => {
      e.stopImmediatePropagation()        // the browser's own (⌘R, ⌘W) still work; the editor's (⌘Z) don't
      if (e.code === 'Space') e.preventDefault()
      if (e.type === 'keydown' && e.key === 'Escape') endShow()
    }
    window.addEventListener('keydown', key, true)
    window.addEventListener('keyup', key, true)
    return () => { window.removeEventListener('keydown', key, true); window.removeEventListener('keyup', key, true) }
  }, [!!show]) // eslint-disable-line react-hooks/exhaustive-deps
  const lit = show ? panelOf(show.plan.steps[show.k]?.kind ?? 'other').lit : []
  const showStepNow = show?.plan.steps[show.k]
  const acting = showStepNow ? { tool: toolOf(showStepNow), key: showStepNow.key ?? showStepNow.shot ?? null,
                                 phase: showStepNow.phase, move: showStepNow.move } : null
  const LIT = 'ring-2 ring-inset ring-accent'
  // Opening a project that's waiting on them: the questions are simply there.
  useEffect(() => {
    if (shown === 'brief' && !brief && clips.length && !asking) startQuestions()
  }, [shown, !!brief, clips.length > 0]) // eslint-disable-line react-hooks/exhaustive-deps
  const answered = async (picks: Picks, extra: string) => {
    if (!asking?.questions) return
    const { text, questions } = asking
    setAsking(null)
    const b = { ...composeBrief(text, questions, picks, extra), said: sayPicks(questions, picks) }
    try {
      const s = await api.brief(b.message, b.style, b.said)
      setSession(s)
      setPeek(null)
      // Past the gate already (approved earlier, nothing built): build now.
      if (s.workflow.state !== 'cut-review' && !s.proposals && !s.board) await send(b.message, b.style)
    } catch (e) { note((e as Error).message) }
  }

  const offerUndo = (s: Session) => {
    const t = s.turns.at(-1)
    if (t?.skipped.length) note(`Couldn’t: ${t.skipped[0]}`)
    if (t && t.lines.length && !t.skipped.length) {
      setUndoable({ turn: t.id, text: t.lines.map((l) => l.text).join(' · ') })
      window.clearTimeout(undoTimer.current)
      undoTimer.current = window.setTimeout(() => setUndoable(null), 7000)
    }
  }

  // A change on the selected stretch from the app's own controls (no AI): the backend cuts at its two
  // ends and changes only what's between, one undoable turn; what reached outside it is said.
  // why the last change on the stretch didn't land (a locked scene, an empty space), said beside the control
  // that asked for it; for a lock, with what was asked, so "Change it anyway" can send it again with her yes
  const [stretchSaid, setStretchSaid] = useState<{ text: string; again?: { change: Record<string, unknown>; label: string } } | null>(null)
  useEffect(() => { setStretchSaid(null) }, [marks.in, marks.out])
  const runStretch = async (change: Record<string, unknown>, label: string, overLock = false) => {
    if (!stretch) return null
    try {
      const s = await api.range(stretch, change, label, overLock)
      setStretchSaid(null)
      setSession(s)
      offerUndo(s)
      if (change.remove) { setMarks({ in: null, out: null }); transport.seek(stretch.a) }
      else if (s.stretch) markStretch({ in: s.stretch[0], out: s.stretch[1], drag: true }, s.version?.rev ?? '')
      // what it did outside the stretch (everything after starts later, the music didn't move): said
      // with its Undo, where the eye is, and kept with the turn in History
      const last = s.turns.at(-1)
      if (last?.reply && !last.skipped.length) setUndoable({ turn: last.id, text: last.reply })
      return s
    } catch (e) {
      const text = (e as Error).message
      setStretchSaid({ text, again: /is locked|are locked/.test(text) ? { change, label } : undefined })
      return null
    }
  }
  const stretchName = stretch ? `${clock(stretch.a)}–${clock(stretch.b)}` : ''

  // a hand edit inside a locked scene asks first (the server names the scene and changes nothing)
  const [lockAsk, setLockAsk] = useState<{ ops: Record<string, unknown>[]; label: string; scenes: string[] } | null>(null)
  // the bottom card: the timeline, or the same edit as scenes (Scenes.tsx)
  const [lane, setLane] = useState<'timeline' | 'scenes'>('timeline')
  const scenesOn = lane === 'scenes' && !!session?.storyboard?.cards.length && !show
  const run = async (ops: Record<string, unknown>[], label: string, overLock = false) => {
    try {
      const s = await api.ops(ops, label, overLock)
      setSession(s)
      if (s.locked_ask?.length) { setLockAsk({ ops, label, scenes: s.locked_ask }); return null }
      offerUndo(s)
      return s
    } catch (e) {
      note(`Couldn’t apply that: ${(e as Error).message}`)
      return null
    }
  }

  // ---- My resources ---------------------------------------------------------
  const loadFolder = useCallback(() => {
    api.resources().then((f) => { setFolderError(null); setFolder(f) }).catch((e) => setFolderError((e as Error).message))
  }, [])
  useEffect(() => { if (side === 'resources') loadFolder() }, [side, loadFolder])
  // where a saved thing is taken from or put: the clicked shot, the clicked cut
  const resourceWhere = (kind: ResourceKind) => {
    const shot = selItem?.kind === 'shot' ? selItem.key : null
    const cut = selJoin ?? null
    if (kind === 'effect' && !shot) {
      // the Effects tab shows every shot's effect when nothing is clicked: take it off the first
      return { shot: tl.items.find((x) => x.kind === 'shot')?.key ?? null, after: cut }
    }
    if (kind === 'transition' && !cut) return { shot, after: session?.mix?.joins?.[0]?.after ?? null }
    if (kind === 'graphic') return { graphic: artSel?.id ?? null }
    return { shot, after: cut }
  }
  const saveResource = async (kind: ResourceKind, why: string | null) => {
    if (why) { note(why); return }
    try {
      const r = await api.saveResource(kind, resourceWhere(kind))
      setFolder((f) => (f ? { ...f, items: r.items } : f))
      note(`Saved “${r.item.name}” to My resources`)
    } catch (e) {
      // signed out: the folder opens on its sign-in card
      if ((e as { status?: number }).status === 401) { setSide('resources'); loadFolder() } else note((e as Error).message)
    }
  }
  const applyResource = async (r: Resource) => {
    try {
      const s = await api.useResource(r.id, { shot: selItem?.kind === 'shot' ? selItem.key : null, after: selJoin ?? null, t: phStore.get() })
      setSession(s)
      offerUndo(s)
    } catch (e) {
      if ((e as { status?: number }).status === 401) loadFolder()
      else note((e as Error).message.replace(/^./, (c) => c.toUpperCase()))
    }
  }

  // ---- your profile, after a video comes out ---------------------------------
  const afterExport = () => {
    if (!exported.current) return
    exported.current = false
    Promise.all([api.profileStart(), api.resources().catch(() => null)]).then(([p, f]) => {
      if (f) setFolder(f)
      // logged out (a shared link) it asks for an account instead, once in this browser
      if (p.signed_in ? p.ask : !askedHere()) setAskProfile(p)
    }).catch(() => {})
  }
  const keepResource = async (kind: ResourceKind) => {
    try {
      const r = await api.saveResource(kind, resourceWhere(kind))
      setFolder((f) => (f ? { ...f, items: r.items } : f))
      return true
    } catch (e) { note((e as Error).message); return false }
  }

  const toggle = async (turn: number) => { setSession(await api.toggle(turn)) }
  const lastDone = [...(session?.turns ?? [])].reverse().find((x) => !x.undone && x.has_ops)
  const lastUndone = [...(session?.turns ?? [])].reverse().find((x) => x.undone && x.has_ops)
  const undoRedo = (redo: boolean) => {
    const target = redo ? lastUndone : lastDone
    if (target) toggle(target.id)
  }
  const classify = async (req: ClassifyReq) => { setSession(await api.classify(req)) }
  const changeRule = async (id: string, action: 'forget' | 'narrow') => {
    try { setSession(await api.rule(id, action)) } catch (e) { note((e as Error).message) }
  }

  // ---- import ----------------------------------------------------------------
  // Follow a reading job to its end, saying where it is. Also used after a
  // reload, when the server is still reading clips the page asked for before.
  const follow = useCallback(async (first: Job, sizeText: string) => {
    let job = first
    while (job.stage !== 'done' && job.stage !== 'error') {
      const frac = job.stage === 'looking' ? 0.95 : 0.3 + 0.6 * (job.done / Math.max(1, job.total))
      setImporting({ frac, text: job.stage === 'looking'
        ? `Read ${job.total} clip${job.total === 1 ? '' : 's'}. Looking at what’s in each shot…`
        : `Reading clip ${Math.min(job.done + 1, job.total)} of ${job.total}${sizeText} — shots, capture time, place, quality, sound…` })
      await new Promise((r) => setTimeout(r, 250))
      job = await api.job(job.id)
    }
    return job
  }, [])

  const runImport = useCallback(async (paths: string[], picked: number, sizeText: string) => {
    const job = await follow(await api.import(paths), sizeText)
    await refresh()
    const added = job.total - job.errors.length
    if (job.stage === 'error') throw new Error(job.errors.at(-1)?.error ?? 'The import failed.')
    return { added, known: job.known, errors: job.errors.length, picked }
  }, [refresh, follow])

  // A reload while clips are being read: the server is still reading them, so the
  // progress comes back instead of an empty Clips page (it used to need a second reload).
  const resumed = useRef<string | null>(null)
  useEffect(() => {
    const r = session?.reading
    if (!r || importing || resumed.current === r.id) return
    resumed.current = r.id
    setImporting({ frac: 0.3, text: `Reading clip ${Math.min(r.done + 1, r.total)} of ${r.total}…` })
    follow(r, '').then(() => refresh()).catch(() => {}).finally(() => setImporting(null))
  }, [session?.reading, importing, follow, refresh])

  const importPicked = useCallback(async (picked: Picked[]) => {
    if (!picked.length) { note('No videos or photos in that drop.'); return }
    if (importing) return
    // Stay on the footage screen while it reads: the creator sees the clips
    // land and moves on when they choose to, not when the machine is done.
    if (shown === 'footage') setPeek('footage')
    const size = picked.reduce((n, p) => n + p.file.size, 0)
    setImporting({ frac: 0.03, text: `Found ${picked.length} clip${picked.length === 1 ? '' : 's'} (${bytes(size)}). Finding ${picked.length === 1 ? 'it' : 'them'} on disk…` })
    try {
      const loc = await api.locate(picked.map((p) => ({
        name: p.file.name, size: p.file.size, mtime: p.file.lastModified, relpath: p.relpath,
      })))
      const paths = picked.map((p) => loc.resolved[p.relpath]).filter(Boolean)
      const missing = picked.filter((p) => !loc.resolved[p.relpath])
      if (missing.length) {
        const batch = uid()
        let k = 0
        for (const p of missing) {
          setImporting({ frac: 0.05 + 0.25 * (k / missing.length), text: isHosted()
            ? `Uploading ${missing.length} clip${missing.length === 1 ? '' : 's'}… ${k}/${missing.length}`
            : `Copying ${missing.length} clip${missing.length === 1 ? '' : 's'} I couldn’t find on disk into the local cache… ${k}/${missing.length}` })
          paths.push((await api.upload(p.file, p.relpath, batch)).path)
          k++
        }
      }
      const r = await runImport(paths, picked.length, ` (${bytes(size)})`)
      const known = r.known ? ` (${r.known} already here)` : ''
      const line = `Added ${r.added} clip${r.added === 1 ? '' : 's'}${known}${r.errors ? ` · ${r.errors} couldn’t be read` : ''}.`
      if (stage === 'story') say(`${line} ${session?.board ? 'They’re on the shelf — nothing in your story changed.' : 'They’re on the shelf.'}`)
      else note(line)
    } catch (e) {
      note(`Import failed: ${(e as Error).message}`)
    } finally {
      setImporting(null)
    }
  }, [importing, runImport, say, stage, shown, session?.board])

  // Clips picked on the home page before this video existed: read them now.
  // Reels pasted beside them (the front door, plan step 4) wait until the
  // clips are read, then a Remix starts with them and lands as the story.
  const frontDoor = useRef<string[] | null>(null)
  const [frontLinks, setFrontLinks] = useState<string | null>(null)
  useEffect(() => {
    if (opened !== 'ok') return
    frontDoor.current = takeRefs()
    const p = takeHandoff()
    if (p?.length) importPicked(p)
    // the hosted beta's sample clips: already on the server, read like any others
    const sample = takeHandoffPaths()
    if (sample?.length) {
      setImporting({ frac: 0.03, text: `Reading ${sample.length} sample clips…` })
      runImport(sample, sample.length, '').then(() => note('These are made-up sample clips. Make a video from them to see how it works.'),
                                               (e) => note(`The sample clips couldn’t be read: ${(e as Error).message}`))
        .finally(() => setImporting(null))
    }
  }, [opened]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!frontDoor.current || importing || !clips.length || stage === 'footage') return
    const links = frontDoor.current.join('\n')
    frontDoor.current = null
    transport.stop(); videoRef.current?.pause(); stopQueue(); setMenu(null)
    setFrontLinks(links)
    setRemixing(true)
  }, [importing, clips.length, stage]) // eslint-disable-line react-hooks/exhaustive-deps

  const retryImport = async (paths: string[]) => {
    if (importing) return
    setImporting({ frac: 0.03, text: `Trying ${paths.length} file${paths.length === 1 ? '' : 's'} again…` })
    try { const r = await runImport(paths, paths.length, ''); note(`Added ${r.added} clip${r.added === 1 ? '' : 's'}${r.errors ? ` · ${r.errors} still can’t be read` : ''}.`) }
    catch (e) { note((e as Error).message) }
    finally { setImporting(null) }
  }

  useEffect(() => {
    const isFiles = (e: DragEvent) => e.dataTransfer?.types.includes('Files')
    const enter = (e: DragEvent) => { if (isFiles(e)) { dragDepth.current++; setDragging(true) } }
    const leave = (e: DragEvent) => { if (isFiles(e) && --dragDepth.current <= 0) { dragDepth.current = 0; setDragging(false) } }
    const over = (e: DragEvent) => { if (isFiles(e)) e.preventDefault() }
    const drop = async (e: DragEvent) => {
      if (!isFiles(e)) return
      e.preventDefault()
      dragDepth.current = 0
      setDragging(false)
      importPicked(await fromDataTransfer(e.dataTransfer!))
    }
    window.addEventListener('dragenter', enter)
    window.addEventListener('dragleave', leave)
    window.addEventListener('dragover', over)
    window.addEventListener('drop', drop)
    return () => {
      window.removeEventListener('dragenter', enter)
      window.removeEventListener('dragleave', leave)
      window.removeEventListener('dragover', over)
      window.removeEventListener('drop', drop)
    }
  }, [importPicked])

  // ---- previews (shelf, storyboard cards): a queue of spans ------------------
  const stopQueue = () => { setQueue(null) }
  const playAt = (q: Queue, k: number) => {
    const it = q.items[k]
    if (!it) { stopQueue(); videoRef.current?.pause(); return }
    transport.stop()
    setQueue({ ...q, index: k })
    setSegment({ key: uid(), clipId: it.clipId, start: it.start, end: it.end, autoplay: true })
  }
  const playSource = (source: string, list: PlayItem[]) => {
    if (source === 'board') {
      if (boardPlay) { transport.stop(); return }
      stopQueue()
      setSegment(null)
      transport.attach(videoRef.current, backRef.current, veilRef.current)
      transport.seek(0)
      transport.play(1)
      setBoardPlay(true)
      return
    }
    if (boardPlay) transport.stop()
    if (queue?.source === source) { stopQueue(); videoRef.current?.pause(); return }
    if (list.length) playAt({ source, items: list, index: 0 }, 0)
  }
  // A shot or a part of the story plays as the edit, not as its raw clip, so
  // its words on screen, joins and sound are what you see.
  const until = useRef<number | null>(null)
  const playEdit = (from: number, to: number) => {
    stopQueue()
    setSegment(null)
    transport.stop()
    transport.attach(videoRef.current, backRef.current, veilRef.current)
    transport.seek(from)
    until.current = to
    transport.play(1)
    setBoardPlay(true)
  }
  useEffect(() => phStore.subscribe(() => {
    if (until.current != null && phStore.get() >= until.current - 0.03) { until.current = null; transport.stop() }
  }), [])
  useEffect(() => { if (!tr.playing) until.current = null }, [tr.playing])
  const spanOf = (keys: string[]) => {
    const its = tl.items.filter((x) => keys.includes(x.key))
    return its.length ? [Math.min(...its.map((x) => x.seq_start)), Math.max(...its.map((x) => x.seq_end))] as const : null
  }
  const preview = (clipId: string, start: number, end: number, shotId: string) => {
    transport.lend()
    stopQueue()
    setSegment({ key: shotId + uid(), clipId, start, end, autoplay: true })
  }
  const timelineOwns = () => { stopQueue(); setSegment(null) }

  // ---- voiceover: Record, 3-2-1, the video plays without its sound while
  // you talk, Stop (or the end of the video) puts the take on its own strip
  // where you started, as one undoable turn (sarah, 2026-10-27: "build
  // voiceover"; the CapCut / iMovie convention). ----
  const [rec, setRec] = useState<{ from: number; count: number; live: boolean } | null>(null)
  const recRef = useRef<Take | null>(null)
  const stopRecording = () => {
    const r = recRef.current
    if (!r) return
    window.clearInterval(r.timer)
    transport.stop()
    transport.silent = false
    if (r.recorder && r.recorder.state !== 'inactive') { r.recorder.stop(); return }   // its onstop saves the take
    r.stream.getTracks().forEach((x) => x.stop())   // stopped during the countdown: nothing was recorded
    recRef.current = null
    setRec(null)
  }
  const startRecording = async () => {
    if (recRef.current) return
    if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      note('This browser can’t record from a microphone. Open VibeCut in Chrome to record your voice.')
      return
    }
    let stream: MediaStream
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
    } catch {
      note('VibeCut can’t hear your microphone. Allow it for this page in Chrome (the icon at the right of the address bar), then press Record again.')
      return
    }
    timelineOwns()
    transport.stop()
    if (phStore.get() >= tl.total - 0.05) transport.seek(0)
    const from = phStore.get()
    const r: Take = { stream, recorder: null, chunks: [], timer: 0 }
    recRef.current = r
    let n = 3
    setRec({ from, count: n, live: false })
    r.timer = window.setInterval(() => {
      n -= 1
      if (n > 0) { setRec({ from, count: n, live: false }); return }
      window.clearInterval(r.timer)
      const type = ['audio/webm;codecs=opus', 'audio/webm', 'audio/mp4'].find((t) => MediaRecorder.isTypeSupported(t))
      const mr = new MediaRecorder(stream, type ? { mimeType: type } : undefined)
      r.recorder = mr
      mr.ondataavailable = (e) => { if (e.data.size) r.chunks.push(e.data) }
      mr.onstop = async () => {
        stream.getTracks().forEach((x) => x.stop())
        recRef.current = null
        setRec({ from, count: 0, live: false })
        try {
          const s = await api.recordVoice(new Blob(r.chunks, { type: mr.mimeType || 'audio/webm' }), from)
          setSession(s)
          offerUndo(s)
        } catch (e) { note((e as Error).message) } finally { setRec(null) }
      }
      mr.start(250)
      transport.silent = true
      snapStore.set(null)
      transport.play(1)
      setRec({ from, count: 0, live: true })
    }, 1000)
  }
  // the video ran out, or something else stopped it: the take ends there
  useEffect(() => { if (rec?.live && !tr.playing) stopRecording() }, [rec?.live, tr.playing]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => () => { const r = recRef.current; if (r) { window.clearInterval(r.timer); r.stream.getTracks().forEach((x) => x.stop()); transport.silent = false } }, [])
  // A click on the timeline while a clip from Media plays: back to the video
  // at that frame, playing (sarah, 2026-10-20). Without a clip up it only seeks.
  const backToVideo = () => {
    if (!segment) return
    videoRef.current?.pause()
    timelineOwns()
    snapStore.set(null)
    transport.play(1)
  }

  // ---- the edit at the playhead ------------------------------------------------
  const tlRef = useRef(tl)
  tlRef.current = tl
  const here = (t: number) => {
    const items = tlRef.current.items
    const k = locate(items, t)
    return k < 0 ? null : items[k]
  }

  const cutAt = async (t: number, why = '') => {
    const it = here(t)
    if (!it) return
    if (it.kind === 'gap') { note('Nothing to cut in a gap'); return }
    if (t - it.seq_start < fr / 2 || it.seq_end - t < fr / 2) { note(`Already a cut at ${clock(t)}`); return }
    const s = await run([{ op: 'split', shot: it.key, at: r3(toSource(it, t)) }], `You cut shot ${it.n} at ${clock(t)}`)
    if (s) note(why || `Cut at ${clock(t)}`)
  }

  // The clip tools next to Split, as every editor has them: Duplicate (the
  // shot again right after itself), Freeze frame (the frame under the
  // playhead held, CapCut's 3 s), and Copy / Paste settings (CapCut's paste
  // attributes: speed, backwards, turn, crop, effect, push and sound).
  const toolShot = (): SeqItem | null => {
    const it = selItem ?? here(phStore.get())
    if (!it || it.kind !== 'shot') { note('Click a shot first'); return null }
    return it
  }
  const duplicate = () => {
    const it = toolShot()
    if (it) run([{ op: 'duplicate_shot', shot: it.key }], `You duplicated shot ${it.n}`)
  }
  const freeze = () => {
    const it = toolShot()
    if (!it) return
    if (it.freeze) { note('This is already a held frame: drag its end to hold it longer'); return }
    const t = phStore.get()
    const at = t >= it.seq_start && t <= it.seq_end ? t : it.seq_start
    run([{ op: 'freeze_frame', shot: it.key, at: r3(toSource(it, at)) }], `You froze a frame of shot ${it.n} at ${clock(at)}`)
  }
  const copyFx = () => {
    const it = toolShot()
    if (!it) return
    const fx = Object.fromEntries(FX_KEYS.map((k) => [k, it[k] ?? FX_PLAIN[k]]))
    setCopiedFx({ n: it.n, fx: it.freeze ? pick(fx, SEEN_FX) : fx })
    note(`Copied shot ${it.n}'s settings. Click another shot and Paste settings.`)
  }
  const pasteFx = () => {
    const it = toolShot()
    if (!it || !copiedFx) return
    // a held frame takes only what it can show: no speed, no sound, nothing backwards
    const fx = it.freeze ? pick(copiedFx.fx, SEEN_FX) : copiedFx.fx
    run([{ op: 'set_shot', shot: it.key, ...fx }], `You gave shot ${it.n} the settings of shot ${copiedFx.n ?? ''}`)
  }

  // A sound strip picked: B splits the strip at the playhead, not the shot under it
  const splitStrip = (): boolean => {
    if (!selAudio) return false
    const a = [...tlRef.current.audio?.strips ?? [], ...tlRef.current.audio?.voice ?? []].find((x) => x.id === selAudio)
    if (!a) return false
    const t = phStore.get()
    if (t <= a.at + 0.1 || t >= a.at + a.dur - 0.1) { note(`Put the playhead inside ${stripName(a)} to split it`); return true }
    void run([{ op: 'split_audio', audio: a.id, at: r3(t) }], `You split ${stripName(a)} at ${clock(t)}`)
    return true
  }

  // Everything under the playhead at once: the shot and each sound strip or
  // recorded take that runs across it (Premiere's Add Edit to All Tracks).
  const splitAll = () => {
    const t = phStore.get()
    const ops: Record<string, unknown>[] = []
    const it = here(t)
    if (it && it.kind !== 'gap' && t - it.seq_start >= fr / 2 && it.seq_end - t >= fr / 2) ops.push({ op: 'split', shot: it.key, at: r3(toSource(it, t)) })
    const under = [...tlRef.current.audio?.strips ?? [], ...tlRef.current.audio?.voice ?? []].filter((a) => t > a.at + 0.1 && t < a.at + a.dur - 0.1)
    for (const a of under) ops.push({ op: 'split_audio', audio: a.id, at: r3(t) })
    if (!ops.length) { note(`Nothing to split at ${clock(t)}`); return }
    void run(ops, `You split everything at ${clock(t)}${under.length ? ` (${under.length} sound strip${under.length > 1 ? 's' : ''} too)` : ''}`)
  }

  const cut = () => {
    if (splitStrip()) return
    const t = phStore.get()
    if (transportStore.get().playing) {
      const r = cutWhilePlaying(tlRef.current.targets, t)
      const d = r.t - t
      cutAt(r.t, r.target ? `Cut on ${r.target.label} (${d >= 0 ? '+' : ''}${d.toFixed(2)}s from your tap)`
        : `Cut at ${clock(t)} — nothing to snap to nearby`)
    } else {
      cutAt(t)
    }
  }

  const trimToPlayhead = async (edge: 'in' | 'out', leaveGap: boolean) => {
    const t = phStore.get()
    const it = here(edge === 'out' ? t - 1e-6 : t)
    if (!it || it.kind === 'gap') { note('Put the playhead inside a shot'); return }
    const s = await run([{ op: 'trim', shot: it.key, edge, to: r3(toSource(it, t)), leave_gap: leaveGap || undefined }],
      `You trimmed the ${edge === 'in' ? 'start' : 'end'} of shot ${it.n} to the playhead${leaveGap ? ' (gap left)' : ''}`)
    if (s && edge === 'in' && !leaveGap) transport.seek(it.seq_start)
  }

  const trimBy = (units: number, unit: 'frame' | 'second' | 'beat') => {
    const t = phStore.get()
    const it = here(t)
    if (!it || it.kind === 'gap') { note('Put the playhead inside a shot'); return }
    const g = tlRef.current.grid
    if (unit === 'beat' && !g) { note('No beat grid — pick a track with a steady tempo under “Music”'); return }
    const size = unit === 'frame' ? fr : unit === 'second' ? 1 : 60 / g!.bpm
    const word = unit === 'frame' ? 'frame' : unit === 'second' ? 'second' : 'beat'
    // the end that plays last: backwards, that's the source's start
    run([{ op: 'trim', shot: it.key, edge: 'out', to: r3(it.reverse ? it.src_start - units * size : it.src_end + units * size) }],
      `You made shot ${it.n} one ${word} ${units < 0 ? 'shorter' : 'longer'}`)
  }

  const deleteSelection = async (leaveGap: boolean) => {
    const items = tlRef.current.items
    if (marks.in != null && marks.out != null && marks.out > marks.in) {
      let a = marks.in
      let z = marks.out
      const ia = items[locate(items, a)]
      const iz = items[locate(items, z - 1e-6)]
      if (ia.kind === 'gap') a = ia.seq_start
      if (iz.kind === 'gap') z = iz.seq_end
      const s = await run([{
        op: 'drop_range', from_shot: ia.key, from_at: r3(toSource(ia, a)),
        to_shot: iz.key, to_at: r3(toSource(iz, z)), leave_gap: leaveGap || undefined,
      }], `You ${leaveGap ? 'lifted' : 'removed'} ${clock(a)}–${clock(z)}`)
      if (s) { setMarks({ in: null, out: null }); transport.seek(a) }
      return
    }
    if (artSel) { dropArt(artSel); return }
    if (selected && picked.length) {
      const keys = [selected, ...picked].filter((k) => items.some((i) => i.key === k))
      await run(keys.map((k) => ({ op: 'drop_shot', shot: k, leave_gap: leaveGap || undefined })),
        `You ${leaveGap ? 'lifted' : 'deleted'} ${keys.length} shots`)
      setSelected(null)
      return
    }
    if (selected) {
      const it = items.find((i) => i.key === selected)
      await run([{ op: 'drop_shot', shot: selected, leave_gap: leaveGap || undefined }],
        `You ${leaveGap ? 'lifted' : 'deleted'} ${it?.kind === 'gap' ? 'a gap' : `shot ${it?.n}`}`)
      setSelected(null)
      return
    }
    note('Select a shot, or mark In (I) and Out (O), then Delete')
  }

  // ---- markers: M adds one at the playhead, or takes away the one it's on ------
  const toggleMarker = (t: number) => {
    const on = (tlRef.current.markers ?? []).find((m) => Math.abs(m.at - t) < fr * 1.5)
    if (on) { void run([{ op: 'drop_marker', marker: on.id }], `You removed the marker at ${clock(on.at)}`); return }
    if (!tlRef.current.items.length) { note('Put a shot on the timeline first'); return }
    void run([{ op: 'add_marker', at: r3(Math.min(t, tlRef.current.total)) }], `You added a marker at ${clock(t)}`)
  }

  // ---- select all, copy, cut, paste: shots, as every editor has them -----------
  const pickedShots = (): string[] => {
    const set = new Set([selected, ...picked].filter(Boolean) as string[])
    return tlRef.current.items.filter((i) => i.kind === 'shot' && set.has(i.key)).map((i) => i.key)
  }
  const selectAll = () => {
    const keys = tlRef.current.items.filter((i) => i.kind === 'shot').map((i) => i.key)
    if (!keys.length) return
    setSelAudio(null); setSelJoin(null); setSelOverlay(null)
    setSelected(keys[0]); setPicked(keys.slice(1))
    note(`${keys.length} shots selected`)
  }
  const copyShots = (cut: boolean) => {
    const keys = pickedShots()
    if (!keys.length) { const it = here(phStore.get()); if (it?.kind === 'shot') keys.push(it.key) }
    if (!keys.length) { note('Click a shot first'); return }
    clip.current = { keys, cut }
    note(`${cut ? 'Cut' : 'Copied'} ${keys.length === 1 ? 'a shot' : `${keys.length} shots`}: put the playhead where it goes and press ⌘V`)
  }
  // ⌘V lands at the cut nearest the playhead: before the shot under it when the
  // playhead is in its first half, after it in its second half.
  const pasteShots = async () => {
    const c = clip.current
    const items = tlRef.current.items
    if (!c) { note('Copy (⌘C) or cut (⌘X) a shot first'); return }
    const keys = c.keys.filter((k) => items.some((i) => i.key === k))
    if (!keys.length) { note('The copied shots are no longer in the edit'); clip.current = null; return }
    const t = phStore.get()
    const k = locate(items, Math.min(t, (items[items.length - 1]?.seq_end ?? 0) - 1e-6))
    const at = items[Math.max(0, k)]
    if (!at) return
    const before = t < (at.seq_start + at.seq_end) / 2
    if (c.cut && keys.includes(at.key)) { note('Put the playhead outside the shots you cut'); return }
    const ops = c.cut
      ? (before ? keys : [...keys].reverse()).map((key) => ({ op: 'move_shot', shot: key, beat: at.beat_id, ...(before ? { before: at.key } : { after: at.key }) }))
      : (before ? keys : [...keys].reverse()).map((key) => ({ op: 'duplicate_shot', shot: key, ...(before ? { before: at.key } : { after: at.key }) }))
    const s = await run(ops, `You ${c.cut ? 'moved' : 'pasted'} ${keys.length === 1 ? 'a shot' : `${keys.length} shots`} ${before ? 'before' : 'after'} shot ${at.n}`)
    if (s && c.cut) clip.current = null
  }

  const goTo = (t: number, target: Parameters<typeof snapStore.set>[0] = null) => {
    transport.seek(t)
    snapStore.set(target)
  }

  // ---- keyboard: industry conventions ----------------------------------------
  useEffect(() => {
    const down = (e: KeyboardEvent) => {
      if (exporting || referencing || remixing || restart || renaming) return
      if (e.key === 'Alt') setAlt(true)
      const tag = (e.target as HTMLElement).tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return
      // while a voiceover records, Space or Escape stops it (and keeps the take)
      if (recRef.current && (e.code === 'Space' || e.key === 'Escape')) { e.preventDefault(); stopRecording(); return }
      if (shown !== 'story') return
      if (level !== 'frames' && !((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'z')) return
      const t = phStore.get()
      const mod = e.metaKey || e.ctrlKey
      const k = e.key.toLowerCase()
      const playing = transportStore.get().playing
      const rate = transportStore.get().rate
      let handled = true

      if (mod && k === 'z') undoRedo(e.shiftKey)
      else if (mod && k === 'a' && !e.shiftKey) selectAll()
      else if (mod && k === 'a' && e.shiftKey) { setSelected(null); setPicked([]) }
      else if (mod && !e.altKey && k === 'c') copyShots(false)
      else if (mod && !e.altKey && k === 'x') copyShots(true)
      else if (mod && !e.altKey && k === 'v') void pasteShots()
      else if ((mod && e.shiftKey && k === 'k') || (k === 'b' && e.shiftKey && !mod)) splitAll()
      else if ((mod && (k === 'k' || k === 'b')) || (k === 'b' && !mod)) cut()
      else if (mod && k === 'd') duplicate()
      else if (mod && e.altKey && e.code === 'KeyC') copyFx()
      else if (mod && e.altKey && e.code === 'KeyV') pasteFx()
      else if (e.code === 'Space') { timelineOwns(); if (playing) transport.stop(); else { snapStore.set(null); transport.play(1) } }
      else if (k === 'l' && !mod) { timelineOwns(); snapStore.set(null); transport.play(playing && rate > 0 ? Math.min(rate * 2, 8) : 1) }
      else if (k === 'j' && !mod) { timelineOwns(); snapStore.set(null); transport.play(playing && rate < 0 ? Math.max(rate * 2, -8) : -1) }
      else if (k === 'k' && !mod) transport.stop()
      else if (k === 'i' && !mod) { setMarks((m) => ({ in: t, out: m.out != null && m.out > t ? m.out : null })); note(`In at ${clock(t)}`) }
      else if (k === 'o' && !mod) { setMarks((m) => ({ in: m.in != null && m.in < t ? m.in : null, out: t })); note(`Out at ${clock(t)}`) }
      else if (k === 'x' && e.altKey) { setMarks({ in: null, out: null }); note('Marks cleared') }
      else if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
        const dir = e.key === 'ArrowRight' ? 1 : -1
        if (playing) transport.stop()
        if (e.altKey) {
          const g = step(tlRef.current.targets, t, dir)
          if (g) goTo(g.t, { target: g, snapped: true })
        } else goTo(t + dir * (e.shiftKey ? 1 : fr))
      } else if (e.key === 'ArrowUp' || e.key === 'ArrowDown') {
        if (playing) transport.stop()
        const g = step(tlRef.current.targets, t, e.key === 'ArrowDown' ? 1 : -1, 'shot')
        if (g) goTo(g.t, { target: g, snapped: true })
      } else if (k === 'm' && !mod && !e.shiftKey) toggleMarker(t)
      else if (k === 'm' && e.shiftKey) {
        // ⇧M next marker, ⇧⌘M previous (Premiere's keys)
        const ms = tlRef.current.markers ?? []
        const m = mod ? [...ms].reverse().find((x) => x.at < t - fr / 2) : ms.find((x) => x.at > t + fr / 2)
        if (m) { if (playing) transport.stop(); goTo(m.at) } else note(ms.length ? `No marker ${mod ? 'before' : 'after'} the playhead` : 'No markers yet: press M to add one')
      }
      else if (k === 's' && !mod) toggleSnap()
      else if (k === 'q' && !mod) trimToPlayhead('in', e.altKey)
      else if (k === 'w' && !mod) trimToPlayhead('out', e.altKey)
      else if (e.key === ',' || e.key === '.' || e.key === '<' || e.key === '>' || e.code === 'Comma' || e.code === 'Period') {
        const units = e.code === 'Comma' || e.key === ',' || e.key === '<' ? -1 : 1
        trimBy(units, mod ? 'beat' : e.shiftKey ? 'second' : 'frame')
      } else if (e.key === 'Delete' || e.key === 'Backspace') deleteSelection(e.altKey)
      else if (e.key === '?') setHelp((h) => !h)
      else if (e.key === 'Escape') { setHelp(false); setSelected(null); setPicked([]); setSelAudio(null); setSelJoin(null); setMarks({ in: null, out: null }) }
      else handled = false
      if (handled) e.preventDefault()
    }
    const up = (e: KeyboardEvent) => { if (e.key === 'Alt') setAlt(false) }
    const blur = () => setAlt(false)
    window.addEventListener('keydown', down)
    window.addEventListener('keyup', up)
    window.addEventListener('blur', blur)
    return () => {
      window.removeEventListener('keydown', down)
      window.removeEventListener('keyup', up)
      window.removeEventListener('blur', blur)
    }
  })

  // ---- direct timeline edits ----------------------------------------------------
  const reorder = (key: string, to: number) => {
    const items = tl.items
    // dragging one of several picked shots moves them all, as a block in their order (CapCut, Premiere)
    const group = pickedShots()
    if (group.length > 1 && group.includes(key)) {
      const inGroup = new Set(group)
      const target = items.slice(to).find((x) => !inGroup.has(x.key))
      const rest = items.filter((x) => !inGroup.has(x.key))
      const after = target ? rest.indexOf(target) : rest.length
      const order = [...rest.slice(0, after).map((x) => x.key), ...group, ...rest.slice(after).map((x) => x.key)]
      if (order.every((k, i) => k === items[i]?.key)) return
      run(group.map((k) => target ? { op: 'move_shot', shot: k, beat: target.beat_id, before: target.key }
        : { op: 'move_shot', shot: k, beat: rest.at(-1)?.beat_id ?? items.at(-1)?.beat_id ?? null }), `You moved ${group.length} shots on the timeline`)
      return
    }
    const from = items.findIndex((x) => x.key === key)
    if (from < 0 || to === from || to === from + 1) return
    const rest = items.filter((x) => x.key !== key)
    const target = rest[to > from ? to - 1 : to]
    run([target ? { op: 'move_shot', shot: key, beat: target.beat_id, before: target.key }
      : { op: 'move_shot', shot: key, beat: rest.at(-1)?.beat_id ?? null }], 'You moved a shot on the timeline')
  }
  const insertShot = (shotId: string, at: number) => {
    const items = tl.items
    const onBoard = items.find((i) => i.key === shotId)
    if (onBoard) { reorder(onBoard.key, at); return }
    const target = items[at]
    run([target ? { op: 'add_shot', shot: shotId, beat: target.beat_id, before: target.key }
      : { op: 'add_shot', shot: shotId, beat: items.at(-1)?.beat_id ?? null }], 'You added a shot from the shelf')
  }
  // Media's "Add to the timeline" (CapCut's +): the clip's shots that aren't in yet, right after
  // the shot under the playhead (else at the end), one turn. On an empty timeline this starts
  // the creator's own cut: nothing is chosen or made for them.
  const addClip = (c: Clip) => {
    const items = tlRef.current.items
    const have = new Set(items.flatMap((x) => (x.shot_id ? [x.shot_id] : [])))
    const shots = c.shots.filter((sh) => !have.has(sh.id))
    if (!shots.length) { note(`All of ${c.name} is already in the video`); return }
    const t = phStore.get()
    const under = items.findIndex((x) => t >= x.seq_start && t < x.seq_end)
    const target = under >= 0 ? items[under + 1] : undefined
    void run(shots.map((sh) => target ? { op: 'add_shot', shot: sh.id, beat: target.beat_id, before: target.key }
      : { op: 'add_shot', shot: sh.id }), `You added ${c.name} to the timeline`).then((s) => {
      // the playhead moves past what was added, so the next clip follows it (as in CapCut)
      const end = s?.timeline.items.filter((x) => shots.some((sh) => sh.id === x.shot_id)).at(-1)?.seq_end
      if (end != null) { snapStore.set(null); transport.seek(Math.min(end, Math.max(0, s!.timeline.total - 0.001))) }
    })
  }
  const beatById = (id: string) => session?.board?.beats.find((b) => b.id === id)
  const beatIndex = (id: string) => session?.board?.beats.findIndex((b) => b.id === id) ?? -1
  const beatAction = (action: 'play' | 'up' | 'down' | 'remove' | 'frames', id: string) => {
    const b = beatById(id)
    if (!b) return
    const i = beatIndex(id)
    if (action === 'play') {
      const span = spanOf(b.shots.map((x) => x.key))
      if (span) playEdit(span[0], span[1])
      else playSource(`beat:${id}`, b.shots.filter((x) => !x.gap && x.clip_id).map((x) => ({ id: x.id, clipId: x.clip_id!, start: x.start, end: x.end })))
    } else if (action === 'up') run([{ op: 'move_beat', beat: id, to_index: i - 1 }], `You moved “${b.title}” up`)
    else if (action === 'down') run([{ op: 'move_beat', beat: id, to_index: i + 1 }], `You moved “${b.title}” down`)
    else if (action === 'remove') { setStorySel(null); run([{ op: 'drop_beat', beat: id }], `You removed “${b.title}”`) }
    else if (action === 'frames') {
      stopQueue()
      setSegment(null)
      setLevel('frames')
      const first = tl.items.find((it) => it.beat_id === id)
      if (first) setTimeout(() => { transport.seek(first.seq_start); snapStore.set(null) }, 50)
    }
  }
  const moveBeat = (id: string, to: number) => run([{ op: 'move_beat', beat: id, to_index: to }], `You moved “${beatById(id)?.title}”`)
  const retitle = (id: string, title: string) => run([{ op: 'retitle_beat', beat: id, title }], `You renamed “${beatById(id)?.title}”`)
  const entry = (key: string) => session?.board?.beats.flatMap((b) => b.shots).find((x) => x.key === key)
  const doSwap = (key: string, withShot: string | null) =>
    run([{ op: 'swap_shot', shot: key, with_shot: withShot }], withShot ? 'You swapped a shot' : 'You asked for a better shot')

  const menuItems = (): { title: string; items: MenuItem[] } => {
    if (!menu) return { title: '', items: [] }
    const e = entry(menu.key)
    const it = tl.items.find((x) => x.key === menu.key)
    if (menu.kind === 'gap') {
      return { title: `Empty space · ${it ? (it.seq_end - it.seq_start).toFixed(1) : '?'}s`, items: [
        { label: 'To fill it, drag a clip from Media onto it', disabled: true, onClick: () => {} },
        { label: 'Close up this empty space', onClick: () => run([{ op: 'drop_shot', shot: menu.key }], 'You closed up an empty space') },
        { label: 'Keep it', onClick: () => {} },
      ] }
    }
    const openSwap = () => e && setSwap({ key: menu.key, thumb: e.thumb, id: e.id })
    if (menu.kind === 'story-shot') {
      return { title: `This shot · ${e ? (e.end - e.start).toFixed(1) : '?'}s`, items: [
        { label: 'Watch this shot', onClick: () => {
          const span = spanOf([menu.key])
          if (span) playEdit(span[0], span[1])
          else if (e?.clip_id) preview(e.clip_id, e.start, e.end, e.id)
        } },
        { label: 'Swap for a different shot…', onClick: openSwap },
        { label: 'Remove from the story', danger: true, onClick: () => run([{ op: 'drop_shot', shot: menu.key }], 'You removed a shot') },
      ] }
    }
    const t = phStore.get()
    return { title: `Shot ${it?.n ?? ''} · at ${clock(t)}`, items: [
      { label: 'Play from here', onClick: () => { timelineOwns(); transport.play(1) } },
      { label: 'Cut the shot in two here', hint: 'B', onClick: () => cutAt(t) },
      { label: 'Start the shot here', hint: 'Q', onClick: () => trimToPlayhead('in', false) },
      { label: 'End the shot here', hint: 'W', onClick: () => trimToPlayhead('out', false) },
      { label: 'Swap for a different shot…', onClick: openSwap },
      tl.audio?.off.includes(menu.key)
        ? { label: 'Its sound is on its own strip below', disabled: true, onClick: () => {} }
        : { label: 'Take the sound off (extract audio)', onClick: () => run([{ op: 'extract_audio', shot: menu.key }], `You took the sound off shot ${it?.n}`) },
      { label: 'Remove — the rest moves up', hint: 'Delete', danger: true, onClick: () => run([{ op: 'drop_shot', shot: menu.key }], `You removed shot ${it?.n}`) },
      { label: 'Remove — leave empty space', hint: '⌥ Delete', danger: true, onClick: () => run([{ op: 'drop_shot', shot: menu.key, leave_gap: true }], `You removed shot ${it?.n}, leaving the space`) },
    ] }
  }
  // ---- words on screen ------------------------------------------------------
  const runOverlay = async (ops: Record<string, unknown>[], label: string) => {
    const before = new Set(ovData.items.map((o) => o.id))
    const s = await run(ops, label)
    const added = s?.overlays.items.find((o) => !before.has(o.id))
    if (added) { setSelOverlay(added.id); showOverlay(added) }
    return s
  }
  const showOverlay = (o: Overlay) => {
    const t = phStore.get()
    if (t < o.start || t >= o.shown_end) transport.seek(Math.min(o.start + 0.6, (o.start + o.shown_end) / 2))
  }
  const watchOverlay = (o: Overlay) => {
    stopQueue()
    setSegment(null)
    transport.seek(Math.max(0, o.start - 0.8))
    transport.play(1)
  }
  const suggestOverlays = async () => {
    const { profile } = loadProfile(window.localStorage)
    const said = session?.proposals?.direction?.trim()
    const s = await api.suggestOverlays({ profile, title: said && said.length <= 48 ? said : undefined })
    setSession(s)
    offerUndo(s)
  }
  const newOverlayAt = (kind: OverlayKind): Record<string, unknown> => {
    const { profile } = loadProfile(window.localStorage)
    const items = tl.items
    const beatId = level === 'story' && storySel ? storySel.beat : null
    const it = level === 'frames' ? items[locate(items, phStore.get())]
      : beatId ? items.find((x) => x.beat_id === beatId) : items[0]
    const where = kind === 'end' || kind === 'chapters' ? {}
      : level === 'frames' ? { start: r3(phStore.get()) }
        : beatId ? { beat: beatId, at: 0.3 } : { start: 0.4 }
    const partNo = it ? parts.findIndex((p) => p.id === it.beat_id) + 1 : 1
    const clip = it?.clip_id ? clips.find((c) => c.id === it.clip_id) : null
    const handle = profile.handle.trim() ? (profile.handle.startsWith('@') ? profile.handle : '@' + profile.handle.trim()) : ''
    const words: Record<OverlayKind, Record<string, unknown>> = {
      title: { text: session?.board?.name ?? 'Title' },
      part: { text: it?.beat_title ?? 'Part', sub: `Part ${partNo}` },
      name: { text: profile.name.trim() || 'Name', sub: handle },
      caption: { text: 'What you said here' },
      date: { text: shortDate(clip?.capture_time) ?? shortDate(new Date().toISOString())! },
      end: { text: 'Thanks for watching', sub: handle },
      chapters: {},
      heading: { text: it?.beat_title ?? 'Chapter', sub: 'what happens here', look: 'spaced' },
    }
    return { ...where, ...words[kind] }
  }
  const editOverlayOnTimeline = (id: string, patch: { start?: number; dur?: number }) => {
    const o = ovData.items.find((x) => x.id === id)
    const what = patch.start != null ? 'moved' : 'changed the length of'
    run([{ op: 'edit_overlay', overlay: id, ...patch }], `You ${what} the ${o ? KIND_META[o.kind].label.toLowerCase() : 'overlay'}`)
  }
  const selectOverlay = (id: string | null) => {
    setSelOverlay(id)
    if (id) { setSelected(null); setSelAudio(null); setSelJoin(null); setInsTab('captions') }   // its Style and Animation are in the inspector
    const o = id ? ovData.items.find((x) => x.id === id) : null
    if (o && level === 'frames') { timelineOwns(); showOverlay(o) }
  }
  // Words dragged on the picture: one undoable edit per drop.
  const overlayEdit: OverlayEdit | undefined = session?.board ? {
    selected: selOverlay,
    onSelect: (id) => { setSelOverlay(id); if (id) { setSelected(null); setSelAudio(null); setSelJoin(null); setInsTab(isArt(id) ? 'graphics' : 'captions') } },
    onPlace: (id, place) => {
      const g = art.find((x) => x.id === id)
      // a graphic's size is its own field, so moving it never resizes it (and the reverse)
      if (g) {
        editArt(g, place ? { place: { x: place.x, y: place.y, scale: 1 }, ...(place.scale !== (g.size ?? 1) ? { size: place.scale } : {}) } : { place: null },
          !place ? `You put the ${artName(g)} back in its usual place` : place.scale !== (g.size ?? 1) ? `You made the ${artName(g)} ${place.scale > (g.size ?? 1) ? 'bigger' : 'smaller'}` : `You moved the ${artName(g)}`)
        return
      }
      const o = ovData.items.find((x) => x.id === id)
      const name = o ? KIND_META[o.kind].label.toLowerCase() : 'words'
      run([{ op: 'edit_overlay', overlay: id, place }], place ? `You moved the ${name}` : `You put the ${name} back in its usual place`)
    },
    onPlaceAll: (place) => {
      const ops = ovData.items.filter((o) => o.kind === 'caption').map((o) => ({ op: 'edit_overlay', overlay: o.id, place }))
      if (ops.length) run(ops, 'You put every caption in the same place')
    },
    onOpen: (id) => (isArt(id) ? selectArt(id) : selectOverlay(id)),
    onWords: (id, patch) => {
      const o = ovData.items.find((x) => x.id === id)
      run([{ op: 'edit_overlay', overlay: id, ...patch }], `You changed the words of the ${o ? KIND_META[o.kind].label.toLowerCase() : 'caption'}`)
    },
    line: selLine,
    onLine: setSelLine,
    onNudge: (id, role, look) => run([{ op: 'edit_overlay', overlay: id, lines: { [role]: look } }], `You moved ${lineName(ovData.items.find((x) => x.id === id), role)}`),
  } : undefined
  const overlaysPanel = session?.board ? (
    <Overlays data={ovData} items={tl.items} level={level} selected={selOverlay} busy={!!pending}
              onSelect={selectOverlay} onRun={runOverlay} onSuggest={suggestOverlays} onWatch={watchOverlay} newAt={newOverlayAt} />
  ) : null
  // ---- graphic animations (graphics.py) ---------------------------------------
  const isArt = (id: string | null) => !!id && art.some((g) => g.id === id)
  const artSel = selOverlay ? art.find((g) => g.id === selOverlay) ?? null : null
  const artName = (g: Graphic) => pieceName(g).toLowerCase()
  const editArt = (g: Graphic, patch: GraphicPatch & { start?: number }, label: string) =>
    run([{ op: 'edit_graphic', graphic: g.id, ...patch }], label)
  const dropArt = (g: Graphic) => {
    run([{ op: 'drop_graphic', graphic: g.id }], `You removed the ${artName(g)}`)
    setSelOverlay(null)
  }
  const selectArt = (id: string | null) => {
    setSelOverlay(id)
    if (!id) return
    setSelected(null); setSelAudio(null); setSelJoin(null); setInsTab('graphics')
    const g = art.find((x) => x.id === id)
    if (g && level === 'frames') {
      timelineOwns()
      const t = phStore.get()
      if (t < g.start || t >= g.shown_end) transport.seek(Math.min(g.start + 0.8, (g.start + g.shown_end) / 2))
    }
  }
  // plays a graphic through once, then stops (a long one: its first seconds)
  const playArt = (g: Graphic, from: number) => {
    timelineOwns()
    transport.seek(from)
    transport.play(1)
    const until = Math.min(g.shown_end + 0.3, from + 6, tl.total)
    const off = phStore.subscribe(() => {
      const playing = transportStore.get().playing
      if (!playing || phStore.get() >= until) { off(); if (playing) transport.stop() }
    })
  }
  const addArt = async (piece: GraphicPiece, asset?: string) => {
    try {
      const s = await api.addGraphic(piece, phStore.get(), asset ? { asset } : {})
      setSession(s)
      offerUndo(s)
      setSelOverlay(s.added)
      const g = s.graphics?.items.find((x) => x.id === s.added)
      // played from its start, so it's seen arriving
      if (g) playArt(g, g.start)
    } catch (e) { note((e as Error).message.replace(/^./, (c) => c.toUpperCase())) }
  }
  // motion designs (motion.py): the director's moments, the gallery, a picked one's words
  const motionHandlers: MotionHandlers = {
    data: motionCat,
    busy: motionBusy,
    onAdd: async (design) => {
      try {
        const s = await api.motionAdd(design, phStore.get())
        setSession(s)
        offerUndo(s)
        setSelOverlay(s.added)
        const g = s.graphics?.items.find((x) => x.id === s.added)
        if (g) playArt(g, g.start)
      } catch (e) { note((e as Error).message.replace(/^./, (c) => c.toUpperCase())) }
    },
    onSuggest: () => api.motionSuggest(),
    onDirect: async (aiOk) => {
      setMotionBusy(true)
      try {
        const s = await api.motionDirect(aiOk)
        setSession(s)
        offerUndo(s)
        if (s.note) note(s.note)
      } catch (e) { note((e as Error).message) } finally { setMotionBusy(false) }
    },
    onEdit: (patch, label) => { if (artSel) run([{ op: 'edit_graphic', graphic: artSel.id, ...patch }], label) },
    onSay: async (text, aiOk) => {
      if (!artSel) return 'Click a design first.'
      try {
        const s = await api.motionSay(artSel.id, text, aiOk)
        setSession(s)
        offerUndo(s)
        return null
      } catch (e) { return (e as Error).message }
    },
  }
  const artThumb = shotThumb(tl.items[locate(tl.items, Math.min(artSel?.start ?? phStore.get(), Math.max(0, tl.total - 1e-3)))])
  const graphicsTab = session?.board ? (
    <GraphicAnimations data={session.graphics ?? null} selected={artSel} thumb={artThumb}
                       onAdd={addArt} onSelect={(id) => (id ? selectArt(id) : setSelOverlay(null))}
                       onEdit={(patch, label) => artSel && editArt(artSel, patch, label)}
                       onDelete={() => artSel && dropArt(artSel)}
                       onWatch={() => artSel && playArt(artSel, Math.max(0, artSel.start - 0.5))}
                       saveReady={!!artSel} onSave={() => saveResource('graphic', artSel ? null : 'Click a graphic animation on the picture or the timeline first')}
                       motion={motionHandlers} />
  ) : <p className="text-[13px] leading-snug text-zinc-300">Make your video first, then put graphic animations on it here.</p>
  const applyTalk = async (captions: boolean) => {
    const { profile } = loadProfile(window.localStorage)
    const s = await api.talkApply(captions, profile)
    setSession(s)
    offerUndo(s)
    setTalkOpen(false)
    setPeek(null)
  }
  const openTalk = () => { transport.stop(); stopQueue(); setMenu(null); setLevel('story'); setTalkOpen(true) }
  const openVoiceover = () => { transport.stop(); setMenu(null); setMore(false); setVoOpen(true) }
  const voLocale = /[\u3040-\u30ff\u3400-\u9fff]/.test(session?.project?.name ?? '') ? 'zh-CN' : 'en-US'
  // Hold to record: the picture plays from the playhead with its own sound low while the button is held
  const recording = {
    locale: voLocale,
    onStart: () => { timelineOwns(); snapStore.set(null); const at = phStore.get(); transport.setQuiet(true); transport.play(1); return at },
    onStop: () => { transport.stop(); transport.setQuiet(false) },
    onDone: (s: Session) => { setSession(s); offerUndo(s); note(s.turns.at(-1)?.reply ?? '') },
  }
  // a shot from Media dropped on an empty space takes its seconds (board.fill_gap), so the voice's timing holds
  const fillGap = (shotId: string, gapKey: string) => run([{ op: 'fill_gap', gap: gapKey, shot: shotId }], 'You filled an empty space from Media')
  const openExport = () => { transport.stop(); videoRef.current?.pause(); stopQueue(); setMenu(null); setExporting(true); track('export_opened') }
  const openRemix = () => { transport.stop(); videoRef.current?.pause(); stopQueue(); setMenu(null); setReferencing(false); setRemixing(true) }
  const remixDone = async () => { await refresh(); setPeek(null); setWatching(true); setLevel('frames') }
  const startOver = async () => {
    setRestart(false)
    try { await api.clear(); await refresh(); setLocal([hello]); setPeek(null); setLevel('story') }
    catch (e) { note((e as Error).message) }
  }
  const rename = async (name: string) => {
    setRenaming(false)
    if (!name.trim() || name.trim() === session?.project?.name) return
    try { await api.renameProject(id, name.trim()); setSession(await api.session()) } catch (e) { note((e as Error).message) }
  }

  const usedIds = useMemo(() => new Set((session?.board?.beats ?? []).flatMap((b) => b.shots.map((x) => x.id))), [session])
  const apply = async (o: Option) => {
    await run([{ op: 'choose_option', option: o.key }], `You started from “${o.name}”`)
    setOthersOpen(false)
    setLevel('frames')
  }
  // No story choice for now (sarah, 2026-10-07: "jump immediately into
  // frames"): the story the shoot suggests (tempo.pick_story) is taken and
  // the edit opens in Frames. The others stay under Story.
  const autoChosen = useRef(false)
  const props = session?.proposals
  const firstOption = !session?.board && !pending && props
    ? props.options.find((o) => o.key === props.recommended) ?? props.options[0] : undefined
  useEffect(() => {
    if (firstOption && !autoChosen.current) { autoChosen.current = true; apply(firstOption).finally(() => { autoChosen.current = false }) }
  }, [firstOption?.key]) // eslint-disable-line react-hooks/exhaustive-deps
  const clear = () => session?.board && run(session.board.beats.map((b) => ({ op: 'drop_beat', beat: b.id })),
    'You cleared the timeline')

  const marksOf = useMemo(() => {
    const d = session?.last?.diff && !session.last.diff.replaced ? session.last.diff : null
    const m: Record<string, 'added' | 'moved' | 'trimmed' | undefined> = {}
    d?.shots.added.forEach((x) => { m[x.id] = 'added' })
    d?.shots.moved.forEach((x) => { m[x.id] ??= 'moved' })
    d?.shots.trimmed.forEach((x) => { m[x.id] ??= 'trimmed' })
    return m
  }, [session])

  const label = queue && segment
    ? (() => {
      const c = clips.find((x) => x.id === segment.clipId)
      return `${queue.source === 'board' ? 'Storyboard' : 'Preview'} ${queue.index + 1}/${queue.items.length} · ${c?.name ?? ''} · ${clock(segment.start)}–${clock(segment.end)}`
    })()
    : segment ? clips.find((x) => x.id === segment.clipId)?.name ?? '' : tl.items.length ? 'Timeline' : ''
  const storyLabel = queue
    ? `${queue.source === 'board' ? 'Your story'
      : queue.source.startsWith('card:') ? `“${session?.proposals?.options.find((o) => `card:${o.key}` === queue.source)?.name ?? 'Option'}”`
        : queue.source.startsWith('beat:') ? `“${beatById(queue.source.slice(5))?.title ?? 'This part'}”` : 'Preview'} — shot ${queue.index + 1} of ${queue.items.length}`
    : segment ? (clips.find((x) => x.id === segment.clipId)?.name ?? 'One shot') : 'Nothing playing'

  // ---- screens -------------------------------------------------------------
  if (opened !== 'ok') {
    return (
      <div className="grid h-full place-items-center bg-ink p-6">
        {opened === 'loading' ? <p className="text-[13px] text-muted">Opening…</p> : (
          <div className="max-w-md text-center">
            <h2 className="text-[24px] text-zinc-100">This video couldn’t be opened</h2>
            <p className="mt-2 text-[13px] text-zinc-400">{opened}</p>
            <Button variant="primary" className="mt-4" onClick={() => go({ kind: 'projects' })}>Back to your videos</Button>
          </div>
        )}
      </div>
    )
  }

  const fmt = brief?.style?.format ?? (tl.frame && tl.frame.w > tl.frame.h ? 'wide' : 'tall')
  const FRAMES: FrameChoice[] = [
    { key: 'short', name: 'Short', ratio: '9:16', about: 'Reels, TikTok, Shorts', wide: false },
    { key: 'tall', name: 'Vlog', ratio: '9:16', about: 'Upright, any length', wide: false },
    { key: 'wide', name: 'Wide', ratio: '16:9', about: 'YouTube, a laptop or TV', wide: true },
  ]
  const pickFrame = async (key: string) => {
    const f = FRAMES.find((x) => x.key === key)
    try { setSession(await api.format(key)); note(`The video is now ${f?.name.toLowerCase()} · ${f?.ratio}`) } catch (e) { note((e as Error).message) }
  }
  const player = (big: boolean) => (
    <Player videoRef={videoRef} backRef={backRef} veilRef={veilRef} bars={session?.mix?.bars} segment={segment}
            label={big ? label : tr.playing && !segment ? 'Your story, with its captions — click to pause' : storyLabel}
            gap={tr.gap && !segment} overlay={overlayView} frame={tl.frame} overlayEdit={overlayEdit}
            onTime={() => {}} onEnd={() => { if (queue) playAt(queue, queue.index + 1) }} onPlayingChange={() => {}}
            dark={big}
            place={big && selItem?.kind === 'shot' && !selItem.freeze ? {
              n: selItem.n ?? 0, transform: selItem.transform ?? null, rotate: selItem.rotate ?? 0, fill: !!selItem.fill,
              from: selItem.seq_start, to: selItem.seq_end,
              onLive: (t) => dress(videoRef.current, { ...selItem, transform: t }),
              onCommit: async (t, label) => !!(await run([{ op: 'set_shot', shot: selItem.key, transform: t }], label)),
            } : null}
            controls={big ? (
              <PreviewBar total={tl.total} clip={segment ? (clips.find((c) => c.id === segment.clipId)?.name ?? 'from Media') : null}
                          onPlay={() => {
                            timelineOwns()
                            if (transportStore.get().playing) { transport.stop(); return }
                            if (phStore.get() >= tl.total - 0.05) transport.seek(0)
                            snapStore.set(null)
                            transport.play(1)
                          }}
                          onBack={() => { videoRef.current?.pause(); timelineOwns(); transport.seek(phStore.get()) }}
                          frames={FRAMES} frame={fmt} onFrame={pickFrame}
                          onFull={() => { stageRef.current?.requestFullscreen?.().catch(() => {}) }} />
            ) : undefined} />
  )
  const selItem = selected ? tl.items.find((x) => x.key === selected) ?? null : null
  // Chat on pause: only while the edit is stopped on a frame, about that frame.
  const pauseChat = session?.board && !tr.playing && !segment
    ? <PauseChat busy={!!pending} onApply={(ops, label) => run(ops, label)} items={tl.items}
                 clipName={(id) => clips.find((c) => c.id === id)?.name ?? id}
                 who={chatWho} aiSwitch={<AISwitch ai={ai} onToggle={toggleAI} />} aiKey={!!ai?.available}
                 onAnswered={() => { api.session().then(setSession, () => {}) }} />
    : null
  const chat = (
    <Chat items={chatItems} pending={pending} onSend={(text, extra) => send(text, undefined, extra)}
          onStop={stopChat} onToggle={toggle}
          onCheck={session?.board ? checkEdit : undefined} pendingLine={checking ? 'Looking over every shot of your cut…' : undefined}
          disabled={!!pending} who={chatWho} turnsKey={turnsKey} spent={session?.ai_spent ?? 0}
          aiSwitch={chatWho ? undefined : <AISwitch ai={ai} onToggle={toggleAI} />} aiKey={!!ai?.available}
          hasBoard={!!session?.board || !!session?.proposals}
          timeline={session?.board ? tl.items : undefined} paused={!tr.playing && !segment} selected={selItem}
          prefs={session?.preferences ?? null} onClassify={classify} onRule={changeRule}
          onSuggest={async (r) => { const s = await api.suggest(r); setSession(s) }}
          review={session?.last ? { turn: session.last.turn, items: session.last.review ?? [] } : null}
          stretch={session?.board ? stretch : null} onStretchClear={() => setMarks({ in: null, out: null })} draft={chatDraft} />
  )

  // ---- the edit screen's pieces ------------------------------------------------
  // The Captions switch: Off / Describe / Subtitles. One undoable turn; what
  // can't be done (no recogniser on this machine, nobody talking) is said
  // where the switch is and nothing changes.
  const captionsMode: CaptionsMode = ovData.mode ?? (ovData.items.length ? 'describe' : 'off')
  const setCaptions = async (mode: CaptionsMode) => {
    if (mode === captionsMode) return
    try { const r = await api.captions(mode !== 'off', mode === 'off' ? undefined : mode); setSession(r); offerUndo(r) }
    catch (e) { note((e as Error).message) }
  }
  // the music's fade in / out: the handles on its strip and the sliders in the Audio tab
  const setMusicFade = async (edge: 'in' | 'out', s: number) => {
    try { const r = await api.musicFades(edge === 'in' ? { fade_in: s } : { fade_out: s }); setSession(r); offerUndo(r) }
    catch (e) { note((e as Error).message) }
  }
  const looking = session?.bed?.stage === 'looking'
  const musicNode = session?.board ? (
    <div className="space-y-3">
      <p className="text-[14px] leading-snug text-zinc-100 [overflow-wrap:anywhere]">
        {looking ? `Finding a song${session.bed?.source ? ` from ${session.bed.source}` : ''}…${session.bed?.total ? ` ${session.bed.done}/${session.bed.total}` : ''}`
          : session.music ? <>Playing under the video: <b className="font-medium">{session.music.title}</b></> : 'No music under this video.'}
      </p>
      {!session.music && !looking && session.bed?.why && <p className="text-[13px] leading-snug text-zinc-300">{session.bed.why}</p>}
      {session.music && (
        <Slider label="Volume" value={Math.round((session.music.volume ?? 1) * 100)} min={0} max={200} step={5} unit="%"
                onCommit={async (v) => {
                  try { const r = await api.musicVolume(v / 100); setSession(r); offerUndo(r) }
                  catch (e) { note((e as Error).message) }
                }} />
      )}
      {session.music && (
        <>
          <Slider label="Fade in" value={session.music.fade_in ?? 0} min={0} max={10} step={0.1} unit=" s"
                  onCommit={(v) => setMusicFade('in', v)} />
          <Slider label="Fade out" value={session.music.fade_out ?? 2} min={0} max={10} step={0.1} unit=" s"
                  onCommit={(v) => setMusicFade('out', v)} />
        </>
      )}
      <Button variant={session.music ? 'secondary' : 'primary'} disabled={looking}
              title={session.music ? 'Take the music out' : 'Find a free song that fits this edit and put the cuts on its beat'}
              onClick={async () => {
                try { const r = await api.bed(!session.music); setSession(r); if (session.music) offerUndo(r) }
                catch (e) { note((e as Error).message) }
              }}>
        {session.music ? 'Take the music out' : 'Find a song for it'}
      </Button>
    </div>
  ) : null
  const selStrip = selAudio ? [...tl.audio?.strips ?? [], ...tl.audio?.voice ?? []].find((x) => x.id === selAudio) ?? null : null
  const stripName = (a: { voice?: boolean; n: number | null; name?: string | null; role?: string | null }) =>
    a.voice ? 'your voice' : a.role === 'voice' ? 'the voiceover' : a.name ? a.name.toLowerCase() : `the sound of shot ${a.n ?? ''}`
  const allJoins = session?.mix?.joins ?? []
  const pickedJoin = selJoin ? allJoins.find((j) => j.after === selJoin) : undefined
  const joinAt = (j: (typeof allJoins)[number]): JoinPick => {
    const k = tl.items.findIndex((x) => x.key === j.after)
    const a = tl.items[k], b = tl.items[k + 1]
    return { join: j, before: a?.n ?? null, after: b?.n ?? null, from: shotThumb(a), to: shotThumb(b) }
  }
  const ovSel = selOverlay ? ovData.items.find((o) => o.id === selOverlay) : undefined
  const capSel = selOverlay ? ovData.items.find((o) => o.id === selOverlay && o.kind === 'caption') : undefined
  const capFirst = capSel ?? ovData.items.find((o) => o.kind === 'caption')
  const capUnder = capFirst ? tl.items[locate(tl.items, Math.min(capFirst.start + 0.1, tl.total - 1e-3))] : tl.items[0]
  const capText = capFirst?.text ?? 'Coffee run'
  // with no shot clicked the Effects tab shows every shot's effect, if they all share one
  const shotItems = tl.items.filter((x) => x.kind === 'shot')
  const same = shotItems.length > 0 && shotItems.every((x) => (x.effect ?? null) === (shotItems[0].effect ?? null)
    && (x.effect_amount ?? 1) === (shotItems[0].effect_amount ?? 1))
  const allEffect = { effect: same ? shotItems[0].effect ?? null : null, amount: same ? shotItems[0].effect_amount ?? 1 : 1,
                      thumb: shotThumb(shotItems[0]) }
  // ...and the Adjust tab every shot's colour, if they all share one
  const sameTone = shotItems.every((x) => TONES.every(([f]) => (x[f] ?? 0) === (shotItems[0][f] ?? 0)))
  // what can be saved to My resources right now (the tabs' Save buttons and the folder's): null = ready
  const st = ovData.style
  const shotSel = selItem?.kind === 'shot' ? selItem : null
  const joinShown = pickedJoin ?? allJoins[0]
  // what the video just exported used: where the profile's questions start
  const profileNow: ProfilePicks = {
    makes: 'vlog',
    pace: (['fast', 'balanced', 'calm'] as const).find((p) => p === brief?.style?.pace) ?? null,
    transition: allJoins.length && allJoins.every((j) => j.picked_all) ? allJoins[0].picked : null,
    captions: ovData.items.length > 0,
    template: st.template ?? null,
  }
  const saveWhy: SaveWhy = {
    caption: st.template || st.text_color || st.typeface || st.outline || st.shadow || st.backdrop || st.thick != null ? null
      : 'Pick a font, colour, outline or word art for your captions first (Captions tab), then save it',
    animation: st.enter ? null : 'Pick an animation for your captions first (Captions tab), then save it',
    transition: joinShown?.picked && joinShown.picked !== 'cut' ? null : 'Pick a transition first (Effects tab), then save it',
    effect: (shotSel ? shotSel.effect : allEffect.effect) ? null
      : shotSel ? `Shot ${shotSel.n} has no effect yet: pick one in the Effects tab, then save it` : 'Click a shot and pick an effect first (Effects tab), then save it',
    shot: !shotSel ? 'Click a shot on the timeline first'
      : SHOT_SETTINGS.some(([k, plain]) => shotSel[k] != null && shotSel[k] !== plain) ? null
        : `Shot ${shotSel.n} is as filmed: change its speed, turn, crop, colour, effect or sound first, then save it`,
    song: session?.music ? null : 'There’s no music under this video',
    graphic: artSel ? null : art.length ? 'Click a graphic animation on the picture or the timeline first'
      : 'Put a graphic animation on your video first (Graphics, on the left), then save it',
  }
  // one setting on every picked shot, as one turn (one Undo)
  const setForPicked = (fields: Record<string, unknown>, what: string) => {
    const keys = pickedShots()
    if (keys.length) void run(keys.map((k) => ({ op: 'set_shot', shot: k, ...fields })), `You set ${keys.length} shots to ${what}`)
  }
  // a setting the picked shots share (the slider shows it), else 0
  const pickedCommon = (k: 'brightness' | 'contrast' | 'saturation'): number => {
    const set = new Set(pickedShots())
    const vals = tl.items.filter((i) => set.has(i.key)).map((i) => Number(i[k] ?? 0))
    return vals.length && vals.every((v) => Math.abs(v - vals[0]) < 1e-6) ? Math.round(vals[0] * 100) : 0
  }
  // Several shots picked: what works on all of them, in one turn each
  const manyShots = (
    <div className="space-y-4 p-4">
      <p className="text-[15px] text-zinc-100"><span className="mono">{picked.length + 1}</span> shots picked</p>
      <div className="flex flex-wrap gap-2">
        <Button variant="secondary" onClick={() => void deleteSelection(false)}>Delete</Button>
        <Button variant="secondary" onClick={() => copyShots(false)}>Copy</Button>
        <Button variant="secondary" onClick={() => copyShots(true)}>Cut</Button>
      </div>
      <div className="space-y-2">
        <p className="text-[13px] text-zinc-300">Speed of all of them</p>
        <div className="flex flex-wrap gap-2">
          {[0.5, 1, 2, 4].map((v) => (
            <Button key={v} variant="secondary" onClick={() => setForPicked({ speed: v }, `${v}× speed`)}><span className="mono">{v}×</span></Button>
          ))}
        </div>
      </div>
      <div className="space-y-2">
        <p className="text-[13px] text-zinc-300">Their own sound</p>
        <Slider label="Volume" value={100} min={0} max={200} step={5} unit="%"
                onCommit={(v) => setForPicked({ gain: v / 100, mute: false }, `volume ${v}%`)} />
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => setForPicked({ mute: true }, 'muted')}>Mute</Button>
          <Button variant="secondary" onClick={() => setForPicked({ mute: false }, 'sound on')}>Sound on</Button>
        </div>
      </div>
      <div className="space-y-2">
        <p className="text-[13px] text-zinc-300">Colour of all of them</p>
        {([['brightness', 'Brightness'], ['contrast', 'Contrast'], ['saturation', 'Saturation']] as const).map(([k, name]) => (
          <Slider key={k} label={name} value={pickedCommon(k)} min={-100} max={100} step={5} unit=""
                  onCommit={(v) => setForPicked({ [k]: v / 100 }, `${name.toLowerCase()} ${v > 0 ? '+' : ''}${v}`)} />
        ))}
        <Button variant="secondary" onClick={() => setForPicked({ brightness: 0, contrast: 0, saturation: 0 }, 'their colour as filmed')}>Back to as filmed</Button>
      </div>
      <div className="space-y-2">
        <p className="text-[13px] text-zinc-300">Effect on all of them</p>
        <div className="flex flex-wrap gap-1.5">
          <Button size="sm" variant="secondary" onClick={() => setForPicked({ effect: null }, 'no effect')}>None</Button>
          {EFFECTS.map(([id, name]) => (
            <Button key={id} size="sm" variant="secondary" onClick={() => setForPicked({ effect: id }, name)}>{name}</Button>
          ))}
        </div>
      </div>
      <p className="text-[14px] leading-snug text-zinc-300">Paste them with ⌘V at the cut nearest the playhead. Click one shot on its own for everything else.</p>
    </div>
  )
  const inspector = (
    <Inspector tab={insTab} onTab={setInsTab} graphicPicked={!!artSel}
               item={selItem} itemThumb={shotThumb(selItem ?? undefined)}
               clipName={selItem?.clip_id ? clips.find((c) => c.id === selItem.clip_id)?.name ?? '' : ''}
               extracted={!!selItem && !!tl.audio?.off.includes(selItem.key)}
               strip={selStrip}
               join={pickedJoin ? joinAt(pickedJoin) : allJoins[0] ? joinAt(allJoins[0]) : null} joinPicked={!!pickedJoin}
               style={ovData.style} captionsMode={captionsMode} captionsToCheck={ovData.items.filter((o) => o.unsure?.length)} hasCaptions={ovData.items.some((o) => o.text?.trim())}
               onCaptionsFile={async (f) => {
                 try { const r = await api.captionsFromSrt(await f.text(), f.name); setSession(r); offerUndo(r) } catch (e) { note((e as Error).message) }
               }} captionThumb={shotThumb(capUnder)}
               captionSample={capText.length > 20 ? capText.slice(0, Math.max(10, capText.lastIndexOf(' ', 20))) : capText}
               caption={ovSel ?? null}
               onCaptionEdit={(patch, label) => ovSel && run([{ op: 'edit_overlay', overlay: ovSel.id, ...patch }], label)}
               onCaptionDelete={() => { if (ovSel) { run([{ op: 'drop_overlay', overlay: ovSel.id }], `You removed the ${KIND_META[ovSel.kind].label.toLowerCase()}`); setSelOverlay(null) } }}
               onCaptionAdd={async () => {
                 if (!stretch) { runOverlay([{ op: 'add_overlay', kind: 'caption', ...newOverlayAt('caption') }], 'You added a caption'); return }
                 // over the stretch, for as long as it lasts; then picked, so its words can be typed
                 const before = new Set(ovData.items.map((o) => o.id))
                 const s = await runStretch({ caption: 'What you said here' }, `You added a caption over ${stretchName}`)
                 const added = s?.overlays.items.find((o) => !before.has(o.id))
                 if (added) setSelOverlay(added.id)
               }}
               stretch={stretch && session?.board ? {
                 name: stretchName, title: stretch.title, seconds: stretch.b - stretch.a,
                 speed: (() => {
                   const under = shotItems.filter((x) => x.seq_end > stretch.a + fr / 2 && x.seq_start < stretch.b - fr / 2)
                   return under.length && under.every((x) => (x.speed ?? 1) === (under[0].speed ?? 1)) ? under[0].speed ?? 1 : null
                 })(),
                 onSpeed: (x) => runStretch({ speed: x }, x === 1 ? `You put ${stretchName} back to normal speed` : `You set ${stretchName} to ${x}×`),
                 onEffect: (patch, label) => runStretch(patch, label),
                 onTone: (patch, label) => runStretch(patch, label),
                 onSound: (patch, label) => runStretch(patch, label),
                 onDelete: () => runStretch({ remove: true }, `You removed ${stretchName}`),
                 onClear: () => setMarks({ in: null, out: null }),
                 said: stretchSaid?.text ?? null,
                 onAnyway: stretchSaid?.again ? () => runStretch(stretchSaid.again!.change, stretchSaid.again!.label, true) : null,
               } : null}
               onCaptionWatch={() => ovSel && watchOverlay(ovSel)}
               onCaptionDone={() => setSelOverlay(null)}
               onCaptionPlace={(place, label) => ovSel && run([{ op: 'edit_overlay', overlay: ovSel.id, place }], label)}
               line={selLine} onLine={setSelLine}
               onLineLook={(role, look, label) => ovSel && run([{ op: 'edit_overlay', overlay: ovSel.id, lines: { [role]: look } }], label)}
               looks={ovData.look ? { id: ovData.look.id, all: ovData.look.all } : null}
               music={musicNode}
               mood={session?.board ? <Mood board={session.board} item={selItem ?? null} onOps={run} /> : null}
               match={session?.board ? <MatchClips items={tl.items} item={selItem ?? null} note={note}
                                                  onSession={(r) => { setSession(r); offerUndo(r) }} onOps={run}
                                                  onSeek={(t) => { timelineOwns(); snapStore.set(null); transport.seek(t) }} /> : null}
               voiceover={session?.board ? <VoiceoverRow current={session.voiceover ?? null} canHear={caps.speech} record={recording} onOpen={openVoiceover} /> : null}
               video={session?.board ? (
                 <div className="space-y-2">
                   <LengthButton wide total={tl.total} onDone={(r) => { setSession(r); offerUndo(r); note(r.length_note) }} />
                   <PaceButton wide pace={brief?.style?.pace} why={brief?.tempo}
                               story={session.board?.option === session.proposals?.recommended ? session.proposals?.why : undefined}
                               onDone={(r) => { setSession(r); offerUndo(r) }} />
                   <SmoothButton wide rough={(session.seams ?? []).filter((x) => x.verdict !== 'ok').length}
                                 onSmooth={async (order, nudge) => { const r = await api.smooth(order, nudge); setSession(r); offerUndo(r) }} />
                   <CutNotes turn={session.last?.turn ?? null} onJump={(n) => {
                     // a cut plays through from just before it; a caption shows from its start
                     timelineOwns(); snapStore.set(null)
                     transport.seek(Math.max(0, n.kind === 'cut' ? n.t - 1.5 : n.t + 0.3))
                     if (n.kind === 'cut') transport.play(1)
                   }} />
                 </div>
               ) : null}
               onFix={(patch, label) => selItem && run([{ op: 'set_shot', shot: selItem.key, ...patch }], label)}
               onTrim={(edge, to) => {
                 if (!selItem) return
                 const longer = edge === 'out' ? to > selItem.src_end : to < selItem.src_start
                 // the bar is the shot as filmed; backwards, its source end plays first ('in')
                 const side = selItem.reverse ? (edge === 'in' ? 'out' : 'in') : edge
                 run([{ op: 'trim', shot: selItem.key, edge: side, to: r3(to) }],
                   `You made shot ${selItem.n ?? ''} ${longer ? 'longer' : 'shorter'} at the ${edge === 'in' ? 'start' : 'end'}`)
               }}
               onSplit={() => {
                 if (!selItem) return
                 const t = phStore.get()
                 cutAt(t > selItem.seq_start + fr && t < selItem.seq_end - fr ? t : (selItem.seq_start + selItem.seq_end) / 2)
               }}
               onDuplicate={duplicate}
               onFreeze={freeze}
               onCopyFx={copyFx}
               onPasteFx={copiedFx ? pasteFx : null}
               onSwap={() => { const e = selItem && entry(selItem.key); if (selItem && e) setSwap({ key: selItem.key, thumb: e.thumb, id: e.id }) }}
               onDelete={() => { if (!selItem) return; run([{ op: 'drop_shot', shot: selItem.key }], `You removed shot ${selItem.n}`); setSelected(null) }}
               onCloseGap={() => { if (!selItem) return; run([{ op: 'drop_shot', shot: selItem.key }], 'You closed up an empty space'); setSelected(null) }}
               onExtract={() => selItem && run([{ op: 'extract_audio', shot: selItem.key }], `You took the sound off shot ${selItem.n}`)}
               onStrip={(patch, label) => selStrip && run([{ op: 'edit_audio', audio: selStrip.id, ...patch }], label)}
                onStripSplit={() => { splitStrip() }}
                onStripDelete={() => { if (!selStrip) return; run([{ op: 'drop_audio', audio: selStrip.id }], `You deleted ${stripName(selStrip)}`); setSelAudio(null) }}
                onCaptions={setCaptions} onCaptionPick={(id) => setSelOverlay(id)}
               onCaptionStyle={(patch, label) => run([{ op: 'overlay_style', ...patch }], label)}
               onJoin={(op, label) => run([{ op: 'set_transition', ...(op.all || !pickedJoin ? {} : { shot: pickedJoin.after }), ...op }], label)}
               onLook={(id, name) => run([{ op: 'set_look', look: id }], `The video now has the ${name} look`)}
               allEffect={allEffect}
               tone={{ values: toneOf(shotSel ?? (sameTone ? shotItems[0] : undefined) ?? {}), mixed: !shotSel && !sameTone }}
               onTone={async (patch, all, label) => {
                 const keys = all ? shotItems.map((x) => x.key) : shotSel ? [shotSel.key] : []
                 if (keys.length && !(await run(keys.map((k) => ({ op: 'set_shot', shot: k, ...patch })), label))) transport.setToneLive(null, null)
               }}
               onToneLive={(patch, all) => transport.setToneLive(all || !shotSel ? null : [shotSel.key], patch)}
               onSave={saveResource} saveWhy={saveWhy} graphics={graphicsTab}
               onEffect={(patch, all, label) => {
                 const keys = all ? tl.items.filter((x) => x.kind === 'shot').map((x) => x.key) : selItem ? [selItem.key] : []
                 if (keys.length) run(keys.map((k) => ({ op: 'set_shot', shot: k, ...patch })), label)
               }} />
  )
  const RAIL: { id: NonNullable<typeof side>; icon: IconName; label: string }[] = [
    { id: 'media', icon: 'media', label: 'Media' },
    { id: 'text', icon: 'text', label: 'Text' },
    { id: 'graphics', icon: 'shapes', label: 'Graphics' },
    { id: 'music', icon: 'music', label: 'Music' },
    // the chat is the AI's way in; with the AI off it still holds every change, each with its Undo
    { id: 'chat', icon: chatWho ? 'spark' : 'history', label: chatWho ? 'AI Edit' : 'History' },
    // what the creator saved to keep, for every video (sarah, 2026-10-19)
    { id: 'resources', icon: 'resources', label: 'My resources' },
  ]
  const panelHead = (title: string, extra?: React.ReactNode) => (
    <header className="flex h-11 shrink-0 items-center gap-2 border-b border-line px-3">
      <span className="text-[13px] font-semibold text-zinc-100">{title}</span>
      <div className="flex-1" />
      {extra}
    </header>
  )
  const sidePanel = side === 'media' ? (
    <Shelf clips={clips} inEdit={inEdit} busy={!!importing} byHand={!session?.board || session.board.option === 'manual'}
           onPick={(fl) => importPicked(fromInput(fl))}
           onPreview={(c) => {
             // what the video uses of it, else its first shot
             const it = tl.items.find((x) => x.clip_id === c.id && x.shot_id)
             const sh = c.shots[0]
             if (it) preview(c.id, it.src_start, it.src_end, it.shot_id!)
             else if (sh) preview(c.id, sh.start, sh.end, sh.id)
           }}
           onAdd={addClip}
           onMove={session?.board ? async (c, into) => {
             try {
               const r = await api.pile(c.id, into)
               setSession(r); offerUndo(r)
               setClips((await api.project()).clips) // the rough cut's call moved with it
             } catch (e) { note((e as Error).message) }
           } : undefined} />
  ) : side === 'text' ? <>
    {panelHead('Text', <Button size="sm" aria-pressed={!!ovData.items.length} onClick={() => setCaptions(ovData.items.length ? 'off' : 'describe')}>{ovData.items.length ? 'Turn captions off' : 'Turn captions on'}</Button>)}
    <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">{overlaysPanel}</div>
  </> : side === 'graphics' ? <>
    {panelHead('Graphics')}
    <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">{graphicsTab}</div>
  </> : side === 'music' ? <>
    {panelHead('Music')}
    <div className="min-h-0 flex-1 space-y-5 overflow-y-auto px-4 pb-4">
      {musicNode}
      {session && <SongPicker session={session} note={note}
                              onSession={(r, undoable) => { setSession(r); if (undoable) offerUndo(r) }} />}
      {session?.board && !caps.hosted && <Music board={session.board} inUse={session.music?.id ?? null} onSession={setSession}
                                folderOnly={!!session.music} />}
    </div>
  </> : side === 'chat' ? <>
    <div className="flex min-h-0 flex-1 flex-col [&>aside]:min-h-0 [&>aside]:flex-1 [&>aside]:border-r-0">{chat}</div>
  </> : side === 'resources' ? <>
    {panelHead('My resources')}
    <div className="min-h-0 flex-1 overflow-y-auto px-4 pb-4">
      <Resources folder={folder} error={folderError} onRetry={loadFolder} onUse={applyResource} saveWhy={saveWhy} onSave={saveResource}
                 onChange={(items) => setFolder((f) => (f ? { ...f, items } : f))} />
    </div>
  </> : null
  // panels sit flush, divided by hairlines: no floating cards around the footage
  const card = 'flex min-h-0 shrink-0 flex-col overflow-hidden bg-panel'

  const centre = talkOpen && caps.speech
    ? <TalkCut onApply={applyTalk} onWatch={preview} onClose={() => setTalkOpen(false)} />
    : screen === 'footage' ? (
      <Footage clips={clips} importing={importing} errors={session?.import_errors ?? []} vision={caps.vision}
               onPick={(fl) => importPicked(fromInput(fl))} onRetry={retryImport}
               onDecide={(c, a) => cutOverride(c.id, a).catch((e) => note((e as Error).message))}
               canContinue={!!clips.length && !importing && stage !== 'footage'} briefDone={!!brief}
               onByHand={session?.board ? undefined : () => goMode('edit')}
               onNext={() => { showStep(stage === 'story' ? 'story' : brief ? 'cut' : 'brief'); if (!brief) startQuestions() }} />
    ) : screen === 'cut' ? (
      <div className="grid flex-1 place-items-center text-[14px] text-zinc-200">Trimming your clips…</div>
    ) : (
      <Story
        session={session}
        clips={clips}
        asking={!!pending}
        playing={boardPlay ? 'board' : queue?.source ?? null}
        nowShot={boardPlay ? (boardShot && entry(boardShot)?.id) ?? null : queue ? queue.items[queue.index]?.id ?? null : null}
        selected={storySel}
        onUse={apply}
        onPlay={playSource}
        onSelect={(sel, anchor) => {
          setStorySel(sel)
          if (sel?.kind === 'shot' && anchor) {
            setMenu({ kind: entry(sel.key)?.gap ? 'gap' : 'story-shot', key: sel.key, anchor })
          } else setMenu(null)
        }}
        onMoveBeat={moveBeat}
        onRetitle={retitle}
        onBeatAction={beatAction}
        onReference={() => setReferencing(true)}
        othersOpen={othersOpen}
        onOthersOpen={(o) => { setOthersOpen(o); if (!o) setLevel('frames') }}
        onSmooth={async (order, nudge) => { const s = await api.smooth(order, nudge); setSession(s); offerUndo(s) }}
        onJoin={(after, sound) => run([{ op: 'set_join', shot: after, sound }],
          sound === 'default' ? 'Sound back to automatic' : 'Changed how the sound crosses a cut')}
      />
    )

  const storyStage = shown === 'story' && !talkOpen
  const framesView = storyStage && level === 'frames'
  const mode: Mode = directing ? 'story' : styling ? 'style' : storyStage ? (framesView && watching ? 'review' : 'edit') : 'footage'
  const goMode = (m: Mode) => {
    transport.stop()
    setMenu(null)
    setDirecting(m === 'story')
    setByHand(m === 'edit' && !session?.board && clips.length > 0)
    setStyling(m === 'style')
    if (m === 'footage') showStep('footage')
    if (m === 'edit' || m === 'review') { setPeek(null); setLevel('frames'); setWatching(m === 'review') }
  }
  const cols = framesView ? 'grid-cols-[minmax(0,1fr)]'
    : storyStage ? (narrow ? 'grid-cols-[minmax(0,1fr)]' : 'grid-cols-[320px_minmax(0,1fr)_420px]')
      : narrow || screen === 'footage' ? 'grid-cols-[minmax(0,1fr)]' : 'grid-cols-[minmax(0,1fr)_400px]'

  return (
    <>
    <ToneDefs tones={tonesOf(tl.items)} moods={moodsOf(tl.items)} />
    {setup && <Setup data={setup.data} busy={setup.busy} progress={setup.progress} onDone={(f, l, m, v, c, st, tr) => makeIt(f, l, m, v, c, st, undefined, tr)} version={versionFor.current}
                     onCancel={() => { if (!setup.busy) { versionFor.current = null; setSetup(null) } }}
                     told={session?.director?.facts ? session.director.facts + (session.director.story ? 1 : 0) : session?.director?.story ? 1 : 0}
                     ai={ai} estimate={estimate} onAI={toggleAI}
                     onReload={async () => { const d = await api.setup(); setSetup((x) => x && { ...x, data: d }) }} />}
    {firstMake && <WhatMaking state={firstMake} clips={clips.length} onPick={firstVideo}
                              onTalk={() => { setFirstMake(null); startQuestions(true) }}
                              onMore={() => { setFirstMake(null); openSetup() }}
                              onSkipMusic={async (job) => { try { await api.makeSkipMusic(job.id) } catch (e) { note((e as Error).message); throw e } }}
                              onClose={() => { if (!firstMake.busy) setFirstMake(null) }} />}
    {asking && <StyleQuestions questions={asking.questions} tailored={asking.tailored}
                               onDone={answered} onCancel={() => setAsking(null)} />}
    <div className="grid h-full grid-rows-[48px_auto_1fr] bg-ink">
      <header className="relative flex items-center gap-1.5 border-b border-line bg-panel px-3">
        <button type="button" onClick={() => go({ kind: 'projects' })} title="All videos" aria-label="All videos"
                className="flex h-8 items-center gap-1 rounded-md pl-1 pr-1.5 text-zinc-400 hover:bg-raised hover:text-zinc-100">
          <svg width="16" height="16" viewBox="0 0 16 16" aria-hidden><path d="M10 3.5L5.5 8l4.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
          <Mark className="size-6" />
        </button>
        {renaming ? (
          <input autoFocus defaultValue={session?.project?.name ?? ''} maxLength={80}
                 onBlur={(e) => rename(e.currentTarget.value)}
                 onKeyDown={(e) => { if (e.key === 'Enter') rename(e.currentTarget.value); if (e.key === 'Escape') setRenaming(false) }}
                 className="h-8 min-w-0 max-w-[260px] rounded-md border border-accent bg-panel px-2 text-[13px] font-medium text-zinc-100 outline-none" />
        ) : (
          <div className="relative min-w-0">
            <button type="button" onClick={() => setMore((m) => !m)} aria-haspopup="menu" aria-expanded={more}
                    title="Rename, make it again, versions and more"
                    className="flex h-8 max-w-[260px] items-center gap-1 rounded-md px-2 text-[13px] font-medium text-zinc-100 hover:bg-raised">
              <span className="truncate">{session?.project?.name ?? '…'}</span>
              <svg width="12" height="12" viewBox="0 0 16 16" aria-hidden className="shrink-0 text-zinc-400"><path d="M4 6l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" /></svg>
            </button>
            {more && (
              <MoreMenu onClose={() => setMore(false)} items={[
                { label: 'Rename', onClick: () => setRenaming(true) },
                { label: 'All videos', onClick: () => go({ kind: 'projects' }) },
                // four different remakes: each runs its own part of the pipeline, so each keeps its own name
                { label: 'Make it again…', hint: 'Fresh cut from the same clips', sep: true, disabled: !clips.length || !session?.board, onClick: () => { transport.stop(); startQuestions() } },
                { label: 'New version…', hint: 'This one stays as it is', disabled: !session?.board, onClick: () => { transport.stop(); setVersionsView('new') } },
                { label: 'Tell it another way…', disabled: !session?.proposals || !session?.board || shown !== 'story', onClick: () => { transport.stop(); setOthersOpen(true); setLevel('story') } },
                { label: 'Borrow a video’s feel…', disabled: !clips.length || shown !== 'story', onClick: () => { transport.stop(); setMenu(null); setReferencing(true) } },
                { label: 'Short from reference reels…', disabled: !clips.length, onClick: openRemix },
                { label: 'Talk it through…', sep: true, disabled: !clips.length, onClick: () => goMode('story') },
                { label: 'Add a voiceover…', disabled: !session?.board, onClick: openVoiceover },
                { label: 'Talking to camera…', hint: caps.speech ? undefined : 'Needs macOS 26', disabled: !caps.speech || !clips.length, onClick: openTalk },
                { label: 'Look at the clips again', disabled: !framesView, onClick: () => showStep('footage') },
                { label: 'Save as my recipe…', sep: true, disabled: !session?.board, onClick: () => setSavingRecipe(true) },
                { label: 'Your style…', onClick: () => goMode('style') },
                { label: 'Start over…', sep: true, danger: true, disabled: !clips.length, onClick: () => setRestart(true) },
              ]} />
            )}
          </div>
        )}
        {session?.sample && (
          <span title="This video is made from VibeCut's sample footage, not your own clips. Everything works on it: change it, make it again, export it."
                className="shrink-0 rounded-full border border-line px-2 py-0.5 text-[12px] text-zinc-200">Sample footage</span>
        )}
        {session?.family && session.family.versions.length > 1 && (
          <VersionSwitcher family={session.family} onPick={(v) => switchVersion(v)}
                           onNew={() => { transport.stop(); setVersionsView('new') }} onAll={() => { transport.stop(); setVersionsView('list') }} />
        )}
        {importing && <span className="hidden items-center gap-1.5 truncate text-[12.5px] text-zinc-400 md:flex" title={importing.text}><Spinner />Reading clips</span>}

        <div className="flex-1" />
        <div className={cx('flex items-center gap-3', !narrow && 'absolute left-1/2 -translate-x-1/2')}>
          <ModeNav mode={mode} can={{ footage: true, story: clips.length > 0, style: false, edit: !!session?.board || clips.length > 0, review: !!session?.board }} onGo={goMode} compact={narrow} />
          {(mode === 'edit' || mode === 'review') && <WatchSwitch watching={mode === 'review'} onPick={(w) => goMode(w ? 'review' : 'edit')} />}
        </div>

        {narrow && storyStage && !framesView && <Button size="sm" onClick={() => setChatOpen((o) => !o)} aria-pressed={chatOpen}>Chat</Button>}
        <AISwitch ai={ai} onToggle={toggleAI} />
        {session?.board && <>
          <span className="mr-1 hidden shrink-0 text-[12.5px] text-zinc-400 lg:inline" role="status">{isSaving ? 'Saving…' : 'Saved'}</span>
          <button type="button" onClick={() => undoRedo(false)} disabled={!lastDone} aria-label="Undo" title={lastDone ? `Undo: ${lastDone.lines.map((l) => l.text).join(' · ') || 'the last change'} (⌘Z)` : 'Nothing to undo'}
                  className="grid size-8 place-items-center rounded-md text-zinc-200 hover:bg-raised disabled:opacity-30"><Icon name="undo" size={18} /></button>
          <button type="button" onClick={() => undoRedo(true)} disabled={!lastUndone} aria-label="Redo" title={lastUndone ? 'Redo (⇧⌘Z)' : 'Nothing to redo'}
                  className="grid size-8 place-items-center rounded-md text-zinc-200 hover:bg-raised disabled:opacity-30"><Icon name="redo" size={18} /></button>
        </>}
        <button type="button" title="Your profile" aria-label="Your profile" onClick={() => { transport.stop(); go({ kind: 'profile' }) }}
                className="ml-1 grid size-7 shrink-0 place-items-center rounded-full bg-zinc-800 text-[12px] font-semibold text-zinc-200 hover:bg-zinc-700">
          {profileInitial}
        </button>
        <Button variant="primary" disabled={!session?.board} onClick={openExport} className="ml-1.5 px-3.5"
                title={session?.board ? 'Render the edit, its captions and its music to one video file' : 'Your edit is still being made'}>
          <Icon name="export" size={16} />Export
        </Button>
      </header>
      <div><MissingClips missing={session?.missing ?? []} hosted={isHosted()} onSession={(s) => setSession(s)} /></div>

      <div className={cx('relative grid min-h-0', cols)}>
        {directing && (
          <div className="absolute inset-0 z-40 bg-ink">
            <StoryStudio locale={voLocale} ai={ai} made={!!session?.board} note={note} onMore={openSetup} onByHand={() => goMode('edit')}
                         cut={session?.storyboard?.cards.length ? (
                           <Scenes board={session.storyboard} height={300}
                                   onSeek={(t) => { goMode('review'); snapStore.set(null); transport.seek(Math.min(t + 0.001, Math.max(0, tl.total - 0.03))) }}
                                   onRun={(ops, label) => { run(ops, label) }} />
                         ) : undefined}
                         onMake={(p, tell) => makeIt(p.format, p.look, p.music, p.vibe, null, p.style, tell)} />
          </div>
        )}
        {styling && <div className="absolute inset-0 z-40 bg-ink"><YourStyle embedded onClose={() => setStyling(false)} /></div>}
        {storyStage && !framesView && (narrow ? (chatOpen && (
          <div className="absolute inset-y-0 left-0 z-30 w-[min(360px,90vw)] shadow-2xl shadow-black/60" onKeyDown={(e) => { if (e.key === 'Escape') setChatOpen(false) }}>{chat}</div>
        )) : chat)}

        {framesView && watching ? (
          <main className="relative flex min-h-0 min-w-0 flex-col">
            <div ref={stageRef} className="flex min-h-0 w-full flex-1 flex-col overflow-hidden bg-canvas">
              {player(true)}
            </div>
            {reviewing && (
              <Review locale={voLocale} note={note} getTime={() => phStore.get()} onQuiet={(q) => transport.setQuiet(q)}
                      onSeek={(t) => { timelineOwns(); snapStore.set(null); transport.seek(t); transport.play(1) }}
                      onChanged={async () => { setSession(await api.session()) }}
                      onClose={() => { setReviewing(false); transport.setQuiet(false); refresh().catch(() => {}) }} />
            )}
            {comparing && session?.family && !reviewing && (
              <CompareBar family={session.family} pair={comparing} onPick={(v) => switchVersion(v)}
                          onDetails={(other) => { transport.stop(); setVersionsView({ compare: other }) }} onDone={() => setComparing(null)} />
            )}
            {/* the video's few big switches on the left, what to do next on the right */}
            <div className={cx('w-full shrink-0 flex-wrap items-center gap-2 border-t border-line bg-panel px-4 py-2.5', reviewing ? 'hidden' : 'flex')}>
              <button type="button" disabled={session?.bed?.stage === 'looking'}
                      title={session?.music ? 'Take the music out' : 'Find a track that fits and put the cuts on its beat'}
                      onClick={async () => { try { const r = await api.bed(!session?.music); setSession(r); if (session?.music) offerUndo(r) } catch (e) { note((e as Error).message) } }}
                      className="flex h-8 max-w-[16rem] items-center gap-1.5 rounded-md border border-line bg-panel px-2.5 text-[13px] text-zinc-200 hover:bg-raised disabled:opacity-60">
                <Icon name="music" size={16} className="shrink-0 text-zinc-400" />
                <span className="truncate">{session?.bed?.stage === 'looking' ? 'Finding music…' : session?.music ? session.music.title : 'No music'}</span>
              </button>
              <LengthButton total={tl.total} onDone={(r) => { setSession(r); offerUndo(r); note(r.length_note) }} />
              <button type="button" title="The look: the colour, the captions' type, how parts join. Click for the next one."
                      onClick={() => {
                        const lk = session?.overlays?.look
                        if (!lk?.all?.length) return
                        const i = lk.all.findIndex((l) => l.id === lk.id)
                        const next = lk.all[(i + 1) % lk.all.length]
                        run([{ op: 'set_look', look: next.id }], `You chose the ${next.name} look`)
                      }}
                      className="flex h-8 items-center gap-1.5 rounded-md border border-line bg-panel px-2.5 text-[13px] text-zinc-200 hover:bg-raised">
                <Icon name="adjust" size={16} className="text-zinc-400" />
                {session?.overlays?.look?.all?.find((l) => l.id === session?.overlays?.look?.id)?.name ?? 'No look'}
              </button>
              <button type="button" role="switch" aria-checked={!!ovData.items.length} title="Captions: a title and a line per stop"
                      onClick={async () => { try { const r = await api.captions(!ovData.items.length); setSession(r); offerUndo(r) } catch (e) { note((e as Error).message) } }}
                      className="flex h-8 items-center gap-1.5 rounded-md border border-line bg-panel px-2.5 text-[13px] text-zinc-200 hover:bg-raised">
                <Icon name="cc" size={16} className="text-zinc-400" />
                Captions {ovData.items.length ? 'on' : 'off'}
              </button>
              <div className="min-w-4 flex-1" />
              <Button variant="secondary" onClick={startReview}
                      title="The video plays; say or type what should change as you watch. Nothing changes until you say so.">
                {session?.review?.queued ? `Request changes · ${session.review.queued}` : 'Request changes'}
              </Button>
              <Button variant="secondary" onClick={() => setWatching(false)} title="The timeline: every shot, caption, cut and sound">Edit video</Button>
              <Button variant="primary" onClick={openExport} title="Render the edit, its captions and its music to one video file you can download">
                <Icon name="export" size={16} />Export video
              </Button>
            </div>
            {(undoable || session?.habits?.length) ? (
              <div className="flex w-full shrink-0 flex-wrap gap-x-4 gap-y-1 bg-panel px-4 pb-2 text-[12.5px] text-zinc-400">
                {undoable && <span>{undoable.text} · <button type="button" className="text-accent hover:underline" onClick={() => toggle(undoable.turn)}>Undo</button></span>}
                {session?.habits?.length ? (
                  <span>
                    Kept {session.habits.map((h) => h.text).join(' and ')}, as you did last time ·{' '}
                    <button type="button" className="text-accent hover:underline" title="Switch this habit off and make the video again without it"
                            onClick={async () => {
                              try {
                                let job = await api.habitSwitch(session.habits![0].id, true, true)
                                while (job.stage && job.stage !== 'done' && job.stage !== 'error') {
                                  await new Promise((r) => window.setTimeout(r, 700))
                                  job = await api.makeStatus(job.id)
                                }
                                playOnLand.current = true
                                setSession(await api.session())
                              } catch (e) { note((e as Error).message) }
                            }}>Undo that</button>
                  </span>
                ) : null}
              </div>
            ) : null}
            {/* one tap on what's wrong, and one question once it has been watched (AfterMake.tsx) */}
            {!reviewing && !comparing && session?.board && (
              <QuickEdits note={note} canAsk={!!chatWho} onUndo={toggle}
                          onSession={(s) => { setSession(s); setUndoable(null) }}
                          onAsk={(sentence) => { setChatDraft((d) => ({ text: sentence, n: (d?.n ?? 0) + 1 })); setWatching(false); setSide('chat') }} />
            )}
            {!reviewing && !comparing && session?.board && (
              <WouldPost verdict={session.verdict ?? null} ready={watchedIt} onSession={setSession} note={note} />
            )}
            {/* this version or that one? her picks teach her taste and tailor this video (PreferCards.tsx) */}
            <PreferCards prefer={session?.prefer ?? null} turns={session?.turns ?? []} onSession={setSession} />
          </main>
        ) : framesView ? (
          <main className="relative flex min-h-0 min-w-0 flex-col">
            <div className="relative flex min-h-0 flex-1">
              <nav aria-label="Panels" className="flex w-16 shrink-0 flex-col items-stretch gap-0.5 border-r border-line bg-panel px-1.5 py-2">
                {RAIL.map((r) => (
                  <button key={r.id} type="button" aria-pressed={side === r.id} onClick={() => setSide(side === r.id ? null : r.id)}
                          title={side === r.id ? `Close ${r.label}` : r.label}
                          className={cx('flex flex-col items-center gap-1 rounded-md px-0.5 py-2 text-[11.5px] leading-tight transition-colors duration-150',
                            side === r.id ? 'bg-selected text-accent' : 'text-zinc-300 hover:bg-raised hover:text-zinc-100')}>
                    <Icon name={r.icon} size={20} />{r.label}
                  </button>
                ))}
              </nav>
              {side && (
                <div className={cx(card, 'paper border-r border-line', narrow && 'absolute bottom-0 left-16 top-0 z-30 shadow-xl shadow-black/20', lit.includes('side') && LIT)} style={{ width: narrow ? Math.min(layout.side, 320) : layout.side }}>
                  {sidePanel}
                </div>
              )}
              {side && !narrow && <Handle axis="x" size={layout.side} onSize={(v, save) => setSize('side', v, save)} className="-mx-1"
                                          max={() => window.innerWidth - layout.inspector - 640} label="Drag to make the left panel wider or narrower" />}
              <div ref={stageRef} className={cx('relative flex min-h-0 min-w-[280px] flex-1 flex-col overflow-hidden bg-canvas', lit.includes('preview') && LIT)}>
                {player(true)}
                {rec && rec.count > 0 && (
                  <div className="pointer-events-none absolute inset-0 z-30 grid place-items-center bg-black/35" aria-live="assertive">
                    <div className="text-center text-white">
                      <div className="text-[96px] font-light leading-none tabular-nums">{rec.count}</div>
                      <div className="mt-2 text-[16px]">Talk when it starts</div>
                    </div>
                  </div>
                )}
              </div>
              <Handle axis="x" size={layout.inspector} grow={-1} onSize={(v, save) => setSize('inspector', v, save)} className="-mx-1"
                      max={() => window.innerWidth - (side && !narrow ? layout.side : 0) - 560} label="Drag to make the right panel wider or narrower" />
              <div className={cx(card, 'paper border-l border-line', lit.includes('inspector') && LIT)} style={{ width: narrow ? Math.min(layout.inspector, 300) : layout.inspector }}>{picked.length && selected ? manyShots : inspector}</div>
            </div>
            {show ? <ShowBar say={show.plan.steps[show.k]?.say ?? 'Done'} k={show.k} n={show.plan.steps.length} onSkip={endShow}
                             tool={toolOf(showStepNow)} score={scoreAt(show.plan.steps, show.k)} />
              : <Handle axis="y" size={layout.timeline} grow={-1} onSize={(v, save) => setSize('timeline', v, save)} className="-my-1"
                        max={() => window.innerHeight - 48 - 320} label="Drag to make the timeline taller or shorter" />}
            {/* Watch it edit plays on the timeline, so the scenes wait until it's done */}
            {session?.storyboard?.cards.length && !show ? (
              <div role="tablist" aria-label="How the edit is shown" className="flex h-9 shrink-0 items-center gap-0.5 border-t border-line bg-panel px-2 text-[12.5px]">
                {([['timeline', 'Timeline', 'Every shot, caption and sound, to the frame'],
                   ['scenes', 'Scenes', 'The same edit as scenes: what each is for, reorder them, lock one when it’s right']] as const).map(([id, label, hint]) => (
                  <button key={id} type="button" role="tab" aria-selected={lane === id} title={hint} onClick={() => setLane(id)}
                          className={cx('h-6 rounded-md px-2.5 transition-colors', lane === id ? 'bg-selected font-medium text-accent' : 'text-zinc-300 hover:bg-raised hover:text-zinc-100')}>
                    {label}{id === 'scenes' && session.board?.locked?.length ? ` · ${session.board.locked.length} locked` : ''}
                  </button>
                ))}
              </div>
            ) : null}
            {scenesOn && session?.storyboard ? (
              <div className={cx(card, 'border-t border-line')}>
                <Scenes board={session.storyboard} height={layout.timeline}
                        onSeek={(t) => { snapStore.set(null); transport.seek(Math.min(t + 0.001, Math.max(0, tl.total - 0.03))) }}
                        onRun={(ops, label) => { run(ops, label) }} />
              </div>
            ) : null}
            <div className={cx(card, 'border-t border-line', scenesOn && 'hidden', lit.includes('timeline') && LIT)}>
              <Timeline tl={tl} marks={marks} onMarks={(m) => markStretch(m)} marksOf={marksOf} selected={selected} selectedMany={picked} flash={flash} alt={alt} snapOff={snapOff} onSnapToggle={toggleSnap}
                        onMarker={(id) => { const m = tl.markers?.find((x) => x.id === id); if (m) { transport.stop(); goTo(m.at) } }}
                        onMarkerEdit={(id, patch) => void run([{ op: 'edit_marker', marker: id, ...patch }],
                          patch.name != null ? (patch.name ? `You named a marker “${patch.name}”` : 'You took a marker’s name off') : `You moved a marker to ${clock(patch.at ?? 0)}`)}
                        height={layout.timeline}
                        fit={show?.fit ?? null} acting={acting}
                        onTrimEdge={(key, edge, to) => {
                          const it = tl.items.find((x) => x.key === key)
                          const longer = edge === 'out' ? to > (it?.src_end ?? to) : to < (it?.src_start ?? to)
                          run([{ op: 'trim', shot: key, edge, to: r3(to) }],
                            `You made shot ${it?.n ?? ''} ${longer ? 'longer' : 'shorter'} at the ${edge === 'in' ? 'start' : 'end'}`)
                        }}
                        onSelect={(key, anchor, how) => {
                          timelineOwns()
                          if (how && key && selected && selected !== key) {
                            const shots = tl.items.filter((x) => x.kind === 'shot').map((x) => x.key)
                            if (how === 'add') {
                              const all = [selected, ...picked]
                              const next = all.includes(key) ? all.filter((k) => k !== key) : [...all, key]
                              setSelected(next[0] ?? null); setPicked(next.slice(1))
                            } else {
                              const a = shots.indexOf(selected), z = shots.indexOf(key)
                              if (a >= 0 && z >= 0) setPicked(shots.slice(Math.min(a, z), Math.max(a, z) + 1).filter((k) => k !== selected))
                            }
                            setSelAudio(null); setSelJoin(null); setSelOverlay(null)
                            return
                          }
                          if (how && key && selected === key && how === 'add' && picked.length) {
                            setSelected(picked[0]); setPicked(picked.slice(1)); return
                          }
                          // a plain press on one of several picked shots keeps them all picked, so they can be dragged together
                          if (!how && key && picked.length && (key === selected || picked.includes(key))) return
                          setPicked([])
                          setSelected(key)
                          const it = tl.items.find((x) => x.key === key)
                          setSelAudio(null)
                          setSelJoin(null)
                          if (key) { setSelOverlay(null); setInsTab((t) => (t === 'audio' && it?.kind === 'shot' ? t : 'edit')) }
                          // a shot's tools are the inspector; only an empty space gets a menu too
                          if (key && anchor && it?.kind === 'gap') setMenu({ kind: 'gap', key, anchor })
                        }}
                        onReorder={reorder} onInsertShot={insertShot} onFillGap={fillGap} onClear={clear} onHelp={() => setHelp(true)}
                        onSplit={cut} onSplitAll={splitAll} onDelete={() => deleteSelection(false)} onTap={backToVideo}
                        onRecord={rec ? stopRecording : () => { void startRecording() }} recording={rec}
                        overlays={ovData.items} graphics={art} selectedOverlay={selOverlay}
                        onSelectOverlay={(id) => (isArt(id) ? selectArt(id) : selectOverlay(id))}
                        onOverlayEdit={(id, patch) => {
                          const g = art.find((x) => x.id === id)
                          if (!g) { editOverlayOnTimeline(id, patch); return }
                          editArt(g, patch, `You ${patch.start != null ? 'moved' : 'changed the length of'} the ${artName(g)}`)
                        }}
                        selectedAudio={selAudio}
                        onSelectAudio={(id) => { timelineOwns(); setSelected(null); setSelJoin(null); setSelAudio(id); setInsTab('audio') }}
                        joins={allJoins} selectedJoin={selJoin}
                        onSelectJoin={(k) => { timelineOwns(); setSelected(null); setSelAudio(null); setSelOverlay(null); setSelJoin(k); setInsTab('effects') }}
                        music={session?.music ?? null}
                        onSelectMusic={() => { setSelected(null); setSelAudio(null); setSelJoin(null); setInsTab('audio') }}
                        onMusicFade={(edge, s) => setMusicFade(edge, s)}
                        onMusicSlip={async (at) => {
                          try { const r = await api.musicStart(at); setSession(r); offerUndo(r) } catch (e) { note((e as Error).message) }
                        }}
                        onAudioMove={(id, at) => {
                          const a = [...tl.audio?.strips ?? [], ...tl.audio?.voice ?? []].find((x) => x.id === id)
                          run([{ op: 'edit_audio', audio: id, at }], `You moved ${a ? stripName(a) : 'the sound'} to ${clock(at)}`)
                        }}
                        onAudioTrim={(id, edge, at) => {
                          const a = [...tl.audio?.strips ?? [], ...tl.audio?.voice ?? []].find((x) => x.id === id)
                          run([{ op: 'edit_audio', audio: id, [edge === 'in' ? 'from_at' : 'to_at']: at }],
                            `You trimmed the ${edge === 'in' ? 'start' : 'end'} of ${a ? stripName(a) : 'the sound'} to ${clock(at)}`)
                        }} />
            </div>
            {undoable && <UndoToast text={undoable.text} lift={layout.timeline + 28} onUndo={() => { toggle(undoable.turn); setUndoable(null) }} />}
            {flash && level !== 'frames' && <Flash text={flash} />}
          </main>
        ) : (
          <>
            <main className="relative flex min-h-0 min-w-0 flex-col bg-panel">
              {centre}
              {undoable && <UndoToast text={undoable.text} onUndo={() => { toggle(undoable.turn); setUndoable(null) }} />}
              {flash && <Flash text={flash} />}
            </main>
            {/* Footage has no preview panel (sarah: the stacks use the width, a
                clip plays in place). Hidden, not removed: the player's videos
                stay attached to the transport. */}
            <aside className={cx('flex min-h-0 flex-col gap-3 overflow-y-auto border-line bg-panel p-3',
              narrow ? 'border-t max-h-[46vh]' : 'border-l', screen === 'footage' && 'hidden')}>
              <div className="flex aspect-[16/10] w-full shrink-0 flex-col overflow-hidden rounded-xl border border-line"
                   onClick={() => { if (tr.playing && !segment) transport.stop() }}>
                {player(false)}
              </div>
              {!segment && !tr.playing && !session?.board && <p className="px-1 text-[12px] text-muted">Press Watch on anything to see it here.</p>}
              {pauseChat && <div className="overflow-hidden rounded-xl border border-line">{pauseChat}</div>}
              {storyStage && overlaysPanel}
              {storyStage && session?.board && !caps.hosted && <Music board={session.board} inUse={session.music?.id ?? null} onSession={setSession} />}
            </aside>
          </>
        )}
      </div>

      {menu && (() => { const m = menuItems(); return <Menu anchor={menu.anchor} title={m.title} items={m.items} onClose={() => setMenu(null)} /> })()}
      {swap && (
        <SwapPicker clips={clips} used={usedIds} current={swap}
                    onPick={(w) => { doSwap(swap.key, w); setSwap(null) }} onClose={() => setSwap(null)} />
      )}
      {session?.music && <audio ref={musicRef} src={session.music.audio} preload="auto" />}
      {session?.mix && <audio ref={mixRef} src={session.mix.audio} preload="auto"
                              onError={() => { transport.mixBroken = true }} />}
      {help && <Keys onClose={() => setHelp(false)} />}
      {exporting && <Export tl={tl} overlays={ovData} graphics={art} parts={parts} music={session?.music?.title ?? null} credit={session?.music?.credit ?? null} style={session?.board?.style}
                            history={session?.exports ?? []} onFinished={() => { exported.current = true }} answered={!!session?.verdict}
                            onClose={() => { setExporting(false); api.session().then(setSession).catch(() => {}); afterExport() }} />}
      {askProfile && <ProfileAsk start={askProfile} current={profileNow} style={ovData.style} from={shotThumb(shotItems[0])} to={shotThumb(shotItems[1])}
                                 folder={folder} keepWhy={saveWhy} onKeep={keepResource} onDone={() => setAskProfile(null)} />}
      {voOpen && <VoiceoverDialog canHear={caps.speech} current={session?.voiceover ?? null} locale={voLocale} record={recording}
                                  onDone={recording.onDone} onClose={() => setVoOpen(false)} />}
      {remixing && <Remix onClose={() => { setRemixing(false); setFrontLinks(null) }} onDone={remixDone} canLinks={caps.links}
                          initialLinks={frontLinks ?? ''} autoStart={!!frontLinks} />}
      {referencing && <BorrowStyle onClose={() => setReferencing(false)} onRemix={openRemix}
                                   onApplied={(s) => { setSession(s); offerUndo(s); setReferencing(false); setPeek(null); setLevel('frames') }} />}
      {versionsView && session?.family && (
        <Versions family={session.family} view={versionsView} format={session.brief?.style?.format ?? null} getTime={() => phStore.get()}
                  onView={setVersionsView} onClose={() => setVersionsView(null)}
                  onSwitch={(v) => switchVersion(v)} onStart={startVersion}
                  onWatchBoth={(a, b) => { setVersionsView(null); setComparing({ a, b }); setWatching(true); setLevel('frames') }}
                  onSession={(s, undo) => { setSession(s); if (undo) offerUndo(s) }}
                  onGone={(to) => { setVersionsView(null); go({ kind: 'project', id: to, view: 'frames' }) }} />
      )}
      {savingRecipe && <SaveRecipe onClose={() => setSavingRecipe(false)}
                                   onSaved={(r, replaced) => { setSavingRecipe(false); note(`${replaced ? 'Replaced' : 'Saved'} your recipe “${r.name}”. Pick it under Cut it like when you make your next video.`) }} />}
      {lockAsk && (
        <Confirm title={lockAsk.scenes.length === 1 ? 'This scene is locked' : 'These scenes are locked'} action="Change it anyway"
                 text={<>You locked {lockAsk.scenes.map((n) => `“${n}”`).join(' and ')}, so nothing has been changed. Change {lockAsk.scenes.length === 1 ? 'it' : 'them'} anyway? {lockAsk.scenes.length === 1 ? 'It stays' : 'They stay'} locked afterwards, as you leave {lockAsk.scenes.length === 1 ? 'it' : 'them'}.</>}
                 onNo={() => setLockAsk(null)}
                 onYes={() => { const a = lockAsk; setLockAsk(null); run(a.ops, a.label, true) }} />
      )}
      {restart && <Confirm title="Start this video over?" action="Start over" danger onNo={() => setRestart(false)} onYes={startOver}
                           text="The footage list, the rough trim, the story and its history are cleared. Your clip files and anything you exported are untouched." />}

      {dragging && (
        <div className="pointer-events-none fixed inset-0 z-50 grid place-items-center bg-black/60 backdrop-blur-[2px]">
          <div className="rounded-xl border-2 border-dashed border-accent px-10 py-8 text-center">
            <div className="text-[18px] font-semibold text-zinc-100">Drop clips or a folder</div>
            <div className="mt-1 text-[12px] text-muted">Videos and photos — added to this video, read on this computer</div>
          </div>
        </div>
      )}
    </div>
    </>
  )
}

// Footage · Edit (sarah 2026-10-07: the style questions, the rough trim and the
// story choice all run on their own). The current one is lit; passed ones
// can be looked at again; the ones ahead say what will happen there.
type Mode = 'footage' | 'story' | 'style' | 'edit' | 'review'
// Clips -> Story -> Edit, then Export (the button at the right). A step that
// isn't reachable yet isn't shown; Style lives with your profile now, and
// watching the video is part of Edit (the Watch / Timeline switch).
const MODES: { id: Mode; label: string; hint: string }[] = [
  { id: 'footage', label: 'Clips', hint: 'Every clip, kept and left out' },
  { id: 'story', label: 'Story', hint: 'Say what happened and see the story take shape' },
  { id: 'edit', label: 'Edit', hint: 'Watch it, then fine-tune every shot, caption and sound' },
]

function ModeNav({ mode, can, onGo, compact }: { mode: Mode; can: Record<Mode, boolean>; onGo: (m: Mode) => void; compact: boolean }) {
  const shown = MODES.filter((m) => can[m.id] || mode === m.id)
  const here = mode === 'review' ? 'edit' : mode
  return (
    <nav aria-label="Steps" className="flex items-center gap-0.5">
      {shown.map((m, i) => (
        <span key={m.id} className="flex items-center gap-0.5">
          {i > 0 && <svg width="14" height="14" viewBox="0 0 16 16" aria-hidden className="text-zinc-600"><path d="M6 4l4 4-4 4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" /></svg>}
          <button type="button" onClick={() => onGo(m.id)} aria-current={here === m.id ? 'step' : undefined} title={m.hint}
                  className={cx('h-7 rounded-md px-2.5 text-[13px] transition-colors duration-150',
                    here === m.id ? 'bg-selected font-semibold text-accent' : 'text-zinc-300 hover:bg-raised hover:text-zinc-100',
                    compact && here !== m.id && m.id === 'footage' && 'hidden')}>
            {m.label}
          </button>
        </span>
      ))}
    </nav>
  )
}

/** In Edit: watch the video as it will be seen, or open the timeline. */
function WatchSwitch({ watching, onPick }: { watching: boolean; onPick: (w: boolean) => void }) {
  return (
    <div role="radiogroup" aria-label="View" className="flex rounded-md bg-raised p-0.5">
      {([[true, 'Watch'], [false, 'Timeline']] as const).map(([w, label]) => (
        <button key={label} type="button" role="radio" aria-checked={watching === w} onClick={() => onPick(w)}
                className={cx('h-6 rounded-[5px] px-2.5 text-[12.5px] transition-colors',
                  watching === w ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>{label}</button>
      ))}
    </div>
  )
}

function MoreMenu({ items, onClose }: { items: { label: string; hint?: string; onClick: () => void; danger?: boolean; disabled?: boolean; sep?: boolean }[]; onClose: () => void }) {
  const box = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const away = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) onClose() }
    const esc = (e: KeyboardEvent) => { if (e.key === 'Escape') onClose() }
    const t = setTimeout(() => window.addEventListener('mousedown', away), 0)
    window.addEventListener('keydown', esc)
    return () => { clearTimeout(t); window.removeEventListener('mousedown', away); window.removeEventListener('keydown', esc) }
  }, [onClose])
  return (
    <div ref={box} role="menu" className="absolute left-0 top-9 z-40 w-64 rounded-lg border border-line bg-panel py-1 shadow-lg shadow-black/15">
      {items.map((it) => (
        <div key={it.label}>
          {it.sep && <div className="my-1 h-px bg-line" aria-hidden />}
          <button type="button" role="menuitem" disabled={it.disabled} onClick={() => { onClose(); it.onClick() }}
                  className={cx('flex h-8 w-full items-center gap-3 px-3 text-left text-[13px] disabled:opacity-40',
                    it.danger ? 'text-rose-300 hover:bg-rose-500/8' : 'text-zinc-100 hover:bg-raised')}>
            <span className="truncate">{it.label}</span>
            {it.hint && <span className="ml-auto shrink-0 text-[12px] text-zinc-400">{it.hint}</span>}
          </button>
        </div>
      ))}
    </div>
  )
}

function UndoToast({ text, onUndo, lift }: { text: string; onUndo: () => void; lift?: number }) {
  return (
    // lifted over the timeline, so it never covers a shot
    <div style={lift ? { bottom: lift } : undefined} className="pointer-events-auto absolute bottom-4 left-1/2 z-30 flex max-w-[90%] -translate-x-1/2 items-center gap-3 rounded-xl border border-line bg-zinc-900 px-4 py-2 shadow-2xl shadow-black/60">
      <span className="truncate text-[12px] text-zinc-200">{text}</span>
      <button type="button" onClick={onUndo} className="shrink-0 rounded-md bg-zinc-700 px-2.5 py-1 text-[12px] text-zinc-100 hover:bg-zinc-600">Undo</button>
    </div>
  )
}

// A short note about something that just happened (or couldn't).
function Flash({ text }: { text: string }) {
  return (
    <div role="status" className="pointer-events-none absolute left-1/2 top-3 z-30 max-w-[90%] -translate-x-1/2 truncate rounded-lg border border-line bg-zinc-900/95 px-3 py-1.5 text-[12px] text-zinc-100 shadow-xl">
      {text}
    </div>
  )
}

/** A shot's picture for a tile (the timeline's own thumbnail). */
function shotThumb(it: SeqItem | undefined): string | null {
  if (!it || it.kind !== 'shot' || !it.clip_id || !it.shot_id) return null
  return `/api/thumbs/${it.clip_id}/shot${String(Number(it.shot_id.split(':')[1])).padStart(3, '0')}.jpg`
}
