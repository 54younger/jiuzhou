export function initWorkSelector(works, onWorkChange) {
  const select = document.getElementById('work-selector');
  works.forEach(w => {
    const opt = document.createElement('option');
    opt.value = w;
    opt.textContent = w;
    select.appendChild(opt);
  });
  const allOpt = document.createElement('option');
  allOpt.value = '';
  allOpt.textContent = '全部作品';
  select.appendChild(allOpt);

  select.addEventListener('change', () => onWorkChange(select.value));
  onWorkChange(select.value);
}
