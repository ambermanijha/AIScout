/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        display: ['"Space Grotesk"', "sans-serif"],
        sans: ["Inter", "sans-serif"],
        mono: ['"JetBrains Mono"', "monospace"],
      },
      colors: {
        space: {
          950: "#05060f",
          900: "#0a0e1c",
          850: "#0d1226",
          800: "#11172e",
          700: "#1a2140",
          600: "#252d52",
        },
        neon: {
          cyan: "#22d3ee",
          blue: "#3b82f6",
          purple: "#a855f7",
          pink: "#f472b6",
          green: "#34d399",
          amber: "#fbbf24",
          red: "#fb7185",
        },
      },
      boxShadow: {
        glow: "0 0 18px rgba(34, 211, 238, 0.35), 0 0 2px rgba(34, 211, 238, 0.6)",
        "glow-purple": "0 0 18px rgba(168, 85, 247, 0.35), 0 0 2px rgba(168, 85, 247, 0.6)",
        "glow-green": "0 0 14px rgba(52, 211, 153, 0.45)",
        "glow-amber": "0 0 14px rgba(251, 191, 36, 0.45)",
        "glow-red": "0 0 14px rgba(251, 113, 133, 0.45)",
        card: "0 8px 32px rgba(0, 0, 0, 0.45)",
      },
      backgroundImage: {
        grid: "linear-gradient(rgba(255,255,255,0.04) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.04) 1px, transparent 1px)",
        "aurora-1": "radial-gradient(circle at 15% 20%, rgba(34,211,238,0.18), transparent 45%)",
        "aurora-2": "radial-gradient(circle at 85% 0%, rgba(168,85,247,0.18), transparent 45%)",
        "aurora-3": "radial-gradient(circle at 50% 100%, rgba(244,114,182,0.10), transparent 50%)",
      },
      animation: {
        "pulse-slow": "pulse 4s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "spin-slow": "spin 6s linear infinite",
        scan: "scan 3s ease-in-out infinite",
      },
      keyframes: {
        scan: {
          "0%, 100%": { transform: "translateY(0%)", opacity: 0 },
          "50%": { opacity: 1 },
          "100%": { transform: "translateY(100%)", opacity: 0 },
        },
      },
    },
  },
  plugins: [],
};
