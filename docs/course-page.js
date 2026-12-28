/* Added to the slides, demos, handouts and practice pages of a course.
   Q goes back: to the course page under the slides, or to the lecture page if this page was opened by itself. */
(() => {
  'use strict';
  const me = document.currentScript;
  if (me.dataset.only && !new URLSearchParams(location.search).has(me.dataset.only)) return;      // a film inside a page keeps its own keys
  const back = me.dataset.back || 'index.html', deck = me.dataset.deck;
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

    /* A slide that has a film (key V) or an interactive picture (key Y: try it yourself) shows a button for it. It opens over the slides; Q comes back. */
    const tries = JSON.parse(me.dataset.tries || '[]');
    if (tries.length && !new URLSearchParams(location.search).has('handout')) {
      const box = document.createElement('div');
      box.className = 'course-try';
      box.innerHTML = '<style>.course-try{position:fixed;left:16px;bottom:14px;z-index:60;display:flex;flex-direction:column;gap:8px;align-items:flex-start}' +
        '.course-try a{font:600 16px/1.3 system-ui,sans-serif;color:#fff;background:#b3400e;border:2px solid #fff;border-radius:22px;padding:7px 16px;text-decoration:none;max-width:70vw}' +
        '.course-try a:focus-visible{outline:3px solid #fae232;outline-offset:2px}@media print{.course-try{display:none}}</style>';
      document.body.append(box);
      let shown = 0;
      const offer = () => {
        const n = at();
        if (n === shown) return;
        shown = n;
        box.querySelectorAll('a').forEach(a => a.remove());
        for (const [, href, title, letter] of tries.filter(t => t[0] === n)) {
          const a = document.createElement('a');
          a.href = href; a.dataset.key = letter; a.title = 'Key ' + letter; a.textContent = (letter === 'V' ? 'Watch: ' : 'Try it: ') + title;
          a.addEventListener('click', e => {
            e.stopPropagation();
            if (!inStage || e.ctrlKey || e.metaKey || e.shiftKey) return;
            e.preventDefault(); tell({ stage: 'open', href: a.href, name: title });
          });
          box.append(a);
        }
      };
      offer(); setInterval(offer, 250);
      addEventListener('keydown', e => {
        const first = box.querySelector(`a[data-key="${/^[yv]$/i.test(e.key) ? e.key.toUpperCase() : '-'}"]`);
        if (first && !e.ctrlKey && !e.metaKey && !e.altKey && !typing(e.target)) { e.preventDefault(); e.stopImmediatePropagation(); first.click(); }
      }, true);
    }
  }
})();
