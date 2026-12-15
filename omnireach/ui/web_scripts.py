"""JavaScript that drives the Rubika web page inside the app window.

The scripts run with ``runJavaScript`` and return a plain JSON object.  Qt
WebEngine cannot await a promise, so long tasks (message send) publish their
result on ``window.__omni`` and the Python side polls it.

Contact registration is split into small steps, so the Python side can send
a real mouse click (from Qt) at the point that each step found.  The steps
come from the user-editable workflow.
"""

from __future__ import annotations

TASK_WRAPPER = """
window.__omni = {done: false, ok: false, step: 'starting', detail: ''};
(async () => {
  try {
    const result = await (async () => {
__BODY__
    })();
    window.__omni = Object.assign({done: true, ok: false}, result || {});
    window.__omni.done = true;
  } catch (err) {
    window.__omni = {done: true, ok: false, step: 'error', detail: String(err)};
  }
})();
"""

# Helpers shared by the task scripts.
HELPERS = """
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const faDigits = '۰۱۲۳۴۵۶۷۸۹';
const arDigits = '٠١٢٣٤٥٦٧٨٩';
const digitsOf = (value) => String(value == null ? '' : value)
  .replace(/[۰-۹]/g, (d) => String(faDigits.indexOf(d)))
  .replace(/[٠-٩]/g, (d) => String(arDigits.indexOf(d)))
  .replace(/[^0-9]/g, '');
const visible = (el) => {
  if (!el) return false;
  const rect = el.getBoundingClientRect();
  return rect.width > 2 && rect.height > 2;
};
const textOf = (el) => String((el && (el.innerText || el.textContent)) || '')
  .replace(/\\s+/g, ' ').trim();
const setValue = (el, value) => {
  const proto = el instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
  const setter = Object.getOwnPropertyDescriptor(proto, 'value').set;
  el.focus();
  setter.call(el, value);
  el.dispatchEvent(new Event('input', {bubbles: true}));
  el.dispatchEvent(new Event('change', {bubbles: true}));
};
const deepest = (nodes) => nodes.filter((el) => !nodes.some((other) => other !== el && el.contains(other)));
const clickByText = (words) => {
  const nodes = [...document.querySelectorAll('button, [role="button"], a, li, div, span')];
  const hits = nodes.filter((el) => {
    if (!visible(el)) return false;
    const text = textOf(el).toLowerCase();
    if (!text || text.length > 80) return false;
    return words.some((word) => text === word || text.includes(word));
  });
  const targets = deepest(hits);
  if (!targets.length) return false;
  const node = targets[0];
  const clickable = node.closest('button, [role="button"], a, li') || node;
  clickable.click();
  return true;
};
"""

SEND_BODY = (
    HELPERS
    + """
const target = __TARGET__;
const text = __TEXT__;
const wanted = digitsOf(target);
const useDigits = wanted.length >= 3;
const needle = String(target).replace(/\\s+/g, ' ').trim().toLowerCase();
const matches = (el) => useDigits
  ? digitsOf(textOf(el)).includes(wanted)
  : (needle !== '' && textOf(el).toLowerCase().includes(needle));

// 1) Look for the contact in the search box of the page.
const inputs = [...document.querySelectorAll('input')].filter(visible);
const search = inputs.find((el) => {
  const hint = ((el.getAttribute('placeholder') || '') + ' '
    + (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('type') || '')).toLowerCase();
  return el.type === 'search' || hint.includes('جست') || hint.includes('search');
}) || inputs[0];
if (search) {
  setValue(search, String(target));
  await sleep(1800);
}

// 2) Click the result that contains the number or the name.
const collect = () => deepest(
  [...document.querySelectorAll('[role="option"], [role="listitem"], [role="button"], li, a, div, span')]
    .filter((el) => visible(el) && matches(el))
);
let rows = collect();
if (!rows.length) { await sleep(2000); rows = collect(); }
if (!rows.length) {
  return {ok: false, step: 'search',
    detail: 'گفتگویی با این شماره یا نام در صفحه پیدا نشد. جستجوی روبیکا را ببینید.'};
}
const result = rows[0].closest('[role="option"], [role="button"], button, a, li') || rows[0];
result.click();
await sleep(1800);

// 3) Type the text in the message box.
const boxes = [...document.querySelectorAll('div[contenteditable="true"], textarea')].filter(visible);
if (!boxes.length) {
  return {ok: false, step: 'composer', detail: 'کادر نوشتن پیام پیدا نشد؛ گفتگو باز نشده است.'};
}
const box = boxes[boxes.length - 1];
box.focus();
await sleep(300);
if (box.tagName === 'TEXTAREA') {
  setValue(box, text);
} else {
  const selection = window.getSelection();
  selection.removeAllRanges();
  const range = document.createRange();
  range.selectNodeContents(box);
  range.collapse(false);
  selection.addRange(range);
  document.execCommand('insertText', false, text);
}
await sleep(500);
const typed = String(box.value || box.innerText || '').trim();
if (!typed) {
  return {ok: false, step: 'typing', detail: 'متن در کادر نوشتن پیام نوشته نشد.'};
}

// 4) Press Enter.  A real user does the same thing.
for (const type of ['keydown', 'keypress', 'keyup']) {
  box.dispatchEvent(new KeyboardEvent(type, {
    key: 'Enter', code: 'Enter', keyCode: 13, which: 13, bubbles: true, cancelable: true
  }));
}
await sleep(1200);
const left = String(box.value || box.innerText || '').trim();
if (left.length < typed.length) {
  return {ok: true, step: 'sent', detail: 'پیام ارسال شد.'};
}
return {ok: false, step: 'enter',
  detail: 'متن در کادر ماند. دکمه ارسال صفحه را ببینید و پیام را دستی بفرستید.'};
"""
)

