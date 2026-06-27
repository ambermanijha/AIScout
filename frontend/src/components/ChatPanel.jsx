import { useState } from "react";
import { api } from "../api.js";

function CitedEvents({ ids, eventCache, onLoad }) {
  if (!ids?.length) return null;
  return (
    <div className="flex flex-wrap gap-2 mt-2">
      {ids.map((id) => {
        const cached = eventCache[id];
        return (
          <button
            key={id}
            onClick={() => onLoad(id)}
            className="text-xs bg-blue-50 text-blue-700 px-2 py-1 rounded hover:bg-blue-100"
          >
            {cached ? cached.event.title : `source [${id.slice(0, 8)}]`}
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
    <div className="border border-gray-200 rounded-lg bg-white flex flex-col h-[28rem]">
      <div className="px-4 py-2 border-b border-gray-200">
        <h2 className="font-semibold text-gray-900 text-sm">Ask AIScout</h2>
      </div>
      <div className="flex-1 overflow-y-auto px-4 py-3 flex flex-col gap-3">
        {messages.length === 0 && (
          <p className="text-sm text-gray-400">
            Ask a question about events AIScout has ingested, e.g. "What's new in speech translation?"
          </p>
        )}
        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "text-right" : "text-left"}>
            <div
              className={`inline-block px-3 py-2 rounded-lg text-sm max-w-[85%] ${
                m.role === "user" ? "bg-blue-600 text-white" : "bg-gray-100 text-gray-800"
              }`}
            >
              {m.content}
            </div>
            {m.role === "assistant" && (
              <CitedEvents ids={m.citedEventIds} eventCache={eventCache} onLoad={loadEvent} />
            )}
          </div>
        ))}
        {loading && <div className="text-xs text-gray-400">Thinking...</div>}
        {error && <div className="text-xs text-red-600">Error: {error}</div>}
      </div>
      <div className="border-t border-gray-200 p-2 flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSend()}
          placeholder="Ask a question..."
          className="flex-1 text-sm border border-gray-300 rounded px-3 py-2 outline-none focus:border-blue-400"
        />
        <button
          onClick={handleSend}
          disabled={loading}
          className="text-sm bg-blue-600 text-white px-4 py-2 rounded disabled:opacity-50"
        >
          Send
        </button>
      </div>
    </div>
  );
}
