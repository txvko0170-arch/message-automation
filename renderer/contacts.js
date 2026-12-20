// Contact extractor. The function below is self-contained: app.js injects its
// source text into the Rubika webview page and gets back the contacts shown in
// the Rubika contacts list.
window.omniExtractContacts = function () {
  return new Promise(function (resolve) {
    function text(el) {
      return el ? String(el.textContent || "").replace(/\s+/g, " ").trim() : "";
    }

    function findContainer() {
      var lists = document.querySelectorAll(".contacts-container");
      var best = null;
      var bestScore = -1;
      for (var i = 0; i < lists.length; i++) {
        var rect = lists[i].getBoundingClientRect();
        var visible = rect.width > 0 && rect.height > 0;
        var score = lists[i].querySelectorAll("li").length + (visible ? 1000 : 0);
        if (score > bestScore) {
          bestScore = score;
          best = lists[i];
        }
      }
      return best;
    }

    function findScroller(el) {
      var node = el;
      while (node && node.nodeType === 1 && node !== document.body) {
        if (node.scrollHeight > node.clientHeight + 8) {
          var style = window.getComputedStyle(node);
          if (/(auto|scroll)/.test(style.overflowY)) return node;
        }
        node = node.parentElement;
      }
      return null;
    }

    function collect() {
      var container = findContainer();
      if (!container) return null;
      var out = [];
      var rows = container.querySelectorAll("li");
      for (var i = 0; i < rows.length; i++) {
        var row = rows[i];
        var nameEl = row.querySelector(".peer-title") || row.querySelector(".user-title");
        var name = text(nameEl);
        if (!name) continue;
        var sub = text(row.querySelector(".user-last-message"));
        var username = "";
        var phone = "";
        if (sub) {
          var cleaned = sub.replace(/^@/, "");
          if (/^\+?[0-9][0-9\s-]{5,}$/.test(cleaned)) {
            phone = cleaned.replace(/[\s-]/g, "");
          } else if (sub.charAt(0) === "@" || /^[A-Za-z0-9_.]{3,}$/.test(cleaned)) {
            username = cleaned;
          }
        }
        out.push({ name: name, username: username, phone: phone });
      }
      return { container: container, rows: out };
    }

    var first = collect();
    if (!first) {
      resolve({ ok: false, reason: "noList", contacts: [] });
      return;
    }

    var scroller = findScroller(first.container);
    var lastCount = -1;
    var stable = 0;
    var rounds = 0;

    function finish() {
      var res = collect();
      resolve({ ok: true, contacts: res ? res.rows : [] });
    }

    function step() {
      var cur = collect();
      var count = cur ? cur.rows.length : 0;
      if (count !== lastCount) {
        lastCount = count;
        stable = 0;
      } else {
        stable++;
      }
      if (!scroller || stable >= 3 || rounds >= 30) {
        finish();
        return;
      }
      rounds++;
      var before = scroller.scrollTop;
      scroller.scrollTop = scroller.scrollHeight;
      try {
        scroller.dispatchEvent(new Event("scroll", { bubbles: true }));
      } catch (e) {}
      if (scroller.scrollTop === before && stable >= 1) {
        finish();
        return;
      }
      setTimeout(step, 350);
    }

    setTimeout(step, 200);
  });
};
