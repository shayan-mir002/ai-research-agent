import type { Conversation } from '../types'

interface Props {
  conversations: Conversation[]
  activeId: string | null
  onSelect: (id: string) => void
  onNew: () => void
  onDelete: (id: string) => void
}

export function Sidebar({ conversations, activeId, onSelect, onNew, onDelete }: Props) {
  return (
    <aside className="sidebar">
      <button className="new-chat" onClick={onNew}>
        <span>+</span> New research
      </button>

      <div className="history">
        {conversations.length === 0 ? (
          <p className="history-empty">No conversations yet</p>
        ) : (
          conversations.map((c) => (
            <div
              key={c.id}
              className={`history-item ${c.id === activeId ? 'active' : ''}`}
              onClick={() => onSelect(c.id)}
            >
              <span className="h-icon">◇</span>
              <span className="h-title">{c.title}</span>
              <button
                className="h-del"
                title="Delete conversation"
                onClick={(e) => {
                  e.stopPropagation()
                  onDelete(c.id)
                }}
              >
                ×
              </button>
            </div>
          ))
        )}
      </div>

      <div className="sidebar-foot">
        <span className="dot" />
        <span>Streaming from your gateway</span>
      </div>
    </aside>
  )
}
