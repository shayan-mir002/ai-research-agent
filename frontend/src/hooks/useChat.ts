import { useCallback, useEffect, useRef, useState } from 'react'
import { streamResearch } from '../api'
import { loadSettings } from '../settings'
import type { AgentAction, AgentState, Conversation, Message, StreamEvent } from '../types'

const CHATS_KEY = 'research-agent-chats'

function uid(): string {
  return crypto.randomUUID()
}

function loadConversations(): Conversation[] {
  try {
    const raw = localStorage.getItem(CHATS_KEY)
    return raw ? (JSON.parse(raw) as Conversation[]) : []
  } catch {
    return []
  }
}

function newAgentState(): AgentState {
  return { status: 'Starting…', actions: [], answer: '', sources: [] }
}

export function useChat() {
  const [conversations, setConversations] = useState<Conversation[]>(loadConversations)
  const [activeId, setActiveId] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)
  const settings = useRef(loadSettings())
  const abortRef = useRef<AbortController | null>(null)
  const rafRef = useRef<number | null>(null)

  useEffect(() => {
    localStorage.setItem(CHATS_KEY, JSON.stringify(conversations.slice(-30)))
  }, [conversations])

  const active = conversations.find((c) => c.id === activeId) ?? null

  const updateMessage = useCallback(
    (convId: string, msgId: string, patch: Partial<Message>) => {
      setConversations((prev) =>
        prev.map((c) =>
          c.id === convId
            ? { ...c, messages: c.messages.map((m) => (m.id === msgId ? { ...m, ...patch } : m)) }
            : c,
        ),
      )
    },
    [],
  )

  const send = useCallback(
    async (text: string) => {
      const trimmed = text.trim()
      if (!trimmed || busy) return

      let convId = activeId
      let conv: Conversation
      if (!convId) {
        conv = { id: uid(), title: trimmed, createdAt: Date.now(), messages: [] }
        setConversations((prev) => [...prev, conv])
        setActiveId(conv.id)
        convId = conv.id
      } else {
        conv = conversations.find((c) => c.id === convId)!
      }

      const userId = uid()
      const agentId = uid()
      const userMsg: Message = { id: userId, role: 'user', content: trimmed }
      const agentMsg: Message = { id: agentId, role: 'agent', content: '', agent: newAgentState() }
      setConversations((prev) =>
        prev.map((c) =>
          c.id === convId ? { ...c, messages: [...c.messages, userMsg, agentMsg] } : c,
        ),
      )

      const acc: AgentState = newAgentState()
      const pushNow = () => updateMessage(convId!, agentId, { agent: { ...acc } })
      // Throttle re-renders to one per animation frame so streaming text always
      // appears progressively, even when many token frames arrive in one chunk
      // (otherwise React 18 batches them into a single end-of-stream render).
      const schedulePush = () => {
        if (rafRef.current !== null) return
        rafRef.current = requestAnimationFrame(() => {
          rafRef.current = null
          pushNow()
        })
      }
      const push = () => {
        if (rafRef.current !== null) {
          cancelAnimationFrame(rafRef.current)
          rafRef.current = null
        }
        pushNow()
      }

      setBusy(true)
      const controller = new AbortController()
      abortRef.current = controller
      try {
        await streamResearch(
          trimmed,
          settings.current,
          (ev: StreamEvent) => {
            switch (ev.type) {
              case 'status':
                acc.status = ev.message
                break
              case 'action': {
                const a: AgentAction = { tool: ev.tool, args: ev.args }
                acc.actions = [...acc.actions, a]
                acc.status = ev.tool === 'fetch_page' ? 'Reading sources…' : 'Searching…'
                break
              }
              case 'token':
                acc.answer += ev.text
                break
              case 'sources':
                acc.sources = ev.sources
                break
              case 'done':
                acc.answer = ev.answer
                acc.sources = ev.sources ?? []
                acc.status = 'Done'
                break
              case 'error':
                acc.error = ev.message
                acc.status = 'error'
                break
            }
            schedulePush()
          },
          controller.signal,
        )
        if (!acc.error && !acc.answer) {
          acc.status = 'Done'
          push()
        } else {
          push()
        }
      } catch (e) {
        if ((e as Error).name === 'AbortError') {
          acc.status = 'Stopped'
          push()
        } else {
          acc.error = e instanceof Error ? e.message : 'Something went wrong'
          acc.status = 'error'
          push()
        }
      } finally {
        setBusy(false)
        abortRef.current = null
      }
    },
    [activeId, busy, conversations, updateMessage],
  )

  const stop = useCallback(() => {
    abortRef.current?.abort()
  }, [])

  const newChat = useCallback(() => {
    setActiveId(null)
  }, [])

  const select = useCallback((id: string) => {
    setActiveId(id)
  }, [])

  const deleteChat = useCallback(
    (id: string) => {
      setConversations((prev) => prev.filter((c) => c.id !== id))
      setActiveId((cur) => (cur === id ? null : cur))
    },
    [],
  )

  return { conversations, activeId, active, busy, send, stop, newChat, select, deleteChat, settings }
}
