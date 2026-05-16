export function initRaceFilter(raceCategoryList, onRaceChange) {
  const container = document.getElementById('race-filter-list');
  let activeRace = null;

  // Extract race name from category string like "蛮族人物" -> "蛮族"
  // Filter out non-race categories like "事件", "人物"
  const EXCLUDE = new Set(['事件', '人物', '']);
  const races = raceCategoryList
    .filter(cat => cat.endsWith('人物') && cat !== '人物')
    .map(cat => ({
      category: cat,
      race: cat.replace('人物', '').trim(),
    }))
    .filter(r => r.race.length > 0 && !EXCLUDE.has(r.race));

  races.forEach(({ category, race }) => {
    const btn = document.createElement('button');
    btn.className = 'race-btn';
    btn.dataset.race = race;
    btn.innerHTML = `<span>${category}</span>`;
    btn.addEventListener('click', () => {
      if (activeRace === race) {
        activeRace = null;
        btn.classList.remove('active');
      } else {
        container.querySelectorAll('.race-btn').forEach(b => b.classList.remove('active'));
        activeRace = race;
        btn.classList.add('active');
      }
      onRaceChange(activeRace);
    });
    container.appendChild(btn);
  });
}
