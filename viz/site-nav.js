/* The header shared by every noise page. Row one shows the section, row two the page inside it. */
(() => {
  'use strict';
  const MAP = [
    ['Check a site', [['Noise maps', 'noise.html'], ['US map', 'national.html'], ['Test a proposal', 'screener.html']]],
    ['Understand', [['Findings', 'noise-overview.html#findings'], ['Complaint records', 'complaints.html'], ['Modeling', 'noise-overview.html#modeling'], ['Ordinances', 'noise-overview.html#ordinances'], ['Setbacks', 'noise-overview.html#setbacks']]],
    ['Take action', [['Recommended rules', 'noise-policy.html']]],
  ];
  const file = location.pathname.split('/').pop() || 'noise.html';
  const section = MAP.find(([, pages]) => pages.some(([, to]) => to.split('#')[0] === file)) || MAP[0];
  const here = () => {
    const mine = section[1].filter(([, to]) => to.split('#')[0] === file);
    return mine.find(([, to]) => to.endsWith(location.hash) && location.hash) || mine[0];
  };
  const style = document.createElement('style');
  style.textContent = `
    .site-head {background:#103f43;color:#fff;font:600 15px/1.2 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
    .site-head > div, .site-sub > div {max-width:1480px;margin:0 auto;padding:0 20px;display:flex;align-items:stretch;box-sizing:border-box}
    .site-head a, .site-sub a {color:inherit;text-decoration:none;display:flex;align-items:center}
    .site-head .brand {font:500 20px/1 Georgia,serif;letter-spacing:-.02em;margin-right:28px;min-height:54px;white-space:nowrap}
    .site-head nav {display:flex;gap:4px;align-items:flex-end}
    .site-head nav a {min-height:46px;padding:0 18px;border-radius:10px 10px 0 0;color:#d3e8e3}
    .site-head nav a:hover {background:#1b5357;color:#fff}
    .site-head nav a[aria-current] {background:var(--panel,var(--surface,#fff));color:var(--ink,var(--text,#17212b))}
    .site-head .all {margin-left:auto;font-size:13px;font-weight:500;color:#d3e8e3;min-height:44px;align-self:center}
    .site-sub {background:var(--panel,var(--surface,#fff));color:var(--mute,var(--text2,#55626f));border-bottom:1px solid var(--line,#d5dbe1);font:600 14px/1.2 -apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,Arial,sans-serif}
    .site-sub > div {gap:24px;overflow-x:auto;scrollbar-width:none}
    .site-sub a {min-height:46px;white-space:nowrap;border-bottom:3px solid transparent;border-top:3px solid transparent}
    .site-sub a:hover {color:var(--ink,var(--text,#17212b))}
    .site-sub a[aria-current] {color:var(--ink,var(--text,#17212b));border-bottom-color:#1f8a72}
    .site-head a:focus-visible, .site-sub a:focus-visible {outline:3px solid #f7bd79;outline-offset:-3px}
    main > h1, main .topbar h1 {font:500 clamp(25px,3vw,36px)/1.12 Georgia,serif;letter-spacing:-.025em;margin:8px 0 6px}
    @media (max-width:760px) {
      .site-head > div {flex-wrap:wrap;padding:0 12px} .site-sub > div {padding:0 12px;gap:20px}
      .site-head .brand {min-height:44px;font-size:18px;margin:0} .site-head nav {order:3;width:100%} .site-head nav a {flex:1;justify-content:center;padding:0 6px;min-height:44px;font-size:14px}
    }
    @media print {.site-head, .site-sub {display:none}}`;
  document.head.append(style);
  const link = ([label, to], on) => `<a href="${to}"${on ? ` aria-current="${on}"` : ''}>${label}</a>`;
  document.currentScript.insertAdjacentHTML('beforebegin',
    `<header class="site-head"><div><a class="brand" href="noise.html">Data center noise</a><nav aria-label="Sections">${MAP.map(s => link([s[0], s[1][0][1]], s === section && 'true')).join('')}</nav><a class="all" href="https://datacentermodeling.vercel.app/">All projects</a></div></header>` +
    `<nav class="site-sub" aria-label="${section[0]}"><div></div></nav>`);
  const row = document.querySelector('.site-sub > div');
  const mark = () => {
    const now = here(), focus = document.activeElement?.getAttribute?.('href');
    row.innerHTML = section[1].map(p => link(p, p === now && 'page')).join('');
    const on = row.querySelector('[aria-current]');
    if (on) row.scrollLeft = Math.max(0, on.offsetLeft - row.offsetLeft - 60);
    if (focus) [...row.children].find(a => a.getAttribute('href') === focus)?.focus({ preventScroll: true });
  };
  mark();
  addEventListener('hashchange', mark);
})();
