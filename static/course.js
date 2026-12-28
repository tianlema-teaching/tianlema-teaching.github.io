/* Course pages: which class is next, slides on top of the page, videos that load on click.
   Plain script, no modules and no requests, so the pages also work from a copy on disk (file://). */
(() => {
  'use strict';

  /* ---- Next class: today's class until midnight, then the next one. ?date=2027-02-08 for a test. ---- */
  const next = document.getElementById('next');
  if (next) {
    const cards = [...next.querySelectorAll('article')];
    const wanted = new URLSearchParams(location.search).get('date');
    const now = new Date(), two = n => String(n).padStart(2, '0');
    const today = /^\d{4}-\d{2}-\d{2}$/.test(wanted || '') ? wanted : `${now.getFullYear()}-${two(now.getMonth() + 1)}-${two(now.getDate())}`;
    let found = cards.findIndex(c => c.dataset.date >= today);
    if (found < 0) found = cards.length - 1;                      // the last card says that the term is over
    let shown = found;
    const [earlier, later] = next.querySelectorAll('.steps button');
    const show = () => {
      cards.forEach((c, i) => { c.hidden = i !== shown; });
      const card = cards[shown], word = card.querySelector('.when strong');
      if (word) word.textContent = shown < found ? 'Earlier class' : shown > found ? 'Later class' : card.dataset.date === today ? 'Today' : found === 0 ? 'First class' : 'Next class';
      earlier.disabled = shown === 0;
      later.disabled = shown >= cards.length - 1;
    };
    earlier.addEventListener('click', () => { shown--; show(); });
    later.addEventListener('click', () => { shown++; show(); });
    next.querySelector('.steps').hidden = false;
    show();
    const row = document.querySelector(`.schedule tr[data-date="${cards[found].dataset.date}"]`);
    if (row) { row.classList.add('is-next'); row.setAttribute('aria-current', 'date'); }
  }

  /* ---- "Continue at slide n": the slides remember their last position in this browser ---- */
  const memory = deck => { try { return +localStorage.getItem('slide:' + deck) || 0; } catch { return 0; } };
  const offerResume = () => document.querySelectorAll('a[data-resume]').forEach(a => {
    const n = memory(a.dataset.resume);
    a.hidden = n < 3;
    a.textContent = `Continue at slide ${n}`;
    a.href = a.href.split('#')[0] + '#' + n;
  });
  offerResume();

  /* ---- The stage: slides and demos in a frame on top of the page ---- */
  let stage = null, opener = null, tipTimer = 0;
  const frames = () => [...stage.querySelectorAll('iframe')];
  const top = () => frames().at(-1);
  const focusTop = () => { const f = top(); if (f) { f.focus(); try { f.contentWindow.focus(); } catch { } } };
  const fullscreen = () => {
    if (document.fullscreenElement) document.exitFullscreen().catch(() => { });
    else stage?.requestFullscreen?.().catch(() => { });
  };
  function tip(text) {
    clearTimeout(tipTimer);
    stage.querySelector('.stage-tip')?.remove();
    const t = document.createElement('div');
    t.className = 'stage-tip'; t.setAttribute('role', 'status'); t.textContent = text;
    stage.append(t);
    tipTimer = setTimeout(() => t.remove(), 3500);
  }
  function push(href, name) {
    const f = document.createElement('iframe');
    f.src = href; f.title = name; f.allow = 'fullscreen; autoplay; clipboard-write';
    f.addEventListener('load', focusTop);
    frames().forEach(old => { old.style.visibility = 'hidden'; });
    stage.querySelector('.stage-frames').append(f);
    label();
  }
  function label() {
    const f = top();
    stage.querySelector('.name').textContent = f.title;
    stage.querySelector('a').href = f.src;
    stage.querySelector('.back').textContent = frames().length > 1 ? '‹ Back to the slides (Q)' : '‹ Back to the page (Q)';
  }
  function openStage(link, full) {
    opener = link;
    stage = document.createElement('div');
    stage.className = 'stage'; stage.setAttribute('role', 'dialog'); stage.setAttribute('aria-modal', 'true'); stage.setAttribute('aria-label', 'Slides');
    stage.innerHTML = '<div class="stage-bar"><button type="button" class="btn back"></button><span class="name"></span>' +
      '<button type="button" class="btn quiet full">Full screen (F)</button><a class="btn quiet wide" target="_blank">New tab</a></div><div class="stage-frames"></div>';
    stage.querySelector('.back').addEventListener('click', pop);
    stage.querySelector('.full').addEventListener('click', () => { fullscreen(); focusTop(); });
    document.body.append(stage);
    document.body.classList.add('stage-open');
    push(link.href, link.dataset.name || link.textContent.trim());
    if (!matchMedia('(max-width: 700px)').matches) {               // a phone has no Q key: it keeps the bar with the Back button
      if (full) fullscreen();
      tip('Press Q to go back to the page');
    }
    try { history.pushState({ stage: 1 }, ''); } catch { }
  }
  function pop() {                                                // one step back: a demo to its slides, the slides to the page
    if (!stage) return;
    if (frames().length > 1) { top().remove(); top().style.visibility = ''; label(); focusTop(); return; }
    close();
    if (history.state?.stage) history.back();
  }
  function close() {
    if (!stage) return;
    if (document.fullscreenElement) document.exitFullscreen().catch(() => { });
    clearTimeout(tipTimer);
    stage.remove(); stage = null;
    document.body.classList.remove('stage-open');
    offerResume();
    opener?.focus();
  }
  addEventListener('popstate', close);                            // the browser's Back button closes the slides too
  addEventListener('message', e => {
    if (!stage || !e.data || !e.data.stage || !frames().some(f => f.contentWindow === e.source)) return;
    if (e.data.stage === 'close') pop();
    else if (e.data.stage === 'fullscreen') fullscreen();
    else if (e.data.stage === 'open' && typeof e.data.href === 'string' && !/^\s*(javascript|data):/i.test(e.data.href)) push(e.data.href, String(e.data.name || 'Demo'));
  });
  addEventListener('keydown', e => {
    if (!stage || e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (k === 'q') { e.preventDefault(); pop(); }
    else if (k === 'f') { e.preventDefault(); fullscreen(); focusTop(); }
    else if (k.startsWith('arrow') || k === ' ') { if (!e.target.closest('.stage-bar') || k !== ' ') focusTop(); }
  });

  /* ---- Clicks: slides and demos on the stage, videos in place ---- */
  document.addEventListener('click', e => {
    if (e.defaultPrevented || e.button || e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
    const link = e.target.closest('a[data-stage]');
    if (link) { e.preventDefault(); openStage(link, link.dataset.stage === 'full'); return; }
    const video = e.target.closest('button[data-video]');
    if (video) {
      const f = document.createElement('iframe');
      f.src = video.dataset.video; f.title = video.dataset.name; f.allow = 'autoplay; fullscreen'; f.allowFullscreen = true;
      f.addEventListener('load', () => f.focus());
      video.replaceWith(f);
      f.scrollIntoView({ block: 'nearest' });
    }
  });
})();
