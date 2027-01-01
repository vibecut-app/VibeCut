import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from 'react'
import { CAPTION_FONTS, fontById, isLibrary, QUIET_FACE, type CaptionFont } from '../captionFonts'
import { FontLibrary, LibTile, asCaptionFont, recentFonts } from './FontLibrary'
import type { SeqItem } from '../sequence'
import { dressOf, HEADING_DEFAULT, HEADINGS, isDressed, KIND_META } from '../overlayDraw'
import { multiline, typable, wordsOf, wordsPatch } from '../captionWords'
import type { CaptionsMode, HeadingLook, JoinInfo, LookInfo, Overlay, OverlayPlace, OverlayStyle, ResourceKind, SoundStrip } from '../types'
import { Button, cx } from '../ui'
import { Icon, type IconName } from './icons'
import { CaptionAnimations, CaptionStyles, Transitions } from './StyleBars'
import { EffectTiles } from './Effects'
import { effectName } from '../effectView'
import { TONES, type Tone } from '../tone'
import { lineLabel, lineName } from '../overlayDraw'
import type { LineLook, LineRole } from '../types'

// The right-hand inspector of the edit screen (sarah, 2026-10-16: the layout
// of her reference picture). Six tabs: Edit (the clicked shot: trim, speed,
// turn, fit or fill; with nothing clicked, the whole video), Captions (the
// clicked caption's words, then one style and entrance for every caption),
// Effects (the clicked shot's effect, else every shot's; the transition at a cut),
// Audio (the shot's or a sound strip's volume and fades, and the music),
// Adjust (Brightness / Contrast / Saturation of the clicked shot, else every
// shot, tone.py; then the look) and Graphic animations (graphics.py: pieces drawn over
// the video, Graphics.tsx). Clicking something on the timeline opens its tab.
// Every change is one undoable turn, sent when a slider is let go.

export type InspectorTab = 'edit' | 'captions' | 'effects' | 'audio' | 'adjust' | 'graphics'
type Patch = Record<string, unknown>

// The tabs follow what is picked (the 2026-12-09 redesign: no row of six
// permanent tabs). A shot shows what a shot can take, a caption its
// captions, a cut its transition, a sound its sound, a graphic its own
// settings; with nothing picked, the whole video. Adding a graphic lives on
// the left rail now; the inspector only tunes the one that is picked.
function tabsFor(o: { shot: boolean; caption: boolean; join: boolean; strip: boolean; graphic: boolean; stretch: boolean }): { id: InspectorTab; label: string }[] {
  if (o.graphic) return [{ id: 'graphics', label: 'Graphic' }]
  if (o.caption) return [{ id: 'captions', label: 'Caption' }]
  if (o.join) return [{ id: 'effects', label: 'Transition' }]
  if (o.strip) return [{ id: 'audio', label: 'Sound' }]
  if (o.shot) return [{ id: 'edit', label: 'Clip' }, { id: 'adjust', label: 'Color' }, { id: 'effects', label: 'Effects' }, { id: 'audio', label: 'Audio' }]
  if (o.stretch) return [{ id: 'edit', label: 'Edit' }, { id: 'adjust', label: 'Color' }, { id: 'effects', label: 'Effects' }, { id: 'captions', label: 'Captions' }]
  return [{ id: 'edit', label: 'Video' }, { id: 'captions', label: 'Captions' }, { id: 'adjust', label: 'Color' }, { id: 'effects', label: 'Effects' }, { id: 'audio', label: 'Audio' }]
}

export type JoinPick = { join: JoinInfo; before: number | null; after: number | null; from: string | null; to: string | null }

