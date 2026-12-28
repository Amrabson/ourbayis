"""Generate the site icons from the house-and-heart mark of the header (a white house on a black tile, solid here
so that it reads at 16px): static/favicon.svg, static/favicon.ico (16/32/48), static/apple-touch-icon.png
(180x180) and the home-screen icons of static/manifest.webmanifest. Dev-time only (needs Pillow); the app just
serves the files.

    python tools/make_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

STATIC = Path(__file__).resolve().parent.parent / "static"
INK, WHITE = "#141414", "#ffffff"   # --ink of style.css
HEART = ((-2.8, -2.2, -5, -4, -5, -6.2), (0, -1.6, 1.2, -2.8, 2.7, -2.8), (1, 0, 1.8, .5, 2.3, 1.3),   # curves from (16, 25)
         (.5, -.8, 1.3, -1.3, 2.3, -1.3), (1.5, 0, 2.7, 1.2, 2.7, 2.8), (0, 2.2, -2.2, 4, -5, 6.2))

SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" rx="7" fill="{INK}"/>
<g transform="translate(4 3.6) scale(.75)">
<path d="M16 3 3 14h3v14h20V14h3L16 3z" fill="{WHITE}"/>
<path d="M16 25{"".join("c" + " ".join("%g" % n for n in c) for c in HEART)}z" fill="{INK}"/>
</g>
</svg>
"""


def heart_points(n=24):
    """The heart's outline as points, along its curves."""
    x, y, out = 16, 25, []
    for x1, y1, x2, y2, x3, y3 in HEART:
        for t in (i / n for i in range(n)):
            a, b, c = 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2, t ** 3
            out.append((x + a * x1 + b * x2 + c * x3, y + a * y1 + b * y2 + c * y3))
        x, y = x + x3, y + y3
    return out


def draw_mark(size, radius=0.0, inset=0.16):
    """The mark at `size` px on its tile, 4x supersampled for clean edges. `radius` = rounded corners, as a part of the size."""
    ss = size * 4
    img = Image.new("RGBA", (ss, ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, ss - 1, ss - 1], radius=ss * radius, fill=INK)
    scale = ss * (1 - 2 * inset) / 32
    off = ss * inset

    def p(x, y):
        return (off + x * scale, off + y * scale)

    d.polygon([p(16, 3), p(3, 14), p(6, 14), p(6, 28), p(26, 28), p(26, 14), p(29, 14)], fill=WHITE)
    d.polygon([p(x, y) for x, y in heart_points()], fill=INK)
    return img.resize((size, size), Image.LANCZOS)


def main():
    (STATIC / "favicon.svg").write_text(SVG, encoding="utf-8", newline="\n")
    draw_mark(48, radius=.22, inset=.12).save(STATIC / "favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
    # phones round the corners themselves and ignore transparency, so a full tile
    for name, px in (("apple-touch-icon", 180), ("icon-192", 192), ("icon-512", 512)):
        draw_mark(px).convert("RGB").save(STATIC / f"{name}.png", optimize=True)
    print("wrote favicon.svg, favicon.ico, apple-touch-icon.png, icon-192.png, icon-512.png")


if __name__ == "__main__":
    main()
