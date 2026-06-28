function faithfulnessBadge(score) {
  if (score === null || score === undefined) return null;
  let classes = "bg-neon-red/10 text-neon-red border-neon-red/30 shadow-glow-red";
  if (score >= 0.85) classes = "bg-neon-green/10 text-neon-green border-neon-green/30 shadow-glow-green";
  else if (score >= 0.6) classes = "bg-neon-amber/10 text-neon-amber border-neon-amber/30 shadow-glow-amber";
  return (
    <span className={`whitespace-nowrap text-[11px] font-mono px-2 py-1 rounded-full border ${classes}`}>
      {Math.round(score * 100)}% faithful
    </span>
  );
}

function formatPublished(isoString) {
  if (!isoString) return null;
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return null;
  return date.toLocaleDateString("en-US", {
    weekday: "long",
    year: "numeric",
    month: "short",
    day: "numeric",
  });
}

export default function EventCard({ event, onSeen }) {
  const publishedLabel = formatPublished(event.published_at);

  return (
    <div className="glass rounded-xl p-4 sm:p-5 shadow-card hover:border-neon-cyan/30 hover:shadow-glow transition-all duration-300 group">
      <div className="flex items-start justify-between gap-3">
        <h3 className="font-display font-semibold text-slate-100 leading-snug group-hover:text-neon-cyan transition-colors">
          {event.source_url ? (
            <a href={event.source_url} target="_blank" rel="noreferrer" className="hover:underline">
              {event.title}
            </a>
          ) : (
            event.title
          )}
        </h3>
        {faithfulnessBadge(event.faithfulness_score)}
      </div>

      {publishedLabel && (
        <p className="text-[11px] font-mono text-slate-500 mt-1">
          <span className="text-neon-purple">published:</span> {publishedLabel}
        </p>
      )}

      <p className="text-sm text-slate-400 mt-2 leading-relaxed">{event.summary}</p>
      <div className="flex flex-wrap gap-1.5 mt-3">
        {event.topics?.map((t) => (
          <span
            key={t}
            className="text-[11px] font-mono uppercase tracking-wide bg-white/5 text-neon-cyan/80 border border-white/10 px-2 py-0.5 rounded"
          >
            {t}
          </span>
        ))}
      </div>
      <div className="flex items-center justify-between mt-3 pt-3 border-t border-white/5">
        {event.interest_reason && (
          <p className="text-[11px] text-slate-500 font-mono">
            <span className="text-neon-purple">$</span> why_shown: {event.interest_reason}
          </p>
        )}
        <div className="flex items-center gap-3">
          {event.source_url && (
            <a
              href={event.source_url}
              target="_blank"
              rel="noreferrer"
              className="text-[11px] font-mono text-neon-cyan/80 hover:text-neon-cyan transition-colors whitespace-nowrap"
            >
              view source ↗
            </a>
          )}
          <button
            onClick={() => onSeen(event.id)}
            className="text-[11px] font-mono text-slate-400 hover:text-neon-cyan transition-colors whitespace-nowrap"
          >
            mark seen →
          </button>
        </div>
      </div>
    </div>
  );
}
