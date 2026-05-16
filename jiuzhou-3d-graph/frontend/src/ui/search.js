import { searchNodes } from '../api.js';

export function initSearch(onSelect) {
  const input = document.getElementById('search-input');
  const results = document.getElementById('search-results');
  let debounce = null;

  input.addEventListener('input', () => {
    clearTimeout(debounce);
    const q = input.value.trim();
    if (!q) { results.hidden = true; return; }
    debounce = setTimeout(async () => {
      const items = await searchNodes(q);
      results.innerHTML = '';
      if (!items.length) { results.hidden = true; return; }
      items.slice(0, 12).forEach(item => {
        const li = document.createElement('li');
        li.textContent = item.label;
        li.addEventListener('click', () => {
          input.value = item.label;
          results.hidden = true;
          onSelect(item.id);
        });
        results.appendChild(li);
      });
      results.hidden = false;
    }, 200);
  });

  document.addEventListener('click', e => {
    if (!input.contains(e.target) && !results.contains(e.target)) {
      results.hidden = true;
    }
  });
}
