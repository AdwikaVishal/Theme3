/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        brand: {
          50:  "#f0f4ff",
          100: "#dde6ff",
          200: "#b3c5ff",
          300: "#80a0ff",
          400: "#4d79ff",
          500: "#2563eb",
          600: "#1d4ed8",
          700: "#1a3fa0",
          800: "#172f78",
          900: "#0f1f52",
        },
        surface: {
          DEFAULT: "#0d0f18",
          100: "#141725",
          200: "#1c1f33",
          300: "#252942",
          400: "#2e3352",
        },
        accent: {
          cyan:   "#06b6d4",
          green:  "#22c55e",
          yellow: "#eab308",
          red:    "#ef4444",
          purple: "#a855f7",
          orange: "#f97316",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "sans-serif"],
        mono: ["JetBrains Mono", "Fira Code", "monospace"],
      },
      animation: {
        "pulse-slow":    "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "fade-in":       "fadeIn 0.3s ease-out",
        "slide-up":      "slideUp 0.4s ease-out",
        "glow":          "glow 2s ease-in-out infinite alternate",
        "spin-slow":     "spin 3s linear infinite",
        "bounce-light":  "bounce 1.5s infinite",
      },
      keyframes: {
        fadeIn:  { from: { opacity: 0 }, to: { opacity: 1 } },
        slideUp: { from: { transform: "translateY(20px)", opacity: 0 }, to: { transform: "translateY(0)", opacity: 1 } },
        glow:    { from: { boxShadow: "0 0 5px #2563eb40" }, to: { boxShadow: "0 0 20px #2563eb80, 0 0 40px #2563eb40" } },
      },
      backdropBlur: { xs: "2px" },
    },
  },
  plugins: [],
};