STEP_MS = 2000  # default wait time between two clicks in the Rubika page

# Shared helpers of the contact registration steps.
CONTACT_HELPERS = """
const compact = (value) => String(value == null ? '' : value)
  .replace(/[\\s\\u200c\\u200d\\u200e\\u200f]+/g, '');
const norm = (value) => compact(value).toLowerCase();
const floating = (el) => {
  let node = el;
  for (let i = 0; i < 8 && node && node !== document.body; i += 1, node = node.parentElement) {
    const pos = getComputedStyle(node).position;
    if (pos === 'fixed' || pos === 'absolute') return true;
  }
  return false;
};
const blueFrom = (value) => {
  const m = String(value || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)(?:,\\s*([\\d.]+))?/);
  if (!m) return false;
  const r = +m[1], g = +m[2], b = +m[3];
  const a = m[4] === undefined ? 1 : +m[4];
  return a > 0.1 && b > 145 && b - r > 45 && b >= g - 20;
};
const roundBlue = (el) => {
  if (!visible(el)) return false;
  const rect = el.getBoundingClientRect();
  const w = rect.width, h = rect.height;
  if (w < 28 || w > 110 || Math.abs(w - h) > 18) return false;
  const style = getComputedStyle(el);
  if (!blueFrom(style.backgroundColor) && !blueFrom(style.backgroundImage)) return false;
  const radius = parseFloat(style.borderTopLeftRadius || style.borderRadius || '0');
  return radius >= Math.min(w, h) * 0.3 || radius >= 12;
};
const inSkip = (el, skip) => {
  if (!skip) return false;
  for (const other of skip) {
    if (other === el || other.contains(el) || el.contains(other)) return true;
  }
  return false;
};
const hasIcon = (el) => Boolean(el.querySelector('svg, img, i, [class*="icon"]'));
// Blue contact avatars have initials in them (for example «و ب»); the real
// floating buttons have an icon and no text.  Score the candidates so the
// button wins over the avatars.
const fabScore = (el) => {
  const rect = el.getBoundingClientRect();
  const style = getComputedStyle(el);
  const txt = compact(textOf(el));
  const icon = hasIcon(el);
  let score = 0;
  if (floating(el)) score += 4;
  if (style.cursor === 'pointer' || el.tagName === 'BUTTON' || el.tagName === 'A'
      || el.getAttribute('role') === 'button') score += 1;
  if (icon) score += 2;
  if (!txt || txt === '+' || txt === '＋' || /افزودن|جدید|مخاطب|پیام/.test(txt)) score += 2;
  if (txt && txt.length <= 4 && !icon) score -= 5;
  if (rect.top > window.innerHeight * 0.65) score += 1;
  return score;
};
const findIconButton = (skip) => {
  const nodes = [...document.querySelectorAll('button, [role="button"], a, div, span')];
  const hits = [];
  for (const el of nodes) {
    if (!visible(el)) continue;
    if (inSkip(el, skip)) continue;
    const rect = el.getBoundingClientRect();
    const w = rect.width, h = rect.height;
    if (w < 28 || w > 100 || Math.abs(w - h) > 16) continue;
    const style = getComputedStyle(el);
    const radius = parseFloat(style.borderTopLeftRadius || style.borderRadius || '0');
    if (!(radius >= Math.min(w, h) * 0.3 || radius >= 12)) continue;
    if (!(floating(el) || rect.top > window.innerHeight * 0.6)) continue;
    const txt = compact(textOf(el));
    const icon = hasIcon(el);
    const hint = (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('title') || '')
      + ' ' + String(el.className || '') + ' ' + txt;
    if (!icon && !/\\+|plus|add|افزودن|جدید/.test(hint)) continue;
    if (txt && txt.length > 4 && !/افزودن|جدید/.test(txt)) continue;
    if (txt && txt.length <= 4 && !icon && !/\\+/.test(txt)) continue;
    hits.push(el);
  }
  if (!hits.length) return null;
  hits.sort((a, b) => (fabScore(b) - fabScore(a))
    || (b.getBoundingClientRect().top - a.getBoundingClientRect().top));
  return hits[0];
};
const findFab = (skip) => {
  const nodes = [...document.querySelectorAll('button, [role="button"], a, div, span')];
  const blue = [];
  for (const el of nodes) {
    if (!roundBlue(el)) continue;
    if ([...el.children].some((child) => roundBlue(child))) continue;
    if (inSkip(el, skip)) continue;
    blue.push(el);
  }
  blue.sort((a, b) => (fabScore(b) - fabScore(a))
    || (b.getBoundingClientRect().top - a.getBoundingClientRect().top));
  const chosen = blue.length ? blue[0] : null;
  if (chosen && fabScore(chosen) >= 0) return chosen;
  const icon = findIconButton(skip);
  if (icon) return icon;
  return chosen;
};
const findTextAction = (words) => {
  const wanted = (words || []).map(norm).filter(Boolean);
  if (!wanted.length) return null;
  const nodes = [...document.querySelectorAll('button, [role="button"], a, li, div, span')];
  const hits = nodes.filter((el) => {
    if (!visible(el)) return false;
    const text = norm(textOf(el));
    if (!text || text.length > 40) return false;
    return wanted.some((word) => text === word || text.includes(word));
  });
  const targets = deepest(hits);
  const exact = targets.filter((node) => wanted.includes(norm(textOf(node))));
  const rest = targets.filter((node) => !wanted.includes(norm(textOf(node))));
  for (const node of exact.concat(rest)) {
    const target = node.closest('button, [role="button"], a, li, [tabindex]') || node;
    if (visible(target)) return target;
  }
  return null;
};
const findDialog = () => {
  let best = null;
  const nodes = [...document.querySelectorAll('div, form, section, aside, [role="dialog"]')];
  for (const el of nodes) {
    if (!visible(el)) continue;
    const text = norm(textOf(el));
    if (!text) continue;
    const inputs = [...el.querySelectorAll('input')].filter(visible);
    if (!inputs.length) continue;
    const titled = text.includes('مخاطبجدید');
    const form = inputs.length >= 3 && text.includes('افزودن');
    if (!titled && !form) continue;
    if (!best || text.length < best.text.length) best = {el, text, inputs};
  }
  return best;
};
const fieldHint = (el) => {
  const parts = [el.getAttribute('placeholder'), el.getAttribute('aria-label'),
    el.getAttribute('name'), el.getAttribute('id')];
  if (el.id) {
    try {
      const label = document.querySelector('label[for="' + CSS.escape(el.id) + '"]');
      if (label) parts.push(textOf(label));
    } catch (err) { /* ignore bad id */ }
  }
  const near = el.closest('label, div');
  if (near) parts.push(textOf(near).slice(0, 80));
  return norm(parts.filter(Boolean).join(' '));
};
const findDialogButton = (dlg, text) => {
  const wanted = norm(text || 'افزودن');
  const nodes = [...dlg.el.querySelectorAll('button, [role="button"], div, span, a')]
    .filter((el) => visible(el) && norm(textOf(el)) === wanted);
  const targets = deepest(nodes);
  const node = targets[0] || nodes[0];
  if (!node) return null;
  return node.closest('button, [role="button"]') || node;
};
// Show an orange ring for a moment where the click happens.
const markClick = (x, y) => {
  try {
    const dot = document.createElement('div');
    dot.setAttribute('data-omni-click', '1');
    dot.style.cssText = 'position:fixed;left:' + (x - 20) + 'px;top:' + (y - 20) + 'px;'
      + 'width:40px;height:40px;border-radius:50%;border:3px solid #ff8a00;'
      + 'background:rgba(255,138,0,0.28);box-sizing:border-box;z-index:2147483647;'
      + 'pointer-events:none;transition:opacity 0.45s ease;opacity:1;';
    (document.body || document.documentElement).appendChild(dot);
    setTimeout(() => { dot.style.opacity = '0'; }, 400);
    setTimeout(() => { try { dot.remove(); } catch (err) { /* ignore */ } }, 1000);
  } catch (err) { /* ignore */ }
};
const clickReal = (el) => {
  if (!el) return false;
  let rect = el.getBoundingClientRect();
  const inView = rect.top >= 0 && rect.left >= 0
    && rect.bottom <= window.innerHeight && rect.right <= window.innerWidth;
  if (!inView) {
    try { el.scrollIntoView({block: 'center', inline: 'center'}); } catch (err) { /* ignore */ }
    rect = el.getBoundingClientRect();
  }
  const x = rect.left + rect.width / 2;
  const y = rect.top + rect.height / 2;
  markClick(x, y);
  const base = {bubbles: true, cancelable: true, view: window, clientX: x, clientY: y, button: 0};
  const pointer = (type, buttons) => {
    const init = Object.assign({}, base, {pointerId: 1, pointerType: 'mouse', isPrimary: true, buttons});
    el.dispatchEvent(typeof PointerEvent === 'function' ? new PointerEvent(type, init) : new MouseEvent(type, init));
  };
  pointer('pointerdown', 1);
  el.dispatchEvent(new MouseEvent('mousedown', base));
  pointer('pointerup', 0);
  el.dispatchEvent(new MouseEvent('mouseup', Object.assign({}, base, {buttons: 0})));
  if (typeof el.click === 'function') el.click();
  else el.dispatchEvent(new MouseEvent('click', Object.assign({}, base, {buttons: 0})));
  return true;
};
"""

