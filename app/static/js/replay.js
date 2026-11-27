(() => {
  const data = document.getElementById('steps-data');
  if (!data) return;
  const steps = JSON.parse(data.textContent);
  const $ = (id) => document.getElementById(id);
  const img = $('shot'), hl = $('hl'), scrub = $('scrub'), list = $('transcript');
  const level = (s) => {
    if (s.outcome === 'done') return 'done';
    if (s.outcome === 'abandoned') return 'abandoned';
    const h = (s.events || []).reduce((a, e) => a + Math.max(e.cost || 0, 0.25), 0);
    return h <= 0.05 ? 'l0' : h < 1 ? 'l1' : h < 2.2 ? 'l2' : h < 3.6 ? 'l3' : 'l4';
  };
  const OP = { click: 'Clicked', keyboard: 'Pressed Enter on', fill: 'Filled in', blocked: 'Couldn’t use', abandon: 'Gave up', done: 'Finished' };
  const describe = (s) => {
    const a = s.action || {};
    let t = `${OP[a.op] || a.op} ${a.op === 'abandon' || a.op === 'done' ? '' : '“' + (a.label || '') + '”'}`;
    if (a.op === 'abandon') t = `Gave up: ${a.label}`;
    if (a.op === 'done') t = 'Reached the goal';
    if (a.tabs) t += ` after ${a.tabs} Tab presses`;
    return t;
  };
  const prettyEv = (t) => t.replace(/_/g, ' ');
  const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  steps.forEach((s, i) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.className = level(s);
    b.setAttribute('aria-label', `Step ${i + 1}: ${describe(s)}`);
    b.title = `Step ${i + 1}: ${describe(s)}`;
    b.addEventListener('click', () => go(i));
    scrub.appendChild(b);
    const li = document.createElement('li');
    li.className = 'tline';
    li.tabIndex = 0;
    const fills = (s.fills || []).filter((f) => f.semantic !== 'choice');
    li.innerHTML = `<span class="i num">${i + 1}</span><div>
      <div class="act">${esc(describe(s))}${s.stage ? ` <span class="muted">on ${esc(s.stage)}</span>` : ''}</div>
      ${s.thought ? `<div class="voice">${esc(s.thought)}</div>` : ''}
      ${fills.length ? `<div class="fills">Typed ${fills.map((f) => esc(f.label.replace(/\*$/, ''))).join(', ')}</div>` : ''}
      ${(s.events || []).length ? `<div class="evs">${s.events.map((e) => `<span class="chip ${e.cost >= 2 ? 'bad' : e.cost > 0.4 ? 'warn' : ''}">${esc(prettyEv(e.type))}</span>`).join('')}</div>` : ''}
    </div>`;
    li.addEventListener('click', () => go(i, false));
    li.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(i, false); } });
    list.appendChild(li);
  });

  let cur = 0, timer = null;
  function go(i, scroll = true) {
    cur = Math.max(0, Math.min(steps.length - 1, i));
    const s = steps[cur];
    img.src = s.screenshot;
    img.alt = `Screenshot of step ${cur + 1}: ${describe(s)}`;
    $('addr').textContent = s.url || '';
    const vp = s.viewport || { w: 1280, h: 800 };
    if (s.bbox && s.bbox.w) {
      hl.hidden = false;
      hl.style.left = `${(s.bbox.x / vp.w) * 100}%`;
      hl.style.top = `${(s.bbox.y / vp.h) * 100}%`;
      hl.style.width = `${(s.bbox.w / vp.w) * 100}%`;
      hl.style.height = `${(s.bbox.h / vp.h) * 100}%`;
      hl.dataset.label = describe(s);
      hl.classList.toggle('blocked', s.outcome === 'blocked');
    } else hl.hidden = true;
    [...scrub.children].forEach((b, j) => (j === cur ? b.setAttribute('aria-current', 'step') : b.removeAttribute('aria-current')));
    [...list.children].forEach((li, j) => (j === cur ? li.setAttribute('aria-current', 'step') : li.removeAttribute('aria-current')));
    if (scroll) {
      const li = list.children[cur];
      const top = li.offsetTop - list.offsetTop;
      if (top < list.scrollTop || top + li.offsetHeight > list.scrollTop + list.clientHeight) list.scrollTo({ top: top - 12, behavior: 'smooth' });
    }
    $('stepno').textContent = `Step ${cur + 1} of ${steps.length}${s.title ? ', ' + s.title : ''}`;
    $('stepact').textContent = `About ${Math.round(s.elapsed || 0)}s in`;
    const pm = s.patience_max || 10;
    $('g-pat').textContent = `${Math.round((s.patience / pm) * 100)}%`;
    $('g-pat-bar').style.width = `${(s.patience / pm) * 100}%`;
    $('g-pat-bar').parentElement.classList.toggle('low', s.patience / pm < 0.3);
    $('g-sen').textContent = `${Math.round(s.sentiment * 100)}%`;
    $('g-sen-bar').style.width = `${s.sentiment * 100}%`;
    $('g-sen-bar').parentElement.classList.toggle('low', s.sentiment < 0.3);
    const u = new URL(location.href);
    u.searchParams.set('step', cur);
    history.replaceState(null, '', u);
  }
  const stop = () => { clearInterval(timer); timer = null; $('play').textContent = 'Play'; };
  $('play').addEventListener('click', () => {
    if (timer) return stop();
    if (cur >= steps.length - 1) go(0);
    $('play').textContent = 'Pause';
    timer = setInterval(() => { if (cur >= steps.length - 1) return stop(); go(cur + 1); }, 2200);
  });
  $('prev').addEventListener('click', () => { stop(); go(cur - 1); });
  $('next').addEventListener('click', () => { stop(); go(cur + 1); });
  document.addEventListener('keydown', (e) => {
    if (['INPUT', 'TEXTAREA', 'SELECT'].includes(document.activeElement.tagName)) return;
    if (e.key === 'ArrowRight') { stop(); go(cur + 1); }
    if (e.key === 'ArrowLeft') { stop(); go(cur - 1); }
  });
  go(Math.min(window.REPLAY_START || 0, steps.length - 1));
})();
