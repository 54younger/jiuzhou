// 密度档位：疏 / 中 / 密 — 同时调节节点大小 + 边粗细
const DENSITY_LEVELS = [
  { key: 'sparse', label: '疏', nodeScale: 0.6, edgeScale: 0.65 },
  { key: 'medium', label: '中', nodeScale: 1.0, edgeScale: 1.0  },
  { key: 'dense',  label: '密', nodeScale: 1.5, edgeScale: 1.5  },
];

export function initDensityControl(onDensityChange) {
  const container = document.getElementById('density-control');
  if (!container) return;

  let activeKey = 'medium';

  DENSITY_LEVELS.forEach(level => {
    const btn = document.createElement('button');
    btn.className   = 'density-btn' + (level.key === activeKey ? ' active' : '');
    btn.textContent = level.label;

    btn.addEventListener('click', () => {
      if (activeKey === level.key) return;
      activeKey = level.key;
      container.querySelectorAll('.density-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      onDensityChange(level);
    });
    container.appendChild(btn);
  });
}