WORKFLOW_INIT_JS = """
(function () {
  window.__omniClicked = new Set();
  window.__omniLast = null;
  window.__omniClickLast = null;
  return {ok: true};
})()
"""

FIND_CLICK_JS = (
    """
(function () {
"""
    + HELPERS
    + CONTACT_HELPERS
    + """
const action = __ACTION__;
const value = __VALUE__;
const selector = __SELECTOR__;
const clicked = window.__omniClicked || (window.__omniClicked = new Set());
let target = null;
let label = '';
// A selector that the user picked from the page wins over the automatic finder.
let picked = null;
if (selector) {
  try {
    const list = [...document.querySelectorAll(selector)].filter(visible);
    picked = list.length ? list[0] : null;
  } catch (err) { picked = null; }
}
if (action === 'click_fab') {
  if (picked) { target = picked; label = 'انتخابگر ' + selector; }
  if (!target && value) {
    let list = [];
    try { list = [...document.querySelectorAll(value)].filter(visible); } catch (err) { list = []; }
    if (list.length) { target = list[0]; label = 'انتخابگر ' + value; }
  }
  if (!target) { target = findFab(clicked); label = 'دکمه گرد آبی'; }
} else if (action === 'click_text') {
  if (picked) { target = picked; label = 'انتخابگر ' + selector; }
  if (!target) {
    const words = value ? [value] : ['پیام جدید', 'مخاطب جدید', 'افزودن مخاطب', 'new message', 'new contact'];
    target = findTextAction(words);
    label = 'گزینه «' + words[0] + '»';
  }
} else if (action === 'click_form_button') {
  if (picked) { target = picked; label = 'انتخابگر ' + selector; }
  if (!target) {
    const dlg = findDialog();
    if (!dlg) return {ok: false, detail: 'پنجره «افزودن مخاطب جدید» باز نیست.'};
    target = findDialogButton(dlg, value || 'افزودن');
    label = 'دکمه «' + (value || 'افزودن') + '»';
  }
}
if (!target) {
  return {ok: false, detail: 'دکمه این مرحله در صفحه پیدا نشد (' + label + ').'};
}
if (action === 'click_form_button') {
  const btn = target.closest('button, [role="button"]') || target;
  const cls = String(btn.className || '');
  if (btn.disabled === true || btn.getAttribute('aria-disabled') === 'true'
      || /(^|\\s)(disabled|pointer-events-none)(\\s|$)/.test(cls)) {
    return {ok: false, detail: 'دکمه «' + (value || 'افزودن') + '» غیرفعال است؛ احتمالاً نام یا شماره درست پر نشده.'};
  }
}
window.__omniLast = target;
window.__omniClickLast = () => clickReal(window.__omniLast);
clicked.add(target);
let rect = target.getBoundingClientRect();
if (rect.top < 0 || rect.left < 0 || rect.bottom > window.innerHeight || rect.right > window.innerWidth) {
  try { target.scrollIntoView({block: 'center', inline: 'center'}); } catch (err) { /* ignore */ }
  rect = target.getBoundingClientRect();
}
const x = Math.round(rect.left + rect.width / 2);
const y = Math.round(rect.top + rect.height / 2);
markClick(x, y);
return {ok: true, x: x, y: y, detail: label};
})()
"""
)

