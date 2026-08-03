import { useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { AgentState } from '../types'

export function AgentMessage({ agent }: { agent: AgentState }) {
  const [copied, setCopied] = useState(false)
  const inProgress = agent.status !== 'Done' && !agent.error

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(agent.answer)
      setCopied(true)
      setTimeout(() => setCopied(false), 1500)
    } catch {
      /* ignore */
    }
  }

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
          <div className="answer">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>{agent.answer}</ReactMarkdown>
          </div>
        </div>
      )}
    </div>
  )
}
