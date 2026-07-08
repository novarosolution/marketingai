/** Derive theme CSS variables from agency primary + accent hex colors. */

function parseHex(hex: string): [number, number, number] | null {
  const h = hex.replace("#", "").trim();
  if (h.length === 3) {
    const r = parseInt(h[0] + h[0], 16);
    const g = parseInt(h[1] + h[1], 16);
    const b = parseInt(h[2] + h[2], 16);
    return [r, g, b];
  }
  if (h.length === 6) {
    const r = parseInt(h.slice(0, 2), 16);
    const g = parseInt(h.slice(2, 4), 16);
    const b = parseInt(h.slice(4, 6), 16);
    if ([r, g, b].some((n) => Number.isNaN(n))) return null;
    return [r, g, b];
  }
  return null;
}

export function applyAccentCssVars(primary: string, accent: string) {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  root.style.setProperty("--accent-royal", primary);
  root.style.setProperty("--accent-cyan", accent);
  root.style.setProperty("--brand-primary", primary);
  root.style.setProperty("--brand-accent", accent);
  root.style.setProperty(
    "--gradient-accent",
    `linear-gradient(135deg, ${accent} 0%, ${primary} 100%)`
  );

  const primaryRgb = parseHex(primary);
  const accentRgb = parseHex(accent);
  if (primaryRgb) {
    root.style.setProperty("--accent-royal-muted", `rgba(${primaryRgb.join(",")}, 0.14)`);
    root.style.setProperty("--shadow-glow", `0 0 20px rgba(${primaryRgb.join(",")}, 0.18)`);
    root.style.setProperty("--shadow-glow-sm", `0 0 12px rgba(${primaryRgb.join(",")}, 0.12)`);
    root.style.setProperty("--shadow-glow-lg", `0 0 36px rgba(${primaryRgb.join(",")}, 0.22)`);
    root.style.setProperty("--chart-royal", primary);
  }
  if (accentRgb) {
    root.style.setProperty("--accent-cyan-muted", `rgba(${accentRgb.join(",")}, 0.12)`);
    root.style.setProperty("--shadow-glow-cyan", `0 0 24px rgba(${accentRgb.join(",")}, 0.12)`);
    root.style.setProperty("--chart-cyan", accent);
  }
}
