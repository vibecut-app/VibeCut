import type { ProjectMeta } from './types'

// Switching version swaps the whole workspace (App is keyed by the video's id), so what should
// carry across the swap waits here for the version that opens next: the moment of the story
// to land on, whether it was playing, and the two being compared.
export type VersionHandOff = { t?: number; play?: boolean; compare?: { a: string; b: string } | null; note?: string }

const waiting = new Map<string, VersionHandOff>()

export const versionHandOff = {
  set(id: string, h: VersionHandOff): void { waiting.set(id, h) },
  /** what was left for this version, once */
  take(id: string): VersionHandOff | null {
    const h = waiting.get(id) ?? null
    waiting.delete(id)
    return h
  },
}

/** the other frame for "made again in the other frame": upright ↔ wide (a short stays a short's length) */
export function otherFrame(format: string | undefined | null, seconds: number | null | undefined): 'short' | 'tall' | 'wide' {
  if (format === 'wide') return (seconds ?? 0) > 90 ? 'tall' : 'short'
  return 'wide'
}

export const FRAME_WORDS: Record<string, string> = { short: 'vertical', tall: 'vertical', wide: 'wide' }

// A video and its versions are one card at Home (backend versions.py): the main version's
// picture and buttons, the versions inside it, the Original first. The list arrives newest
// first; a family sits where its most recently changed version does.
export function families(list: ProjectMeta[]): { main: ProjectMeta; versions: ProjectMeta[] }[] {
  const by = new Map<string, ProjectMeta[]>()
  for (const p of list) {
    const k = p.family ?? p.id
    by.set(k, [...(by.get(k) ?? []), p])
  }
  return [...by.values()].map((vs) => ({
    main: vs.find((p) => p.main) ?? vs[0],
    versions: [...vs].sort((a, b) => Number(!a.original) - Number(!b.original) || a.created - b.created),
  }))
}
