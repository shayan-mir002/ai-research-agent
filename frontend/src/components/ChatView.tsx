import { useEffect, useRef } from 'react'
import type { Conversation } from '../types'
import { AgentMessage } from './AgentMessage'
import { Composer } from './Composer'
import { EmptyState } from './EmptyState'

interface Props {
  conversation: Conversation | null
  busy: boolean
  onSend: (text: string) => void
  onSettings: () => void
  onStop: () => void
}

export function ChatView({ conversation, busy, onSend, onSettings, onStop }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null)
  const nearBottomRef = useRef(true)

  // Auto-follow new content, but with instant scrolling: calling smooth
  // scrollIntoView on every streamed frame restarts the animation each time,
  // which reads as stutter. Only follow while the user is already near bottom.
  useEffect(() => {
    const el = scrollRef.current
    if (el && nearBottomRef.current) el.scrollTop = el.scrollHeight
  }, [conversation?.messages])

  const handleScroll = () => {
    const el = scrollRef.current
    if (el) nearBottomRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 140
  }

  return (
    <main className="chat">
      <header className="chat-header">
        <div className="chat-title">
          {conversation ? conversation.title : 'New research'}
        </div>
        <div className="header-actions">
          {busy && (
            <button className="stop-btn" title="Stop this research" onClick={onStop}>
              <span className="stop-square" />
              Stop
            </button>
          )}
          <button className="icon-btn" title="Settings" onClick={onSettings}>
          <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <circle cx="12" cy="12" r="3" />
            <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z" />
            </svg>
          </button>
        </div>
      </header>

      <div className="scroll-area" ref={scrollRef} onScroll={handleScroll}>
        <div className="messages">
          {!conversation || conversation.messages.length === 0 ? (
            <EmptyState onPick={onSend} />
          ) : (
            conversation.messages.map((m) =>
              m.role === 'user' ? (
                <div key={m.id} className="msg user">
                  {m.content}
                </div>
              ) : (
                <AgentMessage key={m.id} agent={m.agent!} />
              ),
            )
          )}
        </div>
      </div>

      <Composer disabled={busy} onSend={onSend} />
    </main>
  )
}
