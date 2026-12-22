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
  // gershayim are ignored, so a Hebrew word with vowels, or with " for ״, still matches.
  function findNorm(s) {
    return (s || "").toLowerCase().replace(/[\u0591-\u05c7]/g, "").replace(/['"\u05f3\u05f4\u2019\u201d]/g, "")
      .replace(/\s+/g, " ").trim();
  }
  function findSynonyms(raw) {
    var out = {};
    Object.keys(raw || {}).forEach(function (k) { out[findNorm(k)] = (raw[k] || []).map(findNorm); });
    return out;
  }
  function findSingular(w) {
    var out = [];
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
    q = findNorm(q);
    return q ? q.split(" ").map(function (w) {
      var vs = [w].concat(syn[w] || []);
      findSingular(w).forEach(function (s) { vs.push(s); vs = vs.concat(syn[s] || []); });
      return vs;
    }) : [];
  }
  function findMatch(text, parts) {
    return parts.every(function (vs) { return vs.some(function (v) { return text.indexOf(v) !== -1; }); });
  }
  function findSynFrom(el) {
    try { return findSynonyms(JSON.parse(el.getAttribute("data-syn") || "{}")); } catch (e) { return {}; }
  }
  // end of in-page find helpers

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
    var onlyAvail = document.getElementById("only-available");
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
    if (grid) grid.querySelectorAll(".gift-card[data-cat]").forEach(function (card, i) { card.setAttribute("data-order", i); });
    function applyRegistryView() {
      if (!grid) return;
      var cards = Array.prototype.slice.call(grid.querySelectorAll(".gift-card[data-cat]"));
      var shown = 0;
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
                 (!band || (price >= lo && price < hi)) &&
                 (!onlyAvail || !onlyAvail.checked || card.getAttribute("data-available") === "1");
        card.style.display = ok ? "" : "none";
        if (ok) shown++;
      });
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
          grid.appendChild(card);
          if (dlg) grid.appendChild(dlg);
        });
      }
      if (regCount) {
        var label = (shown === 1 && regCount.getAttribute("data-label-one")) || regCount.getAttribute("data-label") || "";
        regCount.textContent = label.replace("{n}", shown) || (shown + " / " + cards.length);
        if (findQ && !shown) regCount.textContent = regCount.getAttribute("data-none") || regCount.textContent;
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
    if (onlyAvail) onlyAvail.addEventListener("change", applyRegistryView);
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
      if (grid && ((onlyAvail && onlyAvail.checked) || (regSort && regSort.value) || (regPrice && regPrice.value) ||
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
        img.style.display = "none";
      }
    },
    true
  );

  // one shared modal opener/closer: any [data-modal] button opens the dialog with that id
  var lastOpener = null;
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
    if (closer) { var d = closer.closest("dialog"); if (d) d.close(); }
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

  // copy-link buttons, with a select+prompt fallback when the Clipboard API fails
  document.addEventListener("click", function (e) {
    var btn = e.target.closest("[data-copy]");
    if (!btn) return;
    var text = btn.getAttribute("data-copy");
    var flash = function () {
      var old = btn.textContent;
      btn.textContent = btn.getAttribute("data-copied-label") || "Copied!";
      setTimeout(function () { btn.textContent = old; }, 1600);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(flash, function () { window.prompt("Copy:", text); });
    } else {
      window.prompt("Copy:", text);
    }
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
    input.addEventListener("input", function () {
      var q = findNorm(input.value), parts = findParts(q, syn), shown = 0;
      var rows = document.querySelectorAll(".mine-row[data-find]");   // read each time: gifts come and go in place
      Array.prototype.forEach.call(rows, function (r) {
        var ok = findMatch(findNorm(r.getAttribute("data-find")), parts);
        r.hidden = !ok;
        if (ok) shown++;
      });
      status.textContent = !q ? "" : shown ? (status.getAttribute("data-tpl") || "")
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
      // /setup-cost also shows "≈ $X": data-est-rate = shekels per foreign unit, data-est-sym = its symbol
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
    // /setup-cost starting points: plain ?start= links that, with JS, re-tick the boxes in place
    document.querySelectorAll("[data-setup-preset]").forEach(function (chip) {
      chip.addEventListener("click", function (e) {
        e.preventDefault();
        var groups = chip.getAttribute("data-groups").split(" ");
        form.querySelectorAll(".starter-group").forEach(function (grp) {
          var on = groups.indexOf(grp.getAttribute("data-group")) !== -1;
          boxes(grp).forEach(function (cb) { cb.checked = on; });
        });
        document.querySelectorAll("[data-setup-preset]").forEach(function (c) {
          c.setAttribute("aria-checked", c === chip ? "true" : "false");
        });
        update();
      });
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

  // coming Back to a page from the back/forward cache would otherwise leave its buttons dead
  window.addEventListener("pageshow", function (e) {
    if (!e.persisted) return;
    document.querySelectorAll("[data-auto-disabled]").forEach(function (b) {
      b.disabled = false;
      b.removeAttribute("data-auto-disabled");
    });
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
  var saved = [];
  try { saved = JSON.parse(localStorage.getItem(KEY) || "[]"); } catch (e) { saved = []; }
  if (!Array.isArray(saved)) saved = [];
  boxes.forEach(function (cb) { cb.checked = saved.indexOf(cb.getAttribute("data-ck")) !== -1; });
  // a closed section (baby) opens by itself when something in it was ticked before
  form.querySelectorAll("details.ck-sec").forEach(function (d) {
    if (d.querySelector("input[data-ck]:checked")) d.open = true;
  });
  function render() {
    var ids = boxes.filter(function (cb) { return cb.checked; }).map(function (cb) { return cb.getAttribute("data-ck"); });
    if (count) {
      count.textContent = count.getAttribute("data-tpl").replace("{n}", ids.length).replace("{total}", boxes.length);
    }
    try { localStorage.setItem(KEY, JSON.stringify(ids)); } catch (e) { /* private mode: nothing to keep */ }
  }
  form.addEventListener("change", function (e) { if (e.target.hasAttribute && e.target.hasAttribute("data-ck")) render(); });
  if (clearBtn) {
    clearBtn.hidden = false;
    clearBtn.addEventListener("click", function () {
      boxes.forEach(function (cb) { cb.checked = false; });
      render();
    });
  }
  if (printBtn) printBtn.hidden = false;
  render();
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
      b.disabled = !!lock;
    });
  }
  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form.hasAttribute("data-plus")) return;
    e.preventDefault();
    var pick = form.getAttribute("data-plus") === "pick", id = form.elements.catalog_id.value;
    var data = new FormData(form), off = pick && form.querySelector("button").getAttribute("aria-pressed") === "true";
    if (off) data.append("off", "1");
    plusState(id, !off, !pick);
    plusQueue = plusQueue.then(function () { return send(form.action, data); }).then(function (d) {
      if (!d) { form.submit(); return; }            // the ordinary way, with its own messages
      if (!d.ok) { plusState(id, off, false); say(d.message, null, true); return; }
      say(d.message);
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
      var steps = box.closest(".cash-steps") || box.closest(".gift-sheet");
      var cur = steps && steps.querySelector('select[name="currency"]');
      if (cur && cur.querySelector('option[value="USD"]')) cur.value = "USD";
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
      if (list) putRow(d, null, form.elements.catalog_id.value);
    });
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
    var n = rows().length, finding = !!(findBox && findBox.value.trim());
    var count = document.querySelector("[data-mine-count]"), empty = document.getElementById("mine-empty");
    if (count) count.textContent = n;
    if (empty) empty.hidden = n > 0;
    if (tools) tools.hidden = !n;
    if (hint) hint.hidden = n < 2 || finding;
    rows().forEach(function (r) {
      r.querySelector("[data-grip]").hidden = n < 2 || finding;   // a filtered list has no order to set
      r.querySelectorAll("[data-step]").forEach(function (b) { b.hidden = false; });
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
