import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          deep: "#060B18",
          base: "#0B1426",
          raised: "#101D35",
          overlay: "#152847",
        },
        surface: {
          bg: "var(--surface-bg)",
          card: "var(--surface-card)",
          raised: "var(--surface-raised)",
        },
        accent: {
          royal: "#2A6BFF",
          cyan: "#22D3FF",
          "royal-muted": "var(--accent-royal-muted)",
          "cyan-muted": "var(--accent-cyan-muted)",
        },
        status: {
          green: "#28E07A",
          amber: "#FFB43C",
          red: "#FF6B6B",
          info: "#5B9CFF",
        },
        text: {
          primary: "#EEF4FF",
          secondary: "#AEC0DE",
          muted: "#8FA3BC",
          disabled: "#5C6F88",
        },
        border: {
          hairline: "rgba(140,170,220,0.13)",
          DEFAULT: "rgba(140,170,220,0.18)",
          strong: "rgba(140,170,220,0.28)",
        },
        divider: "rgba(140,170,220,0.10)",
      },
      spacing: {
        "0": "var(--space-0)",
        "1": "var(--space-1)",
        "2": "var(--space-2)",
        "3": "var(--space-3)",
        "4": "var(--space-4)",
        "5": "var(--space-5)",
        "6": "var(--space-6)",
        "7": "var(--space-7)",
        "8": "var(--space-8)",
        "10": "var(--space-10)",
        "12": "var(--space-12)",
        "16": "var(--space-16)",
      },
      maxWidth: {
        page: "var(--page-max-width)",
      },
      fontFamily: {
        heading: ["var(--font-space-grotesk)", "sans-serif"],
        body: ["var(--font-inter)", "sans-serif"],
      },
      fontSize: {
        display: ["var(--font-display-size)", { lineHeight: "var(--font-display-lh)", fontWeight: "700" }],
        h1: ["var(--font-h1-size)", { lineHeight: "var(--font-h1-lh)", fontWeight: "700" }],
        h2: ["var(--font-h2-size)", { lineHeight: "var(--font-h2-lh)", fontWeight: "600" }],
        h3: ["var(--font-h3-size)", { lineHeight: "var(--font-h3-lh)", fontWeight: "600" }],
        body: ["var(--font-body-size)", { lineHeight: "var(--font-body-lh)" }],
        caption: ["var(--font-caption-size)", { lineHeight: "var(--font-caption-lh)" }],
        micro: ["var(--font-micro-size)", { lineHeight: "var(--font-micro-lh)" }],
      },
      backgroundImage: {
        "accent-gradient": "var(--gradient-accent)",
        "danger-gradient": "var(--gradient-danger)",
      },
      borderRadius: {
        xs: "var(--radius-xs)",
        sm: "var(--radius-sm)",
        DEFAULT: "var(--radius-md)",
        card: "var(--radius-md)",
        "card-lg": "var(--radius-lg)",
        xl: "var(--radius-xl)",
        full: "var(--radius-full)",
      },
      boxShadow: {
        1: "var(--shadow-1)",
        2: "var(--shadow-2)",
        3: "var(--shadow-3)",
        4: "var(--shadow-4)",
        glow: "var(--shadow-glow)",
        "glow-lg": "var(--shadow-glow-lg)",
        "glow-cyan": "var(--shadow-glow-cyan)",
        panel: "var(--shadow-panel)",
      },
      backdropBlur: {
        glass: "var(--blur-glass)",
        overlay: "var(--blur-overlay)",
      },
      transitionDuration: {
        instant: "var(--duration-instant)",
        fast: "var(--duration-fast)",
        DEFAULT: "var(--duration-normal)",
        slow: "var(--duration-slow)",
      },
      transitionTimingFunction: {
        out: "var(--ease-out)",
        "in-out": "var(--ease-in-out)",
        spring: "var(--ease-spring)",
      },
      zIndex: {
        chrome: "0",
        sticky: "20",
        sidebar: "30",
        "drawer-backdrop": "40",
        drawer: "50",
        "modal-backdrop": "100",
        modal: "101",
        "confirm-backdrop": "110",
        confirm: "111",
        toast: "120",
      },
      keyframes: {
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
      },
      animation: {
        shimmer: "shimmer 1.8s ease-in-out infinite",
      },
    },
  },
  plugins: [],
};

export default config;
