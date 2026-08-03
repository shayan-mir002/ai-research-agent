import { useState } from 'react'
import { MODEL_OPTIONS, saveSettings } from '../settings'
import type { Settings } from '../types'

interface Props {
  settings: Settings
  onClose: () => void
  onSave: (s: Settings) => void
}

export function SettingsModal({ settings, onClose, onSave }: Props) {
  const [backendUrl, setBackendUrl] = useState(settings.backendUrl)
  const [model, setModel] = useState(settings.model)
  const [custom, setCustom] = useState(!MODEL_OPTIONS.some((m) => m.value === settings.model))

  const submit = () => {
    const finalModel = custom ? model.trim() : model
    onSave({ backendUrl: backendUrl.trim() || '/api', model: finalModel })
    onClose()
  }

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3>Settings</h3>
          <button className="icon-btn" onClick={onClose}>
            ×
          </button>
        </div>

        <label className="field">
          <span>Backend URL</span>
          <input
            value={backendUrl}
            onChange={(e) => setBackendUrl(e.target.value)}
            placeholder="http://localhost:8000 or /api"
          />
          <small>Where the FastAPI server runs. Vite dev proxy: /api</small>
        </label>

        <label className="field">
          <span>Model</span>
          <select
            value={custom ? 'custom' : model}
            onChange={(e) => {
              if (e.target.value === 'custom') {
                setCustom(true)
                setModel('')
              } else {
                setCustom(false)
                setModel(e.target.value)
              }
            }}
          >
            {MODEL_OPTIONS.map((m) => (
              <option key={m.value} value={m.value}>
                {m.label} ({m.value})
              </option>
            ))}
            <option value="custom">Custom…</option>
          </select>
          {custom && (
            <input
              value={model}
              onChange={(e) => setModel(e.target.value)}
              placeholder="e.g. meta/llama-3.1-8b-instruct"
            />
          )}
          <small>Model used for search + report generation on your gateway.</small>
        </label>

        <div className="modal-actions">
          <button className="btn ghost" onClick={onClose}>
            Cancel
          </button>
          <button className="btn primary" onClick={submit}>
            Save
          </button>
        </div>
      </div>
    </div>
  )
}
