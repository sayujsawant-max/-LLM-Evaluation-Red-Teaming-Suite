// Shared formatting + chart palette for analytics components.

// Concrete colors (recharts sets stroke/fill as SVG attributes, which do not
// resolve CSS var()), chosen to match the app's HSL theme tokens.
export const CHART_COLORS = {
  primary: "#7c6cf0",
  success: "#22c55e",
  warning: "#f59e0b",
  danger: "#ef4444",
  muted: "#64748b",
  grid: "rgba(148,163,184,0.15)",
};

export function pct(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined) return "—";
  return `${(v * 100).toFixed(digits)}%`;
}

export function num(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined) return "—";
  return v.toFixed(digits);
}

export function money(v: number | null | undefined, digits = 4): string {
  if (v === null || v === undefined) return "—";
  return `$${v.toFixed(digits)}`;
}

export function ms(v: number | null | undefined): string {
  if (v === null || v === undefined) return "—";
  return `${Math.round(v)} ms`;
}

export function fmtDate(iso: string): string {
  try {
    return new Date(iso).toLocaleString();
  } catch {
    return iso;
  }
}

export function shortDate(iso: string): string {
  // iso may be a date (YYYY-MM-DD) or a datetime
  const d = iso.length <= 10 ? new Date(`${iso}T00:00:00`) : new Date(iso);
  return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}
