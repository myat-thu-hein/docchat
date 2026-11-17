/** Helpers to find a cited passage inside page text (shared by PDF and text viewers). */

export function normalize(text: string): string {
  return text.toLowerCase().replace(/\s+/g, " ").trim();
}

export function escapeHtml(text: string): string {
  return text.replace(
    /[&<>"']/g,
    (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]!,
  );
}

/**
 * PDF text comes in small pieces (roughly one line each). A piece is highlighted when
 * its text appears in the cited chunk. Very short pieces ("a", "1.") are skipped to
 * avoid highlighting matches all over the page.
 */
export function makeTextRenderer(chunkText: string | null) {
  const haystack = chunkText ? normalize(chunkText) : "";
  return ({ str }: { str: string }) => {
    const needle = normalize(str);
    const escaped = escapeHtml(str);
    if (!haystack || needle.length < 4 || !haystack.includes(needle)) return escaped;
    return `<mark class="citation-mark">${escaped}</mark>`;
  };
}

/** Split text into [before, match, after] around the chunk, or null if not found. */
export function splitAround(text: string, chunk: string): [string, string, string] | null {
  const start = text.indexOf(chunk);
  if (start === -1) {
    // Fall back to the first 80 characters of the chunk (end may differ slightly).
    const head = chunk.slice(0, 80);
    const at = head.length >= 20 ? text.indexOf(head) : -1;
    if (at === -1) return null;
    const end = Math.min(text.length, at + chunk.length);
    return [text.slice(0, at), text.slice(at, end), text.slice(end)];
  }
  return [text.slice(0, start), chunk, text.slice(start + chunk.length)];
}
