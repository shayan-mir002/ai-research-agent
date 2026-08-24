export interface Settings {
  backendUrl: string
  model: string
}

export interface AgentAction {
  tool: string
  args: Record<string, string>
}

export interface Source {
  url: string
  title: string
}

export interface AgentState {
  status: string
  actions: AgentAction[]
  answer: string
  sources: Source[]
  error?: string
}

export interface Message {
  id: string
  role: 'user' | 'agent'
  content: string
  agent?: AgentState
}

export interface Conversation {
  id: string
  title: string
  createdAt: number
  messages: Message[]
}

export type StreamEvent =
  | { type: 'status'; message: string }
  | { type: 'action'; tool: string; args: Record<string, string> }
  | { type: 'sources'; sources: Source[] }
  | { type: 'token'; text: string }
  | { type: 'done'; answer: string; sources?: Source[] }
  | { type: 'error'; message: string }
