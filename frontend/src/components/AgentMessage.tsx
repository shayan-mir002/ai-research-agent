import { useMemo, useState, type ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { AgentState, Source } from '../types'

/** Turn inline [n] markers into links pointing at the cited source URL. */
function linkCitations(md: string, sources: Source[]): string {
  if (!sources.length) return md
  return md.replace(/\[(\d{1,2})\](?!\()/g, (match, n: string) => {
    const s = sources[Number(n) - 1]
    return s ? `[[${n}]](${s.url})` : match
  })
}

/**
 * Streaming performance: re-parsing the whole report on every animation frame
 * gets progressively slower as the text grows (the "hang" while writing).
 * Instead, split the answer at blank lines and parse each completed block
 * exactly once — only the last (still-growing) block is re-parsed per frame.
 * Code fences are tracked so a block is never split mid-fence.
 */
interface BlockEntry {
  key: string
  node: ReactNode
}

const blockCache = new Map<string, BlockEntry>()
let blockSeq = 0

function getCachedBlock(text: string): BlockEntry {
  let entry = blockCache.get(text)
  if (!entry) {
    const key = `blk-${blockSeq++}`
    entry = {
      key,
      node: <ReactMarkdown remarkPlugins={[remarkGfm]}>{text}</ReactMarkdown>,
    }
    blockCache.set(text, entry)
    if (blockCache.size > 600) {
      const oldest = blockCache.keys().next().value
      if (oldest !== undefined) blockCache.delete(oldest)
    }
  }
  return entry
}

function splitStable(answer: string): [string[], string] {
  const parts: string[] = []
  let rest = answer
  let searchFrom = 0
  let fences = 0
  while (true) {
    const idx = rest.indexOf('\n\n', searchFrom)
    if (idx === -1) break
    const seg = rest.slice(0, idx)
    fences += (seg.match(/```/g) ?? []).length
    if (fences % 2 === 0 && seg.trim()) {
      parts.push(seg)
      rest = rest.slice(idx + 2)
      searchFrom = 0
      fences = 0
    } else {
      searchFrom = idx + 2
    }
  }
  return [parts, rest]
}

export function AgentMessage({ agent }: { agent: AgentState }) {
  const [copied, setCopied] = useState(false)
  const stopped = agent.status === 'Stopped'
  const inProgress = agent.status !== 'Done' && !agent.error && !stopped

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(agent.answer)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* ignore */
    }
  }

  const body = useMemo(() => {
    const md = linkCitations(agent.answer, agent.sources)
    const [done, tail] = splitStable(md)
    return (
      <>
        {done.map((t) => {
          const e = getCachedBlock(t)
          return (
            <div key={e.key} className="md-block">
              {e.node}
            </div>
          )
        })}
        {tail.trim() ? (
          <div className="md-block">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{tail}</ReactMarkdown>
          </div>
        ) : null}
      </>
    )
  }, [agent.answer, agent.sources])

  if (agent.error) {
    return (
      <div className="msg agent error">
        <div className="error-box">{agent.error}</div>
      </div>
    )
  }

  return (
    <div className="msg agent">
      <div className="agent-head">
        <span className="agent-avatar">◉</span>
        <span className="agent-name">Research Agent</span>
        {stopped && <span className="status-pill stopped">Stopped</span>}
        {inProgress && (
          <span className="status-pill">
            <span className="pulse" />
            {agent.status}
          </span>
        )}
      </div>

      {inProgress && !agent.answer && <div className="researching">{agent.status}…</div>}

      {agent.answer && (
        <div className="answer-wrap">
          <div className="answer-toolbar">
            <button className="copy-btn" onClick={copy}>
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>
          <div className="answer">{body}</div>
        </div>
      )}
    </div>
  )
}