export function Inspector(p: {
  tab: InspectorTab
  /** a graphic animation is picked: the inspector shows only its settings */
  graphicPicked?: boolean
  onTab: (t: InspectorTab) => void
  /** the clicked shot or empty space */
  item: SeqItem | null
  itemThumb: string | null
  clipName: string
  extracted: boolean
  strip: SoundStrip | null
  /** the clicked cut, else every cut shown on the first one; null when there are none */
  join: JoinPick | null
  joinPicked: boolean
  style: OverlayStyle
  /** which captions are on: off, the time and place of each moment, or subtitles of what's said */
  captionsMode: CaptionsMode
  /** subtitles with words the recogniser wasn't sure of, in time order */
  captionsToCheck: Overlay[]
  /** any caption with words in the video: they can be saved as .srt */
  hasCaptions: boolean
  /** a subtitle file (.srt / .vtt) picked: its lines become captions */
  onCaptionsFile: (file: File) => void
  captionThumb: string | null
  captionSample: string
  /** the caption clicked on the picture or the timeline */
  caption: Overlay | null
  onCaptionEdit: (patch: { text?: string; sub?: string; look?: HeadingLook; unsure?: string[]; lines?: Partial<Record<LineRole, LineLook | null>> }, label: string) => void
  onCaptionPick: (id: string) => void
  onCaptionDelete: () => void
  onCaptionAdd: () => void
  /** a stretch of time selected on the timeline (Shift-drag on the ruler, or I and O): while it is, Speed,
   *  an effect, colour and a new caption go on exactly those seconds; VibeCut cuts at both ends itself */
  stretch?: {
    name: string; title: string; seconds: number
    /** the speed those seconds play at now, null when it differs along the stretch */
    speed: number | null
    onSpeed: (x: number) => void
    onEffect: (patch: { effect?: string | null; effect_amount?: number }, label: string) => void
    onTone: (patch: Tone, label: string) => void
    onSound: (patch: { gain?: number; mute?: boolean }, label: string) => void
    onDelete: () => void
    onClear: () => void
    /** why the last change here didn't land (a locked scene, an empty space), and her way to do it anyway */
    said?: string | null
    onAnyway?: (() => void) | null
  } | null
  onCaptionWatch: () => void
  onCaptionDone: () => void
  onCaptionPlace: (place: OverlayPlace | null, label: string) => void
  looks: { id: string | null; all: LookInfo[] } | null
  music: ReactNode
  /** the voiceover the edit follows, and the way to add one (Voiceover.tsx) */
  voiceover?: ReactNode
  match?: ReactNode     // Match my clips (MatchClips.tsx), under the looks
  mood?: ReactNode      // the look leaned for the video, a part or a shot (Mood.tsx)
  /** Length, tempo, frame, smoother cuts: the whole video's own controls */
  video: ReactNode
  /** the Graphic animations tab (Graphics.tsx) */
  graphics?: ReactNode
  onFix: (patch: Patch, label: string) => void
  onTrim: (edge: 'in' | 'out', to: number) => void
  onSplit: () => void
  /** the clip tools next to Split: the shot again right after itself, the frame under the playhead held */
  onDuplicate: () => void
  onFreeze: () => void
  /** the clicked shot's speed, turn, look, effect and sound settings, kept to put on another shot */
  onCopyFx: () => void
  onPasteFx: (() => void) | null
  onSwap: () => void
  onDelete: () => void
  onCloseGap: () => void
  onExtract: () => void
  onStrip: (patch: Patch, label: string) => void
  onStripDelete: () => void
  /** split the picked sound strip at the playhead */
  onStripSplit: () => void
  onCaptions: (mode: CaptionsMode) => void
  onCaptionStyle: (patch: CaptionStylePatch, label: string) => void
  /** one line of the picked group (a title and the line under it), null = the whole group */
  line: LineRole | null
  onLine: (role: LineRole | null) => void
  onLineLook: (role: LineRole, look: LineLook | null, label: string) => void
  onJoin: (op: { kind: string; dur?: number; all?: boolean }, label: string) => void
  /** every shot's effect when they all share one (with no shot clicked), and a thumbnail to show effects on */
  allEffect: { effect: string | null; amount: number; thumb: string | null }
  onEffect: (patch: { effect?: string | null; effect_amount?: number }, all: boolean, label: string) => void
  onLook: (id: string, name: string) => void
  /** the clicked shot's Brightness / Contrast / Saturation, else every shot's (`mixed`: they differ) */
  tone: { values: Required<Tone>; mixed: boolean }
  onTone: (patch: Tone, all: boolean, label: string) => void
  /** a slider held: the value under the hand, drawn on the picture before it's sent */
  onToneLive: (patch: Tone | null, all: boolean) => void
  /** "Save to My resources": what's on the video now, kept in the folder (signed out: the sign-in card) */
  onSave: (kind: ResourceKind, why: string | null) => void
  /** what can be saved right now: null = ready, else what to do first (App works it out, for the folder too) */
  saveWhy: Record<ResourceKind, string | null>
}) {
  const it = p.item
  // A title with a line under it (or a caption with its place name) is a
  // group: each line can be picked and tuned on its own. A chapter title
  // has its own look, so it has no "every caption" to fall back to.
  const cap = p.caption
  const grouped = !!cap && (!!cap.sub || cap.kind === 'heading')
  const ownLook = cap?.kind === 'heading'
  const role: LineRole | null = cap && grouped ? p.line ?? (ownLook ? 'main' : null) : null
  const shot = it && it.kind === 'shot' ? it : null
  const st = p.stretch ?? null
  // a change on the stretch that didn't land is said right where it was asked for, in every tab that acts on it
  const stSaid = st?.said ? (
    <div role="status" className="rounded-lg border border-amber-400/50 bg-amber-400/10 px-3 py-2 text-[13px] leading-snug text-zinc-100">
      {st.said}
      {st.onAnyway && <div className="pt-1.5"><Chip onClick={st.onAnyway}>Change it anyway</Chip></div>}
    </div>
  ) : null
  // at the top of what it saves, so it's seen without scrolling past the tiles
  const save = (kind: ResourceKind, what: string) => (
    <div><SaveChip what={what} ready={!p.saveWhy[kind]} onClick={() => p.onSave(kind, p.saveWhy[kind])} /></div>
  )
  const tabs = tabsFor({ shot: !!it, caption: !!cap, join: p.joinPicked, strip: !!p.strip, graphic: !!p.graphicPicked, stretch: !!st })
  // the tab asked for, if this pick has it; else the pick's first
  const tab: InspectorTab = tabs.some((t) => t.id === p.tab) ? p.tab : tabs[0].id
  if (tab !== p.tab) p = { ...p, tab }
  return (
    <aside className="flex min-h-0 min-w-0 flex-1 flex-col">
      <nav className="flex h-11 shrink-0 items-end gap-4 overflow-x-auto border-b border-line px-4" role="tablist">
        {tabs.map((t) => (
          <button key={t.id} type="button" role="tab" aria-selected={tab === t.id} onClick={() => p.onTab(t.id)}
                  className={cx('-mb-px h-full shrink-0 border-b-2 text-[13px] transition-colors duration-150',
                    tab === t.id ? 'border-accent font-semibold text-zinc-100' : 'border-transparent text-zinc-400 hover:text-zinc-100')}>
            {t.label}
          </button>
        ))}
      </nav>

      <div className="min-h-0 flex-1 space-y-6 overflow-y-auto px-4 py-4">
        {p.tab === 'edit' && (st ? (
          <Section title={`These seconds · ${st.name}`}>
            {stSaid}
            <Hint>{st.title ? `${st.seconds.toFixed(1)} s in ${st.title}. ` : `${st.seconds.toFixed(1)} s. `}
              What you change here goes on these seconds only: VibeCut cuts at both ends for you. Or say it in AI Edit.</Hint>
            <SpeedLine speed={st.speed ?? 1} onFix={st.onSpeed} />
            {st.speed == null && <Hint>These seconds play at more than one speed now. Picking one sets it for all of them.</Hint>}
            <div className="flex flex-wrap gap-2 pt-1">
              <Chip onClick={() => st.onSound({ mute: true }, `You muted ${st.name}`)}>Mute these seconds</Chip>
              <Chip danger onClick={st.onDelete}><Icon name="trash" size={17} /> Cut these seconds out</Chip>
              <Chip onClick={st.onClear}>Back to the whole video (Esc)</Chip>
            </div>
            <Hint>An effect is under Effects, colour under Color, words under Captions: each goes on {st.name} while it is selected.</Hint>
          </Section>
        ) : shot ? <>
          <Section title="">
            <div className="flex items-center gap-3">
              <span className="h-12 w-16 shrink-0 overflow-hidden rounded-[4px] bg-black">
                {p.itemThumb && <img src={p.itemThumb} alt="" className="size-full object-cover" />}
              </span>
              <div className="min-w-0 flex-1">
                <div className="truncate text-[14px] text-zinc-100">Shot {shot.n} · {p.clipName}</div>
                <div className="text-[13px] tabular-nums text-zinc-300">
                  {mmss(shot.src_start)} – {mmss(shot.src_end)} ({(shot.seq_end - shot.seq_start).toFixed(1)}s)</div>
              </div>
              <Button size="sm" onClick={p.onSwap} title="Put a different shot in its place">Replace</Button>
            </div>
          </Section>
          {shot.freeze ? (
            <Slider label="Hold for" value={Math.round((shot.seq_end - shot.seq_start) * 10) / 10} min={0.5} max={10} step={0.1} unit=" s"
                    onCommit={(v) => p.onTrim('out', shot.src_start + v)} />
          ) : <>
            <Section title="Trim"><TrimBar item={shot} thumb={p.itemThumb} onTrim={p.onTrim} /></Section>
            <SpeedLine speed={shot.speed ?? 1} onFix={(x) => p.onFix({ speed: x }, x === 1 ? `You put shot ${shot.n} back to normal speed` : `You set shot ${shot.n} to ${x}×`)} />
            <Line label="Reverse">
              <Segmented options={[['off', 'Forwards'], ['on', 'Backwards']]} value={shot.reverse ? 'on' : 'off'}
                         onPick={(v) => (v === 'on') !== !!shot.reverse && p.onFix({ reverse: v === 'on' }, v === 'on' ? `Shot ${shot.n} plays backwards` : `Shot ${shot.n} plays forwards again`)} />
            </Line>
            {/* stable.py: shaky handheld footage held steady, cropped in just enough to hide the moving edges */}
            <Slider label="Stabilise" value={Math.round((shot.stabilize ?? 0) * 100)} min={0} max={100} step={10} unit="%"
                    show={(v) => v ? `${v}%` : 'Off'}
                    onCommit={(v) => p.onFix({ stabilize: v / 100 }, v ? `You steadied shot ${shot.n} (${v}%)` : `Shot ${shot.n} is as shaky as filmed again`)} />
          </>}
          <Line label="Rotate">
            <IconChip label="Turn left" icon="turnL" onClick={() => p.onFix({ rotate: ((shot.rotate ?? 0) + 270) % 360 }, `You turned shot ${shot.n} left`)} />
            <IconChip label="Turn right" icon="turnR" onClick={() => p.onFix({ rotate: ((shot.rotate ?? 0) + 90) % 360 }, `You turned shot ${shot.n} right`)} />
            <span className="flex-1" />
            <Value>{shot.rotate ?? 0}°</Value>
          </Line>
          <PlaceLines shot={shot} onFix={p.onFix} />
          <Line label="Mirror">
            <Segmented options={[['off', 'Off'], ['on', 'Mirrored']]} value={shot.mirror ? 'on' : 'off'}
                       onPick={(v) => (v === 'on') !== !!shot.mirror && p.onFix({ mirror: v === 'on' }, `You ${v === 'on' ? 'mirrored' : 'unmirrored'} shot ${shot.n}`)} />
          </Line>
          <Line label="Crop & zoom">
            <Segmented options={[['fit', 'Fit'], ['fill', 'Fill']]} value={shot.fill ? 'fill' : 'fit'}
                       onPick={(v) => (v === 'fill') !== !!shot.fill && p.onFix({ fill: v === 'fill' }, v === 'fill' ? `Shot ${shot.n} fills the frame` : `Shot ${shot.n} shows its whole picture`)} />
          </Line>
          <div className="flex flex-wrap gap-2 pt-1">
            <Chip onClick={p.onSplit}><Icon name="split" size={17} /> Split at the playhead</Chip>
            <Chip onClick={p.onDuplicate} title="The same shot again, right after this one (⌘D)"><Icon name="copy" size={17} /> Duplicate</Chip>
            {!shot.freeze && <Chip onClick={p.onFreeze} title="Hold the frame under the playhead for 3 seconds"><Icon name="freeze" size={17} /> Freeze frame</Chip>}
            <Chip onClick={p.onCopyFx} title="Keep this shot's speed, turn, crop, colour, effect and sound settings (⌥⌘C)"><Icon name="adjust" size={17} /> Copy settings</Chip>
            <Chip onClick={() => p.onPasteFx?.()} disabled={!p.onPasteFx} title="Give this shot the settings you copied (⌥⌘V)"><Icon name="paste" size={17} /> Paste settings</Chip>
            <SaveChip what="settings" ready={!p.saveWhy.shot} onClick={() => p.onSave('shot', p.saveWhy.shot)} />
            <Chip danger onClick={p.onDelete}><Icon name="trash" size={17} /> Delete</Chip>
            {!!(shot.rotate || shot.fill || shot.mirror) && <Chip onClick={() => p.onFix({ rotate: 0, fill: false, mirror: false }, `You put shot ${shot.n} back as filmed`)}>Back to as filmed</Chip>}
          </div>
        </> : it ? (
          <Section title={`Empty space · ${(it.seq_end - it.seq_start).toFixed(1)}s`}>
            <Button variant="primary" onClick={p.onCloseGap}>Close up this empty space</Button>
          </Section>
        ) : <>
          <Section title="Your video">{p.video}</Section>
          <Hint>Click a shot on the timeline to trim it, change its speed, turn it or crop it.</Hint>
        </>)}

        {p.tab === 'captions' && <>
          {p.caption && <CaptionWords key={p.caption.id} o={p.caption} onEdit={p.onCaptionEdit} onDelete={p.onCaptionDelete}
                                      onWatch={p.onCaptionWatch} onDone={p.onCaptionDone} onPlace={p.onCaptionPlace} />}
          {!p.caption && <>
            <Line label="Captions">
              <Segmented options={[['off', 'Off'], ['describe', 'Describe'], ['subtitles', 'Subtitles']]} value={p.captionsMode}
                         onPick={(v) => v !== p.captionsMode && p.onCaptions(v as CaptionsMode)} />
            </Line>
            {p.captionsMode === 'subtitles' && (p.captionsToCheck.length ? (
              <Section title={`Words to check · ${p.captionsToCheck.length}`}>
                <Hint>Heard on this Mac. These words it wasn't sure of: click one to fix it.</Hint>
                <ul className="space-y-1">
                  {p.captionsToCheck.map((o) => (
                    <li key={o.id}>
                      <button type="button" onClick={() => p.onCaptionPick(o.id)}
                              className="block w-full rounded-lg border border-line px-3 py-2 text-left text-[13px] leading-snug text-zinc-200 hover:bg-raised">
                        <span className="text-zinc-400">{mmss(o.start)} · </span>{markUnsure(o.text, o.unsure ?? [])}
                      </button>
                    </li>
                  ))}
                </ul>
              </Section>
            ) : <Hint>Subtitles of what's said, heard on this Mac. Every word was heard clearly.</Hint>)}
            <Button onClick={p.onCaptionAdd}>{st ? `+ Add a caption over ${st.name}` : '+ Add a caption at the playhead'}</Button>
            <label className="inline-flex w-fit cursor-pointer items-center rounded-md border border-line px-3 py-2 text-[14px] text-zinc-100 transition-colors hover:bg-raised"
                   title="Each timed line becomes a caption at its time">
              Add captions from a subtitle file (.srt)
              <input type="file" accept=".srt,.vtt,application/x-subrip,text/vtt" className="hidden"
                     onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) p.onCaptionsFile(f) }} />
            </label>
            {p.hasCaptions && (
              <a href="/api/captions.srt" download title="For YouTube's subtitle upload, or another editor"
                 className="inline-flex w-fit items-center rounded-md border border-line px-3 py-2 text-[14px] text-zinc-100 transition-colors hover:bg-raised">
                Save the captions as a subtitle file (.srt)</a>
            )}
          </>}
          {cap && grouped && (
            <Line label="Change">
              <Segmented options={[...(ownLook ? [] : [['all', 'Every caption'] as [string, string]]),
                                   ...(['main', 'sub'] as LineRole[]).filter((r) => r === 'main' || cap.sub).map((r) => [r, lineLabel(cap, r)] as [string, string])]}
                         value={role ?? 'all'} onPick={(v) => p.onLine(v === 'all' ? null : v as LineRole)} />
            </Line>
          )}
          {cap && role ? <LineLookPanel key={cap.id + role} o={cap} role={role} style={p.style} onLook={(look, label) => p.onLineLook(role, look, label)}
                                           onTitleLook={(look, name) => p.onCaptionEdit({ look, lines: { main: { typeface: null } } }, `The chapter title is in ${name}`)} /> : <>
          {p.captionsMode !== 'off' ? <>
            {save('caption', 'caption look')}
            <Section title={p.caption ? 'Font of every caption' : 'Font'}>
              <CaptionFonts value={p.style.typeface ?? null}
                            onPick={(f) => p.onCaptionStyle({ typeface: f?.id ?? null }, f ? `The captions are in ${f.name}` : 'The captions are back to their own font')} />
            </Section>
            <Section title={p.caption ? 'Colour of every caption' : 'Colour'}>
              <CaptionColours value={p.style.text_color ?? null}
                              onPick={(c) => p.onCaptionStyle({ text_color: c }, c ? 'You changed the colour of the captions' : 'The captions are back to their automatic colour')} />
            </Section>
            <CaptionDress style={p.style} onPick={p.onCaptionStyle} />
            <Section title="Word art"><CaptionStyles style={p.style} thumb={p.captionThumb} onPick={p.onCaptionStyle} /></Section>
            <Section title={p.caption ? 'Animation of every caption' : 'Animation'}>
              {save('animation', 'animation')}
              <CaptionAnimations style={p.style} thumb={p.captionThumb} sample={p.captionSample} onPick={p.onCaptionStyle} />
            </Section>
            {!p.caption && <Hint>One style for every caption. Click a caption on the picture or the timeline to change its words.</Hint>}
          </> : <Hint>Describe puts the time and place of each moment on the video. Subtitles put what's said, heard on this Mac.</Hint>}
          </>}
        </>}

        {p.tab === 'effects' && <>
          {!p.joinPicked && (st ? (
            <Section title={`Effect on ${st.name}`}>
              {stSaid}
              <Hint>On these seconds only. VibeCut cuts at both ends for you.</Hint>
              <EffectTiles n={null} effect={null} amount={1} thumb={p.itemThumb ?? p.allEffect.thumb}
                           onPick={(patch) => st.onEffect(patch, patch.effect === null ? `You took the effect off ${st.name}`
                             : patch.effect ? `You put ${effectName(patch.effect)} on ${st.name}` : `You changed the effect's strength on ${st.name}`)}
                           onAll={() => {}} />
            </Section>
          ) : shot ? (
            <Section title={`Effect on shot ${shot.n}`}>
              {save('effect', 'effect')}
              <EffectTiles n={shot.n} effect={shot.effect ?? null} amount={shot.effect_amount ?? 1} thumb={p.itemThumb}
                           onPick={(patch, label) => p.onEffect(patch, false, label)}
                           onAll={() => p.onEffect({ effect: shot.effect ?? null, effect_amount: shot.effect_amount ?? 1 }, true,
                             shot.effect ? `Every shot now has ${effectName(shot.effect)}` : 'You took the effects off every shot')} />
            </Section>
          ) : (
            <Section title="Effect on every shot">
              <Hint>Or click a shot on the timeline to give just that shot an effect.</Hint>
              {save('effect', 'effect')}
              <EffectTiles n={null} effect={p.allEffect.effect} amount={p.allEffect.amount} thumb={p.allEffect.thumb}
                           onPick={(patch, label) => p.onEffect(patch, true, label)} onAll={() => {}} />
            </Section>
          ))}
          {p.join ? (
            <Section title={p.joinPicked ? `The cut from shot ${p.join.before} to shot ${p.join.after}` : 'Transition at every cut'}>
              {!p.joinPicked && <Hint>Or click the dot between two shots on the timeline to change just that cut.</Hint>}
              {save('transition', 'transition')}
              <Transitions {...p.join} before={p.joinPicked ? p.join.before : null} after={p.joinPicked ? p.join.after : null} onPick={p.onJoin} />
            </Section>
          ) : <Hint>Transitions go between two shots. Your edit has no cuts yet.</Hint>}
        </>}

        {p.tab === 'audio' && (p.strip?.voice ? (
          <Section title="Your voice">
            <Hint>Recorded over your video. The music goes quieter while you talk. Drag the strip on the timeline to move it, or drag an end to trim it.</Hint>
            <SoundLines gain={p.strip.gain} mute={p.strip.mute} fadeIn={p.strip.fade_in ?? 0} fadeOut={p.strip.fade_out ?? 0}
                        onFix={(x, what) => p.onStrip(x, `You ${what} on your voice`)} />
            <div className="flex flex-wrap gap-2 pt-1">
              <Chip onClick={p.onStripSplit}><Icon name="split" size={17} /> Split at the playhead</Chip>
              <Chip danger onClick={p.onStripDelete}><Icon name="trash" size={17} /> Delete this recording</Chip>
            </div>
          </Section>
        ) : p.strip ? (
          <Section title={p.strip.name ?? `Sound of shot ${p.strip.n ?? ''}`}>
            <Hint>{p.strip.role === 'voice'
              ? 'Your recording, as it is, on its own strip under the picture; the music sits under it. Drag the strip on the timeline to move it, or drag an end to trim it.'
              : 'It sits on its own strip under the picture. Drag the strip on the timeline to move it, or drag an end to trim it.'}</Hint>
            <SoundLines gain={p.strip.gain} mute={p.strip.mute} fadeIn={p.strip.fade_in ?? 0} fadeOut={p.strip.fade_out ?? 0}
                        onFix={(x, what) => p.onStrip(x, `You ${what} on ${p.strip!.name ? p.strip!.name.toLowerCase() : `the sound of shot ${p.strip!.n ?? ''}`}`)} />
            <div className="flex flex-wrap gap-2 pt-1">
              <Chip onClick={p.onStripSplit}><Icon name="split" size={17} /> Split at the playhead</Chip>
              <Chip danger onClick={p.onStripDelete}><Icon name="trash" size={17} /> {p.strip.role === 'voice' ? 'Take the voiceover off' : 'Delete this sound'}</Chip>
            </div>
          </Section>
        ) : shot ? (
          <Section title={`Sound of shot ${shot.n}`}>
            {p.extracted
              ? <Hint>This shot's sound is on its own strip under the picture. Click the strip to change it.</Hint>
              : <>
                <SoundLines gain={shot.gain ?? 1} mute={!!shot.mute} fadeIn={shot.fade_in ?? 0} fadeOut={shot.fade_out ?? 0}
                            onFix={(x, what) => p.onFix(x, `You ${what} on shot ${shot.n}`)} />
                <div className="pt-1"><Chip onClick={p.onExtract}>Take the sound off</Chip></div>
              </>}
          </Section>
        ) : <>
          <Section title="Music">{p.music}{!p.saveWhy.song && save('song', 'song')}<Hint>Click a shot on the timeline to change its own sound.</Hint></Section>
          {p.voiceover && <Section title="Voiceover">{p.voiceover}</Section>}
        </>)}

        {p.tab === 'graphics' && p.graphics}

        {p.tab === 'adjust' && st && (
          <Section title={`Colour of ${st.name}`}>
            {stSaid}
            <Hint>On these seconds only. VibeCut cuts at both ends for you.</Hint>
            <ToneSliders key={st.name} tone={{ brightness: 0, contrast: 0, saturation: 0 }} onLive={() => {}}
                         onCommit={(f, v, name) => st.onTone({ [f]: v },
                           `${name} of ${st.name} ${v ? `${v > 0 ? '+' : '−'}${Math.round(Math.abs(v) * 100)}` : 'back to as filmed'}`)} />
            <div className="flex flex-wrap gap-2 pt-1">
              <Chip onClick={() => st.onTone({ brightness: 0, contrast: 0, saturation: 0 }, `The colour of ${st.name} is back to as filmed`)}>Back to as filmed</Chip>
            </div>
          </Section>
        )}
        {p.tab === 'adjust' && !st && (
          <Section title={shot ? `Colour of shot ${shot.n}` : 'Colour of every shot'}>
            {!shot && p.tone.mixed && <Hint>Your shots have their own colour. A slider here sets it on every shot.</Hint>}
            <ToneSliders key={shot?.key ?? 'all'} tone={p.tone.values}
                         onLive={(patch) => p.onToneLive(patch, !shot)}
                         onCommit={(f, v, name) => p.onTone({ [f]: v }, !shot,
                           `${shot ? `Shot ${shot.n}'s` : 'Every shot’s'} ${name.toLowerCase()} ${v ? `${v > 0 ? '+' : '−'}${Math.round(Math.abs(v) * 100)}` : 'back to as filmed'}`)} />
            <div className="flex flex-wrap gap-2 pt-1">
              {shot && <Chip onClick={() => p.onTone(p.tone.values, true, `Every shot now has shot ${shot.n}'s colour`)}>Use for every shot</Chip>}
              {(p.tone.mixed && !shot ? true : Object.values(p.tone.values).some((x) => x)) &&
                <Chip onClick={() => p.onTone({ brightness: 0, contrast: 0, saturation: 0 }, !shot,
                  shot ? `Shot ${shot.n}'s colour is back to as filmed` : 'Every shot’s colour is back to as filmed')}>Back to as filmed</Chip>}
            </div>
          </Section>
        )}
        {p.tab === 'adjust' && p.mood && <Section title="Mood, part by part">{p.mood}</Section>}
        {p.tab === 'adjust' && p.match && <Section title="Match my clips">{p.match}</Section>}
        {p.tab === 'adjust' && !!p.looks?.all.length && (
          <Section title="Look">
            <div className="flex flex-col gap-2">
              {p.looks.all.map((l) => (
                <button key={l.id} type="button" onClick={() => l.id !== p.looks!.id && p.onLook(l.id, l.name)}
                        className={cx('flex items-center gap-3 rounded-xl border px-3 py-2.5 text-left',
                          l.id === p.looks!.id ? 'border-accent bg-accent/8' : 'border-line hover:bg-raised')}>
                  <span className="flex shrink-0 overflow-hidden rounded-md ring-1 ring-zinc-800">
                    {l.palette.slice(0, 4).map((c) => <span key={c} className="h-8 w-3" style={{ background: c }} />)}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className={cx('block text-[14px]', l.id === p.looks!.id ? 'text-accent' : 'text-zinc-100')}>{l.name}</span>
                    <span className="block truncate text-[13px] text-zinc-300">{l.line}</span>
                  </span>
                  {l.id === p.looks!.id && <Icon name="check" className="shrink-0 text-accent" />}
                </button>
              ))}
            </div>
            <Hint>The look sets the colour, the captions' type and how cuts move. Colour shows in the export.</Hint>
          </Section>
        )}
      </div>
    </aside>
  )
}

// The clicked caption's own words. One undoable turn when the box is left
// or Enter is pressed; Escape puts the words back.
function CaptionWords({ o, onEdit, onDelete, onWatch, onDone, onPlace }: {
  o: Overlay
  onEdit: (patch: { text?: string; sub?: string; look?: HeadingLook; unsure?: string[] }, label: string) => void
  onDelete: () => void; onWatch: () => void; onDone: () => void
  onPlace: (place: OverlayPlace | null, label: string) => void
}) {
  // where it sits now: dragged by hand, else its usual spot (the drawing
  // still pulls it inside the safe area)
  const here: OverlayPlace = o.place ?? { x: 0.5, y: o.pos.startsWith('top') ? 0.2 : o.pos === 'center' ? 0.5 : 0.8, scale: 1 }
  const row = here.y < 0.35 ? 'top' : here.y > 0.65 ? 'bottom' : 'middle'
  const name = KIND_META[o.kind].label
  // one box, the lines as they read on the picture (captionWords.ts)
  const shown = wordsOf(o)
  const commit = (v: string) => {
    const patch = wordsPatch(o, v)
    if (patch) onEdit(patch, `You changed the words of the ${name.toLowerCase()}`)
  }
  return (
    <Section title={`This ${name.toLowerCase()} · ${mmss(o.start)}`}>
      {typable(o) && <WordsBox key={o.id + shown} value={shown} lines={multiline(o)} onCommit={commit} />}
      {!!o.unsure?.length && (
        // a subtitle the recogniser doubted: the creator knows what they said
        <div className="space-y-2">
          <p className="text-[13px] leading-snug text-zinc-300">
            Not sure it heard {o.unsure.length === 1 ? 'this' : 'these'} right: {o.unsure.map((w, i) => (
              <span key={w}>{i > 0 && ', '}<b className="font-medium text-amber-300">{w}</b></span>))}
          </p>
          <Chip onClick={() => onEdit({ unsure: [] }, 'You checked the words of the subtitle')}><Icon name="check" size={17} /> Sounds right</Chip>
        </div>
      )}
      <div className="flex flex-wrap gap-2 pt-1">
        <Chip onClick={onWatch}><Icon name="play" size={17} /> See it play</Chip>
        <Chip danger onClick={onDelete}><Icon name="trash" size={17} /> Delete</Chip>
        <Chip onClick={onDone}>Done</Chip>
      </div>
      <Line label="Place">
        <Segmented options={[['top', 'Top'], ['middle', 'Middle'], ['bottom', 'Bottom']]} value={row}
                   onPick={(v) => v !== row && onPlace({ x: 0.5, y: v === 'top' ? 0.2 : v === 'middle' ? 0.5 : 0.8, scale: here.scale },
                     `You moved the ${name.toLowerCase()} to the ${v}`)} />
      </Line>
      <Slider label="Size" value={Math.round(here.scale * 100)} min={40} max={300} step={10} unit="%"
              onCommit={(v) => onPlace({ ...here, scale: v / 100 }, `You made the ${name.toLowerCase()} ${v > here.scale * 100 ? 'bigger' : 'smaller'}`)} />
      <Hint>On the picture, drag it anywhere, drag a corner to size it, or click it again to type its words there.</Hint>
      {o.place && <Chip onClick={() => onPlace(null, `You put the ${name.toLowerCase()} back in its usual place`)}>Put it back in its usual place</Chip>}
    </Section>
  )
}

// A subtitle's words with the doubted ones marked, for the list in the tab.
function markUnsure(text: string, unsure: string[]): ReactNode {
  if (!unsure.length) return text
  const parts = text.split(new RegExp(`(${unsure.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`))
  return parts.map((x, i) => unsure.includes(x) ? <b key={i} className="font-medium text-amber-300">{x}</b> : <span key={i}>{x}</span>)
}

// A chapter title's designs: Plain (set like every other word) and four
// decorative ones, only ever picked here, shown first in its Font grid (sarah,
// 2026-11-12: "what is the difference between font and title look just merge
// them together"). A design is a font with its own size, case and spacing; a
// plain font picked after it keeps the design's case and spacing.
const TITLE_DESIGNS: [HeadingLook, string][] = [['plain', 'Plain'], ['spaced', 'Spaced caps'], ['script', 'Script'], ['serif', 'Serif'], ['bold', 'Bold caps']]
const titleTiles = (): FontTile[] => TITLE_DESIGNS.map(([id, name]) => {
  if (id === 'plain') { const f = fontById(QUIET_FACE)!; return { id, name, style: { fontFamily: f.family, fontWeight: f.weight, fontSize: 17 } } }
  const h = HEADINGS[id]
  return { id, name, style: { fontFamily: h.family, fontWeight: h.weight, textTransform: h.case === 'upper' ? 'uppercase' : 'none',
    letterSpacing: h.track ? `${Math.min(h.track, 0.2)}em` : undefined, fontSize: h.case === 'upper' ? 15 : 19 } }
})

// The captions' colour. Automatic reads the footage behind each caption and
// picks what stands out; a picked colour is kept, with an edge or glow so it
// still reads. One undoable turn per pick.
const TEXT_COLOURS: [string, string][] = [['#ffffff', 'White'], ['#fff3d6', 'Cream'], ['#ffd84d', 'Yellow'], ['#ff9eb5', 'Pink'],
  ['#7fd0ff', 'Sky blue'], ['#8fe3b0', 'Mint'], ['#ff7a59', 'Coral'], ['#141414', 'Black']]
// outlines, shadows and backgrounds: true black first, the way editors offer them
const EDGE_COLOURS: [string, string][] = [['#000000', 'Black'], ['#ffffff', 'White'], ['#ffd84d', 'Yellow'], ['#ff9eb5', 'Pink'],
  ['#ff4d6d', 'Red'], ['#7fd0ff', 'Sky blue'], ['#8fe3b0', 'Mint'], ['#7b5cff', 'Purple']]

export type CaptionStylePatch = Partial<Pick<OverlayStyle, 'template' | 'enter' | 'text_color' | 'typeface' | 'outline' | 'shadow' | 'backdrop' | 'thick'>>

// Outline, shadow, background box and letter weight as plain controls, the
// way CapCut's text panel has them (sarah, 2026-10-18: "for the normal
// adjustments you dont have to have a video background"). Each starts from
// what the captions have now; a slider is one undoable turn when let go.
function CaptionDress({ style, onPick }: { style: OverlayStyle; onPick: (patch: CaptionStylePatch, label: string) => void }) {
  const d = dressOf(style)
  const pc = (x: number) => Math.round(x * 100)
  const onOff = (on: boolean, flip: (on: boolean) => void) => (
    <Segmented options={[['off', 'Off'], ['on', 'On']]} value={on ? 'on' : 'off'} onPick={(v) => (v === 'on') !== on && flip(v === 'on')} />
  )
  const ol = d.outline, sh = d.shadow, bd = d.backdrop
  return <>
    <Section title="Outline">
      {onOff(ol.width > 0, (on) => onPick({ outline: { ...ol, width: on ? 0.12 : 0 } }, on ? 'The captions have an outline' : 'The captions have no outline'))}
      {ol.width > 0 && <>
        <CaptionColours auto={false} value={ol.color} onPick={(c) => c && onPick({ outline: { ...ol, color: c } }, 'You changed the outline colour')} />
        <Slider label="Thickness" value={pc(ol.width)} min={1} max={40} step={1} unit=""
                onCommit={(x) => onPick({ outline: { ...ol, width: x / 100 } }, 'You changed how thick the outline is')} />
      </>}
    </Section>
    <Section title="Shadow">
      {onOff(sh.opacity > 0, (on) => onPick({ shadow: { ...sh, opacity: on ? 0.7 : 0 } }, on ? 'The captions have a shadow' : 'The captions have no shadow'))}
      {sh.opacity > 0 && <>
        <CaptionColours auto={false} value={sh.color} onPick={(c) => c && onPick({ shadow: { ...sh, color: c } }, 'You changed the shadow colour')} />
        <Slider label="Strength" value={pc(sh.opacity)} min={10} max={100} step={5} unit="%"
                onCommit={(x) => onPick({ shadow: { ...sh, opacity: x / 100 } }, 'You changed how strong the shadow is')} />
        <Slider label="Softness" value={pc(sh.blur)} min={0} max={150} step={5} unit=""
                onCommit={(x) => onPick({ shadow: { ...sh, blur: x / 100 } }, 'You changed how soft the shadow is')} />
        <Slider label="Distance" value={pc(sh.dist)} min={0} max={40} step={1} unit=""
                onCommit={(x) => onPick({ shadow: { ...sh, dist: x / 100 } }, 'You moved the shadow')} />
      </>}
    </Section>
    <Section title="Background">
      {onOff(bd.opacity > 0, (on) => onPick({ backdrop: { ...bd, opacity: on ? 0.85 : 0 } }, on ? 'The captions sit on a background' : 'The captions have no background'))}
      {bd.opacity > 0 && <>
        <CaptionColours auto={false} value={bd.color} onPick={(c) => c && onPick({ backdrop: { ...bd, color: c } }, 'You changed the background colour')} />
        <Slider label="Opacity" value={pc(bd.opacity)} min={10} max={100} step={5} unit="%"
                onCommit={(x) => onPick({ backdrop: { ...bd, opacity: x / 100 } }, 'You changed how see-through the background is')} />
        <Slider label="Roundness" value={pc(bd.round)} min={0} max={50} step={1} unit=""
                onCommit={(x) => onPick({ backdrop: { ...bd, round: x / 100 } }, 'You changed how round the background is')} />
      </>}
    </Section>
    <Section title="Boldness">
      <Slider label="Letters" value={pc(d.thick)} min={0} max={15} step={1} unit=""
              onCommit={(x) => onPick({ thick: x / 100 }, x ? 'You made the letters bolder' : 'The letters are back to their usual weight')} />
    </Section>
    {isDressed(style) && <div><Chip onClick={() => onPick({ outline: null, shadow: null, backdrop: null, thick: null }, 'Outline, shadow and background are back to the style\'s own')}>
      Back to the style's own outline, shadow and background</Chip></div>}
  </>
}

// Each font shown in its own letters on a dark tile, the way it will sit on
// the footage; one tap sets it for every caption (one font per video).
type FontTile = { id: string; name: string; style: CSSProperties }
function CaptionFonts({ value, onPick, designs, design, onDesign }: {
  value: string | null; onPick: (f: CaptionFont | null) => void
  designs?: FontTile[]; design?: string; onDesign?: (t: FontTile) => void
}) {
  const tile = (on: boolean) => cx('flex h-14 min-w-0 items-center justify-center rounded-lg border px-2 text-center',
    on ? 'border-accent ring-2 ring-accent ring-offset-2 ring-offset-panel' : 'border-black/15 hover:brightness-125')
  const [library, setLibrary] = useState(false)
  // fonts from the library: the one in use, then the last few picked
  const mine = recentFonts()
  const lib = [...(isLibrary(value) && !mine.some((f) => f.id === value)
    ? [{ id: value!, family: fontById(value)!.name, category: 'sans-serif' }] : []), ...mine]
  return (
    <div>
    <div className="grid grid-cols-2 gap-2.5">
      {designs ? designs.map((t) => {
        const on = !value && design === t.id
        return (
          <button key={t.id} type="button" title={t.name} aria-label={t.name} aria-pressed={on}
                  onClick={() => !on && onDesign?.(t)} className={tile(on)} style={{ background: '#1d1d22' }}>
            <span className="truncate leading-[1.1] text-white" style={t.style}>{t.name}</span>
          </button>
        )
      }) : (
      <button type="button" aria-pressed={!value} onClick={() => value && onPick(null)}
              className={cx('flex h-14 items-center justify-center rounded-lg border px-2 text-[14px]',
                !value ? 'border-accent bg-frost text-accent-ink' : 'border-line bg-panel text-zinc-100 hover:bg-raised')}>Default</button>)}
      {CAPTION_FONTS.map((f) => (
        <button key={f.id} type="button" title={f.name} aria-label={f.name} aria-pressed={value === f.id}
                onClick={() => value !== f.id && onPick(f)} className={tile(value === f.id)} style={{ background: '#1d1d22' }}>
          <span className="leading-[1.1] text-white"
                style={{ fontFamily: f.family, fontWeight: f.weight, fontSize: Math.round((f.name.length > 12 ? 16 : 19) * f.size) }}>{f.name}</span>
        </button>
      ))}
      {lib.map((f) => <LibTile key={f.id} f={f} on={value === f.id} onPick={() => value !== f.id && onPick(asCaptionFont(f))} />)}
    </div>
    {library
      ? <FontLibrary value={value} onPick={(f) => value !== f.id && onPick(f)} onClose={() => setLibrary(false)} />
      : <button type="button" onClick={() => setLibrary(true)}
                className="mt-2.5 w-full rounded-lg border border-dashed border-line py-2 text-[13px] text-zinc-300 hover:bg-raised">
          More fonts — the whole Google Fonts library
        </button>}
    </div>
  )
}

function CaptionColours({ value, onPick, auto = true }: { value: string | null; onPick: (c: string | null) => void; auto?: boolean }) {
  const COLOURS = auto ? TEXT_COLOURS : EDGE_COLOURS
  const [own, setOwn] = useState(value ?? '#ffffff')
  // the picker's native change fires once, when it closes; React's onChange fires on every drag
  const ref = useRef<HTMLInputElement>(null)
  const pick = useRef(onPick)
  pick.current = onPick
  useEffect(() => {
    const el = ref.current
    const done = () => el && el.value !== value && pick.current(el.value)
    el?.addEventListener('change', done)
    return () => el?.removeEventListener('change', done)
  }, [value])
  const custom = !!value && !COLOURS.some(([c]) => c === value)
  return (
    <div className="flex flex-wrap items-center gap-2.5">
      {auto && <button type="button" aria-pressed={!value} onClick={() => value && onPick(null)}
              className={cx('rounded-lg border px-3 py-1.5 text-[13px]',
                !value ? 'border-accent bg-frost text-accent-ink' : 'border-line bg-panel text-zinc-100 hover:bg-raised')}>Automatic</button>}
      {COLOURS.map(([c, name]) => (
        <button key={c} type="button" title={name} aria-label={name} aria-pressed={value === c} onClick={() => value !== c && onPick(c)}
                className={cx('size-9 shrink-0 rounded-full border border-black/15', value === c && 'ring-2 ring-accent ring-offset-2 ring-offset-panel')}
                style={{ background: c }} />
      ))}
      <label title="Any colour" className={cx('relative inline-flex cursor-pointer items-center gap-2 rounded-lg border px-3 py-1.5 text-[13px]',
        custom ? 'border-accent text-accent' : 'border-line bg-panel text-zinc-100 hover:bg-raised')}>
        <span className="size-5 rounded-full border border-black/15" style={{ background: custom ? value! : 'conic-gradient(#ff6b6b, #ffd84d, #8fe3b0, #7fd0ff, #c49bff, #ff6b6b)' }} />
        Other…
        <input ref={ref} type="color" value={custom ? value! : own} onChange={(e) => setOwn(e.target.value)}
               className="absolute inset-0 cursor-pointer opacity-0" />
      </label>
    </div>
  )
}

function WordsBox({ value, lines, onCommit }: { value: string; lines: boolean; onCommit: (v: string) => void }) {
  const [v, setV] = useState(value)   // keyed on value by the caller: a new value remounts
  return (
    <textarea value={v} maxLength={200} aria-label="Words" rows={Math.max(2, v.split('\n').length)} onChange={(e) => setV(e.target.value)}
              onBlur={() => v !== value && onCommit(v)}
              onKeyDown={(e) => {
                e.stopPropagation()   // typing must not split shots or play the video
                // Enter starts a new line where there can be one, like any text box; leaving the box saves
                if (e.key === 'Enter' && (!lines || e.metaKey || e.ctrlKey)) { e.preventDefault(); (e.target as HTMLTextAreaElement).blur() }
                if (e.key === 'Escape') { setV(value); setTimeout(() => (e.target as HTMLTextAreaElement).blur()) }
              }}
              className="block w-full resize-none rounded-lg border border-line bg-panel px-3 py-2 text-[14px] leading-snug text-zinc-100 outline-none focus:border-accent" />
  )
}

const mmss = (t: number) => {
  const m = Math.floor(t / 60)
  return `${String(m).padStart(2, '0')}:${(t - m * 60).toFixed(1).padStart(4, '0')}`
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="space-y-3">
      {title && <h3 className="text-[13px] font-semibold text-zinc-100">{title}</h3>}
      {children}
    </section>
  )
}

function Hint({ children }: { children: ReactNode }) {
  return <p className="text-[13px] leading-snug text-zinc-400">{children}</p>
}

function Line({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex items-center gap-3">
      <span className="w-20 shrink-0 text-[13px] text-zinc-300">{label}</span>
      <div className="flex min-w-0 flex-1 items-center gap-2">{children}</div>
    </div>
  )
}

function Value({ children }: { children: ReactNode }) {
  return <span className="min-w-[3.25rem] shrink-0 rounded-md border border-line bg-panel px-2 py-1 text-right text-[12.5px] tabular-nums text-zinc-100">{children}</span>
}

function Segmented({ options, value, onPick }: { options: [string, string][]; value: string; onPick: (v: string) => void }) {
  return (
    <div className="flex flex-1 rounded-md bg-raised p-0.5">
      {options.map(([id, name]) => (
        <button key={id} type="button" aria-pressed={value === id} onClick={() => onPick(id)}
                className={cx('h-7 flex-1 rounded-[5px] px-2 text-[13px] transition-colors',
                  value === id ? 'bg-panel font-medium text-zinc-100 shadow-sm shadow-black/10' : 'text-zinc-400 hover:text-zinc-100')}>{name}</button>
      ))}
    </div>
  )
}

function IconChip({ icon, label, onClick }: { icon: IconName; label: string; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} title={label} aria-label={label}
            className="grid size-8 shrink-0 place-items-center rounded-md border border-line bg-panel text-zinc-200 hover:bg-raised">
      <Icon name={icon} size={16} />
    </button>
  )
}

/** A labelled slider with its value beside it; one turn when let go. */
/** Where the shot's picture sits in the frame (board transform; CapCut's
 *  Transform): size, left / right, up / down and a free angle, each one turn
 *  when let go, and back to as filmed. */
function PlaceLines({ shot, onFix }: { shot: SeqItem; onFix: (x: Record<string, unknown>, label: string) => void }) {
  const t = shot.transform ?? {}
  const set = (k: 'x' | 'y' | 'scale' | 'angle', v: number, label: string) => onFix({ transform: { ...t, [k]: v } }, label)
  return <>
    <Slider label="Size" value={Math.round((t.scale ?? 1) * 100)} min={10} max={400} step={5} unit="%"
            onCommit={(v) => set('scale', v / 100, `Shot ${shot.n} at ${v}% of its size`)} />
    <Slider label="Left / right" value={Math.round((t.x ?? 0) * 100)} min={-100} max={100} step={1} unit=""
            show={(v) => (v ? `${Math.abs(v)}% ${v > 0 ? 'right' : 'left'}` : 'Middle')}
            onCommit={(v) => set('x', v / 100, `You moved shot ${shot.n}'s picture ${v ? `${Math.abs(v)}% ${v > 0 ? 'right' : 'left'}` : 'back to the middle'}`)} />
    <Slider label="Up / down" value={Math.round((t.y ?? 0) * 100)} min={-100} max={100} step={1} unit=""
            show={(v) => (v ? `${Math.abs(v)}% ${v > 0 ? 'down' : 'up'}` : 'Middle')}
            onCommit={(v) => set('y', v / 100, `You moved shot ${shot.n}'s picture ${v ? `${Math.abs(v)}% ${v > 0 ? 'down' : 'up'}` : 'back to the middle'}`)} />
    <Slider label="Angle" value={Math.round(t.angle ?? 0)} min={-180} max={180} step={1} unit="°"
            onCommit={(v) => set('angle', v, `You turned shot ${shot.n}'s picture to ${v}°`)} />
    {shot.transform && (
      <div><Chip onClick={() => onFix({ transform: null }, `Shot ${shot.n}'s picture is back in the middle, at its own size`)}>Back to as filmed</Chip></div>
    )}
  </>
}

export function Slider({ label, value, min, max, step, unit, disabled, show, onCommit }: {
  label: string; value: number; min: number; max: number; step: number; unit: string; disabled?: boolean
  /** how the value reads beside it, when not the number and its unit */
  show?: (v: number) => string
  onCommit: (v: number) => void
}) {
  const [drag, setDrag] = useState<number | null>(null)
  const v = drag ?? value
  const commit = () => {
    setDrag(null)
    const r = Math.round(v / step) * step
    const x = Math.round(r * 100) / 100
    if (Math.abs(x - value) > 1e-6) onCommit(x)
  }
  return (
    <label className={cx('flex items-center gap-3', disabled && 'opacity-40')}>
      <span className="w-20 shrink-0 text-[13px] text-zinc-300">{label}</span>
      <input type="range" min={min} max={max} step={step} value={v} disabled={disabled} className="min-w-0 flex-1 accent-[#35638b]"
             onChange={(e) => setDrag(Number(e.target.value))} onPointerUp={commit} onKeyUp={commit} />
      <Value>{show ? show(Math.round(v * 100) / 100) : `${Math.round(v * 100) / 100}${unit}`}</Value>
    </label>
  )
}

// Brightness, Contrast, Saturation: -100..100 around the shot as filmed, the
// picture following the hand while the slider is held, one turn when let go.
function ToneSliders({ tone, onLive, onCommit }: {
  tone: Required<Tone>
  onLive: (patch: Tone | null) => void
  onCommit: (f: keyof Tone, v: number, name: string) => void
}) {
  const [drag, setDrag] = useState<{ f: keyof Tone; v: number } | null>(null)
  return (
    <div className="space-y-3">
      {TONES.map(([f, name]) => {
        const v = drag?.f === f ? drag.v : Math.round(tone[f] * 100)
        const commit = () => {
          if (drag?.f !== f) return
          setDrag(null)
          if (Math.abs(drag.v / 100 - tone[f]) > 1e-6) onCommit(f, drag.v / 100, name)
          else onLive(null)
        }
        return (
          <label key={f} className="flex items-center gap-3">
            <span className="w-20 shrink-0 text-[13px] text-zinc-300">{name}</span>
            <input type="range" min={-100} max={100} step={1} value={v} className="min-w-0 flex-1 accent-[#35638b]"
                   onChange={(e) => { const x = Number(e.target.value); setDrag({ f, v: x }); onLive({ [f]: x / 100 }) }}
                   onPointerUp={commit} onKeyUp={commit} />
            <Value>{v > 0 ? `+${v}` : v < 0 ? `−${-v}` : '0'}</Value>
          </label>
        )
      })}
    </div>
  )
}

// Speed on a doubling scale: the middle of the slider is 1×, each quarter
// of the way doubles or halves it.
function SpeedLine({ speed, onFix }: { speed: number; onFix: (x: number) => void }) {
  const [drag, setDrag] = useState<number | null>(null)
  const v = drag ?? Math.log2(speed)
  const shown = Math.round(2 ** v * 100) / 100
  const commit = () => { setDrag(null); if (Math.abs(shown - speed) > 1e-3) onFix(shown) }
  return (
    <div className="space-y-2">
      <label className="flex items-center gap-3">
        <span className="w-20 shrink-0 text-[13px] text-zinc-300">Speed</span>
        <input type="range" min={-2} max={2} step={0.05} value={v} className="min-w-0 flex-1 accent-[#35638b]"
               onChange={(e) => setDrag(Number(e.target.value))} onPointerUp={commit} onKeyUp={commit} />
        <Value>{shown}×</Value>
      </label>
      <div className="flex flex-wrap gap-1 pl-[5.75rem]">
        {[0.5, 1, 2, 4].map((x) => <Chip key={x} on={Math.abs(speed - x) < 1e-3} onClick={() => onFix(x)}>{x}×</Chip>)}
      </div>
    </div>
  )
}

function SoundLines({ gain, mute, fadeIn, fadeOut, onFix }: {
  gain: number; mute: boolean; fadeIn: number; fadeOut: number
  onFix: (patch: Patch, what: string) => void
}) {
  return (
    <div className="space-y-3">
      <Slider label="Volume" value={Math.round(gain * 100)} min={0} max={200} step={5} unit="%" disabled={mute}
              onCommit={(v) => onFix({ gain: v / 100 }, `set the volume to ${v}%`)} />
      <Slider label="Fade in" value={fadeIn} min={0} max={3} step={0.1} unit=" s"
              onCommit={(v) => onFix({ fade_in: v }, v ? `faded the sound in over ${v}s` : 'took the fade in off')} />
      <Slider label="Fade out" value={fadeOut} min={0} max={3} step={0.1} unit=" s"
              onCommit={(v) => onFix({ fade_out: v }, v ? `faded the sound out over ${v}s` : 'took the fade out off')} />
      <Line label="Mute">
        <Segmented options={[['off', 'Sound on'], ['on', 'Muted']]} value={mute ? 'on' : 'off'}
                   onPick={(x) => (x === 'on') !== mute && onFix({ mute: !mute }, mute ? 'unmuted the sound' : 'muted the sound')} />
      </Line>
    </div>
  )
}

/**
 * The shot as filmed, with the part the edit uses between two handles. Drag
 * a handle to start or end the shot elsewhere: shorter, or longer up to the
 * whole shot as filmed. One turn when let go.
 */
function TrimBar({ item, thumb, onTrim }: { item: SeqItem; thumb: string | null; onTrim: (edge: 'in' | 'out', to: number) => void }) {
  const box = useRef<HTMLDivElement>(null)
  const [drag, setDrag] = useState<{ edge: 'in' | 'out'; to: number } | null>(null)
  const lo = item.src_min ?? item.src_start
  const hi = Math.max(item.src_max ?? item.src_end, lo + 0.01)
  const a = drag?.edge === 'in' ? drag.to : item.src_start
  const b = drag?.edge === 'out' ? drag.to : item.src_end
  const pct = (t: number) => `${((t - lo) / (hi - lo)) * 100}%`
  const at = (clientX: number) => {
    const r = box.current!.getBoundingClientRect()
    return lo + Math.max(0, Math.min(1, (clientX - r.left) / r.width)) * (hi - lo)
  }
  const handle = (edge: 'in' | 'out') => (
    <div role="slider" aria-label={edge === 'in' ? 'Where the shot starts' : 'Where the shot ends'} aria-valuenow={edge === 'in' ? a : b}
         className="absolute inset-y-0 z-10 flex w-4 -translate-x-1/2 cursor-ew-resize touch-none items-center justify-center rounded-md bg-frost"
         style={{ left: pct(edge === 'in' ? a : b) }}
         onPointerDown={(e) => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); setDrag({ edge, to: edge === 'in' ? a : b }) }}
         onPointerMove={(e) => {
           if (drag?.edge !== edge) return
           const t = at(e.clientX)
           setDrag({ edge, to: edge === 'in' ? Math.min(t, item.src_end - 0.2) : Math.max(t, item.src_start + 0.2) })
         }}
         onPointerUp={() => {
           const d = drag
           setDrag(null)
           if (d && Math.abs(d.to - (edge === 'in' ? item.src_start : item.src_end)) > 1 / 30) onTrim(edge, Math.round(d.to * 1000) / 1000)
         }}>
      <span className="h-4 w-0.5 rounded bg-white" />
    </div>
  )
  return (
    <div className="space-y-2">
      <div ref={box} className="relative h-12 rounded-lg bg-black"
           style={thumb ? { backgroundImage: `url(${thumb})`, backgroundSize: 'auto 100%', backgroundRepeat: 'repeat-x' } : undefined}>
        <span className="absolute inset-y-0 left-0 rounded-l-lg bg-ink/70" style={{ width: pct(a) }} />
        <span className="absolute inset-y-0 right-0 rounded-r-lg bg-ink/70" style={{ left: pct(b) }} />
        <span className="absolute inset-y-0 border-y-[3px] border-accent" style={{ left: pct(a), right: `calc(100% - ${pct(b)})` }} />
        {handle('in')}
        {handle('out')}
      </div>
      <div className="flex justify-between">
        <Value>{mmss(a)}</Value>
        <span className="self-center text-[13px] text-zinc-300">{((b - a) / (item.speed ?? 1)).toFixed(1)}s in the video</span>
        <Value>{mmss(b)}</Value>
      </div>
    </div>
  )
}

