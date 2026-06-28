import { useEffect, useState } from "react";
import { api } from "../api.js";
import EventCard from "./EventCard.jsx";

function SkeletonCard() {
  return (
    <div className="glass rounded-xl p-5 animate-pulse">
      <div className="h-4 bg-white/10 rounded w-2/3 mb-3" />
      <div className="h-3 bg-white/5 rounded w-full mb-2" />
      <div className="h-3 bg-white/5 rounded w-5/6" />
    </div>
  );
}

export default function BriefingFeed() {
  const [events, setEvents] = useState(null);
  const [error, setError] = useState(null);

  async function load() {
    setError(null);
    try {
      const data = await api.getBriefing();
      setEvents(data);
    } catch (e) {
      setError(e.message);
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function handleSeen(id) {
    await api.markSeen(id);
    setEvents((prev) => prev.filter((e) => e.id !== id));
  }

  return (
    <section>
      <div className="flex items-center justify-between mb-4">
        <h2 className="font-display text-sm font-semibold tracking-widest text-slate-400 uppercase">
          Briefing Feed
        </h2>
        {events && events.length > 0 && (
          <span className="text-[11px] font-mono text-neon-cyan bg-neon-cyan/10 border border-neon-cyan/20 rounded-full px-2 py-0.5">
            {events.length} unseen
          </span>
        )}
      </div>

      {error && (
        <div className="glass rounded-xl p-4 text-sm text-neon-red border-neon-red/20">
          Failed to load briefing: {error}
          <button onClick={load} className="ml-2 text-neon-cyan hover:underline">
            retry
          </button>
        </div>
      )}

      {!error && events === null && (
        <div className="flex flex-col gap-3">
          <SkeletonCard />
          <SkeletonCard />
          <SkeletonCard />
        </div>
      )}

      {!error && events !== null && events.length === 0 && (
        <div className="glass rounded-xl p-8 text-center">
          <p className="text-slate-400 text-sm">No new events. Run the pipeline or check back later.</p>
        </div>
      )}

      {!error && events !== null && events.length > 0 && (
        <div className="flex flex-col gap-3">
          {events.map((event) => (
            <EventCard key={event.id} event={event} onSeen={handleSeen} />
          ))}
        </div>
      )}
    </section>
  );
}
