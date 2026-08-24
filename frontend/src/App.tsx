import { useState } from 'react'
import { ChatView } from './components/ChatView'
import { SettingsModal } from './components/SettingsModal'
import { Sidebar } from './components/Sidebar'
import { useChat } from './hooks/useChat'
import { saveSettings } from './settings'

export default function App() {
  const { conversations, activeId, active, busy, send, stop, newChat, select, deleteChat, settings } =
    useChat()
  const [showSettings, setShowSettings] = useState(false)

  const onSaveSettings = (s: (typeof settings)['current']) => {
    settings.current = s
    saveSettings(s)
  }

  return (
    <div className="layout">
      <Sidebar
        conversations={conversations}
        activeId={activeId}
        onSelect={select}
        onNew={newChat}
        onDelete={deleteChat}
      />
      <ChatView
        conversation={active}
        busy={busy}
        onSend={send}
        onStop={stop}
        onSettings={() => setShowSettings(true)}
      />
      {showSettings && (
        <SettingsModal
          settings={settings.current}
          onClose={() => setShowSettings(false)}
          onSave={onSaveSettings}
        />
      )}
    </div>
  )
}
