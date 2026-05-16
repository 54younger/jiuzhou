export function computeRaceHighlightSet(nodeDataMap, edges, activeRace, raceMode) {
  if (!activeRace) return null;

  const raceNodeIds = new Set();
  nodeDataMap.forEach((n, id) => {
    const matches = n.race === activeRace ||
      (n.race_category && n.race_category.startsWith(activeRace));
    if (matches && n.type === 'Person') raceNodeIds.add(id);
  });

  if (raceMode === 'person') return raceNodeIds;

  // Story mode: also include events connected to race persons
  const storySet = new Set(raceNodeIds);
  edges.forEach(e => {
    if (raceNodeIds.has(e.source)) storySet.add(e.target);
    if (raceNodeIds.has(e.target)) storySet.add(e.source);
  });
  return storySet;
}
