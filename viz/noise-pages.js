/* Helpers shared by noise-overview.html and noise-policy.html. */
'use strict';
const P = window.NOISE_PAGES, M = P.metrics, $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^https?:\/\//.test(u) ? esc(u) : '#';
const out = (u, t) => `<a href="${safeUrl(u)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a>`;
/* Tabs that follow the address bar, so every view can be linked. */
function tabs(list) {
  const all = [...list.querySelectorAll('[role=tab]')];
  const show = (id, push) => {
    const tab = all.find(t => t.dataset.tab === id) || all[0];
    for (const t of all) {
      const on = t === tab;
      t.setAttribute('aria-selected', on); t.tabIndex = on ? 0 : -1;
      $(t.getAttribute('aria-controls')).hidden = !on;
    }
    tab.scrollIntoView?.({block: 'nearest', inline: 'center'});
    if (push) history.replaceState(null, '', '#' + tab.dataset.tab);
  };
  for (const t of all) t.onclick = () => show(t.dataset.tab, true);
  list.onkeydown = e => {
    const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (!step) return;
    e.preventDefault();
    const next = all[(all.indexOf(document.activeElement) + step + all.length) % all.length];
    next.focus(); show(next.dataset.tab, true);
  };
  addEventListener('hashchange', () => show(location.hash.slice(1)));
  show(location.hash.slice(1));
}