FILL_FORM_JS = (
    """
(function () {
"""
    + HELPERS
    + CONTACT_HELPERS
    + """
const name = __NAME__;
const phone = __PHONE__;
const dlg = findDialog();
if (!dlg) {
  return {ok: false, detail: 'پنجره «افزودن مخاطب جدید» باز نیست. مرحله‌های قبل از این مرحله را ببینید.'};
}
const inputs = dlg.inputs;
const hints = inputs.map(fieldHint);
const phoneIdx = hints.findIndex((h) => /شماره|همراه|موبایل|تلفن|phone|mobile|tel/.test(h));
const lastIdx = hints.findIndex((h) => /خانوادگی|last|family/.test(h));
const pIdx = phoneIdx >= 0 ? phoneIdx : inputs.length - 1;
let nameIdx = hints.findIndex((h, i) => i !== pIdx && i !== lastIdx && /نام|name/.test(h));
if (nameIdx < 0) nameIdx = inputs.findIndex((_, i) => i !== pIdx && i !== lastIdx);
if (nameIdx >= 0) setValue(inputs[nameIdx], name);
setValue(inputs[pIdx], phone);
if (nameIdx >= 0) inputs[nameIdx].dispatchEvent(new Event('blur', {bubbles: true}));
inputs[pIdx].dispatchEvent(new Event('blur', {bubbles: true}));
const filledName = nameIdx >= 0 ? String(inputs[nameIdx].value || '') : '';
const filledPhone = String(inputs[pIdx].value || '');
if (filledPhone.indexOf(String(phone).slice(-4)) < 0) {
  return {ok: false, detail: 'شماره در کادر «شماره همراه» نوشته نشد.'};
}
return {ok: true, detail: 'نام و شماره پر شد (نام: ' + (filledName || '—') + ')'};
})()
"""
)

