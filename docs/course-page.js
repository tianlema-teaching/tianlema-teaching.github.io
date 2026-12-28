/* Added to the slides, demos, handouts and practice pages of a course.
   Q goes back: to the course page under the slides, or to the lecture page if this page was opened by itself. */
(() => {
  'use strict';
  const me = document.currentScript, back = me.dataset.back || 'index.html', deck = me.dataset.deck;
  const inStage = window.parent !== window;
  const tell = m => window.parent.postMessage(m, '*');
  const goBack = () => { if (inStage) tell({ stage: 'close' }); else location.assign(back); };
  const typing = t => !!t?.closest?.('input:not([type=range]):not([type=checkbox]):not([type=radio]):not([type=button]),textarea,select,[contenteditable="true"]');

  addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey || typing(e.target)) return;
    const k = e.key.toLowerCase();
    if (k === 'q') { e.preventDefault(); e.stopImmediatePropagation(); goBack(); }
    else if (k === 'f' && inStage) { e.preventDefault(); e.stopImmediatePropagation(); tell({ stage: 'fullscreen' }); }
  }, true);

  addEventListener('click', e => {
    const a = e.target.closest?.('a[href]');
    if (!a || !inStage || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    if (a.hasAttribute('data-back')) { e.preventDefault(); e.stopPropagation(); goBack(); return; }
    const here = location.href.split(/[?#]/)[0].replace(/[^/]*$/, ''), there = a.href.split(/[?#]/)[0];
    if (a.target === '_blank' && there.startsWith(here) && there.endsWith('.html')) {   // a demo opens on top, in the same full screen
      e.preventDefault(); e.stopPropagation();
      tell({ stage: 'open', href: a.href, name: a.textContent.trim() });
    }
  }, true);

  if (deck) {
    const lecture = typeof state !== 'undefined' && typeof navigateTo === 'function';      // the slide viewer of the algorithms course
    const at = () => lecture ? state.currentSlideIndex + 1 : (window.viewer?.S?.i ?? 0) + 1;
    const total = () => lecture ? state.slides.length : window.viewer?.S?.slides.length || 0;
    const start = +location.hash.slice(1);
    if (lecture && start > 1 && start <= total()) navigateTo(start - 1);
    let timer = 0;
    const save = () => { clearTimeout(timer); timer = setTimeout(() => { try { localStorage.setItem('slide:' + deck, at() < total() ? at() : 0); } catch { } }, 500); };
    addEventListener('keyup', save); addEventListener('click', save); addEventListener('touchend', save);
  }
})();
