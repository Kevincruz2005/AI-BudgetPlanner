import { useState } from "react";
import { api } from "../api";

export default function ChatPanel({ sessionId, onAfterChat }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [chatError, setChatError] = useState("");

  async function submitMessage(text, confirm = null, resolveIndex = null) {
    setChatError("");
    if (resolveIndex === null) {
      setMessages((prev) => [...prev, { role: "user", text }]);
      setInput("");
    }
    setSending(true);

    try {
      const res = await api.sendChat(text, sessionId, confirm);
      setMessages((prev) => {
        const updated =
          resolveIndex === null
            ? prev
            : prev.map((m, i) => (i === resolveIndex ? { ...m, resolved: true } : m));
        return [
          ...updated,
          {
            role: "agent",
            text: res.answer,
            route: res.route,
            dateRange: res.date_range,
            rowsUsed: res.rows_used ?? [],
            requiresConfirmation: res.requires_confirmation,
            resolved: false,
          },
        ];
      });
      if (res.action_performed) {
        await onAfterChat();
      }
    } catch (err) {
      setChatError(err.message);
    } finally {
      setSending(false);
    }
  }

  function handleSubmit(e) {
    e.preventDefault();
    const text = input.trim();
    if (!text || sending) return;
    submitMessage(text);
  }

  return (
    <aside className="ai-pane panel-card">
      <div className="ai-header">
        <h3>AI Agent</h3>
        <span className="subtitle">Ask about spending or log expenses</span>
      </div>

      <div className="chat-log">
        {messages.length === 0 && (
          <p className="empty-note">
            Try: &ldquo;Which day did I buy the iPhone?&rdquo; or &ldquo;How much did I spend on
            food in November 2026?&rdquo;
          </p>
        )}

        {messages.map((msg, idx) => (
          <div key={idx} className={`chat-bubble ${msg.role}`}>
            <div className="chat-role">{msg.role === "user" ? "You" : "Agent"}</div>
            <div className="chat-text">{msg.text}</div>

            {msg.requiresConfirmation && !msg.resolved && (
              <div className="confirm-actions">
                <button
                  type="button"
                  className="btn-danger"
                  disabled={sending}
                  onClick={() => submitMessage("confirm", true, idx)}
                >
                  Confirm Delete
                </button>
                <button
                  type="button"
                  className="btn-secondary"
                  disabled={sending}
                  onClick={() => submitMessage("cancel", false, idx)}
                >
                  Cancel
                </button>
              </div>
            )}

            {msg.dateRange && (
              <div className="chat-meta">
                Date range: {msg.dateRange.start} to {msg.dateRange.end}
              </div>
            )}

            {msg.rowsUsed && msg.rowsUsed.length > 0 && (
              <details className="rows-details">
                <summary>Rows used ({msg.rowsUsed.length})</summary>
                <ul>
                  {msg.rowsUsed.map((r) => (
                    <li key={`${r.id}-${r.item}`}>
                      {r.spent_on} · {r.item} ({r.category}) · Rs. {r.amount}
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        ))}

        {sending && <div className="chat-thinking">Thinking...</div>}
      </div>

      {chatError && <div className="error-banner">{chatError}</div>}

      <form className="chat-form" onSubmit={handleSubmit}>
        <input
          type="text"
          placeholder="Ask..."
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={sending}
        />
        <button type="submit" disabled={sending || !input.trim()}>
          Send
        </button>
      </form>
    </aside>
  );
}
