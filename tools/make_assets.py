#!/usr/bin/env python3
"""Draws logo, card icons and hero pictures.
   python3 make_assets.py DISC_PLAYER_LOGO.svg PHOSPHOR_DIR MONTERRA_REPO   (needs rsvg-convert, Pillow)"""
import io, os, re, subprocess, sys
from PIL import Image, ImageFilter
LOGO, PH, REPO = sys.argv[1:4]
OUT = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))


def glyph(name, style="fill"):
    s = open(f"{PH}/assets/{style}/{name}-{style}.svg" if style != "regular" else f"{PH}/assets/regular/{name}.svg").read()
    return re.search(r"<svg[^>]*>(.*)</svg>", s, re.S).group(1)


# logo: the family logo, a broom on the badge
s = open(LOGO).read()
i = s.rindex('<g transform="translate(661')
s = s[:i] + f'<g transform="translate(671 667) scale(0.8984375)" fill="url(#tile)">{glyph("broom")}</g>\n</svg>\n'
open(f"{OUT}/icons/monterra-cleaner.svg", "w").write(s)

SQ = "M32 5 C50.5 5 59 6.8 59 32 C59 57.2 50.5 59 32 59 C13.5 59 5 57.2 5 32 C5 6.8 13.5 5 32 5 Z"
C = {"blue": ("#5AB4FF", "#0A84FF"), "grey": ("#B4B4BA", "#85858C"), "red": ("#FF7B72", "#FF453A"),
     "green": ("#6FE08A", "#28C04E"), "orange": ("#FFC05A", "#FF9500"), "purple": ("#D79BFF", "#B45AF0"),
     "teal": ("#7FE3E0", "#2BB3C0"), "pink": ("#FF8FA8", "#FF375F"), "brown": ("#CDB08C", "#A27F56")}
for name, (g, c) in {
        "overview": ("house", "blue"), "monterra": ("broom", "blue"), "apps": ("package", "orange"),
        "flatpak": ("cube", "teal"), "cache": ("lightning", "green"), "system": ("gear-six", "grey"), "theme": ("paint-brush-broad", "purple"),
        "files": ("folder", "blue"), "disc": ("disc", "teal"), "widget": ("squares-four", "pink"),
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
