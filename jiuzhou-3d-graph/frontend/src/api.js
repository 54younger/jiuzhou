// Empty string = same origin (backend serves frontend).
// Set window.JIUZHOU_CONFIG.apiBase in config.js only when using a remote backend.
const BASE = window.JIUZHOU_CONFIG?.apiBase ?? '';

export async function fetchGraph() {
  const r = await fetch(`${BASE}/api/graph`);
  return r.json();
}

export async function fetchNode(id) {
  const r = await fetch(`${BASE}/api/node/${encodeURIComponent(id)}`);
  return r.json();
}

export async function fetchPath(source, target) {
  const r = await fetch(`${BASE}/api/path?source=${encodeURIComponent(source)}&target=${encodeURIComponent(target)}`);
  return r.json();
}

export async function searchNodes(q) {
  const r = await fetch(`${BASE}/api/search?q=${encodeURIComponent(q)}`);
  return r.json();
}
