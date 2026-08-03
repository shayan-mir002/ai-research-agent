import type { Settings, StreamEvent } from './types'

export async function streamResearch(
  question: string,
  settings: Settings,
  onEvent: (ev: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<void> {
  const base = (settings.backendUrl || '/api').replace(/\/$/, '')
  let res: Response
  try {
    res = await fetch(`${base}/research/stream`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        question,
        model: settings.model || undefined,
        max_steps: 8,
      }),
      signal,
    })
  } catch {
    throw new Error(
      'Cannot reach the backend. Start it with: uvicorn app.api:app --port 8000',
    )
  }
  if (!res.ok) {
    throw new Error(`Request failed (${res.status})`)
  }
  if (!res.body) {
    throw new Error('Backend returned an empty response stream')
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    let idx: number
    while ((idx = buffer.indexOf('\n\n')) >= 0) {
      const block = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      const line = block.split('\n').find((l) => l.startsWith('data: '))
      if (line) {
        try {
          onEvent(JSON.parse(line.slice(6)) as StreamEvent)
        } catch {
          /* ignore malformed frames */
        }
      }
    }
  }
}
