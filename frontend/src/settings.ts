import type { Settings } from './types'

const KEY = 'research-agent-settings'

export const DEFAULT_SETTINGS: Settings = {
  backendUrl: '/api',
  model: 'meta/llama-3.1-8b-instruct',
}

export const MODEL_OPTIONS = [
  { value: 'meta/llama-3.1-8b-instruct', label: 'Llama 3.1 8B Instruct' },
  { value: 'qwen2.5', label: 'Qwen 2.5' },
  { value: 'nvidia/nemotron-mini-4b-instruct', label: 'Nemotron Mini 4B' },
  { value: 'nvidia/nemotron-nano-12b-v2-vl', label: 'Nemotron Nano 12B' },
  { value: 'gpt-5-mini', label: 'GPT-5-mini' },
  { value: 'gpt-4o', label: 'GPT-4o' },
  { value: 'deepseek-ai/deepseek-v4-flash', label: 'DeepSeek V4 Flash' },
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
