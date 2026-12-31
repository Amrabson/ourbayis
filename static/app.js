/* OurBayis — all site JS lives here (CSP: script-src 'self', no inline). */
(function () {
  "use strict";

  // .reveal sections are only hidden once this runs (html.js), so a failed script never blanks the page
  document.documentElement.classList.add("js");

  // programmatic scrolling jumps instead of gliding when the visitor asked for reduced motion
  function scrollMode() {
    return window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth";
  }

  // in-page find (the couple's own gifts on /registry/items, a guest on a registry). Every typed word must appear in
  // the row's data-find in some spelling: as typed, without its plural ending (the rules of ob_search._singular), or
  // one of the other words in data-syn (ob_search.page_find_map: shabbat -> shabbos, plata -> platta). Niqqud and
  // gershayim are ignored, so a Hebrew word with vowels, or with " for ״, still matches. The words in FIND_WHOLE (the
  // list ob_search.WHOLE) are also found inside others ("bin" in cabinet), so they have to stand by themselves.
  function findNorm(s) {
    return (s || "").toLowerCase().replace(/[\u0591-\u05c7\u200e\u200f]/g, "").replace(/['"\u05f3\u05f4\u2019\u201d]/g, "")
      .replace(/\s+/g, " ").trim();
  }
  var FIND_WHOLE = ["shas", "dishes", "glasses", "bin", "hob", "cot", "ac", "iron", "robe", "hammer", "פן", "תה", "לול", "בוש", "מגב", "פוך", "קלחת", "שס"];
  function findSynonyms(raw) {
    var out = {};
    Object.keys(raw || {}).forEach(function (k) { out[findNorm(k)] = (raw[k] || []).map(findNorm); });
    return out;
  }
  function findSingular(w) {
    var out = [];
    if (FIND_WHOLE.indexOf(w) !== -1) return out;
    if (/[\u0590-\u05ff]/.test(w)) {
      if (w.length > 5 && /(ות|ים)$/.test(w)) out.push(w.slice(0, -2));
      if (w.length > 2 && /ה$/.test(w)) out.push(w.slice(0, -1) + "ת");
      return out;
    }
    if (w.length > 4 && /ves$/.test(w)) out.push(w.slice(0, -3) + "fe", w.slice(0, -3) + "f");
    if (w.length > 4 && /ies$/.test(w)) out.push(w.slice(0, -3) + "y");
    if (w.length > 4 && /(ches|shes|sses|xes)$/.test(w)) out.push(w.slice(0, -2));
    if (w.length > 3 && /s$/.test(w) && !/ss$/.test(w)) out.push(w.slice(0, -1));
    return out;
  }
  function findParts(q, syn) {
    var words = findNorm(q).split(" ").filter(Boolean), parts = [], w, n;
    function known(s) { return syn[s]; }
    for (var i = 0; i < words.length; i += n) {
      for (n = Math.min(4, words.length - i); n > 0; n--) {      // a phrase the list knows is one word ("garbage can")
        w = words.slice(i, i + n).join(" ");
        if (n === 1 || known(w) || findSingular(w).some(known)) break;
      }
      var vs = [w].concat(syn[w] || []);
      findSingular(w).forEach(function (s) { vs.push(s); vs = vs.concat(syn[s] || []); });
      parts.push(vs);
    }
    return parts;
  }
  function findHas(text, v) {
    var whole = FIND_WHOLE.indexOf(v) !== -1;
    if (!whole && !/^[a-z]{1,3}$/.test(v)) return text.indexOf(v) !== -1;   // three letters or fewer open a word
    return new RegExp("(^|[^a-zא-ת])" + v + (whole ? "s?($|[^a-zא-ת])" : "")).test(text);
  }
  function findMatch(text, parts) {
    return parts.every(function (vs) { return vs.some(function (v) { return findHas(text, v); }); });
  }
  function findSynFrom(el) {
    try { return findSynonyms(JSON.parse(el.getAttribute("data-syn") || "{}")); } catch (e) { return {}; }
  }
  // end of in-page find helpers

  // a find box over a plain list on the page (/compare): rows that don't match hide, and so do emptied sections
  document.addEventListener("DOMContentLoaded", function () {
    var label = document.querySelector("[data-list-find]"), none = document.querySelector("[data-list-none]");
    var list = label && document.querySelector(label.getAttribute("data-list-find"));
    if (!list) return;
    var box = label.querySelector("input"), syn = findSynFrom(box);
    var rows = [].slice.call(list.querySelectorAll("[data-find]"));
    label.hidden = false;
    function run() {
      var parts = findParts(box.value, syn), left = 0;
      rows.forEach(function (r) {
        var on = findMatch(findNorm(r.getAttribute("data-find")), parts);
        r.hidden = !on;
        if (on) left++;
      });
      [].forEach.call(list.querySelectorAll("section"), function (s) { s.hidden = !s.querySelector("[data-find]:not([hidden])"); });
      if (none) none.hidden = left > 0;
    }
    box.addEventListener("input", run);
    if (box.value) run();
  });

  // the search box in the header: suggestions while typing. Plain links in a list; arrow keys move through them.
  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("hdr-find"), opener = document.querySelector("[data-search-open]");
    if (!form) return;
    var input = form.querySelector("input"), box = null, timer = 0, asked = 0, at = -1, last = "";
    if (opener) opener.addEventListener("click", function (e) {
      e.preventDefault();
      var open = document.querySelector(".site-header").classList.toggle("is-searching");
      opener.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) input.focus(); else close();
    });
    if (!window.fetch || !form.hasAttribute("data-suggest")) return;
    function links() { return box ? [].slice.call(box.querySelectorAll("a")) : []; }
    function close() {
      if (box) { box.remove(); box = null; }
      at = -1;
      input.setAttribute("aria-expanded", "false");
      input.removeAttribute("aria-activedescendant");
    }
    function mark(i) {
      var all = links();
      if (!all.length) return;
      at = (i + all.length + 1) % (all.length + 1);   // the last place is the box itself
      all.forEach(function (a, n) { a.setAttribute("aria-selected", n === at ? "true" : "false"); });
      if (all[at]) { input.setAttribute("aria-activedescendant", all[at].id); all[at].scrollIntoView({ block: "nearest" }); }
      else { at = -1; input.removeAttribute("aria-activedescendant"); }
    }
    function el(tag, cls, text) {
      var n = document.createElement(tag);
      if (cls) n.className = cls;
      if (text) n.textContent = text;
      return n;
    }
    function draw(d) {
      close();
      box = el("div", "suggest");
      box.id = "hdr-suggest";
      box.setAttribute("role", "listbox");
      box.setAttribute("aria-label", input.getAttribute("aria-label"));
      d.rows.concat([{ kind: "all", label: d.all, url: d.url }]).forEach(function (r, i) {
        var a = el("a", "suggest-row suggest-" + r.kind), pic = el("span", "suggest-pic");
        a.href = r.url;
        a.id = "sg-" + i;
        a.tabIndex = -1;
        a.setAttribute("role", "option");
        a.setAttribute("aria-selected", "false");
        if (r.kind !== "all") {
          if (r.img) {
            var img = el("img");
            img.alt = "";
            img.referrerPolicy = "no-referrer";
            img.addEventListener("error", function () { img.remove(); });
            img.src = r.img;
            pic.appendChild(img);
          }
          a.appendChild(pic);
        }
        var name = el("span", "suggest-name", r.label);
        name.dir = "auto";
        a.appendChild(name);
        if (r.note) a.appendChild(el("span", "suggest-note bdi", r.note));
        box.appendChild(a);
      });
      form.appendChild(box);
      input.setAttribute("aria-expanded", "true");
    }
    function ask() {
      var q = input.value.trim(), n = ++asked;
      if (q.length < 2) { last = ""; close(); return; }
      if (q === last && box) return;
      fetch(form.getAttribute("data-suggest") + "?q=" + encodeURIComponent(q), { credentials: "same-origin" })
        .then(function (r) { return r.ok ? r.json() : null; })
        .then(function (d) { if (d && n === asked && document.activeElement === input) { last = q; draw(d); } })
        .catch(function () {});
    }
    input.setAttribute("role", "combobox");
    input.setAttribute("aria-autocomplete", "list");
    input.setAttribute("aria-expanded", "false");
    input.setAttribute("aria-controls", "hdr-suggest");
    input.addEventListener("input", function () { clearTimeout(timer); timer = setTimeout(ask, 140); });
    input.addEventListener("focus", ask);
    input.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" && box) { e.preventDefault(); mark(at + 1); }
      else if (e.key === "ArrowUp" && box) { e.preventDefault(); mark(at === -1 ? links().length - 1 : at - 1); }
      else if (e.key === "Enter" && at > -1) { e.preventDefault(); links()[at].click(); }
      else if (e.key === "Escape" && box) { e.preventDefault(); close(); }
    });
    document.addEventListener("click", function (e) { if (!form.contains(e.target)) close(); });
    form.addEventListener("focusout", function (e) { if (e.relatedTarget && !form.contains(e.relatedTarget)) close(); });
  });

  document.addEventListener("DOMContentLoaded", function () {
    // hamburger nav toggle
    var burger = document.getElementById("hamburger"), nav = document.getElementById("main-nav");
    if (burger) burger.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      burger.setAttribute("aria-expanded", open);
    });
    // Esc closes the open menu and hands focus back to the menu button (keyboard users)
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && burger && nav && nav.classList.contains("open")) {
        nav.classList.remove("open");
        burger.setAttribute("aria-expanded", "false");
        burger.focus();
      }
    });

    // the registry switcher is a <details> popover: Esc closes it and returns focus to its summary,
    // and focus moving out of it (Tab) closes it too
    document.addEventListener("keydown", function (e) {
      if (e.key !== "Escape") return;
      var d = document.querySelector("details.reg-switch[open]");
      if (!d) return;
      d.open = false;
      var sm = d.querySelector("summary");
      if (sm) sm.focus();
    });
    document.addEventListener("focusin", function (e) {
      document.querySelectorAll("details.reg-switch[open]").forEach(function (d) {
        if (!d.contains(e.target)) d.open = false;
      });
    });

    // registry browsing: category chips + "available only" + price sort, all client-side
    // (the whole list is already on the page; nothing here changes server state)
    var chips = document.getElementById("cat-chips");
    var taken = document.getElementById("reg-taken");   // what others already gave, folded under the open gifts
    var regSort = document.getElementById("reg-sort");
    var regCount = document.getElementById("reg-count");
    var regPrice = document.getElementById("reg-price");
    var roomHits = document.getElementById("room-hits");
    var planToggle = document.querySelector(".reg-plan-toggle");
    if (planToggle) planToggle.addEventListener("click", function () {
      var open = planToggle.closest(".reg-plan").classList.toggle("is-open");
      planToggle.setAttribute("aria-expanded", open ? "true" : "false");
    });
    var roomShowing = document.getElementById("reg-room-showing");
    var grid = document.querySelector(".gift-grid");
    var catFilter = "all", roomFilter = "all";
    // the guest's find box (from REG_FIND_MIN gifts): typing looks through every category and room
    var regFind = document.querySelector("[data-reg-find]");
    var regFindInput = regFind ? regFind.querySelector("input") : null;
    var regFindSyn = regFind ? findSynFrom(regFind) : {};
    if (regFind) regFind.hidden = false;
    // remember the couple's own order so "Suggested order" can put it back after a price sort
    function regCards() {
      return Array.prototype.slice.call(grid.querySelectorAll(".gift-card[data-cat]"))
        .concat(taken ? Array.prototype.slice.call(taken.querySelectorAll(".gift-card[data-cat]")) : []);
    }
    if (grid) regCards().forEach(function (card, i) { card.setAttribute("data-order", i); });
    function applyRegistryView() {
      if (!grid) return;
      var cards = regCards();
      var shown = 0, shownTaken = 0;
      var band = regPrice && regPrice.value ? regPrice.options[regPrice.selectedIndex] : null;
      var lo = band ? +band.getAttribute("data-lo") || 0 : 0;
      var hi = band && band.getAttribute("data-hi") ? +band.getAttribute("data-hi") : Infinity;
      var findQ = regFindInput ? findNorm(regFindInput.value) : "";
      var parts = findParts(findQ, regFindSyn);
      cards.forEach(function (card) {
        var price = +card.getAttribute("data-price") || 0;
        var ok = findMatch(findNorm(card.getAttribute("data-find")), parts) &&
                 (catFilter === "all" || card.getAttribute("data-cat") === catFilter) &&
                 (roomFilter === "all" || card.getAttribute("data-room") === roomFilter) &&
                 (!band || (price >= lo && price < hi));
        card.style.display = ok ? "" : "none";
        if (ok) { if (taken && taken.contains(card)) shownTaken++; else shown++; }
      });
      if (taken) {
        taken.hidden = !shownTaken;
        if (findQ && !shown && shownTaken) taken.open = true;   // what they looked for was already given
      }
      if (regSort) {
        var dir = regSort.value === "price_desc" ? -1 : 1;
        var key = regSort.value ? "data-price" : "data-order";
        cards.slice().sort(function (a, b) {
          if (regSort.value === "drop") {
            return ((+b.getAttribute("data-drop") || 0) - (+a.getAttribute("data-drop") || 0)) ||
                   (+a.getAttribute("data-order") - +b.getAttribute("data-order"));
          }
          return dir * ((+a.getAttribute(key) || 0) - (+b.getAttribute(key) || 0)) ||
                 (+a.getAttribute("data-order") - +b.getAttribute("data-order"));
        }).forEach(function (card) {
          var dlg = card.nextElementSibling && card.nextElementSibling.tagName === "DIALOG" ? card.nextElementSibling : null;
          var home = card.parentNode;
          home.appendChild(card);
          if (dlg) home.appendChild(dlg);
        });
      }
      if (regCount) {
        var label = (shown === 1 && regCount.getAttribute("data-label-one")) || regCount.getAttribute("data-label") || "";
        regCount.textContent = label.replace("{n}", shown) || (shown + " / " + cards.length);
        if (findQ && !shown && !shownTaken) regCount.textContent = regCount.getAttribute("data-none") || regCount.textContent;
      }
    }
    if (regFindInput) regFindInput.addEventListener("input", function () {
      if (findNorm(regFindInput.value)) { resetChips(); setRoom("all"); }
      applyRegistryView();
    });
    if (chips) chips.addEventListener("click", function (e) {
      var chip = e.target.closest(".chip");
      if (!chip) return;
      chips.querySelectorAll(".chip").forEach(function (c) {
        c.classList.remove("active");
        c.setAttribute("aria-pressed", "false");
      });
      chip.classList.add("active");
      chip.setAttribute("aria-pressed", "true");
      catFilter = chip.getAttribute("data-filter");
      setRoom("all");
      applyRegistryView();
    });
    if (regSort) regSort.addEventListener("change", applyRegistryView);
    if (regPrice) regPrice.addEventListener("change", applyRegistryView);

    // "their home, filling up": each room of the drawing filters the list to the gifts that live
    // there (a second tap, or "Show every room", brings the whole list back)
    function setRoom(room) {
      roomFilter = room;
      if (!roomHits) return;
      var name = "";
      roomHits.querySelectorAll(".room-hit").forEach(function (b) {
        var on = b.getAttribute("data-room") === room;
        b.setAttribute("aria-pressed", on ? "true" : "false");
        if (on) name = b.getAttribute("data-room-name");
      });
      if (roomShowing) {
        roomShowing.hidden = room === "all";
        roomShowing.querySelector("span").textContent = (roomShowing.getAttribute("data-label") || "").replace("{room}", name);
      }
    }
    function resetChips() {
      if (!chips) return;
      catFilter = "all";
      chips.querySelectorAll(".chip").forEach(function (c) {
        var all = c.getAttribute("data-filter") === "all";
        c.classList.toggle("active", all);
        c.setAttribute("aria-pressed", all ? "true" : "false");
      });
    }
    if (roomHits) roomHits.addEventListener("click", function (e) {
      var b = e.target.closest(".room-hit");
      if (!b) return;
      var room = b.getAttribute("data-room");
      resetChips();
      setRoom(roomFilter === room ? "all" : room);
      applyRegistryView();
      // the drawing follows the gifts: bring the list, and the line saying which room it shows, into view
      var top = document.getElementById("reg-list-head") || grid;
      if (roomFilter !== "all" && top) top.scrollIntoView({ behavior: scrollMode(), block: "start" });
    });
    var roomClear = document.getElementById("reg-room-clear");
    if (roomClear) roomClear.addEventListener("click", function () { setRoom("all"); applyRegistryView(); });
    // browsers restore the checkbox/select after Back or reload; make the list match them
    // (they're restored after DOMContentLoaded, so check again on pageshow)
    window.addEventListener("pageshow", function () {
      if (grid && ((regSort && regSort.value) || (regPrice && regPrice.value) ||
                   (regFindInput && regFindInput.value))) {
        applyRegistryView();
        var openFilters = document.querySelector(".reg-list-head:not(.is-open) .reg-filter");
        var filterBtn = document.querySelector(".reg-filter-toggle");
        if (openFilters && filterBtn) filterBtn.click();   // a filter is on: don't hide it behind the button
      }
    });
  });

  // Messages render at the top of the page, but many actions send you back to a spot lower down
  // (#item-12, #mine, #claim-3) — so the "done" / "that didn't work" line would be off-screen.
  // When the page opens at a #fragment, show the messages as a toast pinned to the bottom instead.
  document.addEventListener("DOMContentLoaded", function () {
    var stack = document.querySelector(".flash-stack");
    if (!stack || !location.hash) return;
    stack.classList.add("flash-toast");
    var x = document.createElement("button");
    x.type = "button";
    x.className = "flash-x";
    x.textContent = "✕";
    x.setAttribute("aria-label", stack.getAttribute("data-close-label") || "Close");
    x.addEventListener("click", function () { stack.remove(); });
    stack.appendChild(x);
    // a success note fades on its own; an error waits until it's closed
    if (!stack.querySelector(".flash-err, .flash-warn")) setTimeout(function () { stack.remove(); }, 7000);
  });

  // v3 phase 2: reveal-on-scroll for elements marked .reveal
  document.addEventListener("DOMContentLoaded", function () {
    var reveals = document.querySelectorAll(".reveal");
    if (!reveals.length) return;
    if (!("IntersectionObserver" in window) ||
        window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      reveals.forEach(function (el) { el.classList.add("in"); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (entry) {
        if (entry.isIntersecting) {
          entry.target.classList.add("in");
          io.unobserve(entry.target);
        }
      });
    }, { threshold: 0.05, rootMargin: "0px 0px -5% 0px" });
    reveals.forEach(function (el) { io.observe(el); });
  });

  // v3 phase 2: swap a broken/missing product photo for its category illustration
  document.addEventListener(
    "error",
    function (e) {
      var img = e.target;
      // a store's smaller copy failed (see the `thumb` filter): try its full-size picture once first
      if (img.tagName === "IMG" && img.dataset && img.dataset.full && img.getAttribute("src") !== img.dataset.full) {
        img.src = img.dataset.full;
        return;
      }
      if (img.tagName === "IMG" && img.classList.contains("gift-img-img")) {
        var box = img.closest(".gift-img");
        if (box) { box.classList.add("ill-box"); }
        img.style.display = "none";
      } else if (img.tagName === "IMG" && img.getAttribute("referrerpolicy") === "no-referrer") {
        // any other store picture (gift dialog, starter list, homepage rows, tracking page): a store that took
        // the product down leaves a broken-picture icon, so drop the picture and keep the text; product cards
        // (homepage rows, Send a gift) show the item's drawing instead
        var pcard = img.closest(".hx-pcard-img");
        if (pcard) { pcard.classList.add("ill-box"); }
        img.style.display = "none";   // an .pic-alt drawing right after it takes its place (style.css)
      }
    },
    true
  );

  // this script is deferred: a picture that failed before it ran never reached the handler above, so send it there now
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("img[referrerpolicy='no-referrer']").forEach(function (img) {
      if (img.complete && !img.naturalWidth && img.getAttribute("src") && img.style.display !== "none") img.dispatchEvent(new Event("error"));
    });
  });

  // one shared modal opener/closer: any [data-modal] link opens the dialog with that id. The links work without this: until it has
  // loaded, and on phones that have no dialogs, the address (#claim-12) shows the window (style.css, dialog:target)
  var lastOpener = null, dialogs = !!(window.HTMLDialogElement && HTMLDialogElement.prototype.showModal);
  if (dialogs) {
    document.documentElement.classList.add("has-dialogs");
    document.addEventListener("DOMContentLoaded", function () {   // tapped before this script was here: the same window, properly
      var asked = /^#[\w-]+$/.test(location.hash) && document.querySelector("dialog" + location.hash);
      if (!asked || asked.open) return;
      asked.showModal();
      history.replaceState(null, "", location.pathname + location.search);   // closed, it stays closed after a reload
    });
  }
  document.addEventListener("keydown", function (e) {   // a link that is a button answers the space bar too
    var a = e.key === " " && e.target.closest && e.target.closest("a[role=button]");
    if (a) { e.preventDefault(); a.click(); }
  });
  document.addEventListener("click", function (e) {
    var opener = e.target.closest("[data-modal]");
    if (opener) {
      var dlg = document.getElementById(opener.getAttribute("data-modal"));
      if (dlg && dlg.showModal) {
        lastOpener = opener;
        dlg.showModal();
        e.preventDefault();
        var first = dlg.querySelector("input:not([type=hidden]):not(.hp), select, textarea");
        if (first) first.focus();
      }
    }
    var closer = e.target.closest("[data-close]");
    if (closer) { var d = closer.closest("dialog"); if (d && dialogs && d.open) { e.preventDefault(); d.close(); } }
    // click on the backdrop closes — but only when the pointer is really outside the box:
    // a click on the dialog's own scrollbar also targets <dialog> and must not lose the form
    if (e.target.tagName === "DIALOG" && e.detail > 0) {
      var r = e.target.getBoundingClientRect();
      if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) {
        e.target.close();
      }
    }

    // data-print: print the page
    var printBtn = e.target.closest("[data-print]");
    if (printBtn) window.print();

    // data-confirm on a button (not the whole form): only that submitter needs
    // confirmation, e.g. a "delete" button next to a harmless "save" button. A form that has it asks when it's
    // submitted (below), not on every click inside it.
    var confirmBtn = e.target.closest("button[data-confirm], a[data-confirm], input[data-confirm]");
    if (confirmBtn && !window.confirm(confirmBtn.getAttribute("data-confirm"))) {
      e.preventDefault();
    }
  });

  // focus return to the element that opened a dialog, once it closes
  document.addEventListener(
    "close",
    function (e) {
      if (e.target.tagName === "DIALOG" && lastOpener && document.contains(lastOpener)) {
        lastOpener.focus();
        lastOpener = null;
      }
    },
    true
  );

  // share beacon: copy-link / WhatsApp buttons on the dashboard tell the server
  // the registry was shared (checklist step); CSRF token comes from <meta>.
  document.addEventListener("click", function (e) {
    var el = e.target.closest("[data-share-beacon]");
    if (!el || !window.fetch) return;
    var meta = document.querySelector('meta[name="csrf-token"]');
    var fd = new FormData();
    fd.append("csrf_token", meta ? meta.getAttribute("content") : "");
    fetch(el.getAttribute("data-share-beacon"), { method: "POST", body: fd, credentials: "same-origin", keepalive: true }).catch(function () {});
  });

  // direct affiliate links skip the /go/ redirect, so the click is counted with a beacon instead
  // (the CSRF token rides in the body, like the share beacon above)
  document.addEventListener("click", function (e) {
    var a = e.target.closest("a[data-go-ping]");
    if (!a || !navigator.sendBeacon) return;
    var meta = document.querySelector('meta[name="csrf-token"]');
    var fd = new FormData();
    fd.append("csrf_token", meta ? meta.getAttribute("content") : "");
    try { navigator.sendBeacon(a.getAttribute("data-go-ping"), fd); } catch (err) {}
  });

  // chip-in dialog: a typed amount replaces the chosen preset, picking a preset clears the typed one
  // (without JS the server simply takes the typed amount when there is one)
  document.addEventListener("input", function (e) {
    var box = e.target.closest(".chip-custom input");
    if (!box) return;
    var form = box.closest("form");
    if (box.value.trim() === "") return;
    form.querySelectorAll('input[name="chip_preset"]').forEach(function (r) { r.checked = false; });
  });
  document.addEventListener("change", function (e) {
    var radio = e.target.closest('input[name="chip_preset"]');
    if (!radio) return;
    var custom = radio.closest("form").querySelector(".chip-custom input");
    if (custom) custom.value = "";
  });

  // share kit: an edited message sends as edited (WhatsApp / email / copy follow the box)
  document.addEventListener("input", function (e) {
    var box = e.target.closest("[data-share-text]");
    if (!box) return;
    var msg = box.closest("[data-share-msg]"), v = box.value;
    var wa = msg.querySelector("[data-share-wa]"), mail = msg.querySelector("[data-share-mail]"),
        copy = msg.querySelector("[data-copy]");
    if (wa) wa.href = "https://wa.me/?text=" + encodeURIComponent(v);
    if (mail) mail.href = "mailto:?subject=" + encodeURIComponent(mail.getAttribute("data-subject") || "") +
      "&body=" + encodeURIComponent(v);
    if (copy) copy.setAttribute("data-copy", v);
  });

  // "show password" checkboxes: data-show-password="<input id>"
  document.addEventListener("change", function (e) {
    var box = e.target.closest("[data-show-password]");
    var input = box && document.getElementById(box.getAttribute("data-show-password"));
    if (input) input.type = box.checked ? "text" : "password";
  });

  // A button that copies says so for a moment, aloud too. (Pressed twice, it stayed "Copied!" for good.)
  function copied(btn) {
    var word = btn.getAttribute("data-copied-label") || "Copied!", box = btn.closest("dialog") || document.body;
    if (!btn._back) btn._words = btn.textContent;
    clearTimeout(btn._back);
    btn.textContent = word;
    btn._back = setTimeout(function () { btn.textContent = btn._words; btn._back = 0; }, 1600);
    if (!box._heard) {
      box._heard = document.createElement("p");
      box._heard.className = "sr-only";
      box._heard.setAttribute("role", "status");
      box.appendChild(box._heard);
    }
    box._heard.textContent = "";
    setTimeout(function () { box._heard.textContent = word; }, 60);
  }

  // copy-link buttons, with a select+prompt fallback when the Clipboard API fails
  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-copy]");
    if (!btn) return;
    var text = btn.getAttribute("data-copy"), words = btn.textContent.trim();
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { copied(btn); }, function () { window.prompt(words, text); });
    } else {
      window.prompt(words, text);
    }
  });

  // "Share this gift": the phone's own share sheet where there is one, else the link is copied
  document.querySelectorAll("[data-share-page]").forEach(function (b) {
    if (!navigator.share && !(navigator.clipboard && navigator.clipboard.writeText)) return;
    b.hidden = false;
    b.addEventListener("click", function () {
      var link = document.querySelector("link[rel=canonical]"), url = link ? link.href : location.href;
      if (navigator.share) { navigator.share({ title: document.title, url: url }).catch(function () {}); return; }
      navigator.clipboard.writeText(url).then(function () { copied(b); }, function () {});
    });
  });

  // data-autosubmit: change on a select/input submits its form
  document.addEventListener("change", function (e) {
    var el = e.target.closest("[data-autosubmit]");
    if (el && el.form) el.form.submit();
  });

  // add-gifts page: the find box over the couple's own gifts (shown from MINE_FIND_MIN gifts). Every typed word
  // must appear in the row's data-find (names in both languages, brand, model, store); niqqud and gershayim are
  // ignored, so ׳ and ' or "מכונת קפה" with vowels still match. Nothing is sent to the server.
  document.addEventListener("DOMContentLoaded", function () {
    var box = document.querySelector("[data-mine-find]");
    if (!box) return;
    var input = box.querySelector("input");
    var status = box.querySelector("[aria-live]");
    var syn = findSynFrom(box);
    box.hidden = false;
    var show = "all";
    function has(r) {   // read each time: a star or an amount changes in place
      if (show === "open") return +r.getAttribute("data-left") > 0 || +r.elements.qty_wanted.value > +r.elements.qty_wanted.defaultValue;
      if (show === "taken") return r.getAttribute("data-taken") === "1";
      return show === "all" || r.elements.priority.checked;
    }
    box.addEventListener("click", function (e) {
      var b = e.target.closest("[data-mine-show]");
      if (!b) return;
      show = b.getAttribute("data-mine-show");
      box.setAttribute("data-showing", show);
      box.querySelectorAll("[data-mine-show]").forEach(function (x) { x.setAttribute("aria-pressed", x === b ? "true" : "false"); });
      input.dispatchEvent(new Event("input", { bubbles: true }));
    });
    input.addEventListener("input", function () {
      var q = findNorm(input.value), parts = findParts(q, syn), shown = 0;
      var rows = document.querySelectorAll(".mine-row[data-find]");   // read each time: gifts come and go in place
      Array.prototype.forEach.call(rows, function (r) {
        var ok = has(r) && findMatch(findNorm(r.getAttribute("data-find")), parts);
        r.hidden = !ok;
        if (ok) shown++;
      });
      status.textContent = !q && show === "all" ? "" : shown ? (status.getAttribute("data-tpl") || "")
        .replace("{n}", shown).replace("{total}", rows.length) : status.getAttribute("data-none") || "";
    });
  });

  // "Send a gift" (/send/<item>): the steps panel is filled in from the form, in this page only. Nothing is
  // stored or sent (the address never reaches OurBayis); without JS the form posts and the server renders the same panel.
  document.addEventListener("change", function (e) {
    var sel = e.target.closest("#send-occasion");
    if (!sel) return;
    var field = document.getElementById("send-note-field");
    if (!field) return;
    var prev = field.getAttribute("data-auto-note") || "", cur = sel.options[sel.selectedIndex].getAttribute("data-note") || "";
    var known = Array.prototype.map.call(sel.options, function (o) { return o.getAttribute("data-note") || ""; });
    // swap the suggested note for the new occasion's, but never overwrite words the visitor typed
    if (!field.value.trim() || field.value === prev || known.indexOf(field.value) !== -1) field.value = cur;
    field.setAttribute("data-auto-note", cur);
  });

  // /concierge: the estimate under the summary follows the chosen currency
  document.addEventListener("change", function (e) {
    var sel = e.target.closest ? e.target.closest("#conc-cur") : null;
    var est = document.getElementById("conc-est");
    if (!sel || !est) return;
    var v = sel.options[sel.selectedIndex].getAttribute("data-est") || "";
    est.textContent = v ? (est.getAttribute("data-tpl") || "{amount}").replace("{amount}", function () { return v; }) : "";
    est.hidden = !v;
  });

  // /send steps: the "have us order it" link follows the chosen occasion (the note it prefills)
  document.addEventListener("change", function (e) {
    var sel = e.target.closest ? e.target.closest("#send-occasion") : null;
    var a = document.getElementById("conc-send-link");
    if (!sel || !a) return;
    var base = a.getAttribute("data-conc-base") || "";
    a.setAttribute("href", sel.value && sel.value !== "any" ? base + (base.indexOf("?") < 0 ? "?" : "&") + "for=" + encodeURIComponent(sel.value) : base);
  });

  document.addEventListener("submit", function (e) {
    var form = e.target.closest ? e.target.closest("[data-send-form]") : null;
    if (!form) return;
    var panel = document.getElementById("send-steps");
    if (!panel || !form.checkValidity()) return;  // no panel (or an invalid form): let the browser / server handle it
    e.preventDefault();
    var v = function (name) { var el = form.elements[name]; return el ? el.value.trim() : ""; };
    var from = v("from_name");
    var lines = [v("recipient"), v("street") + (v("apt") ? ", " + v("apt") : ""), v("city")];
    if (v("phone")) lines.push((panel.getAttribute("data-phone-tpl") || "{phone}").replace("{phone}", function () { return v("phone"); }));
    var sel = form.elements.occasion;
    var note = v("note") || (sel ? sel.options[sel.selectedIndex].getAttribute("data-note") || "" : "");
    if (from && note.toLowerCase().indexOf(from.toLowerCase()) === -1) note += " \u2014 " + from;
    var msg = (panel.getAttribute("data-msg-tpl") || "")
      .replace("{from}", function () { return from; }).replace("{item}", function () { return panel.getAttribute("data-item") || ""; });
    var address = lines.join("\n");
    function put(id, text) {
      var el = document.getElementById(id);
      if (!el) return;
      el.textContent = text;
    }
    put("send-address", address); put("send-note", note); put("send-msg", msg);
    [["send-copy-address", address], ["send-copy-note", note], ["send-copy-msg", msg]].forEach(function (p) {
      var b = document.getElementById(p[0]);
      if (b) b.setAttribute("data-copy", p[1]);
    });
    var wa = document.getElementById("send-wa");
    if (wa) wa.href = "https://wa.me/?text=" + encodeURIComponent(msg);
    panel.hidden = false;
    panel.scrollIntoView({ behavior: scrollMode(), block: "start" });
    // a counter beacon only: no form data leaves the page
    var meta = document.querySelector('meta[name="csrf-token"]'), url = form.getAttribute("data-shown-url");
    if (url && meta && meta.getAttribute("content") && window.fetch) {
      var fd = new FormData();
      fd.append("csrf_token", meta.getAttribute("content"));
      fetch(url, { method: "POST", body: fd, credentials: "same-origin", keepalive: true }).catch(function () {});
    }
  });

  // registry form: the chessed hint shows only while "Chessed / hachnasas kallah" is chosen
  document.addEventListener("change", function (e) {
    var sel = e.target.closest("select[name=event_type]");
    var hint = document.getElementById("event-chessed-hint");
    if (sel && hint) hint.hidden = sel.value !== "chessed";
  });

  // data-confirm on the <form> itself (whole-form actions like /logout forms
  // don't need this, but a single-button "release this gift" form can use it)
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (form.hasAttribute("data-confirm") && !window.confirm(form.getAttribute("data-confirm"))) {
      e.preventDefault();
      return;
    }
    // prevent double submits (not for a form another handler already took over, like the /send steps)
    if (e.defaultPrevented || form.hasAttribute("data-plus")) return;   // "+" looks after its own button
    var b = form.querySelector("button[type=submit]");
    if (b) setTimeout(function () { b.disabled = true; b.setAttribute("data-auto-disabled", ""); }, 0);
    // a gift on its way: kept for this tab until a page of its own comes back (askSent)
    var key = form.elements.form_key;
    if (key && key.value && !(e.submitter && /^(remove|add|back)$/.test(e.submitter.name))) {
      try { sessionStorage.setItem("ob_sent", key.value + (/\/basket$/.test(form.action) ? "?done=1" : "")); } catch (err) { /* private mode */ }
    }
  });

  // registry v6: a guest's basket. The ids live in this browser only (localStorage, one list per registry); the basket
  // page works out prices, stock and routes on the server. Without localStorage or this script the "+" stays hidden and
  // each gift is given on its own, as before.
  function basketRead(slug) {
    try {
      var v = JSON.parse(localStorage.getItem("ob_basket_" + slug) || "[]");
      return Array.isArray(v) ? v.map(String).filter(function (x) { return /^[0-9]{1,12}$/.test(x); }) : [];
    } catch (e) { return []; }
  }
  function basketWrite(slug, ids) {
    try {
      if (ids.length) localStorage.setItem("ob_basket_" + slug, JSON.stringify(ids));
      else localStorage.removeItem("ob_basket_" + slug);
      return true;
    } catch (e) { return false; }
  }
  document.addEventListener("DOMContentLoaded", function () {
    // the basket page and the private page say what the basket holds now (after a removal, or once it was sent)
    var sync = document.querySelector("[data-basket-sync]");
    if (sync) {
      var list = sync.getAttribute("data-basket-ids") || "", mine = basketRead(sync.getAttribute("data-basket-sync"));
      if (sync.hasAttribute("data-basket-bare") && mine.length) {
        location.replace(location.pathname + "?items=" + mine.join(","));   // opened without its list: show the saved one
        return;
      }
      basketWrite(sync.getAttribute("data-basket-sync"), list ? list.split(",") : []);
      if (/[?&]done=1/.test(location.search) && history.replaceState) {
        history.replaceState(null, "", location.pathname);  // so a later visit or reload doesn't empty a new basket
      }
    }
    var sum = document.querySelector("[data-basket-sum]");
    if (sum) document.addEventListener("change", function (e) {
      if (!e.target.hasAttribute || !e.target.hasAttribute("data-basket-qty")) return;
      var total = 0;
      document.querySelectorAll(".basket-line[data-price]").forEach(function (li) {
        var q = li.querySelector("[data-basket-qty]");
        total += (+li.getAttribute("data-price") || 0) * (q ? +q.value || 1 : 1);
      });
      sum.textContent = "₪" + total.toLocaleString("en-US");
      var deliv = document.querySelector("[data-basket-deliv]");
      if (deliv) deliv.hidden = true;   // worked out for the number there was: a store's charge can go by the sum
    });

    // phones: find, price, sort and the room drawing open with one button
    var head = document.getElementById("reg-list-head");
    var toggle = document.querySelector(".reg-filter-toggle");
    if (head && toggle) {
      toggle.hidden = false;
      toggle.addEventListener("click", function () {
        var open = head.classList.toggle("is-open");
        toggle.setAttribute("aria-expanded", open ? "true" : "false");
      });
    }

    // the catalog on a phone: price, kind, quality and sort open with one button
    var ctl = document.querySelector(".ctl-toggle");
    if (ctl) {
      ctl.hidden = false;
      ctl.addEventListener("click", function () {
        ctl.setAttribute("aria-expanded", ctl.closest("form").classList.toggle("is-open") ? "true" : "false");
      });
    }

    // a tap on a gift's picture opens its window, like its button
    var grid = document.querySelector(".reg-body .gift-grid");
    if (grid) {
      grid.querySelectorAll(".gift-card [data-modal]").forEach(function (b) { b.closest(".gift-card").classList.add("can-open"); });
      grid.addEventListener("click", function (e) {
        var pic = e.target.closest(".gift-ph, .gift-img");
        var card = pic && pic.closest(".gift-card.can-open");
        if (card && !e.target.closest("a, button")) card.querySelector("[data-modal]").click();
      });
    }

    var bar = document.getElementById("basket-bar");
    if (!bar || !grid) return;
    var slug = bar.getAttribute("data-basket"), max = +bar.getAttribute("data-max") || 20;
    var go = bar.querySelector("[data-basket-go]"), base = go.getAttribute("href");
    var nEl = bar.querySelector("[data-basket-n]"), totalEl = bar.querySelector("[data-basket-total]");
    var adders = Array.prototype.slice.call(grid.querySelectorAll("[data-basket-add]"));
    if (!basketWrite(slug, basketRead(slug))) return;   // no storage (some private windows): one gift at a time
    adders.forEach(function (b) { b.hidden = false; });
    function render() {
      // a gift that was taken or removed since has no "+" any more, so it leaves the basket here
      var ids = basketRead(slug).filter(function (id) {
        return adders.some(function (b) { return b.getAttribute("data-basket-add") === id; });
      });
      basketWrite(slug, ids);
      var total = 0;
      adders.forEach(function (b) {
        var on = ids.indexOf(b.getAttribute("data-basket-add")) !== -1;
        b.setAttribute("aria-pressed", on ? "true" : "false");
        if (on) total += +b.closest(".gift-card").getAttribute("data-price") || 0;
      });
      var tpl = (ids.length === 1 && bar.getAttribute("data-one")) || (ids.length === 2 && bar.getAttribute("data-two")) ||
                bar.getAttribute("data-many");
      nEl.textContent = tpl.replace("{n}", ids.length);
      totalEl.textContent = total ? "₪" + total.toLocaleString("en-US") : "";   // only gifts with no price: no sum
      go.setAttribute("href", base + (ids.length ? "?items=" + ids.join(",") : ""));
      bar.hidden = !ids.length;
      document.body.classList.toggle("has-basket", !!ids.length);
      return ids;
    }
    grid.addEventListener("click", function (e) {
      var b = e.target.closest("[data-basket-add]");
      if (!b) return;
      var id = b.getAttribute("data-basket-add"), ids = basketRead(slug), at = ids.indexOf(id);
      if (at !== -1) ids.splice(at, 1);
      else if (ids.length >= max) { nEl.textContent = bar.getAttribute("data-full"); totalEl.textContent = ""; return; }
      else ids.push(id);
      basketWrite(slug, ids);
      render();
    });
    // "Add another gift from IKEA" in a gift's window: this one goes in with what the basket holds already
    document.addEventListener("click", function (e) {
      var a = e.target.closest && e.target.closest("[data-basket-with]");
      if (!a) return;
      var id = a.getAttribute("data-basket-with"), ids = basketRead(slug);
      if (ids.indexOf(id) === -1 && ids.length < max) basketWrite(slug, ids.concat(id));
      render();
      a.setAttribute("href", go.getAttribute("href"));
    });
    render();
    window.addEventListener("pageshow", render);   // Back from the basket page shows what's left in it
  });

  // starter-pack picker: live "N gifts selected · ₪total" beside the sticky submit, and a
  // "Select all" / "Clear" toggle per group (the form works the same without any of this)
  document.addEventListener("DOMContentLoaded", function () {
    var form = document.getElementById("starter-form");
    var tally = document.getElementById("starter-tally");
    if (!form || !tally) return;
    function boxes(scope) {
      return Array.prototype.slice.call(scope.querySelectorAll("input[type=checkbox][data-price]:not(:disabled)"));
    }
    function update() {
      var n = 0, total = 0;
      boxes(form).forEach(function (cb) {
        if (!cb.checked) return;
        var qtyInput = form.querySelector("input[name='qty_" + cb.name.slice(4) + "']");
        var qty = Math.max(1, Math.min(99, parseInt(qtyInput && qtyInput.value, 10) || 1));
        n += 1;
        total += (parseInt(cb.getAttribute("data-price"), 10) || 0) * qty;
      });
      var tpl = n === 0 ? tally.getAttribute("data-none") : tally.getAttribute(n === 1 ? "data-one" : "data-many");
      // the six questions' draft also shows "≈ $X": data-est-rate = shekels per foreign unit, data-est-sym = its symbol
      var rate = parseFloat(tally.getAttribute("data-est-rate")) || 0;
      var est = rate && total ? " ≈ " + tally.getAttribute("data-est-sym") + Math.round(total / rate).toLocaleString("en-US") : "";
      tally.textContent = tpl.replace("{n}", n).replace("{total}", "₪" + total.toLocaleString("en-US")).replace("{est}", est);
      form.querySelectorAll("[data-starter-all]").forEach(function (btn) {
        var group = boxes(btn.closest(".starter-group"));
        var all = group.length > 0 && group.every(function (cb) { return cb.checked; });
        btn.textContent = btn.getAttribute(all ? "data-label-none" : "data-label-all");
        btn.hidden = group.length === 0;
      });
    }
    form.addEventListener("change", update);
    form.addEventListener("input", function (e) { if (e.target.type === "number") update(); });
    form.addEventListener("click", function (e) {
      var btn = e.target.closest("[data-starter-all]");
      if (!btn) return;
      var group = boxes(btn.closest(".starter-group"));
      var all = group.every(function (cb) { return cb.checked; });
      group.forEach(function (cb) { cb.checked = !all; });
      update();
    });
    update();
    // the browser may restore checked boxes when coming Back to the page
    window.addEventListener("pageshow", update);
  });

  // registry setup form: the side rail marks the section you're filling in
  document.addEventListener("DOMContentLoaded", function () {
    var links = Array.prototype.slice.call(document.querySelectorAll("[data-rail-link]"));
    if (!links.length || !("IntersectionObserver" in window)) return;
    var byId = {};
    links.forEach(function (a) { byId[a.getAttribute("href").slice(1)] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (!en.isIntersecting || !byId[en.target.id]) return;
        links.forEach(function (a) { a.classList.remove("is-active"); a.removeAttribute("aria-current"); });
        byId[en.target.id].classList.add("is-active");
        byId[en.target.id].setAttribute("aria-current", "location");
        // on a phone the sections are one row that scrolls sideways: bring the current one into view
        var nav = byId[en.target.id].closest("nav");
        if (nav && nav.scrollWidth > nav.clientWidth) {
          var a = byId[en.target.id].getBoundingClientRect(), n = nav.getBoundingClientRect();
          nav.scrollBy({ left: document.documentElement.dir === "rtl" ? a.right - n.right + 20 : a.left - n.left - 20 });
        }
      });
    }, { rootMargin: "-25% 0px -65% 0px" });
    document.querySelectorAll("[data-rail-sec]").forEach(function (sec) { io.observe(sec); });
  });

  // /admin/affiliates: the preset dropdown only prefills the add-rule form
  document.addEventListener("DOMContentLoaded", function () {
    var sel = document.querySelector("[data-aff-preset]");
    if (!sel) return;
    var form = sel.closest("form");
    sel.addEventListener("change", function () {
      var opt = sel.options[sel.selectedIndex];
      if (!opt || !opt.value) return;
      ["host", "kind", "param", "value", "label"].forEach(function (k) {
        var el = form.elements[k];
        if (el) el.value = opt.getAttribute("data-" + k) || "";
      });
      if (form.elements.direct) form.elements.direct.checked = opt.getAttribute("data-direct") === "1";
    });
  });

  // thank-you studio: switching a note's language swaps in the other draft, and every edit keeps
  // the Copy / WhatsApp / Email buttons carrying the note as it now reads
  document.addEventListener("DOMContentLoaded", function () {
    document.querySelectorAll("[data-thanks]").forEach(function (box) {
      var area = box.querySelector("textarea");
      var copyBtn = box.querySelector("[data-note-copy]");
      var wa = box.querySelector("[data-note-wa]");
      var mail = box.querySelector("[data-note-mail]");
      var lang = area.getAttribute("lang") || "en";
      function sync() {
        var text = area.value;
        if (copyBtn) copyBtn.setAttribute("data-copy", text);
        if (wa) wa.href = "https://wa.me/?text=" + encodeURIComponent(text);
        if (mail) mail.href = "mailto:" + box.getAttribute("data-email") +
          "?subject=" + encodeURIComponent(box.getAttribute("data-subject-" + lang) || "") +
          "&body=" + encodeURIComponent(text);
      }
      area.addEventListener("input", sync);
      box.querySelectorAll("[data-note-lang]").forEach(function (b) {
        b.addEventListener("click", function () {
          area.setAttribute("data-note-" + lang, area.value);   // what they changed is there when they switch back
          lang = b.getAttribute("data-note-lang");
          box.querySelectorAll("[data-note-lang]").forEach(function (o) {
            o.setAttribute("aria-pressed", o === b ? "true" : "false");
          });
          area.value = area.getAttribute("data-note-" + lang) || area.value;
          area.setAttribute("dir", lang === "he" ? "rtl" : "ltr");
          area.setAttribute("lang", lang);
          sync();
        });
      });
    });
  });

  // suggestion chips that only prefill a text box: <button data-fill="<input id>" data-fill-value="…">
  document.addEventListener("click", function (e) {
    var chip = e.target.closest("[data-fill]");
    if (!chip) return;
    var input = document.getElementById(chip.getAttribute("data-fill"));
    if (!input) return;
    input.value = chip.getAttribute("data-fill-value") || chip.textContent.trim();
    input.focus();
  });

  // the "Add to OurBayis" bookmarklet is meant to be dragged to the bookmarks bar, not clicked here
  // (our CSP would block the javascript: URL anyway) — say so instead of doing nothing
  document.addEventListener("click", function (e) {
    var bm = e.target.closest("[data-bookmarklet]");
    if (!bm) return;
    e.preventDefault();
    var hint = document.querySelector("[data-bookmarklet-hint]");
    if (hint) hint.hidden = false;
  });

  // 2026-12-29: a gift was sent from this tab and the line dropped before the answer came. The site may have it, and then the registry
  // shows it as taken, as if somebody else had been quicker: ask, and go to the gift's own page.
  document.addEventListener("DOMContentLoaded", function () {
    var sent = "";
    try { sent = sessionStorage.getItem("ob_sent") || ""; } catch (e) { return; }
    var answered = document.querySelector("[data-my-gift], .flash");
    if (!sent || !(answered || document.querySelector("[data-fresh]"))) return;
    if (answered || !window.fetch) { sessionStorage.removeItem("ob_sent"); return; }
    fetch("/sent/" + sent, { credentials: "same-origin" }).then(function (r) {
      sessionStorage.removeItem("ob_sent");
      return r.ok ? r.json() : {};
    }).then(function (d) { if (d.url) location.replace(d.url); }, function () { /* still no line: the next page asks */ });
  });

  // coming Back to a page from the back/forward cache would otherwise leave its buttons dead
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    var gave = false;
    document.querySelectorAll("[data-auto-disabled]").forEach(function (b) {
      if (b.form && b.form.elements.form_key) gave = true;
      b.disabled = false;
      b.removeAttribute("data-auto-disabled");
    });
    // something was given from this registry: show it as it is now, with the gift taken and its window closed
    if (gave && document.querySelector("[data-fresh]")) location.reload();
  });

  // 2026-11-30: a guest who gives once doesn't retype their name and email for the next gift, brocha or cash
  // gift. Kept only in this browser (localStorage); never sent anywhere until the guest submits a form.
  document.addEventListener("DOMContentLoaded", function () {
    var KEY = "ob_guest", saved = {};
    try { saved = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { saved = {}; }
    var fields = document.querySelectorAll('form input[name="guest_name"], form input[name="guest_email"]');
    if (!fields.length) return;
    fields.forEach(function (f) {
      var v = saved[f.name];
      if (v && !f.value) f.value = v;
    });
    document.querySelectorAll("form").forEach(function (form) {
      if (!form.querySelector('input[name="guest_name"]')) return;
      form.addEventListener("submit", function () {
        var n = form.querySelector('input[name="guest_name"]'), m = form.querySelector('input[name="guest_email"]');
        var next = { guest_name: n ? n.value.trim().slice(0, 120) : saved.guest_name || "" };
        next.guest_email = m && m.value.trim() ? m.value.trim().slice(0, 200) : saved.guest_email || "";
        try { localStorage.setItem(KEY, JSON.stringify(next)); } catch (e) { /* private mode: nothing to keep */ }
      });
    });
  });

  // 2026-11-30: carousel arrows (the row also scrolls by touch or trackpad without them)
  document.addEventListener("click", function (e) {
    var btn = e.target.closest && e.target.closest("[data-scroll]");
    if (!btn) return;
    var track = document.getElementById(btn.getAttribute("data-scroll"));
    if (!track) return;
    var dir = parseInt(btn.getAttribute("data-dir"), 10) || 1;
    if (document.documentElement.dir === "rtl") dir = -dir;
    track.scrollBy({ left: dir * Math.max(track.clientWidth * 0.8, 240), behavior: scrollMode() });
  });
})();

