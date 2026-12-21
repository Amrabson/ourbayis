"""Draws static/covers/*.svg, the bands behind the registry covers. Run it after changing a drawing:

    python tools/make_covers.py

Every band is 480 x 120 and repeats sideways: what leaves one edge comes back in at the other (see `wrap`)."""
import math
from pathlib import Path

W, H = 480, 120
OUT = Path(__file__).resolve().parent.parent / "static" / "covers"


def svg(body, bg):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<rect width="{W}" height="{H}" fill="{bg}"/>{body}</svg>\n')


def wrap(shape, x, reach):
    """`shape(x)`, drawn again one width over when it crosses an edge."""
    out = shape(x)
    if x - reach < 0:
        out += shape(x + W)
    if x + reach > W:
        out += shape(x - W)
    return out


def leaf(x, y, length, width, angle, fill):
    return (f'<path transform="translate({x:.1f} {y:.1f}) rotate({angle:.0f})" fill="{fill}" '
            f'd="M0 0C{length * .3:.1f} {-width:.1f} {length * .75:.1f} {-width:.1f} {length} 0'
            f'C{length * .75:.1f} {width:.1f} {length * .3:.1f} {width:.1f} 0 0Z"/>')


def rimon(x, y, r, tilt=0, cut=False):
    red, dark, pale, seed = "#c4314b", "#97233a", "#fbe3d8", "#d9485f"
    crown = (f'<path d="M{-r * .34:.1f} {-r * .84:.1f}L{-r * .5:.1f} {-r * 1.42:.1f}L{-r * .17:.1f} {-r * 1.14:.1f}'
             f'L0 {-r * 1.5:.1f}L{r * .17:.1f} {-r * 1.14:.1f}L{r * .5:.1f} {-r * 1.42:.1f}L{r * .34:.1f} {-r * .84:.1f}Z" fill="{dark}"/>')
    out = crown + f'<circle r="{r}" fill="{red}"/>'
    if cut:
        out += f'<circle r="{r * .8:.1f}" fill="{pale}"/>'
        for ring, n in ((.56, 9), (.26, 4)):
            for i in range(n):
                a = 2 * math.pi * i / n + ring
                out += (f'<ellipse cx="{r * ring * math.cos(a):.1f}" cy="{r * ring * math.sin(a):.1f}" rx="{r * .13:.1f}" '
                        f'ry="{r * .1:.1f}" transform="rotate({math.degrees(a):.0f} {r * ring * math.cos(a):.1f} {r * ring * math.sin(a):.1f})" fill="{seed}"/>')
    else:
        out += (f'<path d="M{-r * .62:.1f} {-r * .1:.1f}A{r * .64:.1f} {r * .64:.1f} 0 0 1 {-r * .1:.1f} {-r * .62:.1f}" '
                f'fill="none" stroke="#e5788a" stroke-width="{r * .13:.1f}" stroke-linecap="round"/>')
    return f'<g transform="translate({x:.1f} {y:.1f}) rotate({tilt})">{out}</g>'


def rimonim():
    g1, g2 = "#5f7d4e", "#86a06c"
    body = ""
    fruit = [(58, 66, 27, -12, False), (152, 50, 20, 16, False), (236, 70, 30, 4, True), (338, 48, 22, -18, False), (424, 70, 26, 14, False)]
    # leaves behind each fruit, fanned out from it
    for i, (x, y, r, tilt, _cut) in enumerate(fruit):
        for k, a in enumerate((-28, 14, 152, 196)):
            col = g1 if (i + k) % 2 else g2
            body += wrap(lambda px, a=a, col=col: leaf(px, y + r * .2, r * 2.05, r * .34, a, col), x, r * 2.2)
    for x, y, r, tilt, cut in fruit:
        body += wrap(lambda px: rimon(px, y, r, tilt, cut), x, r * 1.6)
    for x, y in ((104, 22), (196, 100), (290, 22), (384, 102), (470, 20)):   # loose seeds
        body += wrap(lambda px: f'<ellipse cx="{px}" cy="{y}" rx="4.5" ry="3.4" fill="#d9485f" transform="rotate({x % 90} {px} {y})"/>', x, 6)
    return svg(body, "#f7ddd0")


