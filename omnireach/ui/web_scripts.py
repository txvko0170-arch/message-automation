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

STEP_MS = 2000  # wait time between two clicks in the Rubika page

ADD_CONTACT_BODY = (
    HELPERS
    + """
const name = __NAME__;
const phone = __PHONE__;
const STEP = Number(__STEP__);

// The floating round blue buttons of Rubika: pencil (new chat) and + (new contact).
const roundBlue = (el) => {
  if (!visible(el)) return false;
  const rect = el.getBoundingClientRect();
  const w = rect.width, h = rect.height;
  if (w < 34 || w > 90 || Math.abs(w - h) > 14) return false;
  const style = getComputedStyle(el);
  const m = String(style.backgroundColor || '').match(/rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/);
  if (!m) return false;
  const r = +m[1], g = +m[2], b = +m[3];
  if (!(b > 165 && b - r > 60 && b >= g - 10)) return false;
  const radius = parseFloat(style.borderTopLeftRadius || style.borderRadius || '0');
  return radius >= Math.min(w, h) * 0.3 || radius >= 12;
};
const positioned = (el) => {
  let node = el;
  for (let i = 0; i < 6 && node && node !== document.body; i += 1, node = node.parentElement) {
    const pos = getComputedStyle(node).position;
    if (pos === 'fixed' || pos === 'absolute') return true;
  }
  return false;
};
const findFab = () => {
  const hits = [...document.querySelectorAll('button, [role="button"], a, div, span')]
    .filter(roundBlue)
    .map((el) => ({el, top: el.getBoundingClientRect().top, float: positioned(el)}));
  if (!hits.length) return null;
  const floating = hits.filter((item) => item.float);
  const pool = floating.length ? floating : hits;
  pool.sort((a, b) => b.top - a.top);
  const node = pool[0].el;
  return node.closest('button, [role="button"], a') || node;
};
const findDialog = () => {
  let best = null;
  const nodes = [...document.querySelectorAll('div, form, section, aside, [role="dialog"]')];
  for (const el of nodes) {
    if (!visible(el)) continue;
    const text = textOf(el);
    if (!text.includes('افزودن مخاطب جدید')) continue;
    const inputs = [...el.querySelectorAll('input')].filter(visible);
    if (!inputs.length) continue;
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
  if (near) parts.push(textOf(near).slice(0, 60));
  return parts.filter(Boolean).join(' ').toLowerCase();
};

// 1) Click the pencil button on the chat list (or + on the contacts page).
let fab = findFab();
if (!fab) {
  const back = [...document.querySelectorAll('[aria-label], [title], button, [role="button"]')]
    .filter((el) => visible(el) && /بازگشت|back/i.test(
      (el.getAttribute('aria-label') || '') + ' ' + (el.getAttribute('title') || '') + ' ' + textOf(el)))
    .pop();
  if (back) { back.click(); await sleep(STEP); fab = findFab(); }
}
if (!fab) {
  return {ok: false, step: 'pencil',
    detail: 'دکمه مداد در صفحه روبیکا پیدا نشد. صفحه اصلی روبیکا (لیست گفتگوها) را باز کنید و دوباره بزنید.'};
}
fab.click();
await sleep(STEP);

// 2) If the new-contact window is not open yet, click the + button.
let dlg = findDialog();
if (!dlg) {
  const plus = findFab();
  if (plus) { plus.click(); await sleep(STEP); dlg = findDialog(); }
}
if (!dlg) {
  return {ok: false, step: 'dialog',
    detail: 'پنجره «افزودن مخاطب جدید» باز نشد. دکمه + صفحه مخاطبین را ببینید.'};
}

// 3) Fill the form: name and mobile number.
const inputs = dlg.inputs;
const hints = inputs.map(fieldHint);
const phoneIdx = hints.findIndex((h) => /شماره|همراه|موبایل|تلفن|tel|phone|mobile/.test(h));
const lastIdx = hints.findIndex((h) => /خانوادگی|last/.test(h));
const pIdx = phoneIdx >= 0 ? phoneIdx : inputs.length - 1;
let nameIdx = hints.findIndex((h, i) => i !== pIdx && i !== lastIdx && /نام|name/.test(h));
if (nameIdx < 0) nameIdx = inputs.findIndex((_, i) => i !== pIdx && i !== lastIdx);
if (nameIdx >= 0) setValue(inputs[nameIdx], name);
setValue(inputs[pIdx], phone);
await sleep(STEP);

// 4) Click «افزودن» inside the window.
const addNodes = [...dlg.el.querySelectorAll('button, [role="button"], div, span')]
  .filter((el) => visible(el) && textOf(el).replace(/\\s+/g, '') === 'افزودن')
  .map((el) => el.closest('button, [role="button"]') || el)
  .filter((el, i, arr) => arr.indexOf(el) === i);
if (!addNodes.length) {
  return {ok: false, step: 'save',
    detail: 'دکمه «افزودن» پیدا نشد. نام و شماره در فرم نوشته شد؛ خودتان افزودن را بزنید.'};
}
addNodes[0].click();
await sleep(STEP);

// 5) Check that the form closed.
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
  return {
    url: String(location.href || ''),
    title: String(document.title || ''),
    saved_at: new Date().toISOString(),
    elements: items,
  };
})()
"""