// 2026-11-30: product page phone bar. Shown once the main "add to registry" button has scrolled out of view.
(function () {
  var bar = document.getElementById("item-bar"), main = document.getElementById("item-actions");
  if (!bar || !main || !("IntersectionObserver" in window)) return;
  new IntersectionObserver(function (entries) {
    var off = !entries[0].isIntersecting && entries[0].boundingClientRect.top < 0;
    bar.classList.toggle("is-shown", off);
    bar.setAttribute("aria-hidden", off ? "false" : "true");
  }).observe(main);
})();

// 2026-12-11: /checklist. Ticks live only in this browser (localStorage, one array of language-independent
// line ids); the page is a plain list that posts its ticked boxes without any of this.
(function () {
  var form = document.getElementById("ck-form");
  if (!form) return;
  var KEY = "ob_checklist_v1";
  var boxes = Array.prototype.slice.call(form.querySelectorAll("input[data-ck]"));
  var count = document.getElementById("ck-count");
  var clearBtn = document.getElementById("ck-clear");
  var printBtn = document.getElementById("ck-print");
  var fills = Array.prototype.slice.call(document.querySelectorAll("[data-ck-fill]"));
  var saved = [];
  try { saved = JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { saved = []; }
  if (!Array.isArray(saved)) saved = [];
  // opened at a starting point (?start=): the page came ticked. Otherwise the ticks from last time.
  if (!form.hasAttribute("data-start")) boxes.forEach(function (cb) { cb.checked = saved.indexOf(cb.getAttribute("data-ck")) !== -1; });
  // a closed section (baby) opens by itself when something in it was ticked before
  form.querySelectorAll("details.ck-sec").forEach(function (d) {
    if (d.querySelector("input[data-ck]:checked")) d.open = true;
  });
  function render(keep) {
    var ids = boxes.filter(function (cb) { return cb.checked; }).map(function (cb) { return cb.getAttribute("data-ck"); });
    if (count) {
      var sum = boxes.reduce(function (n, cb) { return n + (cb.checked ? +cb.getAttribute("data-nis") || 0 : 0); }, 0);
      var rate = parseFloat(count.getAttribute("data-est-rate")) || 0;
      count.textContent = count.getAttribute(ids.length ? (ids.length === 1 ? "data-one" : "data-many") : "data-none")
        .replace("{n}", ids.length).replace("{total}", "₪" + sum.toLocaleString("en-US"))
        .replace("{est}", rate && sum ? " ≈ " + count.getAttribute("data-est-sym") + Math.round(sum / rate).toLocaleString("en-US") : "");
    }
    if (keep === false) return;
    try { localStorage.setItem(KEY, JSON.stringify(ids)); } catch (e) { /* private mode: nothing to keep */ }
  }
  function mark(which) {
    fills.forEach(function (a) {
      a.classList.toggle("active", a === which);
      if (a === which) a.setAttribute("aria-current", "true"); else a.removeAttribute("aria-current");
    });
  }
  form.addEventListener("change", function (e) { if (e.target.hasAttribute && e.target.hasAttribute("data-ck")) { mark(null); render(); } });
  fills.forEach(function (a) {   // links that open the page ticked; with JS the page ticks itself in place
    a.addEventListener("click", function (e) {
      e.preventDefault();
      var groups = a.getAttribute("data-ck-fill").split(" ");
      boxes.forEach(function (cb) { cb.checked = groups.indexOf(cb.getAttribute("data-group")) !== -1; });
      mark(a);
      render();
    });
  });
  if (clearBtn) {
    clearBtn.hidden = false;
    clearBtn.addEventListener("click", function () {
      boxes.forEach(function (cb) { cb.checked = false; });
      mark(null);
      render();
    });
  }
  if (printBtn) printBtn.hidden = false;
  render(!form.hasAttribute("data-start"));   // a link to a starting point doesn't replace their own ticks until they change something
  // print every section, including the closed one, then put the page back
  var reopened = [];
  window.addEventListener("beforeprint", function () {
    reopened = Array.prototype.slice.call(form.querySelectorAll("details.ck-sec:not([open])"));
    reopened.forEach(function (d) { d.open = true; });
  });
  window.addEventListener("afterprint", function () {
    reopened.forEach(function (d) { d.open = false; });
    reopened = [];
  });
})();

// concierge order packet (admin): ticks remembered per request in this browser only
(function () {
  var box = document.querySelector("[data-packet]");
  if (!box) return;
  var key = "ob-packet-" + box.getAttribute("data-packet");
  var saved = {};
  try { saved = JSON.parse(localStorage.getItem(key) || "{}") || {}; } catch (e) { saved = {}; }
  var boxes = box.querySelectorAll("[data-packet-step]");
  var paint = function (input) {
    var li = input.closest(".packet-step");
    if (li) li.classList.toggle("is-done", input.checked);
  };
  Array.prototype.forEach.call(boxes, function (input) {
    input.checked = !!saved[input.getAttribute("data-packet-step")];
    paint(input);
  });
  box.addEventListener("change", function (e) {
    var input = e.target.closest("[data-packet-step]");
    if (!input) return;
    saved[input.getAttribute("data-packet-step")] = input.checked;
    paint(input);
    try { localStorage.setItem(key, JSON.stringify(saved)); } catch (err) { /* private mode: ticks just aren't kept */ }
  });
  var reset = box.querySelector("[data-packet-reset]");
  if (reset) reset.addEventListener("click", function () {
    saved = {};
    try { localStorage.removeItem(key); } catch (err) { /* ignore */ }
    Array.prototype.forEach.call(boxes, function (input) { input.checked = false; paint(input); });
  });
})();

// registry v6: the couple's own list saves as it changes. Every row is an ordinary form (so the page works without this
// script); here the same form goes by fetch and the server answers in JSON. Also: remove with undo, add from the
// catalog without a reload, and drag (or arrow keys) to set the order guests see.
(function () {
  var toast, toastTimer;
  // one line at the bottom of the screen, read out by screen readers; `undo` = {label, go}
  function say(text, undo, bad) {
    if (!toast) {
      toast = document.createElement("div");
      toast.className = "toast";
      toast.setAttribute("role", "status");
      document.body.appendChild(toast);
    }
    clearTimeout(toastTimer);
    toast.textContent = "";
    toast.classList.toggle("is-bad", !!bad);
    var line = document.createElement("span");
    line.dir = "auto";
    line.textContent = text;
    toast.appendChild(line);
    if (undo) {
      var b = document.createElement("button");
      b.type = "button";
      b.textContent = undo.label;
      b.addEventListener("click", undo.go);
      toast.appendChild(b);
    }
    toast.classList.add("is-on");
    var hide = function () {
      // not while someone is on the Undo button
      if (toast.contains(document.activeElement) || toast.matches(":hover")) { toastTimer = setTimeout(hide, 3000); return; }
      toast.classList.remove("is-on");
      toastTimer = setTimeout(function () { toast.textContent = ""; }, 300);
    };
    toastTimer = setTimeout(hide, undo || bad ? 12000 : 2500);
    return toast.querySelector("button");
  }

  // resolves to the server's JSON, or null when there is none (offline, signed out, an error page)
  function send(url, data) {
    return fetch(url, {
      method: "POST", body: new URLSearchParams(data), credentials: "same-origin", keepalive: true,
      headers: { "X-Requested-With": "fetch", "Accept": "application/json" }
    }).then(function (r) {
      return (r.headers.get("Content-Type") || "").indexOf("application/json") === 0 ? r.json() : null;
    }).catch(function () { return null; });
  }
  if (!window.fetch || !window.URLSearchParams || !window.FormData) return;

  // "+" on a product: straight onto the couple's registry, or picked for the one a visitor is about to open.
  // The button answers at once; the requests go one at a time, because each answer carries the updated session.
  var plusQueue = Promise.resolve();
  function plusState(id, on, lock) {
    document.querySelectorAll("form[data-plus]").forEach(function (f) {
      if (f.elements.catalog_id.value !== id) return;
      var b = f.querySelector("button");
      b.setAttribute("aria-pressed", on ? "true" : "false");
      if (lock) b.setAttribute("aria-disabled", "true"); else b.removeAttribute("aria-disabled");   // (not `disabled`: Tab would start from the top of the page again)
    });
  }
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form.hasAttribute("data-plus")) return;
    e.preventDefault();
    if (form.querySelector("button").getAttribute("aria-disabled")) return;
    var pick = form.getAttribute("data-plus") === "pick", id = form.elements.catalog_id.value;
    var data = new FormData(form), off = pick && form.querySelector("button").getAttribute("aria-pressed") === "true";
    if (off) data.append("off", "1");
    plusState(id, !off, !pick);
    plusQueue = plusQueue.then(function () { return send(form.action, data); }).then(function (d) {
      if (!d) { form.submit(); return; }            // the ordinary way, with its own messages
      if (!d.ok) { plusState(id, off, false); say(d.message, null, true); return; }
      say(d.message);
      if (!pick) regCount(d.count);
      var bar = document.getElementById("pick-bar");
      if (pick && bar) {
        bar.querySelector("[data-pick-n]").textContent = d.bar;
        bar.hidden = !d.n;
        document.body.classList.toggle("has-basket", !!d.n);
      }
    });
  });
  var pickBar = document.getElementById("pick-bar");
  if (pickBar && !pickBar.hidden) document.body.classList.add("has-basket");

  // "Show Zelle and bank details": fetched when asked, so the page itself never carries them
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form.hasAttribute("data-us-reveal")) return;
    e.preventDefault();
    var b = form.querySelector("button");
    b.disabled = true;
    send(form.action, new FormData(form)).then(function (d) {
      if (!d || !d.ok) { form.submit(); return; }
      form.insertAdjacentHTML("afterend", d.html);
      var box = form.nextElementSibling;
      form.remove();
      box.focus({ preventScroll: true });
      // what they send this way is dollars: the "say it's from you" form below should say so too
      // (the cash window, or the private page of a gift with no price)
      var steps = box.closest("[data-cash-flow]") || box.closest(".gift-sheet");
      var cur = steps && steps.querySelector('select[name="currency"]');
      if (cur && cur.querySelector('option[value="USD"]')) {
        cur.value = "USD";
        cur.dispatchEvent(new Event("change", { bubbles: true }));   // the amounts to pick from follow the currency
      }
    });
  });

  // "Add" on a catalog card
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form.hasAttribute("data-add-inline")) return;
    e.preventDefault();
    var b = form.querySelector("button");
    b.disabled = true;
    send(form.action, new FormData(form)).then(function (d) {
      if (!d || !d.ok) { form.submit(); return; }   // the ordinary way, with its own messages
      var done = document.createElement("span");
      done.className = "btn btn-ghost btn-sm added-here";
      done.tabIndex = -1;
      done.textContent = form.getAttribute("data-add-inline");
      b.disabled = false;
      form.hidden = true;
      form.parentNode.insertBefore(done, form);
      done.focus({ preventScroll: true });
      say(d.message);
      regCount(d.count);
      if (list) putRow(d, null, (form.elements.catalog_id || {}).value);
    });
  });

  // the couple's bar in the shop, and on a dashboard that was empty until now
  function regCount(n) {
    var bar = document.getElementById("reg-bar");
    if (!bar || n === undefined) return;
    bar.querySelector("[data-reg-n]").textContent = n;
    bar.hidden = !n;
    document.body.classList.toggle("has-basket", !!n);
  }
  regCount((document.querySelector("[data-reg-n]") || {}).textContent - 0 || 0);

  // the one box for adding a gift: matches appear while typing; a link or a list goes to the server as an ordinary form
  document.querySelectorAll("[data-add-box]").forEach(function (form) {
    var box = form.elements.text, go = form.querySelector("[type=submit]"), found = form.parentNode.querySelector("[data-add-found]");
    var said = form.parentNode.querySelector("[data-add-say]"), timer = 0, asked = 0, shown = "";
    function kind() {
      var v = box.value.trim();
      return /https?:\/\/|www\./i.test(v) ? "link" : /\n/.test(v) ? "list" : "find";
    }
    function look() {
      var q = box.value.trim(), turn = ++asked;
      clearTimeout(timer);
      if (kind() !== "find" || q.length < 2) { found.hidden = true; shown = ""; return Promise.resolve(false); }
      if (q === shown) return Promise.resolve(true);
      return fetch(form.getAttribute("data-add-box") + "?q=" + encodeURIComponent(q), { credentials: "same-origin", headers: { "X-Requested-With": "fetch" } })
        .then(function (r) { return r.ok && !r.redirected ? r.text() : null; }).catch(function () { return null; })
        .then(function (html) {
          if (turn !== asked) return true;            // more was typed meanwhile
          if (html === null) return false;
          found.innerHTML = html;
          found.hidden = false;
          shown = q;
          var n = found.querySelector("[data-count]").getAttribute("data-count");
          said.textContent = n > 0 ? said.getAttribute("data-n").replace("{n}", n) : said.getAttribute("data-none");
          return true;
        });
    }
    function fit() {
      go.textContent = go.getAttribute("data-go-" + kind());
      box.style.height = "auto";
      box.style.height = Math.min(box.scrollHeight + 4, 260) + "px";
      box.style.overflowY = box.scrollHeight > 260 ? "auto" : "hidden";
    }
    box.addEventListener("input", function () { fit(); clearTimeout(timer); timer = setTimeout(look, 220); });
    box.addEventListener("keydown", function (e) {
      if (e.key !== "Enter" || e.shiftKey || e.isComposing || kind() === "list") return;
      e.preventDefault();
      if (box.value.trim()) go.click();
    });
    form.addEventListener("submit", function (e) {
      if (kind() !== "find") return;
      e.preventDefault();
      look().then(function (ok) { if (!ok) form.submit(); });
    });
    if (box.value) fit();
  });

  var list = document.getElementById("mine-list");
  if (!list) return;
  var csrf = (document.querySelector("input[name=csrf_token]") || {}).value || "";
  var failed = list.getAttribute("data-failed");
  var hint = document.querySelector("[data-order-hint]"), reset = document.querySelector("[data-order-reset]");
  var tools = document.querySelector("[data-mine-tools]"), findBox = document.getElementById("mine-find-q");
  var queue = Promise.resolve();                    // one request at a time, so a later change is never overtaken
  function inTurn(fn) { queue = queue.then(fn, fn); return queue; }
  function rows() { return Array.prototype.slice.call(list.querySelectorAll(".mine-row")); }

  function refresh() {
    var shown = findBox && findBox.closest("[data-mine-find]").getAttribute("data-showing");
    var n = rows().length, finding = !!(findBox && (findBox.value.trim() || (shown && shown !== "all")));
    var count = document.querySelector("[data-mine-count]"), empty = document.getElementById("mine-empty");
    if (count) count.textContent = n;
    if (empty) empty.hidden = n > 0;
    if (tools) tools.hidden = !n;
    if (hint) hint.hidden = n < 2 || finding;
    rows().forEach(function (r) {
      r.querySelector("[data-grip]").hidden = n < 2 || finding;   // a filtered list has no order to set
      r.querySelectorAll("[data-step], [data-mine-open]").forEach(function (b) { b.hidden = false; });
      stepState(r);
    });
  }
  function stepState(row) {
    var q = row.elements.qty_wanted, v = parseInt(q.value, 10) || 1;
    row.querySelectorAll("[data-step]").forEach(function (b) {
      // aria-disabled, not disabled: the button keeps keyboard focus when the end is reached
      var stop = b.getAttribute("data-step") < 0 ? v <= +q.min : v >= +q.max;
      b.setAttribute("aria-disabled", stop ? "true" : "false");
    });
    var note = row.querySelector("[data-qty-note]");
    if (note) note.textContent = v > 1 ? "×" + v : "";
  }
  function remember(row) {
    row._saved = { qty: row.elements.qty_wanted.value, priority: row.elements.priority.checked };
  }
  // a row the server has rendered, before `before` (null = at the end)
  function putRow(d, before, catalogId) {
    if (document.getElementById("item-" + d.id)) return null;
    var box = document.createElement("div");
    box.innerHTML = d.row;
    var row = box.querySelector(".mine-row");
    if (catalogId) row._catalog = catalogId;
    list.insertBefore(row, before && before.parentNode === list ? before : null);
    remember(row);
    statusLine();
    refresh();
    return row;
  }
  function statusLine() {   // its numbers are from when the page loaded
    var p = document.querySelector(".items-status-row");
    if (p) p.hidden = true;
  }

  // ---- quantity and "most wanted"
  function save(row) {
    clearTimeout(row._timer);
    row._timer = 0;
    var q = row.elements.qty_wanted, v = Math.round(+q.value);
    q.value = Math.min(+q.max, Math.max(+q.min, v || +q.min));   // as the server would
    stepState(row);
    var now = { qty: q.value, priority: row.elements.priority.checked };
    if (now.qty === row._saved.qty && now.priority === row._saved.priority) return;
    var before = row._saved;
    row._saved = now;
    var data = new FormData(row);
    inTurn(function () {
      return send(row.action, data).then(function (d) {
        if (d && d.ok) { say(d.message); return; }
        if (row._saved === now) {                    // nothing newer is on its way: show what is really stored
          row._saved = d && d.qty ? { qty: String(d.qty), priority: d.priority } : before;
          q.value = row._saved.qty;
          row.elements.priority.checked = row._saved.priority;
          stepState(row);
        }
        say(d && d.message || failed, null, true);
      });
    });
  }
  list.addEventListener("change", function (e) {
    if (e.target.name === "qty_wanted" || e.target.name === "priority") save(e.target.form);
  });
  list.addEventListener("keydown", function (e) {
    if (e.key === "Enter" && e.target.name === "qty_wanted") { e.preventDefault(); save(e.target.form); }
  });
  list.addEventListener("click", function (e) {
    var b = e.target.closest("[data-step]");
    if (!b || b.getAttribute("aria-disabled") === "true") return;
    var row = b.closest(".mine-row"), q = row.elements.qty_wanted;
    q.value = (parseInt(q.value, 10) || 1) + +b.getAttribute("data-step");
    stepState(row);
    clearTimeout(row._timer);
    row._timer = setTimeout(function () { save(row); }, 450);   // several taps, one save
  });
  // on a phone a gift's controls are folded: the arrow, or the gift itself, opens them
  list.addEventListener("click", function (e) {
    var b = e.target.closest("[data-mine-open]"), row = e.target.closest(".mine-row");
    if (!row || (!b && (!e.target.closest(".mine-info, .mine-thumb") || e.target.closest("a, button")))) return;
    b = row.querySelector("[data-mine-open]");
    if (!b || !b.offsetParent) return;                       // a wide screen shows them all
    b.setAttribute("aria-expanded", row.classList.toggle("is-open") ? "true" : "false");
  });
  window.addEventListener("pagehide", function () {
    rows().forEach(function (r) { if (r._timer) save(r); });
    if (orderTimer) saveOrder();
  });

  // ---- remove, with undo
  list.addEventListener("submit", function (e) {
    var row = e.target, by = e.submitter;
    if (e.defaultPrevented || !row.classList.contains("mine-row")) return;
    if (by && by.classList.contains("mine-save")) { e.preventDefault(); save(row); return; }
    if (!by || by.name !== "delete") return;        // the catalog price and its like: an ordinary page load
    e.preventDefault();
    clearTimeout(row._timer);
    row._timer = 0;
    by.disabled = true;
    inTurn(function () {
      return send(row.action, { csrf_token: csrf, "delete": "1" }).then(function (d) {
        by.disabled = false;
        if (!d || !d.ok) { say(d && d.message || failed, null, true); return; }
        var next = row.nextElementSibling, card = row._catalog && document.getElementById("c-" + row._catalog);
        row.remove();
        cardAdded(card, false);
        statusLine();
        refresh();
        say(d.message, { label: list.getAttribute("data-undo"), go: function () {
          this.disabled = true;
          inTurn(function () {
            return send(row.getAttribute("data-restore"), { csrf_token: csrf }).then(function (r) {
              if (!r || !r.ok) { say(r && r.message || failed, null, true); return; }
              var back = putRow(r, next, row._catalog);
              cardAdded(card, true);
              say(r.message);
              if (back) back.querySelector("[name=delete]").focus({ preventScroll: true });
            });
          });
        } }).focus({ preventScroll: true });
      });
    });
  });
  function cardAdded(card, on) {   // a card that was added on this very page
    var done = card && card.querySelector(".added-here"), form = card && card.querySelector("[data-add-inline]");
    if (done && form) { done.hidden = !on; form.hidden = on; }
  }

  // ---- the order
  var orderTimer = 0, orderSaved = ids();
  function ids() { return rows().map(function (r) { return r.id.slice(5); }).join(","); }
  function saveOrder() {
    clearTimeout(orderTimer);
    orderTimer = 0;
    var now = ids(), before = orderSaved;
    if (now === before) return;
    orderSaved = now;
    inTurn(function () {
      return send(list.getAttribute("data-order-url"), { csrf_token: csrf, ids: now }).then(function (d) {
        if (d && d.ok) { say(d.message); if (reset) reset.hidden = false; return; }
        if (orderSaved === now) {
          orderSaved = before;
          before.split(",").forEach(function (id) { var r = document.getElementById("item-" + id); if (r) list.appendChild(r); });
        }
        say(d && d.message || failed, null, true);
      });
    });
  }
  // The neighbour moves, never the row in hand: a node that is taken out loses the pointer and the keyboard focus.
  function step(row, down) {
    var other = down ? row.nextElementSibling : row.previousElementSibling;
    if (!other) return false;
    list.insertBefore(other, down ? row : row.nextElementSibling);
    return true;
  }
  var held = null, heldY = 0, raf = 0;
  function follow() {
    var s, box;
    while ((s = held.nextElementSibling) && (box = s.getBoundingClientRect()) && heldY > box.top + box.height / 2) step(held, true);
    while ((s = held.previousElementSibling) && (box = s.getBoundingClientRect()) && heldY < box.top + box.height / 2) step(held, false);
  }
  function edge() {   // near the top or bottom of the screen the page scrolls along
    if (!held) return;
    var top = 110 - heldY, bottom = heldY - (window.innerHeight - 90);
    if (top > 0) window.scrollBy(0, -Math.min(18, top / 4));
    else if (bottom > 0) window.scrollBy(0, Math.min(18, bottom / 4));
    if (top > 0 || bottom > 0) follow();
    raf = requestAnimationFrame(edge);
  }
  list.addEventListener("pointerdown", function (e) {
    var grip = e.target.closest("[data-grip]");
    if (!grip || held || e.button) return;
    held = grip.closest(".mine-row");
    heldY = e.clientY;
    grip.setPointerCapture(e.pointerId);
    held.classList.add("is-held");
    raf = requestAnimationFrame(edge);
  });
  list.addEventListener("pointermove", function (e) {
    if (held) { heldY = e.clientY; follow(); }
  });
  function drop() {
    if (!held) return;
    cancelAnimationFrame(raf);
    held.classList.remove("is-held");
    held = null;
    saveOrder();
  }
  list.addEventListener("pointerup", drop);
  list.addEventListener("pointercancel", drop);
  list.addEventListener("keydown", function (e) {
    var grip = e.target.closest("[data-grip]");
    if (!grip || (e.key !== "ArrowUp" && e.key !== "ArrowDown")) return;
    e.preventDefault();
    var row = grip.closest(".mine-row"), all;
    if (!step(row, e.key === "ArrowDown")) return;
    all = rows();
    row.scrollIntoView({ block: "nearest" });
    say(list.getAttribute("data-moved").replace("{n}", all.indexOf(row) + 1).replace("{total}", all.length));
    clearTimeout(orderTimer);
    orderTimer = setTimeout(saveOrder, 900);
  });

  if (findBox) findBox.addEventListener("input", refresh);
  rows().forEach(remember);
  list.classList.add("is-live");
  refresh();
})();

