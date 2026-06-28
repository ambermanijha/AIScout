import BriefingFeed from "./components/BriefingFeed.jsx";
import ChatPanel from "./components/ChatPanel.jsx";
import EvalStrip from "./components/EvalStrip.jsx";
import LeaderboardPanel from "./components/LeaderboardPanel.jsx";

export default function App() {
  return (
    <div className="min-h-screen relative overflow-x-hidden">
      <div className="fixed inset-0 grid-overlay pointer-events-none [mask-image:linear-gradient(to_bottom,black,transparent_85%)]" />

      <header className="relative z-10 border-b border-white/5">
        <div className="max-w-6xl mx-auto px-6 py-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="relative w-9 h-9 rounded-lg bg-gradient-to-br from-neon-cyan to-neon-purple shadow-glow flex items-center justify-center">
              <span className="font-display font-bold text-space-950 text-sm">AI</span>
            </div>
            <div>
              <h1 className="font-display text-2xl font-bold tracking-tight text-gradient">
                AISCOUT
              </h1>
              <p className="text-xs text-slate-400 -mt-1 tracking-wide">
                Research-intelligence briefing
              </p>
            </div>
          </div>
          <div className="hidden sm:flex items-center gap-2 text-xs font-mono text-slate-400">
            <span className="relative flex h-2 w-2">
              <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-neon-green opacity-75" />
              <span className="relative inline-flex rounded-full h-2 w-2 bg-neon-green" />
            </span>
            LIVE
          </div>
        </div>
      </header>

      <main className="relative z-10 max-w-6xl mx-auto px-4 sm:px-6 py-8 grid grid-cols-1 lg:grid-cols-[2fr_1fr] gap-6">
        <BriefingFeed />
        <div className="flex flex-col gap-6">
          <ChatPanel />
          <EvalStrip />
          <LeaderboardPanel />
        </div>
      </main>
    </div>
  );
}
