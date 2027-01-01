#!/usr/bin/env python3
"""Draws logo, card icons and hero pictures.
   python3 make_assets.py FAMILY_LOGO.svg PHOSPHOR_DIR MONTERRA_REPO   (needs rsvg-convert, Pillow)"""
import io, os, re, subprocess, sys
from PIL import Image
LOGO, PH, REPO = sys.argv[1:4]
OUT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def glyph(name, style="fill"):
    s = open(f"{PH}/assets/{style}/{name}-{style}.svg" if style != "regular" else f"{PH}/assets/regular/{name}.svg").read()
    return re.search(r"<svg[^>]*>(.*)</svg>", s, re.S).group(1)


# logo: tile, light, shadows and badge of the family logo; the broom large, the Monterra sign on the badge
s = open(LOGO).read()
start = s.index('<g transform="translate(160 160)')
end = s.index("</svg></g>", start) + len("</svg></g>")
sign = s[start:end].split(">", 1)[1].rsplit("</g>", 1)[0]
sign = sign.replace('stroke="#fff" stroke-width="18"', 'stroke="#fff" stroke-width="28"').replace('r="236"', 'r="230"')
sign = sign.replace('<circle cx="256" cy="256" r="204"/>', '<circle cx="256" cy="256" r="200"/>')
sign = sign.replace('fill="#FFFFFF" mask', 'fill="url(#tile)" mask')
broom = f'<g transform="translate(160 160) scale(2.75)" fill="#FFFFFF" filter="url(#sh2)">{glyph("broom")}</g>'
s = s[:start] + broom + s[end:]
i = s.rindex("<g transform=")
s = s[:i] + f'<g transform="translate(676 676) scale(0.4297)">{sign}</g>\n</svg>\n'
open(f"{OUT}/icons/monterra-cleaner.svg", "w").write(s)

SQ = "M32 5 C50.5 5 59 6.8 59 32 C59 57.2 50.5 59 32 59 C13.5 59 5 57.2 5 32 C5 6.8 13.5 5 32 5 Z"
C = {"blue": ("#5AB4FF", "#0A84FF"), "grey": ("#B4B4BA", "#85858C"), "red": ("#FF7B72", "#FF453A"),
     "green": ("#6FE08A", "#28C04E"), "orange": ("#FFC05A", "#FF9500"), "purple": ("#D79BFF", "#B45AF0"),
     "teal": ("#7FE3E0", "#2BB3C0"), "pink": ("#FF8FA8", "#FF375F"), "brown": ("#CDB08C", "#A27F56")}
for name, (g, c) in {
        "overview": ("house", "blue"), "monterra": ("broom", "blue"), "apps": ("package", "orange"),
        "flatpak": ("cube", "teal"), "cache": ("lightning", "green"), "system": ("gear-six", "grey"), "theme": ("paint-brush-broad", "purple"),
        "files": ("folder", "blue"), "disc": ("disc", "teal"), "audio": ("cassette-tape", "orange"), "video": ("monitor-play", "purple"), "seasons": ("leaf", "green"), "widget": ("squares-four", "pink"),
        "extension": ("puzzle-piece", "green"), "personal": ("note-pencil", "orange"), "trash": ("trash", "red"),
        "browser": ("globe", "blue"), "image": ("image", "teal"), "log": ("list-bullets", "grey"),
        "starter": ("app-window", "purple"), "done": ("check", "green"), "warning": ("warning", "orange"),
        "kernel": ("cpu", "brown"), "package": ("package", "brown"), "clock": ("clock", "grey"),
        "shield": ("shield-check", "green"), "config": ("sliders-horizontal", "purple")}.items():
    a, b = C[c]
    open(f"{OUT}/assets/card-{name}.svg", "w").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64"><defs>'
        f'<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient></defs>'
        f'<path d="{SQ}" fill="url(#g)"/><g transform="translate(17 17) scale(0.1171875)" fill="#fff">{glyph(g, "bold" if g == "check" else "fill")}</g></svg>\n')
for name, g in {"refresh": "arrow-clockwise", "menu": "list", "down": "caret-down", "right": "caret-right"}.items():
    open(f"{OUT}/icons/monterra-cleaner-{name}-symbolic.svg", "w").write(
        f'<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 256 256" fill="#2e3436">{glyph(g, "bold")}</svg>\n')

png = subprocess.run(["rsvg-convert", "-w", "250", f"{OUT}/icons/monterra-cleaner.svg"], capture_output=True, check=True).stdout
logo = Image.open(io.BytesIO(png)).convert("RGBA")
for v, w in (("light", "Sky-Light"), ("dark", "Blossom-Dark")):
    im = Image.open(f"{REPO}/wallpapers/Monterra-{w}.jpg").convert("RGB")
    im = im.resize((1440, round(im.height * 1440 / im.width)), Image.LANCZOS)
    top = (im.height - 400) // 2
    im = im.crop((0, top, 1440, top + 400)).convert("RGBA")
    im.alpha_composite(logo, (595, 75))
    im.convert("RGB").save(f"{OUT}/assets/hero-{v}.jpg", quality=90)
