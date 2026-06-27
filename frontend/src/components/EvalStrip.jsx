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
    return <div className="text-xs text-red-600">Failed to load eval metrics: {error}</div>;
  }

  if (metrics === null) {
    return <div className="text-xs text-gray-400">Loading eval trend...</div>;
  }

  const faithfulness = metrics.filter((m) => m.metric === "faithfulness");
  const interest = metrics.filter((m) => m.metric === "interest_score");

  if (faithfulness.length === 0 && interest.length === 0) {
    return <div className="text-xs text-gray-400">No eval data logged yet.</div>;
  }

  return (
    <div className="border border-gray-200 rounded-lg bg-white p-4 flex flex-col gap-4">
      <Trend
        title="Faithfulness trend"
        rows={faithfulness}
        barClass={(v) => (v >= 0.85 ? "bg-green-400" : v >= 0.6 ? "bg-amber-400" : "bg-red-400")}
      />
      <Trend title="Interest score trend" rows={interest} barClass={() => "bg-blue-400"} maxValue={3} />
    </div>
  );
}

function Trend({ title, rows, barClass, maxValue = 1 }) {
  if (rows.length === 0) {
    return (
      <div>
        <h2 className="font-semibold text-gray-900 text-sm mb-1">{title}</h2>
        <p className="text-xs text-gray-400">No data logged yet.</p>
      </div>
    );
  }

  const avg = rows.reduce((sum, m) => sum + m.value, 0) / rows.length;
  const recent = rows.slice(-20);

  return (
    <div>
      <h2 className="font-semibold text-gray-900 text-sm mb-1">{title}</h2>
      <p className="text-xs text-gray-500 mb-2">
        Average over {rows.length} logged events: <span className="font-medium">{avg.toFixed(2)}</span>
      </p>
      <div className="flex items-end gap-0.5 h-12">
        {recent.map((m, i) => (
          <div
            key={i}
            title={`${m.value.toFixed(2)} @ ${m.logged_at}`}
            className={`flex-1 rounded-t ${barClass(m.value)}`}
            style={{ height: `${Math.max(4, (m.value / maxValue) * 100)}%` }}
          />
        ))}
      </div>
    </div>
  );
}
