// Element picker. The function below is self-contained: app.js injects its
// source text into the Rubika webview page and gets back the picked element.
window.omniPickElement = function () {
  return new Promise(function (resolve) {
    if (window.__omniPicker && typeof window.__omniPicker.cancel === "function") {
      try { window.__omniPicker.cancel(); } catch (e) {}
    }

    var uid = "__omni_picker_" + Date.now();
    var done = false;

    var box = document.createElement("div");
    box.setAttribute("data-omni-picker", "1");
    box.style.cssText =
      "position:fixed;z-index:2147483646;pointer-events:none;display:none;" +
      "border:2px solid #8b5cff;background:rgba(139,92,255,0.18);border-radius:6px;" +
      "box-shadow:0 0 0 1px rgba(0,0,0,0.25);box-sizing:border-box;";

    var tag = document.createElement("div");
    tag.setAttribute("data-omni-picker", "1");
    tag.style.cssText =
      "position:fixed;z-index:2147483647;pointer-events:none;display:none;direction:ltr;" +
      "background:#1b1f33;color:#fff;font:12px/1.4 system-ui,sans-serif;padding:4px 8px;" +
      "border-radius:6px;border:1px solid #8b5cff;max-width:340px;white-space:nowrap;" +
      "overflow:hidden;text-overflow:ellipsis;box-sizing:border-box;";

    var hint = document.createElement("div");
    hint.setAttribute("data-omni-picker", "1");
    hint.style.cssText =
      "position:fixed;top:10px;left:50%;transform:translateX(-50%);z-index:2147483647;" +
      "pointer-events:none;background:#1b1f33;color:#fff;font:13px/1.5 system-ui,sans-serif;" +
      "padding:8px 14px;border-radius:999px;border:1px solid #8b5cff;direction:rtl;" +
      "box-shadow:0 8px 24px rgba(0,0,0,0.35);white-space:nowrap;";
    hint.textContent = "روی دکمه یا عنصر مورد نظر کلیک کنید · Esc برای لغو";

    function cssEscape(value) {
      if (window.CSS && typeof window.CSS.escape === "function") return window.CSS.escape(value);
      return String(value).replace(/[^a-zA-Z0-9_-]/g, "\\$&");
    }

    function isUnique(selector) {
      try {
        return document.querySelectorAll(selector).length === 1;
      } catch (e) {
        return false;
      }
    }

    function attrSelector(el) {
      var names = ["data-testid", "data-test-id", "data-test", "data-qa", "data-id", "name", "aria-label", "title"];
      for (var i = 0; i < names.length; i++) {
        var val = el.getAttribute(names[i]);
        if (val && val.trim() && val.length <= 60) {
          var safe = val.replace(/\\/g, "\\\\").replace(/"/g, '\\"');
          var sel = el.tagName.toLowerCase() + "[" + names[i] + '="' + safe + '"]';
          if (isUnique(sel)) return sel;
        }
      }
      return "";
    }

    function buildSelector(el) {
      if (!el || el.nodeType !== 1) return "";
      if (el.id && isUnique("#" + cssEscape(el.id))) return "#" + cssEscape(el.id);
      var own = attrSelector(el);
      if (own) return own;

      var parts = [];
      var node = el;
      while (node && node.nodeType === 1 && node !== document.documentElement) {
        if (node.id && isUnique("#" + cssEscape(node.id))) {
          parts.unshift("#" + cssEscape(node.id));
          return parts.join(" > ");
        }
        var sel = node.tagName.toLowerCase();
        var parent = node.parentElement;
        if (parent) {
          var index = 1;
          var count = 0;
          for (var i = 0; i < parent.children.length; i++) {
            var child = parent.children[i];
            if (child.tagName === node.tagName) {
              count++;
              if (child === node) index = count;
            }
          }
          if (count > 1) sel += ":nth-of-type(" + index + ")";
        }
        parts.unshift(sel);
        var candidate = parts.join(" > ");
        if (isUnique(candidate)) return candidate;
        node = parent;
      }
      return parts.join(" > ");
    }

    function targetOf(el) {
      if (!el || el.nodeType !== 1) return null;
      var clickable = el.closest
        ? el.closest('button,a,[role="button"],input,select,textarea,[onclick],[tabindex]')
        : null;
      return clickable || el;
    }

    function describe(el) {
      var text = el.innerText || el.value || el.getAttribute("aria-label") || el.getAttribute("title") || "";
      text = String(text).replace(/\s+/g, " ").trim();
      if (text.length > 40) text = text.slice(0, 40) + "…";
      return text;
    }

    function onMove(e) {
      var el = targetOf(document.elementFromPoint(e.clientX, e.clientY));
      if (!el) {
        box.style.display = "none";
        tag.style.display = "none";
        return;
      }
      var r = el.getBoundingClientRect();
      box.style.display = "block";
      box.style.left = r.left + "px";
      box.style.top = r.top + "px";
      box.style.width = r.width + "px";
      box.style.height = r.height + "px";
      var text = describe(el);
      tag.textContent = el.tagName.toLowerCase() + (text ? " · " + text : "");
      tag.style.display = "block";
      var top = r.top - 28;
      if (top < 4) top = Math.min(window.innerHeight - 26, r.bottom + 6);
      tag.style.top = Math.max(4, top) + "px";
      tag.style.left = Math.max(4, Math.min(r.left, window.innerWidth - 250)) + "px";
    }

    function swallow(e) {
      e.preventDefault();
      e.stopPropagation();
      if (e.stopImmediatePropagation) e.stopImmediatePropagation();
    }

    function onDown(e) {
      swallow(e);
    }

    function onClick(e) {
      swallow(e);
      var el = targetOf(e.target);
      if (!el) return;
      var selector = buildSelector(el);
      finish({
        cancelled: false,
        selector: selector,
        label: describe(el),
        tagName: el.tagName.toLowerCase()
      });
    }

    function onKey(e) {
      if (e.key === "Escape" || e.key === "Esc") {
        swallow(e);
        finish({ cancelled: true });
      }
    }

    function finish(result) {
      if (done) return;
      done = true;
      document.removeEventListener("mousemove", onMove, true);
      document.removeEventListener("pointerdown", onDown, true);
      document.removeEventListener("mousedown", onDown, true);
      document.removeEventListener("mouseup", onDown, true);
      document.removeEventListener("click", onClick, true);
      document.removeEventListener("keydown", onKey, true);
      if (box.parentNode) box.parentNode.removeChild(box);
      if (tag.parentNode) tag.parentNode.removeChild(tag);
      if (hint.parentNode) hint.parentNode.removeChild(hint);
      if (window.__omniPicker && window.__omniPicker.uid === uid) window.__omniPicker = null;
      resolve(result);
    }

    document.documentElement.appendChild(box);
    document.documentElement.appendChild(tag);
    document.documentElement.appendChild(hint);

    document.addEventListener("mousemove", onMove, true);
    document.addEventListener("pointerdown", onDown, true);
    document.addEventListener("mousedown", onDown, true);
    document.addEventListener("mouseup", onDown, true);
    document.addEventListener("click", onClick, true);
    document.addEventListener("keydown", onKey, true);

    window.__omniPicker = { uid: uid, cancel: function () { finish({ cancelled: true }); } };
  });
};
