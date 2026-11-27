(() => {
  // ---------------------------------------------------------- live run view
  const live = document.getElementById('live');
  if (live) {
    const runId = live.dataset.run;
    const tiles = {};
    live.querySelectorAll('[data-session]').forEach((t) => { tiles[t.dataset.session] = t; });
    let done = 0;
    const total = Object.keys(tiles).length;
    const t0 = Number(live.dataset.t0) || Date.now() / 1000;
    const feed = document.getElementById('feed');
    const pipe = document.getElementById('pipe');
    const pmap = window.PMAP || {};
    const names = { orchestrator: 'Orchestrator', auditor: 'Auditor', analyst: 'Analyst', reviewer: 'Reviewer', reporter: 'Reporter' };
    const labels = { waiting: 'waiting', active: 'working', done: 'done', error: 'failed' };
    let audited = 0;
    const stage = (key, state, meta) => {
      const li = pipe && pipe.querySelector(`[data-agent="${key}"]`);
      if (!li) return;
      if (state && !(li.className === 'done' && state === 'active')) {
        li.className = state;
        li.querySelector('[data-state-label]').textContent = labels[state];
      }
      if (meta !== undefined) li.querySelector('[data-meta]').textContent = meta;
    };
    const addTrace = (ev) => {
      if (!feed) return;
      const [kind, pid] = ev.agent.split(':');
      const p = kind === 'persona' ? pmap[pid] : null;
      const li = document.createElement('li');
      li.className = `ag-${kind} new`;
      const ft = document.createElement('span'); ft.className = 'ft num'; ft.textContent = `${Math.max(0, ev.ts - t0).toFixed(1)}s`;
      const fa = document.createElement('span'); fa.className = 'fa';
      if (p) {
        const a = document.createElement(p.photo ? 'img' : 'span'); a.className = 'av sm'; a.style.setProperty('--c', p.color);
        if (p.photo) { a.src = p.photo; a.alt = ''; } else { a.textContent = p.initials; a.setAttribute('aria-hidden', 'true'); }
        fa.appendChild(a);
      }
      else { const g = document.createElement('span'); g.className = 'glyph'; g.setAttribute('aria-hidden', 'true'); fa.appendChild(g); }
      const fx = document.createElement('span'); fx.className = 'fx';
      const b = document.createElement('b'); b.textContent = p ? p.name.split(' ')[0] : (names[kind] || kind);
      const fv = document.createElement('span'); fv.className = 'fv'; fv.textContent = ev.action;
      const fd = document.createElement('span'); fd.className = 'fd'; fd.textContent = ev.detail || '';
      fx.append(b, ' ', fv, ' ', fd);
      li.append(ft, fa, fx);
      feed.appendChild(li);
      feed.scrollTop = feed.scrollHeight;
      if (kind === 'persona') stage('persona', 'active');
      if (kind === 'auditor' && ev.action === 'audited') { audited += 1; stage('auditor', 'active', `${audited} page${audited === 1 ? '' : 's'}`); }
      if (kind === 'analyst') { stage('orchestrator', 'active'); stage('persona', 'done'); stage('auditor', 'done'); stage('analyst', 'active'); }
      if (kind === 'reviewer') { stage('analyst', 'done'); stage('reviewer', ev.action === 'approved' ? 'done' : 'active'); }
      if (kind === 'reporter') { stage('analyst', 'done'); stage('reviewer', 'done'); stage('reporter', 'done'); }
    };
    audited = feed ? feed.querySelectorAll('.ag-auditor').length : 0;
    const es = new EventSource(`/api/runs/${runId}/stream`);
    es.onmessage = (m) => {
      const ev = JSON.parse(m.data);
      if (ev.kind === 'agent') { if (ev.ts > Number(feed?.dataset.last || 0)) addTrace(ev); return; }
      if (ev.kind === 'analyzing') { stage('persona', 'done'); stage('auditor', 'done'); stage('analyst', 'active'); }
      const t = tiles[ev.session_id];
      if (ev.kind === 'session_started' && t) t.querySelector('[data-state]').textContent = 'Running';
      if (ev.kind === 'step' && t) {
        if (ev.screenshot) {
          const shot = t.querySelector('.shot');
          let img = shot.querySelector('img');
          if (!img) { shot.innerHTML = ''; img = document.createElement('img'); img.alt = ''; shot.appendChild(img); }
          img.src = ev.screenshot;
        }
        if (ev.thought) t.querySelector('[data-thought]').textContent = ev.thought;
        t.querySelector('[data-step]').textContent = `${ev.idx + 1} steps`;
        t.querySelector('[data-state]').textContent = ev.action ? `${ev.outcome === 'abandoned' ? 'Gave up' : ev.outcome === 'done' ? 'Finished' : 'Now'}: ${ev.action}` : 'Running';
        const pct = Math.max(0, Math.min(100, (ev.patience / (ev.patience_max || 10)) * 100));
        const bar = t.querySelector('[data-patience]');
        bar.style.width = `${pct}%`;
        bar.parentElement.classList.toggle('low', pct < 30);
      }
      if (ev.kind === 'session_finished' && t) {
        done += 1;
        t.querySelector('[data-state]').textContent = ev.status === 'completed' ? `Completed in ${ev.steps} steps` : `Abandoned: ${ev.reason || ''}`;
        document.getElementById('live-count').textContent = `Testing: ${done} of ${total} sessions finished`;
        stage('persona', done >= total ? 'done' : 'active', `${done} of ${total}`);
      }
      if (ev.kind === 'run_finished') {
        es.close();
        document.getElementById('live-count').textContent = 'Building the findings report…';
        setTimeout(() => location.reload(), 700);
      }
    };
    return;
  }

  // ---------------------------------------------------------- tabs
  const tabs = [...document.querySelectorAll('.tabs [role=tab]')];
  const select = (id) => {
    tabs.forEach((a) => {
      const on = a.getAttribute('href') === `#${id}`;
      a.setAttribute('aria-selected', on ? 'true' : 'false');
      document.getElementById(a.getAttribute('aria-controls')).hidden = !on;
    });
  };
  tabs.forEach((a) => a.addEventListener('click', (e) => { e.preventDefault(); select(a.getAttribute('href').slice(1)); history.replaceState(null, '', a.getAttribute('href')); }));
  if (location.hash === '#sessions') select('sessions');
  if (location.hash.startsWith('#f-')) { const d = document.querySelector(location.hash); if (d) { d.open = true; d.scrollIntoView({ block: 'start' }); } }

  // ---------------------------------------------------------- filters
  const filters = [...document.querySelectorAll('[data-filter]')];
  const applyFilters = () => {
    document.querySelectorAll('details.finding').forEach((d) => {
      const ok = filters.every((f) => {
        const v = f.value;
        if (!v) return true;
        const have = d.dataset[f.dataset.filter] || '';
        return f.dataset.filter === 'personas' ? have.split(' ').includes(v) : have === v;
      });
      d.hidden = !ok;
    });
  };
  filters.forEach((f) => f.addEventListener('change', applyFilters));

  // ---------------------------------------------------------- review
  const refreshCount = () => {
    const all = document.querySelectorAll('details.finding');
    const reviewed = [...all].filter((d) => d.dataset.status !== 'open').length;
    const c = document.getElementById('rev-count');
    if (c) c.textContent = `${reviewed} of ${all.length} reviewed`;
    const b = document.getElementById('rev-bar');
    if (b) b.style.width = `${(reviewed / (all.length || 1)) * 100}%`;
  };
  const CHIP = { accepted: '<span class="chip ok">Accepted</span>', rejected: '<span class="chip">Rejected</span>', needs_info: '<span class="chip warn">Needs info</span>', open: '<span class="chip line">To review</span>' };
  const applyStatus = (card, status) => {
    card.dataset.status = status;
    card.className = `finding st-${status}`;
    card.querySelector('.status-chip').innerHTML = CHIP[status];
    card.querySelectorAll('.decide button').forEach((b) => b.setAttribute('aria-pressed', b.dataset.status === status ? 'true' : 'false'));
  };
  document.querySelectorAll('[data-review]').forEach((box) => {
    const id = box.dataset.review;
    const card = box.closest('details');
    box.querySelectorAll('.decide button').forEach((b) => b.addEventListener('click', async () => {
      const status = b.getAttribute('aria-pressed') === 'true' ? 'open' : b.dataset.status;
      try {
        await postJSON(`/api/findings/${id}`, { status });
        applyStatus(card, status);
        refreshCount();
        toast(status === 'open' ? 'Decision cleared' : `Marked as ${status.replace('_', ' ')}`);
      } catch (err) { toast(err.message); }
    }));
    const note = box.querySelector('[data-note]');
    let h;
    note.addEventListener('input', () => { clearTimeout(h); h = setTimeout(async () => { await postJSON(`/api/findings/${id}`, { note: note.value }); toast('Note saved'); }, 700); });
    box.querySelector('[data-sev]').addEventListener('change', async (e) => {
      const f = await postJSON(`/api/findings/${id}`, { severity: e.target.value });
      const pri = card.querySelector('summary .pri');
      pri.className = `pri ${f.priority}`;
      pri.textContent = f.priority;
      card.dataset.priority = f.priority;
      toast(`Severity set to ${f.severity}, now ${f.priority}`);
    });
  });
  document.querySelector('[data-bulk]')?.addEventListener('click', async (e) => {
    const r = await postJSON(`/api/runs/${e.target.dataset.run}/bulk`, { action: 'accept_urgent' });
    document.querySelectorAll('details.finding').forEach((d) => {
      if (d.dataset.status === 'open' && (d.dataset.priority === 'P0' || d.dataset.priority === 'P1')) applyStatus(d, 'accepted');
    });
    refreshCount();
    toast(`${r.updated} findings accepted`);
  });
  const so = document.getElementById('signoff');
  so?.querySelector('[data-signoff]')?.addEventListener('click', async () => {
    try {
      await postJSON(`/api/runs/${so.dataset.run}/signoff`, { name: document.getElementById('so-name').value, note: document.getElementById('so-note').value });
      location.reload();
    } catch (err) { toast(err.message); document.getElementById('so-name').focus(); }
  });
  document.querySelector('[data-jira-push]')?.addEventListener('click', async (e) => {
    toast('Creating Jira issues…');
    try {
      const r = await postJSON(`/api/runs/${e.currentTarget.dataset.jiraPush}/jira`, { scope: 'accepted' });
      toast(r.ok ? `Created ${r.created.length} Jira issues` : (r.error || r.errors[0]));
    } catch (err) { toast(err.message); }
  });
})();
