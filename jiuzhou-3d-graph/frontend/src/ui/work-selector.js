export function initWorkSelector(works, onWorkChange) {
  const container  = document.getElementById('work-selector');
  const defaultWork = works.includes('缥缈录') ? '缥缈录' : (works[0] ?? '');
  let activeWork    = defaultWork;

  [...works, ''].forEach(w => {
    const btn = document.createElement('button');
    btn.className   = 'work-pill' + (w === activeWork ? ' active' : '');
    btn.textContent = w || '全部';
    btn.dataset.work = w;
    btn.addEventListener('click', () => {
      if (activeWork === w) return;
      activeWork = w;
      container.querySelectorAll('.work-pill').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      onWorkChange(w);
    });
    container.appendChild(btn);
  });
}