// "Save to My resources", where the thing was made (CapCut's "Save as preset").
// Always there; with nothing to keep yet it's quieter, and a click says what to do first.
export function SaveChip({ what, ready, onClick }: { what: string; ready: boolean; onClick: () => void }) {
  return (
    <button type="button" onClick={onClick} title={`Keep this ${what} in My resources, to use on any video`}
            className={cx('inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border border-dashed px-3 py-1.5 text-[13px] hover:bg-raised',
              ready ? 'border-accent/60 text-accent' : 'border-line text-zinc-300')}>
      <Icon name="resources" size={17} /> Save {what} to My resources
    </button>
  )
}

export function Chip({ children, onClick, on, danger, disabled, title }: {
  children: ReactNode; onClick: () => void; on?: boolean; danger?: boolean; disabled?: boolean; title?: string
}) {
  return (
    <button type="button" onClick={onClick} disabled={disabled} title={title}
            className={cx('inline-flex h-7 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-md border px-2.5 text-[13px] transition-colors disabled:opacity-40 disabled:pointer-events-none',
              on ? 'border-accent/40 bg-selected font-medium text-accent' : danger ? 'border-rose-300/30 text-rose-300 hover:bg-rose-500/8'
                : 'border-line bg-panel text-zinc-100 hover:bg-raised')}>
      {children}
    </button>
  )
}

