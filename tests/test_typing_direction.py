# -*- coding: utf-8 -*-
"""Text boxes that follow the language typed in them (app.js, 2026-12-28), and the last of the old frames in the stylesheet."""
import json
import re
import subprocess
from pathlib import Path

import pytest

BASE = Path(__file__).resolve().parent.parent


def _node():
    try:
        return subprocess.run(["node", "--version"], capture_output=True).returncode == 0
    except OSError:
        return False


@pytest.mark.skipif(not _node(), reason="node not installed")
def test_a_box_follows_what_is_typed_in_it():
    js = (BASE / "static" / "app.js").read_text(encoding="utf-8")
    script = js[js.index("// A box follows the language typed in it"):]
    stub = """
var on = {};
function box(value, dir) {
  return { value: value, d: dir, matches: function () { return true; }, getAttribute: function () { return this.d === undefined ? null : this.d; },
           setAttribute: function (_n, v) { this.d = v; }, removeAttribute: function () { this.d = undefined; } };
}
var boxes = [box(""), box("", "auto"), box("Chana & Moshe"), box("משפחת לוי"), box("050-000-0000"), box("a@b.com", "ltr"), box("", "rtl")];
var document = { querySelectorAll: function () { return boxes; }, addEventListener: function (n, f) { on[n] = f; } };
var window = { addEventListener: function (n, f) { on[n] = f; } };
"""
    after = """
var out = [boxes.map(function (b) { return b.d || ""; })];
boxes[0].value = "מזל טוב!"; on.input({ target: boxes[0] });
boxes[2].value = ""; on.input({ target: boxes[2] });
boxes[3].value = "12"; on.pageshow();
on.input({ target: document });      // not a box
out.push(boxes.map(function (b) { return b.d || ""; }));
console.log(JSON.stringify(out));
"""
    r = subprocess.run(["node", "-e", stub + script + after], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout) == [["", "", "auto", "auto", "", "ltr", "rtl"], ["auto", "", "", "", "", "ltr", "rtl"]]


def test_the_old_frames_are_gone():
    """Panels are flat: no stripe down one side, no dashed or doubled frame, no ring inside a pill. (On paper dashes mark where to cut or tick.)"""
    css = re.sub(r"/\*.*?\*/", "", (BASE / "static" / "style.css").read_text(encoding="utf-8"), flags=re.S)
    for name in (".notice-panel", ".delivery-box", ".gift-step-body.delivery-box p", ".bracha-card", ".reg-closed", ".ideas-cta", ".people-new", ".pay-locked", ".check-suggest", ".check-ok",
                 ".rform-later", ".gift-rush", ".lookup-note", ".sheet .he-fields", ".chip-fill", ".cta-panel"):
        for body in re.findall(r"(?:^|\})\s*%s\s*\{([^}]*)\}" % re.escape(name), css):
            assert not re.search(r"border-(inline-start|left|right): *[2-9]px|dashed|double|inset 0|gradient", body), (name, body)
    assert "stamp-in " not in css and re.findall(r"\.stamp\s*\{([^}]*)\}", css)[-1].count("box-shadow: none") == 1
