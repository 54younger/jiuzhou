export function computeRaceHighlightSet(nodeDataMap, edges, activeRace, raceMode) {
  if (!activeRace) return null;

  const raceNodeIds = new Set();
  // Treat 人族 as a superset including 蛮族 and 华族 for highlighting
  const allowedRaces = activeRace === '人族'
    ? new Set(['人族', '蛮族', '华族'])
    : new Set([activeRace]);

  nodeDataMap.forEach((n, id) => {
    const matches = (n.race && allowedRaces.has(n.race)) ||
      (n.race_category && Array.from(allowedRaces).some(r => n.race_category === `${r}人物`));
    if (matches && n.type === 'Person') raceNodeIds.add(id);
  });

  if (raceMode === 'person') return raceNodeIds;

  // Story mode: also include events connected to race persons
  const storySet = new Set(raceNodeIds);
  edges.forEach(e => {
    // Only add connected nodes if they are events — avoid coloring related persons
    if (raceNodeIds.has(e.source)) {
      const tgt = nodeDataMap.get(e.target);
      if (tgt && tgt.type === 'Event') storySet.add(e.target);
    }
    if (raceNodeIds.has(e.target)) {
      const src = nodeDataMap.get(e.source);
      if (src && src.type === 'Event') storySet.add(e.source);
    }
  });

  storySet.forEach(id => {
    const n = nodeDataMap.get(id);
    if (n && n.type === 'Person' && !raceNodeIds.has(id)) storySet.delete(id);
  });
  return storySet;
}