def olive():
    g1, g2, fruit, stem = "#6f8455", "#98aa78", "#3f4a33", "#7c6a4a"
    def y_at(x, base, amp, phase):
        return base + amp * math.sin(2 * math.pi * x / W * 2 + phase)
    body = ""
    for base, amp, phase, sign in ((42, 13, 0, 1), (84, 13, math.pi * .9, -1)):
        pts = " ".join(f"{x},{y_at(x, base, amp, phase):.1f}" for x in range(-8, W + 9, 8))
        body += f'<polyline points="{pts}" fill="none" stroke="{stem}" stroke-width="2.6" stroke-linecap="round"/>'
        for i in range(20):
            x = 12 + i * 24
            y = y_at(x, base, amp, phase)
            for side in (-1, 1):
                col = g1 if (i + (side > 0)) % 2 else g2
                body += wrap(lambda px: leaf(px, y, 31, 5.6, side * 38 if sign > 0 else 180 + side * 38, col), x, 34)
            if i % 4 == 1:
                oy = y + (12 if sign > 0 else -12)
                body += wrap(lambda px: f'<ellipse cx="{px}" cy="{oy:.1f}" rx="6" ry="8" fill="{fruit}"/><ellipse cx="{px - 1.8}" cy="{oy - 2.6:.1f}" rx="1.5" ry="2.4" fill="#7f8c6a"/>', x, 10)
    return svg(body, "#e3ead5")