DIALOG_CHECK_JS = (
    """
(function () {
"""
    + HELPERS
    + CONTACT_HELPERS
    + """
const dlg = findDialog();
if (!dlg) return {ok: true, open: false, detail: ''};
return {ok: true, open: true, detail: textOf(dlg.el).slice(0, 140)};
})()
"""
)

PROBE_JS = """
(function () {
  const visible = (el) => {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 2 && rect.height > 2;
  };
  const boxes = [...document.querySelectorAll('div[contenteditable="true"], textarea')].filter(visible);
  const rows = [...document.querySelectorAll('[role="listitem"], [class*="chat"]')].filter(visible);
  return {
    url: String(location.href || ''),
    title: String(document.title || ''),
    composer: boxes.length > 0,
    chats: rows.length,
    inputs: [...document.querySelectorAll('input')].filter(visible).length,
  };
})()
"""

DUMP_JS = """
(function () {
  const visible = (el) => {
    if (!el) return false;
    const rect = el.getBoundingClientRect();
    return rect.width > 2 && rect.height > 2;
  };
  const items = [];
  const nodes = document.querySelectorAll(
    'input, textarea, button, a, [contenteditable="true"], [role="button"], [role="listitem"]'
  );
  nodes.forEach((el) => {
    if (!visible(el) || items.length >= 600) return;
    items.push({
      tag: el.tagName.toLowerCase(),
      type: el.getAttribute('type') || '',
      role: el.getAttribute('role') || '',
      placeholder: el.getAttribute('placeholder') || '',
      aria: el.getAttribute('aria-label') || '',
      text: String((el.innerText || '').trim()).slice(0, 70),
      cls: String(el.className || '').slice(0, 100),
    });
  });
  const blueButtons = [];
  const blueish = (value) => {
    const m = String(value || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
    if (!m) return false;
    const r = +m[1], g = +m[2], b = +m[3];
    return b > 145 && b - r > 45 && b >= g - 20;
  };
  document.querySelectorAll('div, span, button, a, [role="button"]').forEach((el) => {
    if (blueButtons.length >= 80 || !visible(el)) return;
    const style = getComputedStyle(el);
    if (!blueish(style.backgroundColor) && !blueish(style.backgroundImage)) return;
    const rect = el.getBoundingClientRect();
    if (rect.width < 20 || rect.width > 140 || Math.abs(rect.width - rect.height) > 28) return;
    blueButtons.push({
      tag: el.tagName.toLowerCase(),
      text: String((el.innerText || '').trim()).slice(0, 40),
      aria: el.getAttribute('aria-label') || '',
      cls: String(el.className || '').slice(0, 120),
      position: style.position,
      radius: style.borderTopLeftRadius || style.borderRadius || '',
      rect: [Math.round(rect.left), Math.round(rect.top), Math.round(rect.width), Math.round(rect.height)],
    });
  });
  return {
    url: String(location.href || ''),
    title: String(document.title || ''),
    saved_at: new Date().toISOString(),
    elements: items,
    blue_buttons: blueButtons,
  };
})()
"""

