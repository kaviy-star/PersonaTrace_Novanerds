(() => {
  const form = document.getElementById('newform');
  if (!form) return;
  const showTarget = () => {
    const kind = form.querySelector('input[name=target_kind]:checked')?.value || 'demo';
    form.querySelectorAll('[data-show]').forEach((el) => { el.hidden = el.dataset.show !== kind; });
    form.querySelector('#url').required = kind === 'url';
    form.querySelector('#goal').required = kind === 'url';
    count();
  };
  const count = () => {
    const n = form.querySelectorAll('input[name=personas]:checked').length;
    const note = document.getElementById('count-note');
    const max = Number(form.dataset.max) || 12;
    note.textContent = !n ? 'Choose at least one persona.' : n > max ? `Choose up to ${max} personas.` : `${n} persona${n === 1 ? '' : 's'}, each in their own browser.`;
    form.querySelector('button[type=submit]').disabled = n === 0 || n > max;
  };
  form.addEventListener('change', (e) => {
    if (e.target.name === 'target_kind') showTarget();
    if (e.target.name === 'personas') count();
  });
  form.querySelector('[data-select-all]')?.addEventListener('click', () => {
    const boxes = [...form.querySelectorAll('input[name=personas]')];
    const all = boxes.every((b) => b.checked);
    boxes.forEach((b) => { b.checked = !all; });
    count();
  });
  if (location.hash === '#target-url') form.querySelector('#target-url').checked = true;
  form.addEventListener('submit', () => {
    const b = form.querySelector('button[type=submit]');
    b.textContent = 'Starting browsers…';
    b.disabled = true;
  });
  showTarget();
})();
