function faithfulnessBadge(score) {
  if (score === null || score === undefined) return null;
  let color = "bg-red-100 text-red-700";
  if (score >= 0.85) color = "bg-green-100 text-green-700";
  else if (score >= 0.6) color = "bg-amber-100 text-amber-700";
  return (
    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${color}`}>
      faithfulness {Math.round(score * 100)}%
    </span>
  );
}

export default function EventCard({ event, onSeen }) {
  return (
    <div className="border border-gray-200 rounded-lg p-4 shadow-sm bg-white">
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-semibold text-gray-900">{event.title}</h3>
        {faithfulnessBadge(event.faithfulness_score)}
      </div>
      <p className="text-sm text-gray-600 mt-2">{event.summary}</p>
      <div className="flex flex-wrap gap-1 mt-3">
        {event.topics?.map((t) => (
          <span key={t} className="text-xs bg-gray-100 text-gray-600 px-2 py-0.5 rounded">
            {t}
          </span>
        ))}
      </div>
      {event.interest_reason && (
        <p className="text-xs text-gray-400 mt-2">why you're seeing this: {event.interest_reason}</p>
      )}
      <button
        onClick={() => onSeen(event.id)}
        className="mt-3 text-xs text-blue-600 hover:underline"
      >
        Mark as seen
      </button>
    </div>
  );
}
