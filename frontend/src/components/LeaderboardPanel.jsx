import { useEffect, useState } from "react";
import { api } from "../api.js";

export default function LeaderboardPanel() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    api
      .getLeaderboards()
      .then(setItems)
      .catch((e) => setError(e.message));
  }, []);

  if (error) {
    return (
      <div className="glass rounded-xl p-4 text-xs text-neon-red font-mono">
        Failed to load leaderboard movers: {error}
      </div>
    );
  }

  if (items === null) {
    return (
      <div className="glass rounded-xl p-4 text-xs text-slate-500 font-mono animate-pulse">
        Loading leaderboard movers...
      </div>
    );
  }

  return (
    <div className="glass rounded-xl p-4 sm:p-5 shadow-card">
      <h2 className="font-display text-sm font-semibold tracking-widest text-slate-400 uppercase mb-3">
        Leaderboard Movers
      </h2>
      {items.length === 0 ? (
        <p className="text-xs text-slate-500 font-mono">No new entrants detected yet.</p>
      ) : (
        <ul className="flex flex-col gap-2">
          {items.map((item) => (
            <li key={item.id}>
              <a
                href={item.url}
                target="_blank"
                rel="noreferrer"
                className="text-xs text-slate-300 hover:text-neon-cyan transition-colors flex items-center gap-1.5"
              >
                <span className="text-neon-purple">↗</span>
                {item.title}
              </a>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