// a gift set: the price follows what is ticked
(function () {
  var form = document.querySelector("[data-set]");
  if (!form) return;
  var total = form.querySelector("[data-set-total]"), go = form.querySelector("button[type=submit]");
  function fit() {
    var sum = 0;
    form.querySelectorAll("input[data-price]:checked").forEach(function (i) { sum += +i.getAttribute("data-price"); });
    total.textContent = "\u20aa" + sum.toLocaleString("en-US");
    go.disabled = !sum;
  }
  form.addEventListener("change", fit);
  window.addEventListener("pageshow", fit);        // the browser's "back" brings the ticks with it
  fit();
})();

// keilim: each tap saves itself, one request at a time
(function () {
  var form = document.querySelector("[data-keilim]");
  if (!form || !window.fetch || !window.URLSearchParams) return;
  var left = document.querySelector("[data-keilim-left]"), queue = Promise.resolve();
  form.addEventListener("change", function (e) {
    var data = new URLSearchParams();
    data.append("csrf_token", form.elements.csrf_token.value);
    data.append(e.target.name, e.target.value);
    queue = queue.then(function () {
      return fetch(form.action, { method: "POST", body: data, credentials: "same-origin", keepalive: true, headers: { "X-Requested-With": "fetch" } });
    }).then(function (r) { return r.ok && !r.redirected ? r.json() : null; }).catch(function () { return null; })
      .then(function (d) { left.textContent = d ? d.left || left.textContent : form.getAttribute("data-failed"); });
  });
})();

