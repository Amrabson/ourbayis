/* The static preview only (tools/export_static.py copies it to docs/): there is no server, so a form opens an example of
   the page that follows it, a small change on the page stays until it's reloaded, and nothing is saved or sent. */
(function () {
  "use strict";
  var he = document.documentElement.lang === "he";
  var SAY = he ? {
    next: "זו דוגמה לעמוד הבא. שום דבר לא נשמר ולא נשלח.",
    kept: "כאן זו רק דוגמה: השינוי לא נשמר.",
    off: "החלק הזה לא כלול בתצוגה המקדימה.",
    find: "החיפוש והסינון עובדים רק באתר עצמו.",
    pay: "ברשימה אמיתית זה פותח את קישור התשלום של הזוג.",
    friend: "בעמוד אמיתי זה פותח את קישור התשלום של מי שאוסף את הכסף.",
    order: "בהזמנה אמיתית זה פותח את קישור התשלום ששלחנו.",
    pick: "קודם בוחרים לפחות מתנה אחת.",
    same: "עוד מתנות מ-IKEA", one: "הכול מגיע במשלוח אחד.", add: "הוספה"
  } : {
    next: "This is an example of the next page. Nothing was saved or sent.",
    kept: "This is only an example, so the change isn't saved.",
    off: "This part isn't in the preview.",
    find: "Search and filters only work on the real site.",
    pay: "On a real registry this opens the couple's own payment link.",
    friend: "On a real page this opens the payment link of whoever is collecting.",
    order: "On a real order this opens the payment link we sent.",
    pick: "Choose at least one gift first.",
    same: "Also from IKEA", one: "It all comes in one delivery.", add: "Add"
  };
  var box, timer;
  function say(text) {
    if (!box) {
      box = document.createElement("div");
      box.className = "demo-say";
      box.setAttribute("role", "status");
      document.body.appendChild(box);
    }
    box.textContent = "";
    // a dialog covers everything outside it: speak from inside the open one
    (document.querySelector("dialog[open]") || document.body).appendChild(box);
    setTimeout(function () { box.textContent = text; box.classList.add("is-on"); }, 30);
    clearTimeout(timer);
    timer = setTimeout(function () { box.classList.remove("is-on"); }, 6000);
  }
  function flag(set) {
    try {
      if (set) sessionStorage.setItem("ob_demo_next", "1");
      else {
        var was = sessionStorage.getItem("ob_demo_next");
        sessionStorage.removeItem("ob_demo_next");
        return was;
      }
    } catch (e) { return ""; }
  }
  if (flag()) say(SAY.next);

  // ---- the basket page holds every gift that's open: keep the ones this visitor chose, before app.js reads the page
  var bag = document.querySelector("[data-basket-sync][data-basket-ids]"), list = bag && bag.querySelector(".basket-list");
  function basketKey() { return "ob_basket_" + bag.getAttribute("data-basket-sync"); }
  if (list) {
    var want = /[?&]items=([0-9,]*)/.exec(location.search), ids;
    try { ids = want ? want[1].split(",") : JSON.parse(localStorage.getItem(basketKey()) || "[]"); } catch (e) { ids = []; }
    var lines = [].slice.call(list.querySelectorAll(".basket-line")), sum = 0;
    var idOf = function (li) { return li.querySelector("input[name=item]").value; };
    if (!lines.some(function (li) { return ids.indexOf(idOf(li)) !== -1; })) ids = lines.slice(0, 3).map(idOf);
    var ikea = false, more = [];
    lines.forEach(function (li) {
      var from = li.getAttribute("data-store") === "IKEA";
      if (ids.indexOf(idOf(li)) === -1) { li.remove(); if (from) more.push(li); return; }
      sum += +li.getAttribute("data-price") || 0;
      ikea = ikea || from;
    });
    // the page's delivery charges are for every gift on it: only IKEA's is the same for a few of them
    var deliv = bag.querySelector("[data-basket-deliv]");
    if (deliv) [].forEach.call(deliv.querySelectorAll("span"), function (s) { if (s.textContent.indexOf("IKEA") !== 0) s.remove(); });
    if (deliv && !ikea) deliv.remove();
    if (deliv && ikea && more.length) {   // the site's own "Also from IKEA" (templates/basket.html)
      var box2 = document.createElement("section"), ul = document.createElement("ul");
      box2.className = "basket-same";
      box2.innerHTML = "<h2></h2><p class=hint></p>";
      box2.firstChild.textContent = SAY.same;
      box2.lastChild.textContent = SAY.one;
      more.slice(0, 3).forEach(function (li) {
        var row = document.createElement("li"), name = document.createElement("span"), b = document.createElement("button");
        [].forEach.call(li.querySelectorAll(".basket-thumb"), function (p) { row.appendChild(p); });
        name.className = "same-name";
        name.appendChild(li.querySelector(".basket-name bdi"));
        name.appendChild(li.querySelector(".gift-price"));
        b.className = "btn btn-ghost btn-sm";
        b.name = "add";
        b.value = idOf(li);
        b.textContent = "+ " + SAY.add;
        row.appendChild(name);
        row.appendChild(b);
        ul.appendChild(row);
      });
      box2.appendChild(ul);
      deliv.after(box2);
    }
    bag.setAttribute("data-basket-ids", ids.join(","));
    var forAll = bag.querySelector(".basket-all");   // one gift left: its own question is enough
    if (forAll && ids.length < 2) forAll.remove();
    var total = bag.querySelector("[data-basket-sum]");
    if (total) total.textContent = "₪" + sum.toLocaleString("en-US");
  }

  // ---- forms
  function way(form, by) {
    var f = new FormData(form), order = false, cash = false;
    if (f.get("step") === "order") return "send";
    var all = f.get("give_all");
    if (all && all !== "each") return all;
    f.forEach(function (v, k) {
      if (k === "give" || k.indexOf("give_") === 0) { order = order || v === "order"; cash = cash || v === "cash"; }
    });
    if (order) return "order";
    if (f.get("give") === "chip" && f.get("chip_preset") !== "store") return "chip";
    return cash ? "cash" : "buy";
  }
  function go(form, by) {
    var next = by && by.getAttribute("data-demo-next") || form.getAttribute("data-demo-next");
    if (by && (by.name === "back" || by.value === "edit")) { history.back(); return; }
    if (by && (by.name === "remove" || by.name === "add") && list) {
      var left = [].map.call(list.querySelectorAll("input[name=item]"), function (i) { return i.value; })
        .filter(function (id) { return id !== by.value; }).concat(by.name === "add" ? [by.value] : []);
      try { localStorage.setItem(basketKey(), JSON.stringify(left)); } catch (e) { /* the address says it too */ }
      if (left.length) location.replace(location.pathname + "?items=" + left.join(","));
      else history.back();
      return;
    }
    if (!next) { say((form.getAttribute("method") || "get").toLowerCase() === "get" ? SAY.find : SAY.kept); return; }
    next = JSON.parse(next);
    if (next.choose && way(form, by) !== "send" && !form.querySelector("input[name=item]:checked, input[name=item][type=hidden]")) {
      say(SAY.pick);
      return;
    }
    var how = way(form, by);
    flag(true);
    location.href = next[how] || next[how === "send" ? "send" : "choose"] || next[""] || next[Object.keys(next)[0]];
  }
  // these are answered on the page itself, by app.js, through the fetch below
  var LIVE = ".mine-row, [data-add-inline], [data-plus], [data-us-reveal], [data-send-form], [data-add-box]";
  document.querySelectorAll("form[data-demo-next]").forEach(function (f) { f.noValidate = true; });
  document.addEventListener("submit", function (e) {
    var lines = e.target.hasAttribute("data-add-box") && /\n|https?:|www\./i.test(e.target.elements.text.value.trim());   // a link or a list
    if (e.target.matches(LIVE) && !lines) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    go(e.target, e.submitter);
  }, true);
  HTMLFormElement.prototype.submit = function () { go(this); };

  // the "add a gift" box: matches from the catalog file the export wrote
  var gifts;
  function matches(url) {
    var at = url.split("?q="), q = decodeURIComponent(at[1] || "").toLowerCase();
    gifts = gifts || real(at[0]).then(function (r) { return r.json(); });
    return gifts.then(function (all) {
      var words = q.split(/\s+/).map(function (w) { return w.length > 3 ? w.replace(/(es|s)$/, "") : w; });
      var hits = all.filter(function (g) {
        var names = (g[0] + " " + g[1]).toLowerCase();
        return words.every(function (w) { return names.indexOf(w) !== -1; });
      }).sort(function (a, b) { return (b[0].toLowerCase().indexOf(words[0]) === 0) - (a[0].toLowerCase().indexOf(words[0]) === 0); }).slice(0, 6);
      var ul = document.createElement("ul"), add = he ? "הוספה" : "Add", added = he ? "✓ נוסף" : "Added ✓";
      ul.setAttribute("data-count", hits.length);
      hits.concat([null]).forEach(function (g) {
        var li = ul.appendChild(document.createElement("li"));
        if (g) {
          var pic = li.appendChild(document.createElement("span"));
          if (g[4]) { pic = pic.appendChild(document.createElement("img")); pic.src = g[4]; pic.alt = ""; pic.referrerPolicy = "no-referrer"; }
        } else li.className = "add-own";
        var what = li.appendChild(document.createElement("span")), small = document.createElement("small");
        what.className = "add-what";
        what.appendChild(document.createElement("strong")).textContent = g ? g[0] : (he ? "להוסיף כמו שכתבתם: " : "Add as you wrote it: ") + q;
        small.textContent = g ? (g[2] ? "₪" + g[2].toLocaleString("en-US") : "") + (g[3] ? " · " + g[3] : "") : (he ? "אפשר להשלים מחיר או קישור אחר כך" : "You can put in a price or a link afterwards");
        what.appendChild(small);
        var f = li.appendChild(document.createElement("form")), b = f.appendChild(document.createElement("button"));
        f.setAttribute("data-add-inline", added);
        f.setAttribute("action", "#");
        b.className = "btn btn-sm " + (g ? "btn-primary" : "btn-ghost");
        b.textContent = add;
      });
      return new Response(ul.outerHTML, { headers: { "Content-Type": "text/html" } });
    });
  }

  var real = window.fetch, rows = {};
  if (real) window.fetch = function (url, opt) {
    if (/gifts\.json\?q=/.test(url)) return matches(url);
    if (!opt || (opt.method || "GET").toUpperCase() !== "POST") return real.apply(this, arguments);
    if (/\.json$/.test(url)) return real(url);     // an answer the export recorded
    var out = { ok: true, message: SAY.kept, n: 0, bar: "" }, body = String(opt.body || "");
    var row = [].filter.call(document.querySelectorAll(".mine-row"), function (r) { return r.action === url; })[0];
    if (/(^|&)delete=1/.test(body) && row) rows[row.getAttribute("data-restore")] = { id: row.id.slice(5), row: row.outerHTML };
    if (rows[url]) { out.id = rows[url].id; out.row = rows[url].row; }
    if (/(^|&)catalog_id=/.test(body) && !document.querySelector("form[data-plus]")) out.ok = false;
    return Promise.resolve(new Response(JSON.stringify(out), { headers: { "Content-Type": "application/json" } }));
  };

  // ---- links that need the server, or a real couple
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("[data-demo-off], [data-demo-pay]");
    if (!a) return;
    e.preventDefault();
    say(a.hasAttribute("data-demo-off") ? SAY.off : SAY[a.getAttribute("data-demo-pay") || "pay"]);
  }, true);
})();
