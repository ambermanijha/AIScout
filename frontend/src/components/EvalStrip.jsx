import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function EvalStrip() {
  const [metrics, setMetrics] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .getEvalMetrics()
      .then(setMetrics)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="glass rounded-xl p-4 text-xs text-neon-red font-mono">
        Failed to load eval metrics: {error}
      </div>
    );
  }

  if (metrics === null) {
    return (
      <div className="glass rounded-xl p-4 text-xs text-slate-500 font-mono animate-pulse">
        Loading eval trend...
      </div>
    );
  }

  const faithfulness = metrics.filter((m) => m.metric === "faithfulness");
  const interest = metrics.filter((m) => m.metric === "interest_score");

  return (
    <div className="glass rounded-xl p-4 sm:p-5 flex flex-col gap-5 shadow-card">
      <h2 className="font-display text-sm font-semibold tracking-widest text-slate-400 uppercase -mb-1">
        Eval Metrics
      </h2>
      <Trend
        title="Faithfulness trend"
        rows={faithfulness}
        barClass={(v) =>
          v >= 0.85 ? "bg-neon-green shadow-glow-green" : v >= 0.6 ? "bg-neon-amber shadow-glow-amber" : "bg-neon-red shadow-glow-red"
        }
      />
      <Trend title="Interest score trend" rows={interest} barClass={() => "bg-neon-cyan shadow-glow"} maxValue={3} />
    </div>
  );
}

function Trend({ title, rows, barClass, maxValue = 1 }) {
  if (rows.length === 0) {
    return (
      <div>
        <h3 className="font-medium text-slate-300 text-sm mb-1">{title}</h3>
        <p className="text-xs text-slate-500 font-mono">No data logged yet.</p>
      </div>
    );
  }

  const avg = rows.reduce((sum, m) => sum + m.value, 0) / rows.length;
  const recent = rows.slice(-20);

  return (
    <div>
      <h3 className="font-medium text-slate-300 text-sm mb-1">{title}</h3>
      <p className="text-xs text-slate-500 mb-2 font-mono">
        avg over {rows.length}: <span className="text-slate-300 font-medium">{avg.toFixed(2)}</span>
      </p>
      <div className="flex items-end gap-0.5 h-12 bg-black/20 rounded p-1">
        {recent.map((m, i) => (
          <div
            key={i}
            title={`${m.value.toFixed(2)} @ ${m.logged_at}`}
            className={`flex-1 rounded-t ${barClass(m.value)} opacity-80 hover:opacity-100 transition-opacity`}
            style={{ height: `${Math.max(6, (m.value / maxValue) * 100)}%` }}
          />
        ))}
      </div>
    </div>
  );
}
