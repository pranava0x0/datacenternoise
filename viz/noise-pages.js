/* Helpers shared by noise-overview.html and noise-policy.html. */
'use strict';
const P = window.NOISE_PAGES, M = P.metrics, $ = id => document.getElementById(id);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeUrl = u => /^https?:\/\//.test(u) ? esc(u) : '#';
const out = (u, t) => `<a href="${safeUrl(u)}" target="_blank" rel="noopener noreferrer">${esc(t)}</a>`;
/* Shows the part of the page named in the address, so every part can be linked. The header marks it. */
function sections(titles) {
  const show = () => {
    const id = titles[location.hash.slice(1)] ? location.hash.slice(1) : Object.keys(titles)[0];
    for (const k in titles) $('p-' + k).hidden = k !== id;
    $('title').textContent = titles[id];
    document.title = titles[id] + ' · Data center noise';
  };
  addEventListener('hashchange', () => { show(); scrollTo(0, 0); });
  show();
}
