// Onboarding: switch steps in place (links still work without JS).
(() => {
  const root = document.querySelector('.onb');
  if (!root) return;
  const panes = [...root.querySelectorAll('[data-pane]')];
  const links = [...root.querySelectorAll('[data-go]')];
  const prev = root.querySelector('[data-prev]');
  const next = root.querySelector('[data-next]');
  const count = root.querySelector('[data-count]');
  const last = panes.length - 1;
  let cur = Number(root.dataset.step) || 0;

  const show = (i, focus = true) => {
    cur = Math.max(0, Math.min(last, i));
    panes.forEach((p, k) => { p.hidden = k !== cur; });
    links.forEach((a, k) => (k === cur ? a.setAttribute('aria-current', 'step') : a.removeAttribute('aria-current')));
    prev.hidden = cur === 0;
    next.hidden = cur === last;
    prev.href = `/welcome?step=${Math.max(0, cur - 1)}`;
    next.href = `/welcome?step=${Math.min(last, cur + 1)}`;
    count.textContent = `Step ${cur + 1} of ${panes.length}`;
    history.replaceState(null, '', `/welcome?step=${cur}`);
    if (focus) {
      const h = panes[cur].querySelector('h1');
      h.setAttribute('tabindex', '-1');
      h.focus({ preventScroll: true });
      window.scrollTo({ top: 0 });
    }
  };
  links.forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); show(Number(a.dataset.go)); }));
  prev.addEventListener('click', (e) => { e.preventDefault(); show(cur - 1); });
  next.addEventListener('click', (e) => { e.preventDefault(); show(cur + 1); });
  document.addEventListener('keydown', (e) => {
    if (e.target.closest('input, textarea, select')) return;
    if (e.key === 'ArrowRight') show(cur + 1);
    if (e.key === 'ArrowLeft') show(cur - 1);
  });
})();
