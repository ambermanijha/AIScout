import BriefingFeed from "./components/BriefingFeed.jsx";

export default function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 px-6 py-4">
        <h1 className="text-xl font-bold text-gray-900">AIScout</h1>
        <p className="text-sm text-gray-500">Research-intelligence briefing</p>
      </header>
      <main className="max-w-2xl mx-auto px-4 py-6">
        <BriefingFeed />
      </main>
    </div>
  );
}