// one gift to several homes: another empty row, or one less, without leaving the page
(function () {
  var box = document.querySelector("[data-home-rows]"), add = document.querySelector("[data-home-add]");
  if (!box || !add) return;
  function all() { return box.querySelectorAll("[data-home]"); }
  function clear(row) {
    row.classList.remove("is-bad");
    row.querySelectorAll("input").forEach(function (i) { i.value = ""; i.removeAttribute("aria-invalid"); });
  }
  function number() {
    var rows = all();
    rows.forEach(function (row, i) {
      var off = row.querySelector("[data-home-off]");
      row.querySelector("legend").textContent = box.getAttribute("data-n").replace("{n}", i + 1);
      off.value = "drop-" + i;
      off.setAttribute("aria-label", box.getAttribute("data-off").replace("{n}", i + 1));
    });
    add.hidden = rows.length >= +box.getAttribute("data-max");
  }
  add.addEventListener("click", function (e) {
    e.preventDefault();
    var rows = all(), row = rows[rows.length - 1].cloneNode(true);
    clear(row);
    box.appendChild(row);
    number();
    row.querySelector("input").focus();
  });
  box.addEventListener("click", function (e) {
    var off = e.target.closest("[data-home-off]");
    if (!off) return;
    e.preventDefault();
    var row = off.closest("[data-home]"), next = row.nextElementSibling || row.previousElementSibling;
    if (all().length > 2) { box.removeChild(row); number(); } else { clear(row); next = row; }
    next.querySelector("input").focus();
  });
})();

