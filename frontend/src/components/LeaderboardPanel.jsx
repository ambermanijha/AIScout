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
    return <div className="text-xs text-red-600">Failed to load leaderboard movers: {error}</div>;
  }

  if (items === null) {
    return <div className="text-xs text-gray-400">Loading leaderboard movers...</div>;
  }

  if (items.length === 0) {
    return (
      <div className="border border-gray-200 rounded-lg bg-white p-4">
        <h2 className="font-semibold text-gray-900 text-sm mb-1">Leaderboard movers</h2>
        <p className="text-xs text-gray-400">No new entrants detected yet.</p>
      </div>
    );
  }

  return (
    <div className="border border-gray-200 rounded-lg bg-white p-4">
      <h2 className="font-semibold text-gray-900 text-sm mb-2">Leaderboard movers</h2>
      <ul className="flex flex-col gap-1">
        {items.map((item) => (
          <li key={item.id} className="text-xs text-gray-600">
            <a href={item.url} target="_blank" rel="noreferrer" className="hover:underline">
              {item.title}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
