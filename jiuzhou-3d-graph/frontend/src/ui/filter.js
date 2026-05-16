export function initRaceFilter(raceCategoryList, raceColors, onRaceChange) {
  const container = document.getElementById('race-filter-list');
  let activeRace  = null;

  const EXCLUDE = new Set(['事件', '人物', '']);
  const races = raceCategoryList
    .filter(cat => cat.endsWith('人物') && cat !== '人物')
    .map(cat => ({ race: cat.replace('人物', '').trim() }))
    .filter(r => r.race.length > 0 && !EXCLUDE.has(r.race));

  races.forEach(({ race }) => {
    const btn = document.createElement('button');
    btn.className    = 'race-btn';
    btn.dataset.race = race;

    const dot = document.createElement('span');
    dot.className = 'race-dot';
    const col = raceColors?.[race];
    if (col) dot.style.background = `#${col.getHexString()}`;

    const label = document.createElement('span');
    label.textContent = race;

    btn.appendChild(dot);
    btn.appendChild(label);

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