// The card maker (/card): the canvas is the card itself, so what is shown, saved and printed is one picture.
(function () {
  "use strict";
  var page = document.getElementById("card-maker"), canvas = document.getElementById("card-canvas");
  if (!page || !canvas || !canvas.getContext) return;
  var ctx = canvas.getContext("2d"), W = canvas.width, H = canvas.height, art = {}, drawn = 0;
  var f = {};
  ["kind", "to", "head", "text", "from"].forEach(function (k) { f[k] = document.getElementById("card-" + k); });
  var FONT = "Heebo, Arial, sans-serif";
  function isHebrew(s) { return /[\u0590-\u05ff]/.test(s); }
  function wrap(text, width) {
    var out = [];
    text.split("\n").forEach(function (para) {
      var line = "";
      para.split(/\s+/).forEach(function (w) {
        while (ctx.measureText(w).width > width && w.length > 1) {   // one very long word: break it
          var n = w.length;
          while (n > 1 && ctx.measureText(w.slice(0, n)).width > width) n--;
          if (line) { out.push(line); line = ""; }
          out.push(w.slice(0, n));
          w = w.slice(n);
        }
        var next = line ? line + " " + w : w;
        if (line && ctx.measureText(next).width > width) { out.push(line); line = w; } else line = next;
      });
      out.push(line);
    });
    return out;
  }
  // the biggest size, from `max` down to `min`, at which `text` fits the box; {size, lines}
  function fit(text, weight, max, min, width, height, lead) {
    for (var size = max; ; size -= 2) {
      ctx.font = weight + " " + size + "px " + FONT;
      var lines = wrap(text, width);
      if (lines.length * size * lead <= height || size <= min) return { size: size, lines: lines, h: lines.length * size * lead };
    }
  }
  function put(block, weight, colour, top, lead) {
    ctx.font = weight + " " + block.size + "px " + FONT;
    ctx.fillStyle = colour;
    block.lines.forEach(function (l, i) {
      ctx.direction = isHebrew(l) ? "rtl" : "ltr";
      ctx.fillText(l, W / 2, top + (i + 0.78) * block.size * lead);
    });
  }
  function design() { return page.querySelector("input[name=design]:checked"); }
  // a couple's own registry picture: its QR code sits between the words and the link
  var qrSrc = f.from.getAttribute("data-qr"), link = f.from.getAttribute("data-link") || "", qr = null, QR = 420;
  if (qrSrc) {
    var qi = new Image();
    qi.onload = function () { qr = qi; draw(); };
    qi.src = qrSrc;
  }
  function draw() {
    var d = design(), url = d.getAttribute("data-art"), n = ++drawn;
    if (url && !art[url]) {
      var im = new Image();
      im.onload = function () { art[url] = im; if (n === drawn) draw(); };
      im.src = url;
    }
    ctx.fillStyle = d.getAttribute("data-paper");
    ctx.fillRect(0, 0, W, H);
    var ink = d.getAttribute("data-ink"), top = 120;
    if (url && art[url]) {
      ctx.drawImage(art[url], 0, 0, W, W / 4);
      ctx.drawImage(art[url], 0, 0, 480, 120, 0, H - 100, 400, 100);
      ctx.drawImage(art[url], 0, 0, 480, 120, 400, H - 100, 400, 100);
      ctx.drawImage(art[url], 0, 0, 480, 120, 800, H - 100, 400, 100);
      top = 300;
    } else if (!url) {
      ctx.fillStyle = ink;
      ctx.fillRect(0, 0, W, 56);
      ctx.fillRect(0, H - 56, W, 56);
    }
    ctx.textAlign = "center";
    var width = W - 240, body = "#2a2a2a", room = H - 100 - top - 120;
    var to = f.to.value.trim(), head = f.head.value.trim(), text = f.text.value.trim(), from = f.from.value.trim();
    var parts = [];
    if (to) parts.push([fit(to, 700, 60, 34, width, 130, 1.2), 700, body, 1.2, 34]);
    if (head) parts.push([fit(head, 800, 132, 56, width, 300, 1.08), 800, ink, 1.08, 50]);
    var used = parts.reduce(function (s, p) { return s + p[0].h + p[4]; }, 0) + (from ? 150 : 0) + (qrSrc ? QR + 40 : 0);
    if (text) parts.push([fit(text, 400, 54, 24, width, room - used, 1.45), 400, body, 1.45, 56]);
    if (qrSrc) parts.push([{ h: QR, qr: true }, 0, 0, 0, 40]);
    if (from) parts.push([fit(from, 700, qrSrc ? 40 : 54, 30, width, 130, 1.2), 700, body, 1.2, 0]);
    var total = parts.reduce(function (s, p, i) { return s + p[0].h + (i < parts.length - 1 ? p[4] : 0); }, 0);
    var y = top + 60 + Math.max(0, (room - total) / 2);
    parts.forEach(function (p) {
      if (!p[0].qr) put(p[0], p[1], p[2], y, p[3]);
      else {
        ctx.fillStyle = "#fff";
        ctx.fillRect((W - QR) / 2, y, QR, QR);
        if (qr) { ctx.imageSmoothingEnabled = false; ctx.drawImage(qr, (W - QR) / 2, y, QR, QR); ctx.imageSmoothingEnabled = true; }
      }
      y += p[0].h + p[4];
    });
    canvas.setAttribute("aria-label", [to, head, text, from].filter(Boolean).join(". "));
  }
  function file(done) {
    canvas.toBlob(function (b) { if (b) done(b); }, "image/png");
  }
  page.addEventListener("input", function (e) {
    if (e.target === f.kind) {
      // the ready words follow the occasion, but only while they are still the ready words
      var opts = [].slice.call(f.kind.options), now = f.kind.options[f.kind.selectedIndex];
      ["head", "text"].forEach(function (k) {
        var own = f[k].value.trim();
        if (!own || opts.some(function (o) { return o.getAttribute("data-" + k) === own; })) f[k].value = now.getAttribute("data-" + k);
      });
    }
    draw();
  });
  document.getElementById("card-save").addEventListener("click", function () {
    file(function (b) {
      var a = document.createElement("a");
      a.href = URL.createObjectURL(b);
      a.download = "card.png";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(function () { URL.revokeObjectURL(a.href); }, 60000);
    });
  });
  document.getElementById("card-print").addEventListener("click", function () {
    var im = document.getElementById("card-print-img");
    im.onload = function () { window.print(); };
    im.hidden = false;
    im.src = canvas.toDataURL("image/png");
  });
  // printed another way (Ctrl+P, a phone's menu) the card itself is printed, never the picture of an earlier version
  window.addEventListener("afterprint", function () { document.getElementById("card-print-img").hidden = true; });
  var share = document.getElementById("card-share");
  try {
    if (navigator.canShare && navigator.canShare({ files: [new File(["x"], "card.png", { type: "image/png" })] })) {
      share.hidden = false;
      document.getElementById("card-save").className = "btn btn-ghost";
      var ready = null, timer = 0;   // made ahead: sharing must start straight from the tap
      var make = function () { clearTimeout(timer); timer = setTimeout(function () { file(function (b) { ready = b; }); }, 250); };
      page.addEventListener("input", function () { ready = null; make(); });
      make();
      setTimeout(make, 1500);         // again once the drawing and the font are in
      share.addEventListener("click", function () {
        var go = function (b) { navigator.share(link ? { files: [new File([b], "card.png", { type: "image/png" })], text: link } : { files: [new File([b], "card.png", { type: "image/png" })] }).catch(function () {}); };
        if (ready) go(ready); else file(go);
      });
    }
  } catch (e) { share.hidden = true; }
  draw();
  if (document.fonts && document.fonts.load) {
    Promise.all([400, 700, 800].map(function (w) { return document.fonts.load(w + " 40px Heebo", "Mazal tov מזל טוב"); })).then(draw, function () {});
  }
})();

