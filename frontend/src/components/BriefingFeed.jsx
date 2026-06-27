import { useEffect, useState } from "react";
import { api } from "../api.js";
import EventCard from "./EventCard.jsx";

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

  if (error) {
    return (
      <div className="text-red-600 text-sm">
        Failed to load briefing: {error}
        <button onClick={load} className="ml-2 text-blue-600 underline">
          retry
        </button>
      </div>
    );
  }

  if (events === null) {
    return <div className="text-gray-400 text-sm">Loading briefing...</div>;
  }

  if (events.length === 0) {
    return (
      <div className="text-gray-400 text-sm">
        No new events. Run the pipeline or check back later.
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-3">
      {events.map((event) => (
        <EventCard key={event.id} event={event} onSeen={handleSeen} />
      ))}
    </div>
  );
}
