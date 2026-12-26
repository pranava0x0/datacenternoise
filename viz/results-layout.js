/* Keep scenario editing after results on narrow screens, with native disclosure semantics. */
(() => {
  'use strict';
  const editor = document.querySelector('[data-scenario-editor]');
  if (!editor) return;
  const compact = matchMedia('(max-width:960px)');
  const state = editor.querySelector('[data-scenario-state]');
  const value = id => document.getElementById(id)?.value || '';
  const selected = id => document.getElementById(id)?.selectedOptions?.[0]?.textContent || '';
  function describe() {
    state.textContent = editor.dataset.scenarioEditor === 'proposal'
      ? `${value('itmw')} MW · ${selected('mode').split(' (')[0]} · ${value('ord_night')} dB(A) night`
      : `${selected('mode')} · ${value('lim')} dB(A) limit`;
  }
  function size() { editor.open = !compact.matches; }
  size();
  compact.addEventListener('change', size);
  document.addEventListener('change', describe);
  document.addEventListener('input', describe);
  // Site selectors load asynchronously. Observe option changes, never our own summary.
  editor.querySelectorAll('select').forEach(el => new MutationObserver(describe).observe(el, {childList:true, subtree:true, characterData:true}));
  const returnButton = editor.querySelector('[data-return-results]');
  // Keep the active input focused until click. In WebKit, blur can move the
  // form between mouse-down and mouse-up and send click to its old position.
  returnButton?.addEventListener('mousedown', event => event.preventDefault());
  returnButton?.addEventListener('click', () => {
    const result = document.querySelector('[data-primary-result]');
    result?.focus({preventScroll:true});
    if (compact.matches) editor.open = false;
    result?.scrollIntoView({block:'start', behavior:matchMedia('(prefers-reduced-motion:reduce)').matches ? 'instant' : 'smooth'});
  });
  describe();
})();