# Select/Inspect mode: the user moves the mouse over the page, the element under
# the cursor gets an orange frame.  Left click works as usual, so the user can
# navigate the page.  A right click on an element opens a menu with the actions
# (click_fab / click_text / click_form_button).  Choosing one builds the CSS
# selector for that element and writes it with the action on
# ``window.__omniPick``.  The Python side polls that value.  Esc cancels the mode.
PICK_INIT_JS = """
(function () {
  if (window.__omniPickCleanup) {
    try { window.__omniPickCleanup(); } catch (err) { /* ignore */ }
  }
  const host = document.body || document.documentElement;
  if (!host) return {ok: false, detail: 'صفحه آماده نیست.'};
  window.__omniPick = {done: false, cancelled: false, selector: '', text: '', tag: '', action: '', detail: ''};
  window.__omniPicking = true;
  const textOf = (el) => String((el && (el.innerText || el.textContent)) || '')
    .replace(/\\s+/g, ' ').trim();
  const esc = (value) => {
    if (window.CSS && typeof CSS.escape === 'function') return CSS.escape(String(value));
    return String(value).replace(/[^a-zA-Z0-9_-]/g, '\\\\$&');
  };
  const unique = (sel) => {
    try { return document.querySelectorAll(sel).length === 1; } catch (err) { return false; }
  };
  const selectorOf = (el) => {
    if (el.id && unique('#' + esc(el.id))) return '#' + esc(el.id);
    const parts = [];
    let node = el;
    for (let i = 0; i < 8 && node && node.nodeType === 1; i += 1) {
      if (node === document.body || node === document.documentElement) break;
      let part = node.tagName.toLowerCase();
      const classes = [...node.classList].filter((name) => name && name.length <= 40).slice(0, 2);
      if (classes.length) part += '.' + classes.map(esc).join('.');
      const parent = node.parentElement;
      if (parent) {
        const same = [...parent.children].filter((child) => child.tagName === node.tagName);
        if (same.length > 1) part += ':nth-of-type(' + (same.indexOf(node) + 1) + ')';
      }
      parts.unshift(part);
      const candidate = parts.join(' > ');
      if (unique(candidate)) return candidate;
      if (!parent) break;
      node = parent;
    }
    return parts.join(' > ');
  };
  const box = document.createElement('div');
  box.setAttribute('data-omni-pick', '1');
  box.style.cssText = 'position:fixed;left:0;top:0;width:0;height:0;z-index:2147483646;'
    + 'border:2px solid #ff8a00;background:rgba(255,138,0,0.18);border-radius:4px;'
    + 'box-sizing:border-box;pointer-events:none;display:none;';
  const style = document.createElement('style');
  style.setAttribute('data-omni-pick', '1');
  style.textContent = '[data-omni-pick-menu] .omni-pick-item:hover{background:rgba(255,138,0,0.22);}';
  const tip = document.createElement('div');
  tip.setAttribute('data-omni-pick', '1');
  tip.textContent = 'کلیک چپ عادی است — کلیک راست روی المان = انتخاب اکشن — Esc برای لغو';
  tip.style.cssText = 'position:fixed;top:10px;left:50%;transform:translateX(-50%);'
    + 'z-index:2147483647;background:#1f2937;color:#ffffff;padding:8px 16px;'
    + 'border-radius:8px;font:13px Tahoma,sans-serif;direction:rtl;pointer-events:none;'
    + 'max-width:92vw;text-align:center;'
    + 'box-shadow:0 2px 12px rgba(0,0,0,0.4);';
  host.appendChild(style);
  host.appendChild(box);
  host.appendChild(tip);
  const ACTIONS = [
    {action: 'click_fab', label: 'کلیک روی دکمه یا آیکون', hint: 'مثل دکمه مداد یا +'},
    {action: 'click_text', label: 'کلیک روی متن یا گزینه منو', hint: 'مثل «پیام جدید»'},
    {action: 'click_form_button', label: 'کلیک روی دکمه فرم', hint: 'مثل دکمه «افزودن»'},
  ];
  let current = null;
  let menu = null;
  let menuTarget = null;
  const pickable = (target) => {
    if (!target || target.nodeType !== 1) return null;
    if (target === document.body || target === document.documentElement) return null;
    if (target.closest && target.closest('[data-omni-pick]')) return null;
    const rect = target.getBoundingClientRect();
    if (rect.width < 2 || rect.height < 2) return null;
    return target;
  };
  const placeBox = (el) => {
    const rect = el.getBoundingClientRect();
    box.style.display = 'block';
    box.style.left = Math.round(rect.left) + 'px';
    box.style.top = Math.round(rect.top) + 'px';
    box.style.width = Math.round(rect.width) + 'px';
    box.style.height = Math.round(rect.height) + 'px';
  };
  const closeMenu = () => {
    if (menu) {
      try { menu.remove(); } catch (err) { /* ignore */ }
      menu = null;
    }
    menuTarget = null;
  };
  const cleanup = () => {
    document.removeEventListener('mousemove', onMove, true);
    document.removeEventListener('contextmenu', onContext, true);
    document.removeEventListener('click', onClick, true);
    document.removeEventListener('mousedown', onDown, true);
    document.removeEventListener('keydown', onKey, true);
    closeMenu();
    try { box.remove(); } catch (err) { /* ignore */ }
    try { tip.remove(); } catch (err) { /* ignore */ }
    try { style.remove(); } catch (err) { /* ignore */ }
    window.__omniPickCleanup = null;
    window.__omniPicking = false;
  };
  const finish = (el, action) => {
    const selector = selectorOf(el);
    const text = textOf(el).slice(0, 60);
    const tag = el.tagName.toLowerCase();
    cleanup();
    window.__omniPick = {done: true, cancelled: false, selector: selector, text: text, tag: tag, action: action, detail: ''};
  };
  const openMenu = (el, x, y) => {
    closeMenu();
    menuTarget = el;
    current = el;
    placeBox(el);
    menu = document.createElement('div');
    menu.setAttribute('data-omni-pick', '1');
    menu.setAttribute('data-omni-pick-menu', '1');
    menu.style.cssText = 'position:fixed;left:0;top:0;z-index:2147483647;background:#111827;color:#ffffff;'
      + 'border:1px solid #374151;border-radius:10px;padding:6px;min-width:250px;max-width:340px;'
      + 'font:13px Tahoma,sans-serif;direction:rtl;text-align:right;'
      + 'box-shadow:0 8px 28px rgba(0,0,0,0.45);';
    const title = document.createElement('div');
    const label = textOf(el).slice(0, 40);
    title.textContent = 'المان: ' + el.tagName.toLowerCase() + (label ? ' — «' + label + '»' : '');
    title.style.cssText = 'padding:6px 8px;color:#9ca3af;font-size:12px;'
      + 'border-bottom:1px solid #374151;margin-bottom:4px;'
      + 'white-space:nowrap;overflow:hidden;text-overflow:ellipsis;';
    menu.appendChild(title);
    const section = document.createElement('div');
    section.textContent = 'اکشن این المان را انتخاب کنید:';
    section.style.cssText = 'padding:4px 8px;color:#fbbf24;font-size:12px;';
    menu.appendChild(section);
    ACTIONS.forEach((item) => {
      const row = document.createElement('div');
      row.className = 'omni-pick-item';
      row.setAttribute('data-omni-pick-action', item.action);
      row.style.cssText = 'padding:7px 8px;border-radius:6px;cursor:pointer;';
      const main = document.createElement('div');
      main.textContent = item.label;
      const sub = document.createElement('div');
      sub.textContent = item.hint;
      sub.style.cssText = 'font-size:11px;color:#9ca3af;margin-top:2px;';
      row.appendChild(main);
      row.appendChild(sub);
      menu.appendChild(row);
    });
    const sep = document.createElement('div');
    sep.style.cssText = 'border-top:1px solid #374151;margin:4px 0;';
    menu.appendChild(sep);
    const cancel = document.createElement('div');
    cancel.className = 'omni-pick-item';
    cancel.setAttribute('data-omni-pick-cancel', '1');
    cancel.textContent = 'لغو انتخاب المان (Esc)';
    cancel.style.cssText = 'padding:7px 8px;border-radius:6px;cursor:pointer;color:#fca5a5;';
    menu.appendChild(cancel);
    host.appendChild(menu);
    const rect = menu.getBoundingClientRect();
    let left = x;
    let top = y;
    if (left + rect.width > window.innerWidth - 8) left = window.innerWidth - rect.width - 8;
    if (left < 8) left = 8;
    if (top + rect.height > window.innerHeight - 8) top = y - rect.height;
    if (top < 8) top = 8;
    menu.style.left = Math.round(left) + 'px';
    menu.style.top = Math.round(top) + 'px';
  };
  const onMove = (event) => {
    if (menu) return;
    const el = pickable(event.target);
    if (el === current) return;
    current = el;
    if (!el) { box.style.display = 'none'; return; }
    placeBox(el);
  };
  const onContext = (event) => {
    const el = pickable(event.target);
    if (!el) return;
    event.preventDefault();
    event.stopPropagation();
    if (event.stopImmediatePropagation) event.stopImmediatePropagation();
    openMenu(el, event.clientX, event.clientY);
  };
  const onDown = (event) => {
    const target = event.target;
    if (menu && target && target.closest && target.closest('[data-omni-pick-menu]')) {
      event.preventDefault();
      event.stopPropagation();
    }
  };
  // Left click stays normal: the page works as usual.  Only clicks on the
  // right-click menu are handled here.
  const onClick = (event) => {
    const target = event.target;
    const inMenu = menu && target && target.closest && target.closest('[data-omni-pick-menu]');
    if (inMenu) {
      event.preventDefault();
      event.stopPropagation();
      if (event.stopImmediatePropagation) event.stopImmediatePropagation();
      const pickedEl = menuTarget;
      if (target.closest('[data-omni-pick-cancel]')) {
        cleanup();
        window.__omniPick = {done: true, cancelled: true, selector: '', text: '', tag: '', action: '', detail: ''};
        return;
      }
      const item = target.closest('[data-omni-pick-action]');
      if (item && pickedEl) finish(pickedEl, item.getAttribute('data-omni-pick-action') || '');
      return;
    }
    if (menu) closeMenu();
    current = null;
    box.style.display = 'none';
  };
  const onKey = (event) => {
    if (event.key !== 'Escape') return;
    event.preventDefault();
    if (menu) { closeMenu(); return; }
    cleanup();
    window.__omniPick = {done: true, cancelled: true, selector: '', text: '', tag: '', action: '', detail: ''};
  };
  window.__omniPickCleanup = cleanup;
  document.addEventListener('mousemove', onMove, true);
  document.addEventListener('contextmenu', onContext, true);
  document.addEventListener('click', onClick, true);
  document.addEventListener('mousedown', onDown, true);
  document.addEventListener('keydown', onKey, true);
  return {ok: true};
})()
"""

PICK_STOP_JS = """
(function () {
  if (window.__omniPickCleanup) {
    try { window.__omniPickCleanup(); } catch (err) { /* ignore */ }
  }
  window.__omniPicking = false;
  return {ok: true};
})()
"""
