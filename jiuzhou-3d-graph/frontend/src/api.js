// Static deployment: all data loaded from /data/graph.json, all queries run client-side.

let _cache = null;

async function getGraph() {
  if (_cache) return _cache;
  const r = await fetch('/data/graph.json');
  const data = await r.json();

  // Build indexes for O(1) lookup
  data._nodeMap = Object.fromEntries(data.nodes.map(n => [n.id, n]));
  data._adjList = {};
  for (const e of data.edges) {
    (data._adjList[e.source] ??= []).push(e);
    (data._adjList[e.target] ??= []).push(e);
  }

  _cache = data;
  return _cache;
}

export async function fetchGraph() {
  return getGraph();
}

export async function fetchNode(id) {
  const g = await getGraph();
  const center = g._nodeMap[id];
  if (!center) return null;
  const edges = g.edges.filter(e => e.source === id || e.target === id);
  const neighborIds = new Set(edges.map(e => e.source === id ? e.target : e.source));
  const neighbors = [...neighborIds].map(nid => g._nodeMap[nid]).filter(Boolean);
  return { center, neighbors, edges };
}

export async function searchNodes(q) {
  if (!q) return [];
  const g = await getGraph();
  const ql = q.toLowerCase();
  return g.nodes
    .filter(n => n.label.toLowerCase().includes(ql))
    .slice(0, 20)
    .map(n => ({ id: n.id, label: n.label, type: n.type }));
}

export async function fetchPath(source, target, maxHops = 5) {
  const g = await getGraph();
  if (source === target) return { found: true, nodes: [g._nodeMap[source]], edges: [] };

  const queue = [[source, [source]]];
  const visited = new Set([source]);

  while (queue.length) {
    const [cur, path] = queue.shift();
    if (path.length - 1 >= maxHops) continue;
    for (const e of (g._adjList[cur] ?? [])) {
      const nb = e.source === cur ? e.target : e.source;
      if (nb === target) {
        const pathIds = [...path, nb];
        const pathEdges = [];
        for (let i = 0; i < pathIds.length - 1; i++) {
          const s = pathIds[i], t = pathIds[i + 1];
          const edge = g.edges.find(
            e => (e.source === s && e.target === t) || (e.source === t && e.target === s)
          );
          if (edge) pathEdges.push(edge);
        }
        return { found: true, nodes: pathIds.map(id => g._nodeMap[id]).filter(Boolean), edges: pathEdges };
      }
      if (!visited.has(nb)) {
        visited.add(nb);
        queue.push([nb, [...path, nb]]);
      }
    }
  }

  return { found: false, nodes: [], edges: [] };
}