def yerushalayim():
    far, mid, near, win, tree, tree2 = "#ecd3a8", "#dfbb84", "#cc9f63", "#8a6338", "#667a52", "#7f9368"
    def arch(x, y, w, h, fill):
        return f'<path d="M{x} {y}v{-(h - w / 2)}a{w / 2} {w / 2} 0 0 1 {w} 0v{h - w / 2}Z" fill="{fill}"/>'
    body = '<circle cx="372" cy="36" r="19" fill="#f6b45c"/>'
    for x, w, top in ((0, 58, 66), (58, 40, 52), (98, 62, 72), (160, 46, 58), (206, 70, 68), (276, 44, 50), (320, 60, 70), (380, 48, 60), (428, 52, 74)):
        body += f'<rect x="{x}" y="{top}" width="{w + .5}" height="{H - top}" fill="{far}"/>'
    for x, w, top, dome in ((14, 60, 80, 0), (92, 44, 70, 1), (150, 72, 84, 0), (236, 52, 74, 1), (300, 66, 86, 0), (386, 50, 72, 0)):
        if dome:   # a plain whitewashed house dome, as on the old courtyard houses
            body += f'<path d="M{x + 7} {top}a{w / 2 - 7} {w / 2 - 9} 0 0 1 {w - 14} 0Z" fill="{mid}"/>'
        body += f'<rect x="{x}" y="{top}" width="{w}" height="{H - top}" fill="{mid}"/>'
        n = max(2, w // 22)
        for i in range(n):
            body += arch(round(x + (i + .5) * w / n - 4, 1), top + 22, 8, 14, win)
    # the windmill of Mishkenos Shaananim
    body += ('<path d="M443 100L448 52H470L475 100Z" fill="#fffaf0" stroke="#cc9f63" stroke-width="1.5"/><path d="M446 52a13 12 0 0 1 26 0Z" fill="#a8743f"/>'
             '<g stroke="#8a6338" stroke-width="2.4" stroke-linecap="round"><path d="M459 47L440 24M459 47L478 24M459 47L440 70M459 47L478 70"/></g>'
             '<circle cx="459" cy="47" r="2.8" fill="#8a6338"/><path d="M455 100v-9a4 4 0 0 1 8 0v9Z" fill="#8a6338"/>')
    # the old wall along the front
    for x in range(0, W, 20):
        body += f'<path d="M{x} 104v-7h12v7h8v16H{x}Z" fill="{near}"/>'
    body += "".join(f'<path d="M{x} 112h9M{x + 14} 117h7" stroke="#b98a50" stroke-width="1.4"/>' for x in range(6, W - 20, 40))
    body += arch(222, 120, 18, 20, win)
    for x, y, r in ((82, 104, 6.5), (142, 104, 5.5), (292, 104, 7), (374, 104, 6)):
        body += f'<ellipse cx="{x}" cy="{y - 21}" rx="{r}" ry="22" fill="{tree if x % 4 else tree2}"/>'
    return svg(body, "#fbe8cb")


def candles():
    silver, shade, wax, flame, glow = "#d5dbe8", "#aab4c9", "#f7f1e3", "#ffc65c", "#ffe9b8"
    def stick(px, top=0):
        return (f'<g transform="translate({px} {top})"><circle cy="24" r="17" fill="{glow}" opacity=".16"/><circle cy="24" r="10" fill="{glow}" opacity=".2"/>'
                f'<path d="M0 13C5 20 5.5 24 5.5 26a5.5 5.5 0 0 1-11 0C-5.5 24-5 20 0 13Z" fill="{flame}"/><path d="M0 20c2.6 4 2.6 5.5 2.6 7a2.6 2.6 0 0 1-5.2 0C-2.6 25.5-2.6 24 0 20Z" fill="#fff6dc"/>'
                f'<rect x="-4" y="34" width="8" height="24" fill="{wax}"/><path d="M-9 58H9L6 66H-6Z" fill="{silver}"/>'
                f'<rect x="-2.5" y="66" width="5" height="8" fill="{shade}"/><ellipse cy="77" rx="8" ry="5" fill="{silver}"/>'
                f'<rect x="-2.5" y="81" width="5" height="12" fill="{shade}"/><ellipse cy="95" rx="6" ry="3.5" fill="{silver}"/>'
                f'<path d="M-15 112C-13 102-6 99 0 98C6 99 13 102 15 112Z" fill="{silver}"/><path d="M-15 112H15v3H-15Z" fill="{shade}"/></g>')
    def cup(px):
        return (f'<g transform="translate({px} 0)"><path d="M-15 66H15C15 84 9 91 0 92C-9 91-15 84-15 66Z" fill="{silver}"/><ellipse cy="66" rx="15" ry="3.6" fill="#7b2740"/>'
                f'<path d="M-13 75c8 5 18 5 26 0" fill="none" stroke="{shade}" stroke-width="2"/><rect x="-2" y="91" width="4" height="14" fill="{shade}"/>'
                f'<path d="M-12 115C-11 107-5 105 0 104C5 105 11 107 12 115Z" fill="{silver}"/></g>')
    body = f'<rect y="112" width="{W}" height="8" fill="#f1ecdf"/>'
    for x in (72, 112, 312, 352):
        body += stick(x)
    body += cup(212) + wrap(cup, 452, 16)
    for x, y, r in ((24, 30, 1.6), (150, 22, 1.3), (176, 48, 1.8), (232, 28, 1.5), (268, 44, 1.3), (392, 26, 1.7), (420, 50, 1.3), (460, 18, 1.4)):
        body += f'<circle cx="{x}" cy="{y}" r="{r}" fill="{glow}"/>'
    return svg(body, "#27365c")


def tiles():
    blue, sky, gold, white = "#2f5f9e", "#8fb7de", "#e2ae4a", "#f7fafd"
    s, body = 60, ""
    for col in range(W // s):
        for row in range(H // s):
            x, y = col * s, row * s
            cx, cy = x + s / 2, y + s / 2
            body += f'<rect x="{x}" y="{y}" width="{s}" height="{s}" fill="{white if (col + row) % 2 else "#e8f1fa"}"/>'
            if (col + row) % 2:   # four petals and a round middle
                for a in (0, 90, 180, 270):
                    body += leaf(cx, cy, 27, 8.5, a + 45, blue)
                    body += leaf(cx, cy, 19, 4.6, a, sky)
                body += f'<circle cx="{cx}" cy="{cy}" r="6" fill="{gold}"/><circle cx="{cx}" cy="{cy}" r="2.4" fill="{blue}"/>'
            else:                 # a ring with corner arcs that meet the next tile's
                body += (f'<circle cx="{cx}" cy="{cy}" r="17" fill="none" stroke="{blue}" stroke-width="4"/><circle cx="{cx}" cy="{cy}" r="9.5" fill="{sky}"/>'
                         f'<circle cx="{cx}" cy="{cy}" r="3.6" fill="{gold}"/>')
                for px, py, sweep in ((x, y, f"M{x + 14} {y}A14 14 0 0 1 {x} {y + 14}"), (x + s, y, f"M{x + s - 14} {y}A14 14 0 0 0 {x + s} {y + 14}"),
                                      (x, y + s, f"M{x} {y + s - 14}A14 14 0 0 1 {x + 14} {y + s}"), (x + s, y + s, f"M{x + s} {y + s - 14}A14 14 0 0 0 {x + s - 14} {y + s}")):
                    body += f'<path d="{sweep}" fill="none" stroke="{blue}" stroke-width="3"/>'
    for i in range(W // s + 1):
        body += f'<path d="M{i * s} 0V{H}" stroke="#d3e2f1" stroke-width="1.5"/>'
    body += f'<path d="M0 {s}H{W}" stroke="#d3e2f1" stroke-width="1.5"/>'
    return svg(body, white)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, draw in (("rimonim", rimonim), ("olive", olive), ("yerushalayim", yerushalayim), ("candles", candles), ("tiles", tiles)):
        (OUT / f"{name}.svg").write_bytes(draw().encode("utf-8"))
        print(name, (OUT / f"{name}.svg").stat().st_size, "bytes")
