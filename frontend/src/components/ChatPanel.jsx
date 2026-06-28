import { useState } from "react";
import { api } from "../api.js";

function CitedEvents({ ids, eventCache, onLoad }) {
  if (!ids?.length) return null;
  return (
    <div className="flex flex-wrap gap-1.5 mt-2">
      {ids.map((id) => {
        const cached = eventCache[id];
        return (
          <button
            key={id}
            onClick={() => onLoad(id)}
            className="text-[11px] font-mono bg-neon-cyan/10 text-neon-cyan border border-neon-cyan/20 px-2 py-1 rounded hover:bg-neon-cyan/20 hover:shadow-glow transition-all"
          >
            {cached ? cached.event.title.slice(0, 28) : `src:${id.slice(0, 8)}`}
          </button>
        );
      })}
    </div>
  );
}

export default function ChatPanel() {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [eventCache, setEventCache] = useState({});

  async function loadEvent(id) {
    if (eventCache[id]) return;
    try {
      const detail = await api.getEvent(id);
      setEventCache((prev) => ({ ...prev, [id]: detail }));
    } catch {
      // best-effort preview only; chat answer already stands on its own
    }
  }

  async function handleSend() {
    const text = input.trim();
    if (!text || loading) return;

    const history = messages.map((m) => ({ role: m.role, content: m.content }));
    setMessages((prev) => [...prev, { role: "user", content: text }]);
    setInput("");
    setLoading(true);
    setError(null);

    try {
      const resp = await api.chat(text, history);
      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: resp.answer, citedEventIds: resp.cited_event_ids },
      ]);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="glass-strong rounded-xl flex flex-col h-[28rem] shadow-card overflow-hidden">
      <div className="px-4 py-3 border-b border-white/5 flex items-center gap-2 bg-white/[0.02]">
        <span className="w-1.5 h-1.5 rounded-full bg-neon-purple shadow-glow-purple" />
        <h2 className="font-display font-semibold text-sm tracking-wide text-slate-200">Ask AIScout</h2>
      </div>
      <div className="flex-1 overflow-y-auto px-4 py-3 flex flex-col gap-3">
        {messages.length === 0 && (
          <p className="text-sm text-slate-500 font-mono leading-relaxed">
            <span className="text-neon-purple">{">"}</span> Ask about events AIScout has ingested, e.g.{" "}
            <span className="text-slate-400">"What's new in speech translation?"</span>
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
            <div
              className={`inline-block px-3 py-2 rounded-lg text-sm max-w-[85%] ${
                m.role === "user"
                  ? "bg-gradient-to-br from-neon-cyan to-neon-blue text-space-950 font-medium shadow-glow"
                  : "bg-white/5 text-slate-300 border border-white/5"
              }`}
            >
              {m.content}
            </div>
            {m.role === "assistant" && (
              <CitedEvents ids={m.citedEventIds} eventCache={eventCache} onLoad={loadEvent} />
            )}
          </div>
        ))}
        {loading && (
          <div className="text-xs text-neon-cyan font-mono flex items-center gap-1.5">
            <span className="w-1 h-1 rounded-full bg-neon-cyan animate-ping" />
            thinking...
          </div>
        )}
        {error && <div className="text-xs text-neon-red font-mono">error: {error}</div>}
      </div>
      <div className="border-t border-white/5 p-2 flex gap-2 bg-white/[0.02]">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSend()}
          placeholder="Ask a question..."
          className="flex-1 text-sm bg-white/5 border border-white/10 rounded px-3 py-2 outline-none text-slate-200 placeholder:text-slate-500 focus:border-neon-cyan/50 focus:shadow-glow transition-all"
        />
        <button
          onClick={handleSend}
          disabled={loading}
          className="text-sm font-medium bg-gradient-to-br from-neon-cyan to-neon-purple text-space-950 px-4 py-2 rounded disabled:opacity-40 hover:shadow-glow transition-all"
        >
          Send
        </button>
      </div>
    </div>
  );
}
