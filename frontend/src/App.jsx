import BriefingFeed from "./components/BriefingFeed.jsx";
import ChatPanel from "./components/ChatPanel.jsx";
import EvalStrip from "./components/EvalStrip.jsx";
import LeaderboardPanel from "./components/LeaderboardPanel.jsx";

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <h1 className="text-xl font-bold text-gray-900">AIScout</h1>
        <p className="text-sm text-gray-500">Research-intelligence briefing</p>
      </header>
      <main className="max-w-5xl mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-[2fr_1fr] gap-6">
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
