// Page observer. Evaluated in the page; returns a compact model of what a person could see and do.
() => {
  const MAX = 260;
  const vw = window.innerWidth, vh = window.innerHeight;

  const parse = (s) => {
    const m = (s || '').match(/rgba?\(([^)]+)\)/);
    if (!m) return [255, 255, 255, 0];
    const p = m[1].split(/[,\s/]+/).filter(Boolean).map(Number);
    return [p[0], p[1], p[2], p.length > 3 ? p[3] : 1];
  };
  const blend = (top, bottom) => {
    const a = top[3];
    return [top[0] * a + bottom[0] * (1 - a), top[1] * a + bottom[1] * (1 - a), top[2] * a + bottom[2] * (1 - a), 1];
  };
  const lum = (c) => {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(c[0]) + 0.7152 * f(c[1]) + 0.0722 * f(c[2]);
  };
  const ratio = (a, b) => { const l1 = lum(a), l2 = lum(b); return (Math.max(l1, l2) + 0.05) / (Math.min(l1, l2) + 0.05); };
  const effBg = (el) => {
    const stack = [];
    let n = el;
    while (n && n.nodeType === 1) {
      const c = parse(getComputedStyle(n).backgroundColor);
      if (c[3] > 0) { stack.push(c); if (c[3] >= 1) break; }
      n = n.parentElement;
    }
    let bg = [255, 255, 255, 1];
    for (let i = stack.length - 1; i >= 0; i--) bg = blend(stack[i], bg);
    return bg;
  };
  const hex = (c) => '#' + c.slice(0, 3).map((v) => Math.round(v).toString(16).padStart(2, '0')).join('');

  const visible = (el) => {
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) return false;
    let n = el;
    while (n && n.nodeType === 1) {
      const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden' || parseFloat(s.opacity) === 0) return false;
      n = n.parentElement;
    }
    return true;
  };
  const clean = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const textOf = (el) => clean(el.innerText || el.textContent || '');

  const labelFor = (el) => {
    if (el.id) {
      const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
      if (l) return { text: clean(l.innerText), el: l };
    }
    const wrap = el.closest('label');
    if (wrap) return { text: clean(wrap.innerText), el: wrap };
    return null;
  };
  const accName = (el) => {
    const lb = el.getAttribute('aria-labelledby');
    if (lb) {
      const t = lb.split(/\s+/).map((id) => document.getElementById(id)).filter(Boolean).map(textOf).join(' ');
      if (t) return [t, 'aria-labelledby'];
    }
    const al = el.getAttribute('aria-label');
    if (al && al.trim()) return [clean(al), 'aria-label'];
    const tag = el.tagName.toLowerCase();
    const isField = ['input', 'select', 'textarea'].includes(tag);
    if (isField) {
      const type = (el.getAttribute('type') || '').toLowerCase();
      if (['submit', 'button', 'reset'].includes(type)) return [clean(el.value || type), 'value'];
      const l = labelFor(el);
      if (l && l.text) return [l.text, 'label'];
      if (el.title) return [clean(el.title), 'title'];
      if (el.placeholder) return [clean(el.placeholder), 'placeholder'];
      if (tag === 'select' && el.options.length) return [clean(el.options[0].text), 'first-option'];
      return ['', 'none'];
    }
    if (tag === 'img') return [clean(el.alt || ''), el.hasAttribute('alt') ? 'alt' : 'none'];
    const t = textOf(el);
    if (t) return [t.slice(0, 120), 'text'];
    const img = el.querySelector('img[alt]');
    if (img && img.alt) return [clean(img.alt), 'alt'];
    if (el.title) return [clean(el.title), 'title'];
    return ['', 'none'];
  };

  const nativeInteractive = (el) => {
    const tag = el.tagName.toLowerCase();
    if (tag === 'a') return el.hasAttribute('href');
    return ['button', 'input', 'select', 'textarea', 'summary'].includes(tag);
  };
  const roleOf = (el) => {
    const r = el.getAttribute('role');
    if (r) return r;
    const tag = el.tagName.toLowerCase();
    if (tag === 'a' && el.hasAttribute('href')) return 'link';
    if (tag === 'button') return 'button';
    if (tag === 'select') return 'combobox';
    if (tag === 'textarea') return 'textbox';
    if (tag === 'input') {
      const t = (el.type || 'text').toLowerCase();
      if (['submit', 'button', 'reset', 'image'].includes(t)) return 'button';
      if (t === 'checkbox') return 'checkbox';
      if (t === 'radio') return 'radio';
      if (t === 'hidden') return 'hidden';
      return 'textbox';
    }
    return 'generic';
  };

  document.querySelectorAll('[data-pa]').forEach((n) => n.removeAttribute('data-pa'));

  const cand = new Set();
  document.querySelectorAll('a[href], button, input, select, textarea, summary, [role=button], [role=link], [role=checkbox], [role=radio], [role=tab], [role=menuitem], [onclick], [tabindex]').forEach((n) => cand.add(n));
  // Mouse-only widgets: pointer cursor with no interactive ancestor.
  document.querySelectorAll('div, span, li, p, td, img, svg').forEach((n) => {
    if (cand.size > 1200) return;
    if (getComputedStyle(n).cursor === 'pointer' && !n.closest('a[href], button, label, [onclick], [role=button]') && !(n.parentElement && getComputedStyle(n.parentElement).cursor === 'pointer')) cand.add(n);
  });

  const elements = [];
  let i = 0;
  for (const el of cand) {
    if (elements.length >= MAX) break;
    const tag = el.tagName.toLowerCase();
    const type = (el.getAttribute('type') || '').toLowerCase();
    if (tag === 'input' && type === 'hidden') continue;
    if (!visible(el)) continue;
    const r = el.getBoundingClientRect();
    const cs = getComputedStyle(el);
    const fg = parse(cs.color);
    const bg = effBg(el);
    const fgEff = fg[3] < 1 ? blend(fg, bg) : fg;
    let contrast = ratio(fgEff, bg);
    const isField = ['input', 'select', 'textarea'].includes(tag);
    const [name, src] = accName(el);
    const lbl = isField ? labelFor(el) : null;
    let labelBox = null;
    if (lbl && lbl.el) { const lr = lbl.el.getBoundingClientRect(); labelBox = { w: Math.round(lr.width), h: Math.round(lr.height) }; }
    let hrefPath = null;
    if (tag === 'a' && el.href) { try { const u = new URL(el.href, location.href); if (u.origin === location.origin) hrefPath = u.pathname; } catch (e) {} }
    let labelContrast = null;
    if (lbl && lbl.el) {
      const lcs = getComputedStyle(lbl.el);
      const lfg = parse(lcs.color);
      const lbg = effBg(lbl.el);
      labelContrast = Math.round(ratio(lfg[3] < 1 ? blend(lfg, lbg) : lfg, lbg) * 100) / 100;
    }
    const desc = (el.getAttribute('aria-describedby') || '').split(/\s+/).map((id) => document.getElementById(id)).filter(Boolean).map(textOf).join(' ');
    const focusable = el.tabIndex >= 0 && !el.disabled;
    const id = String(i++);
    el.setAttribute('data-pa', id);
    const fs = parseFloat(cs.fontSize);
    const fw = parseInt(cs.fontWeight, 10) || 400;
    let required = el.required || el.getAttribute('aria-required') === 'true';
    if (!required && isField && /\*\s*$/.test(name)) required = true;
    let options = null;
    if (tag === 'select') options = Array.from(el.options).map((o) => ({ value: o.value, text: clean(o.text) }));
    elements.push({
      id, tag, type, role: roleOf(el), name, name_source: src, options,
      text: textOf(el).slice(0, 160),
      value: isField ? (el.type === 'checkbox' || el.type === 'radio' ? (el.checked ? 'on' : '') : (el.value || '')) : null,
      checked: el.checked === true,
      placeholder: el.getAttribute('placeholder') || '',
      field_name: el.getAttribute('name') || '',
      field_id: el.id || '',
      autocomplete: el.getAttribute('autocomplete') || '',
      required, disabled: !!el.disabled || el.getAttribute('aria-disabled') === 'true',
      native: nativeInteractive(el), focusable,
      onclick: el.hasAttribute('onclick'),
      is_field: isField && !['submit', 'button', 'reset', 'image'].includes(type),
      form: el.form ? (el.form.getAttribute('action') || 'form') : (el.closest('form') ? 'form' : ''),
      describedby: desc.slice(0, 200),
      invalid: el.getAttribute('aria-invalid') === 'true',
      bbox: { x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) },
      page_y: Math.round(r.top + window.scrollY),
      in_view: r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw,
      font_size: fs, font_weight: fw,
      large_text: fs >= 24 || (fs >= 18.66 && fw >= 700),
      color: hex(fgEff), bg: hex(bg), contrast: Math.round(contrast * 100) / 100,
      label_contrast: labelContrast, label_bbox: labelBox, href_path: hrefPath,
      in_nav: !!el.closest('header, nav, [role=navigation], [role=banner]'),
      outline: [cs.outlineStyle, cs.outlineWidth, cs.outlineColor, cs.boxShadow, cs.borderColor, cs.backgroundColor].join('|'),
      selector: (() => {
        if (el.id) return `#${el.id}`;
        let s = tag;
        if (el.getAttribute('name')) s += `[name="${el.getAttribute('name')}"]`;
        else if (el.classList.length) s += '.' + Array.from(el.classList).slice(0, 2).join('.');
        const p = el.parentElement;
        if (p && !el.getAttribute('name')) {
          const sib = Array.from(p.children).filter((c) => c.tagName === el.tagName);
          if (sib.length > 1) s += `:nth-of-type(${sib.indexOf(el) + 1})`;
        }
        return s;
      })(),
    });
  }

  // Error messages and how they're tied to fields.
  const errors = [];
  const seen = new Set();
  document.querySelectorAll('[role=alert], [aria-live=assertive], .error, .alert-error, .msg, [class*="error"], [id^="e-"], [class*="invalid"]').forEach((n) => {
    if (seen.has(n) || !visible(n)) return;
    const t = textOf(n);
    if (!t || t.length > 300) return;
    seen.add(n);
    let assoc = null;
    if (n.id) {
      const f = document.querySelector(`[aria-describedby~="${CSS.escape(n.id)}"]`);
      if (f) assoc = f.getAttribute('data-pa');
    }
    let near = null;
    const wrap = n.parentElement;
    if (wrap) {
      const inputs = wrap.querySelectorAll('input:not([type=hidden]), select, textarea');
      if (inputs.length === 1) near = inputs[0].getAttribute('data-pa');
    }
    const cs = getComputedStyle(n);
    const fg = parse(cs.color), bg = effBg(n);
    errors.push({ text: t, associated: assoc, near, role_alert: n.getAttribute('role') === 'alert' || !!n.closest('[role=alert]'),
      font_size: parseFloat(cs.fontSize), contrast: Math.round(ratio(fg, bg) * 100) / 100 });
  });

  // Money: find the total shown on the page.
  let total = null;
  const moneyRe = /[£$€]\s?(\d[\d,]*(?:\.\d{2})?)/;
  document.querySelectorAll('.total, [class*="total"], tr, .row, li, div, p, dd').forEach((n) => {
    const t = textOf(n);
    if (t.length > 60 || !/total/i.test(t)) return;
    const m = t.match(moneyRe);
    if (m) total = parseFloat(m[1].replace(/,/g, ''));
  });

  const bodyText = clean(document.body ? document.body.innerText : '');
  const headings = Array.from(document.querySelectorAll('h1,h2,h3')).filter(visible).map((h) => ({ level: +h.tagName[1], text: textOf(h).slice(0, 100) }));
  const labelsText = Array.from(document.querySelectorAll('legend, label, h1, h2, h3, th')).filter(visible).map(textOf).filter((t) => t && t.length < 160).slice(0, 40);
  const imgs = Array.from(document.querySelectorAll('img')).filter(visible).map((im) => ({ alt: im.getAttribute('alt'), src: (im.getAttribute('src') || '').slice(0, 60) }));
  let h = 0;
  const sig = bodyText + '|' + elements.map((e) => e.value || '').join(',') + '|' + location.href;
  for (let k = 0; k < sig.length; k++) h = (h * 31 + sig.charCodeAt(k)) | 0;

  return {
    url: location.href, path: location.pathname, title: document.title, lang: document.documentElement.getAttribute('lang') || '',
    viewport: { w: vw, h: vh }, scroll_y: Math.round(window.scrollY), doc_h: document.documentElement.scrollHeight,
    headings, imgs, elements, errors, total, labels_text: labelsText,
    text: bodyText.slice(0, 4000), word_count: bodyText.split(' ').length,
    step_indicator: /step\s*\d+\s*(of|\/)\s*\d+/i.test(bodyText),
    hash: h,
  };
}
