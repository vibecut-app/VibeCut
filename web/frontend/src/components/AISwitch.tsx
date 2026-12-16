import type { AIState } from '../api'

// The AI switch (sarah, 2026-10-18: "an ai button that turns on and off,
// when it's on, it calculates how much is spent for that edit before i
// proceed"). Off by default. On, every Make shows what that edit will cost
// first and nothing is spent until she presses Make; AI Edit (the chat)
// answers too, each message showing its cost on Send. No key on this Mac:
// it says so instead of turning on.
export function AISwitch({ ai, onToggle, busy }: { ai: AIState | null; onToggle: (on: boolean) => void; busy?: boolean }) {
  if (!ai) return null
  const on = ai.available && ai.on
  return (
    <button type="button" role="switch" aria-checked={on} disabled={!ai.available || busy}
            onClick={() => onToggle(!on)}
            title={!ai.available ? 'No AI key on this Mac' : on ? `AI plans Make my video and answers AI Edit (${ai.model}); each shows its cost before it goes` : 'Turn on for AI to plan your edit and answer AI Edit; you see the cost first'}
            className={`flex h-8 shrink-0 items-center gap-2 rounded-md px-2 text-[12.5px] transition-colors disabled:opacity-40 ${on ? 'text-zinc-100': 'text-zinc-400 hover:bg-raised hover:text-zinc-100'}`}>
      <span className={`relative h-4 w-7 rounded-full transition-colors ${on ? 'bg-accent' : 'bg-zinc-700'}`} aria-hidden>
        <span className={`absolute top-0.5 size-3 rounded-full bg-white shadow-sm transition-all ${on ? 'left-3.5' : 'left-0.5'}`} />
      </span>
      AI {on ? 'on' : 'off'}
    </button>
  )
}
