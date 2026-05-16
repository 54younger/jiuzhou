export function showDetailPanel(nodeData, edges, nodeDataMap, onRelationClick) {
  const panel = document.getElementById('detail-panel');
  const content = document.getElementById('detail-content');

  const typeCN = nodeData.type === 'Person' ? '人物' : '事件';
  const raceStr = nodeData.race || nodeData.race_category || '';
  const eraStr = nodeData.era || '';
  const factionStr = nodeData.faction || '';
  const summaryStr = nodeData.summary || nodeData.description || '';
  const worksStr = nodeData.works?.join('、') || '';

  let html = `
    <h2>${nodeData.label}</h2>
    <div class="detail-type">${typeCN}</div>
  `;

  if (raceStr) html += `<div class="detail-prop"><div class="prop-label">种族</div><div class="prop-value">${raceStr}</div></div>`;
  if (eraStr) html += `<div class="detail-prop"><div class="prop-label">时代</div><div class="prop-value">${eraStr}</div></div>`;
  if (factionStr) html += `<div class="detail-prop"><div class="prop-label">阵营</div><div class="prop-value">${factionStr}</div></div>`;
  if (worksStr) html += `<div class="detail-prop"><div class="prop-label">出处</div><div class="prop-value">${worksStr}</div></div>`;
  if (summaryStr) html += `<div class="detail-prop"><div class="prop-label">简介</div><div class="prop-value">${summaryStr}</div></div>`;

  const nodeEdges = edges.filter(e => e.source === nodeData.id || e.target === nodeData.id);
  if (nodeEdges.length > 0) {
    html += `<div class="detail-divider"></div><div class="rel-section-title">关系（${nodeEdges.length}）</div>`;
    const shown = nodeEdges.slice(0, 30);
    shown.forEach(e => {
      const otherId = e.source === nodeData.id ? e.target : e.source;
      const otherNode = nodeDataMap.get(otherId);
      const otherLabel = otherNode?.label || otherId;
      html += `<div class="rel-item" data-target="${otherId}">
        <span class="rel-type">${e.relation}</span>
        <span class="rel-target">${otherLabel}</span>
      </div>`;
    });
    if (nodeEdges.length > 30) {
      html += `<div style="color:var(--text-muted);font-size:12px;padding:6px 0">还有 ${nodeEdges.length - 30} 条关系…</div>`;
    }
  }

  content.innerHTML = html;
  panel.classList.remove('hidden');

  content.querySelectorAll('.rel-item').forEach(el => {
    el.addEventListener('click', () => {
      onRelationClick(el.dataset.target);
    });
  });
}

export function hideDetailPanel() {
  const panel = document.getElementById('detail-panel');
  panel.classList.add('hidden');
}