// One line of a group, tuned on its own (sarah, 2026-10-20: "make them into a
// group of captions, and we can tune it independently"): the same controls
// as every caption's, for this line only, plus its size. Dragging the line on
// the picture moves it away from the rest of the group.
function LineLookPanel({ o, role, style, onLook, onTitleLook }: {
  o: Overlay; role: LineRole; style: OverlayStyle; onLook: (look: LineLook | null, label: string) => void
  onTitleLook: (look: HeadingLook, name: string) => void
}) {
  const title = o.kind === 'heading' && role === 'main'
  const L: LineLook = o.lines?.[role] ?? {}
  const name = lineName(o, role)
  const Name = name[0].toUpperCase() + name.slice(1)
  // what the sliders start from: this line's own settings over a plain line
  const own: OverlayStyle = { ...style, template: null, text_color: L.text_color ?? null, typeface: L.typeface ?? null,
    outline: L.outline ?? null, shadow: L.shadow ?? null, backdrop: L.backdrop ?? null, thick: L.thick ?? null }
  const say = (label: string) => label.replace(/^The captions/, Name).replace(/the captions'?/g, name)
  const scale = L.scale ?? 1
  return <>
    <Hint>Only {name} changes. The rest stays as it is and moves with it.</Hint>
    <Section title="Font">
      <CaptionFonts value={L.typeface ?? null} onPick={(f) => onLook({ typeface: f?.id ?? null }, f ? `${Name} is in ${f.name}` : `${Name} is back to its own font`)}
                    {...(title ? { designs: titleTiles(), design: o.look ?? HEADING_DEFAULT,
                                   onDesign: (t: FontTile) => onTitleLook(t.id as HeadingLook, t.name) } : {})} />
    </Section>
    <Section title="Colour">
      <CaptionColours value={L.text_color ?? null} onPick={(c) => onLook({ text_color: c }, c ? `You changed the colour of ${name}` : `${Name} is back to its own colour`)} />
    </Section>
    <Slider label="Size" value={Math.round(scale * 100)} min={40} max={300} step={10} unit="%"
            onCommit={(v) => onLook({ scale: v === 100 ? null : v / 100 }, `You made ${name} ${v > scale * 100 ? 'bigger' : 'smaller'}`)} />
    <CaptionDress style={own} onPick={(patch, label) => onLook(patch as LineLook, say(label))} />
    <div className="flex flex-wrap gap-2">
      {!!(L.dx || L.dy) && <Chip onClick={() => onLook({ dx: null, dy: null }, `You put ${name} back in its place`)}>Put it back in its place</Chip>}
      {Object.keys(L).length > 0 && <Chip onClick={() => onLook(null, `${Name} is back to how it was`)}>Back to how it was</Chip>}
    </div>
  </>
}
