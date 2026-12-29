import { useState } from 'react'

// Sends one message to our own server, which runs the agent. The server streams
// back one JSON event per line, and we pass each one to onEvent as it arrives.
async function askAgent(message, history, onEvent) {
  const response = await fetch('/api/chat', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, history }),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.error ?? 'The server did not answer. Is it running?')
  }

  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader()
  let buffer = '' // the start of a line whose end hasn't arrived yet
  while (true) {
    const { done, value } = await reader.read()
    if (done) break
    buffer += value
    const lines = buffer.split('\n')
    buffer = lines.pop()
    for (const line of lines) {
      if (line) onEvent(JSON.parse(line))
    }
  }
}

async function sendApproval(id, approved) {
  const response = await fetch(`/api/approvals/${id}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved }),
  })
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    throw new Error(body.detail ?? body.error ?? 'Could not send approval.')
  }
}

function ApprovalCard({ message, onRespond }) {
  const [submitting, setSubmitting] = useState(false)
  const entries = Object.entries(message.args ?? {})

  async function choose(approved) {
    if (submitting || message.decision !== null) return
    setSubmitting(true)
    try {
      await onRespond(message.id, approved)
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div className="message approval">
      <p className="approval-title">
        Allow <code>{message.name}</code>?
      </p>

      {entries.length > 0 && (
        <dl className="approval-args">
          {entries.map(([key, value]) => (
            <div key={key} className="approval-arg">
              <dt>{key}</dt>
              <dd>
                <pre>{typeof value === 'string' ? value : JSON.stringify(value, null, 2)}</pre>
              </dd>
            </div>
          ))}
        </dl>
      )}

      {message.decision === null ? (
        <div className="approval-actions">
          <button type="button" disabled={submitting} onClick={() => choose(true)}>
            Allow
          </button>
          <button
            type="button"
            className="secondary"
            disabled={submitting}
            onClick={() => choose(false)}
          >
            Deny
          </button>
        </div>
      ) : (
        <p className="approval-status">{message.decision ? 'Allowed' : 'Denied'}</p>
      )}
    </div>
  )
}

export default function App() {
  const [messages, setMessages] = useState([]) // what the page shows
  const [draft, setDraft] = useState('') // what is typed in the box
  const [waiting, setWaiting] = useState(false)

  function addMessage(role, text) {
    setMessages((current) => [...current, { role, text }])
  }

  // A piece of the answer: add it to the agent's last message, or start a new one.
  function addText(text) {
    setMessages((current) => {
      const last = current.at(-1)
      if (last?.role !== 'agent') return [...current, { role: 'agent', text }]
      return [...current.slice(0, -1), { ...last, text: last.text + text }]
    })
  }

  function handleEvent(event) {
    if (event.type === 'token') addText(event.text)
    if (event.type === 'tool_start') addMessage('tool', `Using ${event.name}`)
    if (event.type === 'approval') {
      setMessages((current) => [
        ...current,
        { role: 'approval', id: event.id, name: event.name, args: event.args, decision: null },
      ])
    }
    if (event.type === 'error') addMessage('error', event.error)
  }

  async function handleApproval(id, approved) {
    try {
      await sendApproval(id, approved)
      setMessages((current) =>
        current.map((msg) => (msg.role === 'approval' && msg.id === id ? { ...msg, decision: approved } : msg))
      )
    } catch (error) {
      addMessage('error', error.message)
    }
  }

  async function handleSubmit(event) {
    event.preventDefault()
    const message = draft.trim()
    if (!message || waiting) return

    const history = messages.filter(({ role }) => role === 'user' || role === 'agent')

    addMessage('user', message)
    setDraft('')
    setWaiting(true)
    try {
      await askAgent(message, history, handleEvent)
    } catch (error) {
      addMessage('error', error.message)
    } finally {
      setWaiting(false)
    }
  }

  const writing = messages.at(-1)?.role === 'agent'

  return (
    <main>
      <h1>AI agent</h1>

      <div className="messages" aria-live="polite">
        {messages.length === 0 && <p className="hint">Send a message to start.</p>}
        {messages.map((message, index) =>
          message.role === 'approval' ? (
            <ApprovalCard key={message.id} message={message} onRespond={handleApproval} />
          ) : (
            <p key={index} className={`message ${message.role}`}>
              {message.text}
            </p>
          )
        )}
        {waiting && !writing && <p className="hint">Waiting for the model…</p>}
      </div>

      <form onSubmit={handleSubmit}>
        <input
          aria-label="Your message"
          placeholder="Type a message"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          autoFocus
        />
        <button disabled={waiting}>Send</button>
      </form>
    </main>
  )
}