// 2026-12-24 (v10): a guest's own gifts, remembered on their device. The private page (/g/..., /b/...) saves its own
// link in localStorage; the couple's registry, /find and the "page not found" page list what was kept. Nothing is sent.
// A question (/q/...), an order we place for them (/o/...) and a gift with friends (/together/...) are kept the same way.
(function () {
  var KEY = "ob_mine", MAX = 40;
  function load() {
    try {
      var v = JSON.parse(localStorage.getItem(KEY) || "[]");
      return Array.isArray(v) ? v.filter(function (g) { return g && /^\/(?:[gbqo]|together(?:\/(?:mine|in))?)\/[\w.-]{20,}$/.test(g.u) && typeof g.n === "string"; }) : [];
    } catch (e) { return []; }
  }
  function save(list) {
    try {
      if (list.length) localStorage.setItem(KEY, JSON.stringify(list.slice(0, MAX)));
      else localStorage.removeItem(KEY);
      return true;
    } catch (e) { return false; }   // private mode: nothing is kept, and the page says nothing about it
  }
  var here = document.querySelector("[data-my-gift]");
  if (here) {
    // the link in an email is written differently from the first one, so the same gift is known by its key
    var url = here.getAttribute("data-my-gift").split("?")[0], gone = here.hasAttribute("data-gone"), key = here.getAttribute("data-key");
    var was = here.getAttribute("data-was") || key;   // a reserved gift we now order: its order takes its place
    var rest = load().filter(function (g) { return g.u !== url && g.k !== key && g.k !== was; });
    if (!gone) rest.unshift({ u: url, k: key, s: here.getAttribute("data-reg"), n: here.getAttribute("data-name").slice(0, 160),
                              h: here.getAttribute("data-name-he").slice(0, 160),
                              c: here.getAttribute("data-couple").slice(0, 160) });
    if (save(rest) && !gone) here.querySelectorAll("[data-kept]").forEach(function (p) { p.hidden = false; });
  }
  // friends giving together: this device knows them, but the page doesn't (the browser was closed since). Back to their part;
  // ?in=0 is the server saying they're no longer on the page. The mark in the address goes, so a reload asks again.
  var pool = document.querySelector("[data-tog-key]");
  if (pool) {
    var poolKey = pool.getAttribute("data-tog-key"), out = /[?&]in=0/.test(location.search);
    var way = load().filter(function (g) { return g.k === poolKey && g.u.indexOf("/together/in/") === 0; })[0];
    if (way && out) save(load().filter(function (g) { return g.k !== poolKey; }));
    else if (way && !/[?&]in=1/.test(location.search)) location.replace(way.u);
  }
  if (/^\/together\/[^/]+$/.test(location.pathname) && /^\?in=[01]$/.test(location.search) && history.replaceState) {
    history.replaceState(null, "", location.pathname);
  }
  // a link that no longer opens is not worth keeping
  var lost = document.querySelector("[data-lost-gift]");
  if (lost) save(load().filter(function (g) { return g.u !== location.pathname; }));

  document.querySelectorAll("[data-your-gifts]").forEach(function (box) {
    var slug = box.getAttribute("data-your-gifts"), ul = box.querySelector("ul");
    var mine = load().filter(function (g) { return !slug || g.s === slug; });
    if (!mine.length) return;
    mine.forEach(function (g) {
      var li = document.createElement("li"), a = document.createElement("a"), b = document.createElement("bdi");
      a.href = g.u;
      b.textContent = document.documentElement.lang === "he" && g.h ? g.h : g.n;
      a.appendChild(b);
      li.appendChild(a);
      if (!slug && g.c) {
        var who = document.createElement("span"), c = document.createElement("bdi");
        c.textContent = g.c;
        who.appendChild(c);
        li.appendChild(who);
      }
      ul.appendChild(li);
    });
    box.hidden = false;
    box.querySelector("[data-forget]").addEventListener("click", function () {
      save(load().filter(function (g) { return slug && g.s !== slug; }));
      box.hidden = true;
    });
  });
})();

