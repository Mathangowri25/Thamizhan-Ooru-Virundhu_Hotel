import { useEffect, useRef, useState } from "react";
import { Bot, RotateCcw, Send, Sparkles, X } from "lucide-react";
import { apiFetch } from "../lib/api";

export default function ChatbotWidget({ token, onBookingCreated, autoOpen = true }) {
  const [open, setOpen] = useState(autoOpen);
  const [sessionId] = useState(() => {
    const existing = sessionStorage.getItem("sr_chat_session_id");
    if (existing) return existing;
    const id = "chat-" + Math.random().toString(36).slice(2, 10);
    sessionStorage.setItem("sr_chat_session_id", id);
    return id;
  });
  const [messages, setMessages] = useState([
    {
      role: "bot",
      text: "Hi! I'm the Saffron & Sage AI Booking Concierge. I can check live Green/Red tables, book your slot, and help you pre-order healthy dishes. Ready to book a table?",
    },
  ]);
  const [quickReplies, setQuickReplies] = useState([
    "Book a table for 7:00 PM",
    "Show healthy menu",
    "6:00 PM",
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const listRef = useRef(null);

  useEffect(() => {
    if (listRef.current) {
      listRef.current.scrollTop = listRef.current.scrollHeight;
    }
  }, [messages, open]);

  async function sendText(text) {
    const trimmed = text.trim();
    if (!trimmed || sending) return;
    setMessages((prev) => [...prev, { role: "user", text: trimmed }]);
    setInput("");
    setSending(true);
    try {
      const res = await apiFetch("/api/chatbot/message", {
        method: "POST",
        token,
        body: { session_id: sessionId, message: trimmed },
      });
      setMessages((prev) => [...prev, { role: "bot", text: res.reply }]);
      setQuickReplies(res.quick_replies || []);
      if (res.booking_created && onBookingCreated) {
        onBookingCreated(res.booking_created);
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: "bot", text: `Error: ${err.message}` }]);
    } finally {
      setSending(false);
    }
  }

  async function handleReset() {
    setSending(true);
    try {
      const res = await apiFetch("/api/chatbot/reset", {
        method: "POST",
        token,
        body: { session_id: sessionId },
      });
      setMessages([{ role: "bot", text: res.reply }]);
      setQuickReplies(res.quick_replies || []);
    } finally {
      setSending(false);
    }
  }

  if (!open) {
    return (
      <button type="button" className="chatbot-launcher" onClick={() => setOpen(true)}>
        <Bot size={19} /> AI Table &amp; Pre-Order Assistant
      </button>
    );
  }

  return (
    <div className="chatbot-panel">
      <div className="chatbot-header">
        <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
          <Sparkles size={18} />
          <div>
            <div style={{ fontWeight: 700, fontSize: "0.95rem" }}>AI Booking Concierge</div>
            <div style={{ fontSize: "0.73rem", opacity: 0.85 }}>Live Slot &amp; Menu Synced</div>
          </div>
        </div>
        <div style={{ display: "flex", gap: 6 }}>
          <button
            type="button"
            onClick={handleReset}
            title="Restart Conversation"
            style={{
              background: "rgba(255,255,255,0.15)",
              border: "none",
              color: "#fff",
              borderRadius: 8,
              padding: "0.35rem",
              cursor: "pointer",
            }}
          >
            <RotateCcw size={15} />
          </button>
          <button
            type="button"
            onClick={() => setOpen(false)}
            title="Minimize Chatbot"
            style={{
              background: "rgba(255,255,255,0.15)",
              border: "none",
              color: "#fff",
              borderRadius: 8,
              padding: "0.35rem",
              cursor: "pointer",
            }}
          >
            <X size={16} />
          </button>
        </div>
      </div>

      <div className="chatbot-messages" ref={listRef}>
        {messages.map((m, idx) => (
          <div key={idx} className={`chat-bubble ${m.role}`}>
            {m.text}
          </div>
        ))}
        {sending && <div className="chat-bubble bot">Checking live tables &amp; kitchen...</div>}
      </div>

      {quickReplies.length > 0 && (
        <div
          style={{
            padding: "0.45rem 0.75rem",
            display: "flex",
            gap: "0.4rem",
            flexWrap: "wrap",
            borderTop: "1px solid var(--border)",
            background: "#fff",
          }}
        >
          {quickReplies.map((q) => (
            <button
              key={q}
              type="button"
              className="btn btn-outline btn-sm"
              style={{ fontSize: "0.75rem", padding: "0.28rem 0.6rem" }}
              onClick={() => sendText(q)}
              disabled={sending}
            >
              {q}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendText(input);
        }}
        style={{
          display: "flex",
          gap: "0.45rem",
          padding: "0.65rem",
          borderTop: "1px solid var(--border)",
          background: "#fff",
        }}
      >
        <input
          className="input"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type name, time slot, table, or dish..."
        />
        <button className="btn btn-primary btn-sm" type="submit" disabled={sending || !input.trim()}>
          <Send size={15} />
        </button>
      </form>
    </div>
  );
}
