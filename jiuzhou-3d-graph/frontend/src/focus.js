export function computeFocusWeights(nodeDataMap, focusWork) {
  const weights = new Map();
  nodeDataMap.forEach((n, id) => {
    if (!focusWork) {
      weights.set(id, 1.0);
      return;
    }
    const inWork = n.works && n.works.includes(focusWork);
    weights.set(id, inWork ? 1.0 : 0.1);
  });
  return weights;
}