// 2026-12-24 (v10): the cash-gift window. Picking an amount fills in the form and, for the couple's own paypal.me link,
// opens PayPal with that amount already there. Without this script the links and the form work as before.
(function () {
  var box = document.querySelector("[data-cash-flow]");
  if (!box) return;
  var picks = box.querySelector("[data-cash-picks]");
  var amount = box.querySelector("[name=amount]"), cur = box.querySelector("[name=currency]");
  var takes = box.getAttribute("data-pay-cur").split(" "), noCur = box.querySelector("[data-pay-nocur]");
  function money(n) {
    try {
      return new Intl.NumberFormat("en-US", { style: "currency", currency: cur.value, currencyDisplay: "narrowSymbol",
                                           minimumFractionDigits: n % 1 ? 2 : 0, maximumFractionDigits: 2 }).format(n);
    } catch (e) { return n + " " + cur.value; }
  }
  function sync() {
    var n = Math.round(parseFloat(amount.value) * 100) / 100;
    if (!(n > 0 && n < 1000000)) n = 0;
    var can = takes.indexOf(cur.value) > -1, links = box.querySelectorAll("[data-pay-base]");   // PayPal has no rand
    links.forEach(function (a) {
      if (!a.hasAttribute("data-plain")) a.setAttribute("data-plain", a.getAttribute("href"));
      a.href = n && can ? a.getAttribute("data-pay-base") + "/" + (n % 1 ? n.toFixed(2) : n) + cur.value : a.getAttribute("data-plain");
      a.querySelector("[data-pay-sum]").textContent = n && can ? "· " + money(n) : "";
    });
    noCur.hidden = can || !links.length;
    noCur.textContent = noCur.hidden ? "" : noCur.getAttribute("data-pay-nocur").replace("{cur}", cur.value);
    picks.querySelectorAll("button").forEach(function (b) {
      b.setAttribute("aria-pressed", String(parseFloat(b.value) === n));
    });
  }
  function draw() {
    picks.textContent = "";
    (picks.getAttribute("data-" + cur.value.toLowerCase()) || picks.getAttribute("data-other")).split(" ").forEach(function (v) {
      var b = document.createElement("button");
      b.type = "button";
      b.value = v;
      b.className = "cash-pick bdi";
      b.textContent = money(parseInt(v, 10));
      b.addEventListener("click", function () { amount.value = amount.value === v ? "" : v; sync(); });
      picks.appendChild(b);
    });
    picks.hidden = false;
    sync();
  }
  amount.addEventListener("input", sync);
  cur.addEventListener("change", draw);
  draw();
})();

// 2026-12-24 (v10): the registry's settings are one long form. Say so while something isn't saved, and ask before leaving.
(function () {
  var form = document.querySelector("form[data-guard]");
  if (!form) return;
  var note = form.querySelector("[data-unsaved]"), dirty = false;
  function mark() { if (!dirty) { dirty = true; note.hidden = false; } }
  form.addEventListener("input", mark);
  form.addEventListener("change", mark);
  form.addEventListener("submit", function () { dirty = false; });
  if (form.getAttribute("data-guard") === "unsaved") mark();   // the server sent it back with something to correct
  window.addEventListener("beforeunload", function (e) { if (dirty) { e.preventDefault(); e.returnValue = ""; } });
})();

// 2026-12-24 (v12): sharing the cost of a gift with friends, on the guest's own page: how many, how much each, a
// message to send them. The amounts and messages come with the page; nothing is sent from here.
(function () {
  var box = document.querySelector("[data-split]");
  if (!box) return;
  var n = box.querySelector("select"), each = box.querySelector("[data-split-each]");
  var wa = box.querySelector("[data-split-wa]"), copy = box.querySelector("[data-copy]");
  function show() {
    var o = n.options[n.selectedIndex], text = o.getAttribute("data-text");
    each.textContent = o.getAttribute("data-each");
    wa.href = "https://wa.me/?text=" + encodeURIComponent(text);
    copy.setAttribute("data-copy", text);
  }
  n.addEventListener("change", show);
  show();
  box.hidden = false;
})();

// 2026-12-24 (v12): "One year" on the receipts page: the warranty's end, counted from the day it arrived
document.querySelectorAll("[data-year-from]").forEach(function (b) {
  var from = document.getElementById(b.getAttribute("data-year-from")), to = document.getElementById(b.getAttribute("data-year-to"));
  b.hidden = false;
  b.addEventListener("click", function () {
    var now = new Date();
    now.setMinutes(now.getMinutes() - now.getTimezoneOffset());   // (toISOString gives the day in London)
    var p = (from.value || now.toISOString().slice(0, 10)).split("-");
    // 29 February has no anniversary most years
    to.value = (+p[0] + 1) + "-" + p[1] + "-" + (p[1] === "02" && p[2] === "29" ? "28" : p[2]);
    to.focus();
  });
});

// 2026-12-24 (v13): "What fits my budget?" on a registry: one, two or three open gifts that come to about the amount, or
// part of a shared gift. Everything is already on the page, and the basket's own "+" buttons do the adding.
document.addEventListener("DOMContentLoaded", function () {
  var box = document.querySelector("[data-fit]"), grid = document.querySelector(".reg-body .gift-grid");
  if (!box || !grid) return;
  var sum = box.querySelector("#fit-sum"), cur = box.querySelector("#fit-cur"), out = box.querySelector(".fit-out");
  function plus(card) { return card.querySelector("[data-basket-add]:not([hidden])"); }
  function read() {
    return Array.prototype.slice.call(grid.querySelectorAll(".gift-card[data-price]")).map(function (card) {
      return { card: card, price: +card.getAttribute("data-price") || 0, left: +card.getAttribute("data-chip-left") || 0,
               wanted: card.hasAttribute("data-wanted") ? 1 : 0, name: card.querySelector("h3").textContent.trim() };
    });
  }
  var all = read();
  if (all.filter(function (g) { return g.price && plus(g.card); }).length < 3) return;
  box.hidden = false;

  // best = nearest the amount, a little over is allowed, what the couple wants most breaks near ties
  function ideas(want) {
    var g = all.filter(function (x) { return x.price && x.price <= want * 1.1 && plus(x.card); })
               .sort(function (a, b) { return b.wanted - a.wanted || b.price - a.price; }).slice(0, 80);
    var found = [];
    function add(set) {
      var total = 0, wanted = 0;
      set.forEach(function (x) { total += x.price; wanted += x.wanted; });
      if (total < want * 0.75 || total > want * 1.1) return;
      found.push({ set: set, total: total,
                   off: Math.abs(want - total) / want + (total > want ? 0.03 : 0) - 0.03 * wanted / set.length });
    }
    for (var i = 0; i < g.length; i++) {
      add([g[i]]);
      for (var j = i + 1; j < g.length; j++) {
        if (g[i].price + g[j].price > want * 1.1) continue;
        add([g[i], g[j]]);
        for (var k = j + 1; k < g.length; k++) add([g[i], g[j], g[k]]);
      }
    }
    found.sort(function (a, b) { return a.off - b.off || a.set.length - b.set.length; });
    var used = [], picked = [];
    [1, 2, 3, 0].forEach(function (size) {   // one of each size first, then the next best of any; no gift twice
      for (var i = 0; i < found.length && picked.length < 4; i++) {
        var f = found[i];
        if ((size && f.set.length !== size) || f.set.some(function (x) { return used.indexOf(x) !== -1; })) continue;
        picked.push(f);
        used = used.concat(f.set);
        if (size) break;
      }
    });
    return picked;
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text) e.textContent = text;
    return e;
  }
  function row(gifts, before, price, label, act) {
    var li = el("li"), pics = el("div", "fit-pics"), p = el("p", "fit-names"), b = el("button", "btn btn-ghost btn-sm", label);
    if (before) p.appendChild(document.createTextNode(before + " "));
    gifts.forEach(function (g, i) {
      if (i) p.appendChild(document.createTextNode(" + "));
      p.appendChild(el("bdi", "", g.name));
      var from = g.card.querySelector("img");
      if (!from) return;
      var img = el("img");
      img.alt = "";
      img.referrerPolicy = "no-referrer";
      img.src = from.getAttribute("src");
      img.addEventListener("error", function () { img.remove(); });
      pics.appendChild(img);
    });
    li.appendChild(pics);
    li.appendChild(p);
    if (price) li.appendChild(el("strong", "bdi", price));
    b.type = "button";
    b.addEventListener("click", function () { act(b); });
    li.appendChild(b);
    out.appendChild(li);
  }
  function show() {
    var typed = parseInt(sum.value.replace(/[^0-9]/g, ""), 10) || 0;
    var want = Math.round(typed * (cur ? +cur.value || 1 : 1));
    out.textContent = "";
    if (!want) { sum.focus(); return; }
    ideas(want).forEach(function (f) {
      var one = f.set.length === 1;
      row(f.set, "", "₪" + f.total.toLocaleString("en-US"),
          box.getAttribute(one ? "data-see" : "data-goes"), function (b) {
        if (one) { f.set[0].card.querySelector("[data-modal]").click(); return; }
        f.set.forEach(function (x) { var p = plus(x.card); if (p && p.getAttribute("aria-pressed") !== "true") p.click(); });
        if (f.set.every(function (x) { return plus(x.card).getAttribute("aria-pressed") === "true"; })) {
          b.textContent = box.getAttribute("data-in");
          b.disabled = true;
        }
      });
    });
    var shared = all.filter(function (x) { return x.left > want && want >= 20; }).sort(function (a, b) { return b.wanted - a.wanted; })[0];
    if (shared) {
      row([shared], box.getAttribute("data-chip").replace("{n}", want.toLocaleString("en-US")), "", box.getAttribute("data-see"), function () {
        var btn = shared.card.querySelector("[data-modal]"), dlg = document.getElementById(btn.getAttribute("data-modal"));
        var amount = dlg && dlg.querySelector("input[name=chip_amount]");
        if (amount) {
          amount.value = want;
          dlg.querySelectorAll("input[name=chip_preset]").forEach(function (r) { r.checked = false; });
        }
        btn.click();
      });
    }
    if (!out.children.length) out.appendChild(el("li", "fit-none", box.getAttribute("data-none")));
  }
  box.querySelector("[data-fit-go]").addEventListener("click", show);
  sum.addEventListener("keydown", function (e) { if (e.key === "Enter") { e.preventDefault(); show(); } });
});

