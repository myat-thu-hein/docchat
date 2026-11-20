/**
 * Tiny shared flag: "the server is waking up". Set by the API client while it waits
 * for a sleeping backend (free hosting), read by the on-screen notice.
 */
type Listener = () => void;

let waking = false;
const listeners = new Set<Listener>();

export function setServerWaking(value: boolean): void {
  if (waking === value) return;
  waking = value;
  listeners.forEach((listener) => listener());
}

export function isServerWaking(): boolean {
  return waking;
}

export function subscribeServerStatus(listener: Listener): () => void {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
