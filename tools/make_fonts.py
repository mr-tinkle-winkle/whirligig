"""Cuts the fixed weights the themes use out of the variable fonts.  Qt doesn't pick a variable font's weight reliably.

    pip install fonttools;  python tools/make_fonts.py <folder with the [wght].ttf files from github.com/google/fonts>
"""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

OUT = Path(__file__).resolve().parent.parent / "whirligig" / "fonts"
# "Playfair Display" is a Reserved Font Name: the licence says a changed copy needs another name.
RENAME = {"PlayfairDisplay": ("MaisonDisplay", "Maison Display")}
NAMES = {400: "Regular", 500: "Medium", 600: "SemiBold", 700: "Bold", 800: "ExtraBold"}
WANT = {"Grandstander": (500, 800), "Jost": (400, 500, 600), "Nunito": (600, 800), "PixelifySans": (400, 600), "PlayfairDisplay": (500, 800)}

for name, weights in WANT.items():
    src = next(Path(sys.argv[1]).glob(name + "*.ttf"))
    for w in weights:
        f = TTFont(src)
        family = f["name"].getBestFamilyName()
        file, family = RENAME.get(name, (name, family))
        f = instantiateVariableFont(f, {"wght": w})
        style = NAMES[w]
        n = f["name"]
        for i in (1, 2, 3, 4, 6, 16, 17, 21, 22, 25):
            n.removeNames(nameID=i)
        plain = w in (400, 700)
        for i, s in {1: family if plain else f"{family} {style}", 2: style if plain else "Regular", 3: f"{family}-{style}", 4: f"{family} {style}",
                     6: f"{file}-{style}", 16: family, 17: style}.items():
            n.setName(s, i, 3, 1, 0x409)
        f["OS/2"].usWeightClass = w
        f["OS/2"].fsSelection = (f["OS/2"].fsSelection & ~0x61) | (0x20 if w == 700 else 0x40)
        f["head"].macStyle = 1 if w == 700 else 0
        f.save(OUT / f"{file}-{style}.ttf")
        print(name, style)
