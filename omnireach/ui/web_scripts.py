"""JavaScript that drives the Rubika web page inside the app window.

Every task script is a body of an ``async`` function.  It must end with a
``return {ok, step, detail}`` object.  :data:`TASK_WRAPPER` runs it and
publishes the result on ``window.__omni``, because Qt WebEngine cannot
await a promise returned from ``runJavaScript``.

The page layout of Rubika can change.  The scripts therefore look for
elements by their role, their placeholder text and their visible text, and
they report the step that failed instead of failing silently.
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

ADD_CONTACT_BODY = (
    HELPERS
    + """
const name = __NAME__;
const phone = __PHONE__;
const STEP = Math.max(400, Number(__STEP__) || 2000);
const compact = (value) => String(value == null ? '' : value)
  .replace(/[\\s\\u200c\\u200d\\u200e\\u200f]+/g, '');
const norm = (value) => compact(value).toLowerCase();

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

// Rubika buttons answer to pointer and mouse events, not only to click().
const clickReal = (el) => {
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
  const base = {bubbles: true, cancelable: true, view: window,
    clientX: x, clientY: y, button: 0};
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
};

// The floating round blue buttons of Rubika: pencil (new chat) and + (new contact).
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
const floating = (el) => {
  let node = el;
  for (let i = 0; i < 8 && node && node !== document.body; i += 1, node = node.parentElement) {
    const pos = getComputedStyle(node).position;
    if (pos === 'fixed' || pos === 'absolute') return true;
  }
  return false;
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
    if (skip && inSkip(el, skip)) continue;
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
  const wanted = words.map(norm);
  const nodes = [...document.querySelectorAll('button, [role="button"], a, li, div, span')];
  const hits = nodes.filter((el) => {
    if (!visible(el)) return false;
    const text = norm(textOf(el));
    if (!text || text.length > 40) return false;
    return wanted.some((word) => text === word || text.includes(word));
  });
  const targets = deepest(hits);
  for (const node of targets) {
    const target = node.closest('button, [role="button"], a, li, [tabindex]') || node;
    if (visible(target)) return target;
  }
  return null;
};
const findBack = () => {
  const nodes = [...document.querySelectorAll('[aria-label], [title], button, [role="button"]')];
  const hits = nodes.filter((el) => {
    if (!visible(el)) return false;
    const hint = (el.getAttribute('aria-label') || '') + ' '
      + (el.getAttribute('title') || '') + ' ' + textOf(el);
    return /بازگشت|back/i.test(hint);
  });
  return hits.length ? hits[hits.length - 1] : null;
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
const waitDialog = async (ms) => {
  const end = Date.now() + ms;
  for (;;) {
    const found = findDialog();
    if (found) return found;
    if (Date.now() >= end) return null;
    await sleep(300);
  }
};

// 1) Open the «افزودن مخاطب جدید» window: pencil, then + (or the window may
// already be open).  Every button gets a real pointer click.
let dlg = findDialog();
const clicked = new Set();
let last = null;
let sameTries = 0;
let note = 'دکمه‌ای پیدا نشد';
for (let attempt = 0; attempt < 5 && !dlg; attempt += 1) {
  let target = null;
  let kind = '';
  if (last && last.isConnected && visible(last)) {
    const menu = findTextAction(['پیام جدید', 'مخاطب جدید', 'افزودن مخاطب', 'new message', 'new contact']);
    if (menu && !clicked.has(menu)) {
      target = menu;
      kind = 'گزینه «مخاطب جدید»';
    } else if (sameTries < 1) {
      target = last;
      kind = 'کلیک دوباره روی همان دکمه';
      sameTries += 1;
    } else {
      break;
    }
  } else {
    const menu = findTextAction(['پیام جدید', 'مخاطب جدید', 'افزودن مخاطب', 'new message', 'new contact']);
    if (menu && !clicked.has(menu)) {
      target = menu;
      kind = 'گزینه «مخاطب جدید»';
      sameTries = 0;
    } else {
      const fab = findFab(clicked);
      if (fab) { target = fab; kind = 'دکمه گرد آبی'; sameTries = 0; }
    }
    if (!target) {
      const back = findBack();
      if (back && !clicked.has(back)) { target = back; kind = 'دکمه بازگشت'; sameTries = 0; }
    }
    if (!target) break;
  }
  clicked.add(target);
  last = target;
  note = kind;
  clickReal(target);
  dlg = await waitDialog(Math.max(STEP, 1200));
  if (!dlg) await sleep(250);
}
if (!dlg) {
  return {ok: false, step: 'dialog',
    detail: 'پنجره «افزودن مخاطب جدید» باز نشد (آخرین کار: ' + note
      + '). صفحه روبیکا را ببینید؛ اگر پنجره‌ای باز است آن را ببندید و دوباره بزنید.'};
}

// 2) Fill the form: name and mobile number.
const inputs = dlg.inputs;
const hints = inputs.map(fieldHint);
const phoneIdx = hints.findIndex((h) => /شماره|همراه|موبایل|تلفن|phone|mobile|tel/.test(h));
const lastIdx = hints.findIndex((h) => /خانوادگی|last|family/.test(h));
const pIdx = phoneIdx >= 0 ? phoneIdx : inputs.length - 1;
let nameIdx = hints.findIndex((h, i) => i !== pIdx && i !== lastIdx && /نام|name/.test(h));
if (nameIdx < 0) nameIdx = inputs.findIndex((_, i) => i !== pIdx && i !== lastIdx);
if (nameIdx >= 0) setValue(inputs[nameIdx], name);
setValue(inputs[pIdx], phone);
await sleep(350);
if (nameIdx >= 0) inputs[nameIdx].blur();
inputs[pIdx].blur();
await sleep(Math.min(STEP, 1000));
if (nameIdx >= 0) setValue(inputs[nameIdx], name);
setValue(inputs[pIdx], phone);
await sleep(250);

// 3) Click «افزودن» inside the window.
const addNodes = [...dlg.el.querySelectorAll('button, [role="button"], div, span, a')]
  .filter((el) => visible(el) && norm(textOf(el)) === 'افزودن')
  .map((el) => el.closest('button, [role="button"]') || el)
  .filter((el, i, arr) => arr.indexOf(el) === i);
if (!addNodes.length) {
  return {ok: false, step: 'save',
    detail: 'دکمه «افزودن» پیدا نشد. نام و شماره در فرم نوشته شد؛ خودتان افزودن را بزنید.'};
}
const addButton = addNodes[0];
const cls = String(addButton.className || '');
const disabled = addButton.disabled === true
  || addButton.getAttribute('aria-disabled') === 'true'
  || /(^|\\s)(disabled|pointer-events-none)(\\s|$)/.test(cls);
if (disabled) {
  return {ok: false, step: 'save',
    detail: 'دکمه «افزودن» غیرفعال است؛ احتمالاً نام یا شماره درست پر نشده. فرم را ببینید.'};
}
clickReal(addButton);

// 4) Check that the form closed.
const end = Date.now() + Math.max(STEP * 2, 2500);
while (Date.now() < end) {
  if (!findDialog()) break;
  await sleep(300);
}
const still = findDialog();
if (still) {
  const msg = textOf(still.el).slice(0, 140);
  return {ok: false, step: 'save',
    detail: 'پنجره «افزودن مخاطب جدید» بسته نشد (احتمالاً شماره تکراری است). متن پنجره: ' + msg};
}
return {ok: true, step: 'saved', detail: 'مخاطب ' + name + ' (' + phone + ') در روبیکا ثبت شد.'};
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