// folded parts of a page (settings, "add it yourself"): a link into one opens it, and so does a field in it that needs fixing
(function () {
  function open(el) {
    for (var d = el && el.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
  }
  function at() {
    var el = location.hash.length > 1 && document.getElementById(decodeURIComponent(location.hash.slice(1)));
    if (el && el.closest("details:not([open])")) { open(el); el.scrollIntoView(); }
  }
  window.addEventListener("hashchange", at);
  document.addEventListener("click", function (e) {      // the same link pressed twice changes no hash
    var a = e.target.closest('a[href*="#"]');
    if (a && a.hash && a.hash === location.hash && a.pathname === location.pathname) at();
  });
  document.addEventListener("invalid", function (e) { open(e.target); }, true);
  at();
})();

// "Someone told us": how many only for a gift with more than one open, an amount only where people chip in
(function () {
  var sel = document.querySelector("[data-told]");
  if (!sel) return;
  var qty = document.querySelector("[data-told-qty]"), amount = document.querySelector("[data-told-amount]");
  function fit() {
    var o = sel.options[sel.selectedIndex], left = o && o.value ? +o.getAttribute("data-left") : -1;
    if (qty) { qty.hidden = left < 2; qty.querySelector("input").max = left > 1 ? left : 99; if (left < 2) qty.querySelector("input").value = 1; }
    if (amount) { amount.hidden = left !== 0; amount.querySelector("input").required = left === 0; }
  }
  sel.addEventListener("change", fit);
  fit();
})();

// giving with friends: gifts that fit how many they are and about how much each gives, dearest first
(function () {
  var form = document.querySelector("[data-tog-find]"), box = document.getElementById("tog-gifts");
  if (!form || !box) return;
  var cards = box.querySelectorAll("[data-goal]"), none = document.getElementById("tog-none"), symbol = form.getAttribute("data-symbol");
  form.querySelector("button").hidden = true;
  function fit() {
    var n = Math.max(2, parseInt(form.elements.n.value, 10) || 0), each = Math.max(0, parseFloat(form.elements.each.value) || 0), shown = 0;
    if (!each) return;
    cards.forEach(function (card) {
      var goal = +card.getAttribute("data-goal"), line = card.querySelector("[data-each]");
      card.hidden = goal > n * each * 100;
      if (!card.hidden) shown++;
      line.textContent = line.getAttribute("data-each").replace("{amount}", symbol + Math.ceil(goal / (n * 100)).toLocaleString("en"));
    });
    none.hidden = shown > 0;
  }
  form.addEventListener("input", fit);
  form.addEventListener("submit", function (e) { e.preventDefault(); fit(); });
  fit();
})();

// the shelf names slide on a phone: the one you're on is in view (right-to-left too, so by the boxes on screen)
(function () {
  var on = document.querySelector(".type-chips .active"), row = on && on.parentElement;
  if (!row || row.scrollWidth <= row.clientWidth) return;
  var a = on.getBoundingClientRect(), b = row.getBoundingClientRect();
  row.scrollLeft += (a.left + a.right - b.left - b.right) / 2;
})();

// 2026-12-31: what's pasted into a box for an address, a link or a number. WhatsApp and a phone's contacts put marks around it that nobody
// sees, and the browser refused it: "should not contain the symbol". The site takes them off as well (as_it_looks in app.py).
(function () {
  var UNSEEN = /[\u00ad\u061c\u200b-\u200f\u202a-\u202e\u2060-\u2069\ufeff]/g;
  function plain(text) { return text.replace(UNSEEN, "").replace(/[\u00a0\u202f]/g, " ").replace(/[\u2010-\u2012]/g, "-"); }
  function mailIn(text) {   // "mailto:rivka@example.com", "Rivka Stern <rivka@example.com>"
    var who = /<([^<>\s]+@[^<>\s]+)>\s*$/.exec(text);
    return (who ? who[1] : text.replace(/^\s*mailto:/i, "")).trim();
  }
  function numberIn(text) {   // "" when the browser can do it, or when it isn't one number
    var n = /^\D*(\d{1,3}(?:[,\s]\d{3})+|\d+)(?:[.,](\d{1,2}))?\D*$/.exec(text);
    return n && !/^\d+$/.test(text) && !/^\D*-\d/.test(text) ? n[1].replace(/\D/g, "") + (n[2] ? "." + n[2] : "") : "";
  }
  // (end of numberIn)
  function put(box, text) {
    box.value = text;
    box.dispatchEvent(new Event("input", { bubbles: true }));
  }
  document.addEventListener("input", function (e) {
    var box = e.target;
    if (!box.matches || !box.matches("input[type=email], input[type=url], input[type=tel], input[inputmode=url]")) return;
    var now = plain(box.value);
    if (box.type === "email") now = mailIn(now);
    if (now !== box.value) put(box, now);
  });
  // "\u20aa1,299.90" in a number box: Safari and Firefox take it in and then say it isn't a number
  document.addEventListener("paste", function (e) {
    var box = e.target, from = e.clipboardData;
    if (!from || !box.matches || !box.matches("input[type=number]")) return;
    var n = numberIn(plain(from.getData("text")).trim());
    if (!n) return;
    e.preventDefault();
    put(box, n);
  });
})();

// 2026-12-29: a slip in an email address ("gmial.com"). Everything we send goes there, a guest's way back to their gift too, so the
// page asks. Nobody is held up twice: pressed again, the form goes as it is.
(function () {
  var MAIL_HOSTS = ["gmail.com", "hotmail.com", "outlook.com", "yahoo.com", "icloud.com", "walla.co.il", "walla.com"];
  var MAIL_REAL = MAIL_HOSTS.concat("mail.com", "ymail.com", "email.com");   // one letter from gmail.com, and real
  function oneSlip(a, b) {   // one letter missing, added or wrong, or two that changed places
    for (var i = 0; i < a.length && a[i] === b[i];) i++;
    var x = a.slice(i), y = b.slice(i);
    return x.slice(1) === y || x === y.slice(1) || x.slice(1) === y.slice(1) || (x[0] === y[1] && x[1] === y[0] && x.slice(2) === y.slice(2));
  }
  function mailSlip(address) {
    var at = address.lastIndexOf("@"), host = address.slice(at + 1).trim().toLowerCase();
    if (at < 1 || !host || MAIL_REAL.indexOf(host) >= 0) return "";
    var meant = /^gmail(\.|$)/.test(host) ? "gmail.com" : MAIL_HOSTS.filter(function (h) { return oneSlip(host, h); })[0];
    return meant ? address.slice(0, at + 1) + meant : "";
  }
  // (end of mailSlip)
  var BOX = "input[type=email]:not([data-as-is])", tpl = document.getElementById("mail-slip");
  if (!tpl || !tpl.content) return;
  function note(box) { return box.slipNote && box.slipNote.isConnected ? box.slipNote : null; }
  function ask(box) {   // true when the question has only now been put
    var meant = mailSlip(box.value), old = note(box);
    if (old && old.getAttribute("data-for") === box.value) return !box.slipHeld && Date.now() - box.slipAt < 800;   // (the press that left the box)
    if (old) old.remove();
    if (!meant) return false;
    var p = tpl.content.firstElementChild.cloneNode(true);
    p.setAttribute("data-for", box.value);
    p.querySelector("bdi").textContent = meant;
    p.querySelector("button").addEventListener("click", function () {
      var send = box.form && box.form.querySelector("button[type=submit], button:not([type])");
      box.value = meant;
      p.remove();
      (send || box).focus({ preventScroll: true });   // (not the box: that opens a phone's keyboard)
    });
    var label = box.closest("label");
    if (label) label.after(p); else box.form.appendChild(p);
    box.slipNote = p;
    box.slipAt = Date.now();
    box.slipHeld = false;
    return true;
  }
  document.addEventListener("change", function (e) { if (e.target.matches && e.target.matches(BOX)) ask(e.target); });
  document.addEventListener("submit", function (e) {
    if (e.submitter && e.submitter.formNoValidate) return;
    var held = Array.prototype.filter.call(e.target.querySelectorAll(BOX), ask)[0];
    if (!held) return;
    e.preventDefault();
    e.stopPropagation();
    held.slipHeld = true;
    note(held).querySelector("button").focus();
  }, true);
})();

// A box follows the language typed in it: a Hebrew message on the English page, English names in the Hebrew settings. Otherwise the
// full stop lands on the wrong side. Empty, or with only numbers in it, it goes with the page. A box whose direction never changes
// (dir="ltr" on emails and links, "rtl"/"ltr" on ready texts) keeps it.
(function () {
  var BOX = "textarea, input:not([type]), input[type=text], input[type=search]", LETTER = /[A-Za-z\u00C0-\u024F\u0590-\u05FF]/;
  function follow(box) {
    if (!box.matches || !box.matches(BOX) || /^(ltr|rtl)$/.test(box.getAttribute("dir") || "")) return;
    if (LETTER.test(box.value)) box.setAttribute("dir", "auto");
    else box.removeAttribute("dir");
  }
  function all() { document.querySelectorAll(BOX).forEach(follow); }
  document.addEventListener("input", function (e) { follow(e.target); });
  window.addEventListener("pageshow", all);   // (coming back to a page, the browser puts back what was typed)
  all();
})();

// Browsers from before 2021 leave no gap between the parts of a flex row, and there are phones that never get a newer one: "Mark thanked"
// stood against "Cancel reservation", and a tick against its words. There the space goes on the parts themselves.
(function flexGap() {
  function known() {
    var d = document.createElement("div");
    d.style.cssText = "display:flex;flex-direction:column;row-gap:1px;position:absolute;visibility:hidden";
    d.appendChild(document.createElement("i"));
    d.appendChild(document.createElement("i"));
    document.body.appendChild(d);
    var tall = d.offsetHeight;
    document.body.removeChild(d);
    return tall === 1;
  }
  function room(el, side, gap) {   // what's there already counts, also a margin that takes all the space there is
    if (gap > (parseFloat(getComputedStyle(el)[side]) || 0)) el.style[side] = gap + "px";
  }
  function beside(el, step) {      // the next thing in the row: another part, or bare words (true)
    var n = el[step];
    while (n && (n.nodeType === 8 || n.nodeType === 3 && !n.data.trim())) n = n[step];
    return n && (n.nodeType === 3 || n);
  }
  function all() {
    document.querySelectorAll("body *").forEach(function (box) {
      if (box.flexGap || box.ownerSVGElement) return;
      var s = getComputedStyle(box);
      if (s.display === "none") return;        // shut now: looked at again after the press that opens it
      box.flexGap = true;
      if (!/flex$/.test(s.display)) return;
      var down = /^column/.test(s.flexDirection), end = down ? "marginBottom" : "marginInlineEnd";
      var gap = parseFloat(down ? s.rowGap : s.columnGap) || 0, lines = !down && s.flexWrap !== "nowrap" && parseFloat(s.rowGap) || 0;
      Array.prototype.forEach.call(box.children, function (el) {
        if (getComputedStyle(el).position === "absolute") return;
        if (gap && beside(el, "nextSibling")) room(el, end, gap);
        if (gap && beside(el, "previousSibling") === true) room(el, down ? "marginTop" : "marginInlineStart", gap);
        if (lines) room(el, "marginBottom", lines);
      });
    });
  }
  document.addEventListener("DOMContentLoaded", function () {
    if (known()) return;
    all();
    document.addEventListener("click", function () { setTimeout(all, 0); });   // a window that opened, a gift that was added
  });
})();

// Tab onto something that's half out of sight: the browser leaves a link in the black bar cut off, and a box for a longer text or a date under
// the header (it only looks whether the first line is on the screen). How far things keep from the header is in style.css ("In sight").
document.addEventListener("keyup", function (e) {
  var el = document.activeElement;
  if (e.key === "Tab" && el && el !== document.body && "scrollBehavior" in el.style) el.scrollIntoView({ block: "nearest", inline: "nearest" });
});
