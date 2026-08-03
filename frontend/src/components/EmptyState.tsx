const SUGGESTIONS = [
  'Why is the sky blue?',
  'What is the current state of AI regulation in the EU?',
  'Compare Apple M5 and Snapdragon X Elite chips',
  'Key findings about microplastics in drinking water',
]

export function EmptyState({ onPick }: { onPick: (q: string) => void }) {
  return (
    <div className="empty">
      <div className="orb" aria-hidden>
        <span>◉</span>
      </div>
      <h1>Research Agent</h1>
      <p>
        Ask anything. The agent searches the live web, reads sources, and writes a
        cited report — no pre-loaded knowledge base.
      </p>
      <div className="chips">
        {SUGGESTIONS.map((s) => (
          <button key={s} className="chip" onClick={() => onPick(s)}>
            {s}
          </button>
        ))}
      </div>
    </div>
  )
}
