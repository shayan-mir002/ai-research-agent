import type { Settings } from './types'

const KEY = 'research-agent-settings'

export const DEFAULT_SETTINGS: Settings = {
  backendUrl: '/api',
  model: 'openai/gpt-oss-20b',
}

export const MODEL_OPTIONS = [
  { value: 'openai/gpt-oss-20b', label: 'GPT-OSS 20B (fast)' },
  { value: 'openai/gpt-oss-120b', label: 'GPT-OSS 120B (best)' },
  { value: 'qwen/qwen3.6-27b', label: 'Qwen 3.6 27B' },
  { value: 'groq/compound-mini', label: 'Compound Mini' },
  { value: 'allam-2-7b', label: 'ALLaM 2 7B' },
]

export function loadSettings(): Settings {
  try {
    const raw = localStorage.getItem(KEY)
    return raw ? { ...DEFAULT_SETTINGS, ...(JSON.parse(raw) as Settings) } : DEFAULT_SETTINGS
  } catch {
    return DEFAULT_SETTINGS
  }
}

export function saveSettings(s: Settings) {
  localStorage.setItem(KEY, JSON.stringify(s))
}
