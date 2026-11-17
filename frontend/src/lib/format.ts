export function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / 1048576).toFixed(1)} MB`;
}

const rtf = new Intl.RelativeTimeFormat("en", { numeric: "auto" });

export function timeAgo(iso: string, now: number = Date.now()): string {
  const seconds = Math.round((new Date(iso).getTime() - now) / 1000);
  const abs = Math.abs(seconds);
  if (abs < 60) return "just now";
  if (abs < 3600) return rtf.format(Math.round(seconds / 60), "minute");
  if (abs < 86400) return rtf.format(Math.round(seconds / 3600), "hour");
  if (abs < 86400 * 30) return rtf.format(Math.round(seconds / 86400), "day");
  return new Date(iso).toLocaleDateString();
}

export function initials(name: string | null, email: string): string {
  const source = name?.trim() || email;
  const parts = source.split(/[\s@._-]+/).filter(Boolean);
  return ((parts[0]?.[0] ?? "") + (parts[1]?.[0] ?? "")).toUpperCase() || "?";
}

/**
 * Turn citation markers into Markdown links the renderer can turn into buttons:
 * "[1]" → "[1](#cite-1)", "[1, 2]" → "[1](#cite-1)[2](#cite-2)".
 */
export function linkCitations(text: string): string {
  // Some models write 【1】 or 【1†L3-L5】; treat them like [1] (also while streaming).
  const normalized = text.replace(/【\s*(\d+(?:\s*,\s*\d+)*)\s*(?:†[^】]*)?】/g, "[$1]");
  return normalized.replace(/\[(\d+(?:\s*,\s*\d+)*)\](?!\()/g, (_, group: string) =>
    group
      .split(/\s*,\s*/)
      .map((n) => `[${n}](#cite-${n})`)
      .join(""),
  );
}
