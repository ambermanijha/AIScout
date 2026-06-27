const API_BASE = import.meta.env.VITE_API_BASE || "http://localhost:8000";

async function request(path, options = {}) {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`${resp.status} ${resp.statusText}: ${text}`);
  }
  return resp.json();
}

export const api = {
  getBriefing: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return request(`/briefing${qs ? `?${qs}` : ""}`);
  },
  getEvent: (id) => request(`/events/${id}`),
  markSeen: (id) => request(`/events/${id}/seen`, { method: "POST" }),
  runPipeline: () => request(`/pipeline/run`, { method: "POST" }),
  chat: (message, history) =>
    request(`/chat`, { method: "POST", body: JSON.stringify({ message, history }) }),
  getLeaderboards: () => request(`/leaderboards`),
  getEvalMetrics: () => request(`/eval/metrics`),
  getGraphQuery: (type) => request(`/graph/query?type=${encodeURIComponent(type)}`),
};
