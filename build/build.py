#!/usr/bin/env python3
"""Add coloured marks for chosen words to a TrueType font.

    python build/build.py Input.ttf Output.ttf --name "Uh-Oh Mono" --style Regular
    python build/build.py Input.ttf Output.ttf --name "My Words" --words "prod, api key, token*" --color "#ffd60a"

The web page in make/ runs this same file in the browser.
"""
import argparse
import pathlib
import re
import unicodedata

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

ROOT = pathlib.Path(__file__).resolve().parent.parent
RED, WHITE, BLACK = (0.80, 0.16, 0.18, 1), (1, 1, 1, 1), (0, 0, 0, 1)
STYLES = {"Regular", "Bold", "Italic", "Bold Italic"}


def read_rules(path):
    rules = []
    for line in path.read_text(encoding="ascii").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            rules.append((line.rstrip("*"), line.endswith("*")))
    texts = [text for text, _ in rules]
    if len(set(texts)) != len(texts):
        raise SystemExit("duplicate rule in " + str(path))
    return sorted(rules, key=lambda rule: len(rule[0]), reverse=True)


def parse_words(text):
    """One word or phrase per line, or separated by commas. A * at the end also matches longer words."""
    rules = {}
    for item in re.split(r"[,\n]", unicodedata.normalize("NFC", text)):
        item = " ".join(item.split())
        word = item.rstrip("*").rstrip()
        if word:
            key = word.casefold()
            rules[key] = (word, item.endswith("*") or rules.get(key, ("", False))[1])
    return sorted(rules.values(), key=lambda rule: len(rule[0]), reverse=True)


def both_cases(char):
    if char in "iI\u0130":  # Turkish and Azerbaijani have a dotted capital I
        return "iI\u0130"
    if char == "\u0131":
        return "\u0131I"
    return "".join(dict.fromkeys(c for c in (char.lower(), char.upper()) if len(c) == 1)) or char


def hex_color(text):
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", text):
        raise ValueError("Write the colour like #cc2a2e.")
    return tuple(int(text[i:i + 2], 16) / 255 for i in (1, 3, 5)) + (1,)


def text_on(color):
    """Black or white, whichever is easier to read on this colour."""
    r, g, b = (c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in color[:3])
    return WHITE if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.25 else BLACK


def is_word(char):
    return char.isalnum() or char in "_-"


def feature_code(rules, cmap, red, any_case=False):
    if any_case:
        # Only letters and digits count as part of a word here, so "prod" is also found in prod_db.
        word_glyphs = dict.fromkeys(name for code, name in cmap.items() if chr(code).isalnum() and name not in ("space", ".notdef"))
        word_char = str.isalnum
        glyph = lambda char: "[%s]" % " ".join(dict.fromkeys(cmap[ord(c)] for c in both_cases(char) if ord(c) in cmap))
    else:
        word_glyphs = [cmap[c] for c in range(0x20, 0x7F) if is_word(chr(c))]
        word_char = is_word
        glyph = lambda char: cmap[ord(char)]
    out = ["@WORD = [%s];" % " ".join(word_glyphs)]
    out.append("lookup RED { %s } RED;" % " ".join(f"sub {a} by {b};" for a, b in red.items()))
    # One lookup per command. The ligature reader in VS Code's terminal (xterm.js)
    # silently skips other layouts, so keep this shape.
    for i, (text, open_end) in enumerate(rules):
        plain = " ".join(glyph(c) + "'" for c in text)
        parts = []
        if word_char(text[0]):
            parts.append(f"ignore sub @WORD {plain};")
        if word_char(text[-1]) and not open_end:
            parts.append(f"ignore sub {plain} @WORD;")
        if not parts:  # never matches, but keeps this rule in the layout xterm.js can read
            parts.append(f"ignore sub uhoh.box {plain};")
        parts.append("sub %s;" % " ".join(glyph(c) + "' lookup RED" for c in text))
        out.append("lookup R%d {\n%s\n} R%d;" % (i, "\nsubtable;\n".join(parts), i))
    # calt is what the terminal reader looks for. rclt is the "required" version, which
    # keeps working in apps that turn ligatures off.
    for tag in ("calt", "rclt"):
        out.append("feature %s { %s } %s;" % (tag, " ".join(f"lookup R{i};" for i in range(len(rules))), tag))
    return "\n".join(out)


def rename(font, family, style):
    ps_name = family.replace(" ", "") + "-" + style.replace(" ", "")
    names = {1: family, 2: style, 3: ps_name, 4: f"{family} {style}", 6: ps_name}
    table = font["name"]
    table.names = [r for r in table.names if r.nameID in (0, 5, 13, 14)]
    for name_id, value in names.items():
        table.setName(value, name_id, 3, 1, 0x409)
        table.setName(value, name_id, 1, 0, 0)


def build(source, target, family, style="Regular", words=None, color=RED):
    """Without words, marks the commands in rules.txt exactly as written there.
    With words (the text people type on the web page), marks those in any letter case."""
    any_case = words is not None
    rules = parse_words(words) if any_case else read_rules(ROOT / "rules.txt")
    if not rules:
        raise ValueError("Add at least one word.")
    font = TTFont(source)
    if "glyf" not in font:
        raise ValueError("This font has no TrueType outlines. Use a .ttf file.")
    if "fvar" in font:  # a variable font: keep its default weight and width
        font = instancer.instantiateVariableFont(font, {axis.axisTag: None for axis in font["fvar"].axes})
    cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
    glyf, metrics, order = font["glyf"], font["hmtx"].metrics, list(font.getGlyphOrder())
    for tag in ("GPOS", "GDEF"):  # read these before the glyph list grows
        if tag in font:
            font[tag].ensureDecompiled()
    top, bottom = font["hhea"].ascent, font["hhea"].descent
    if any_case:
        needed = dict.fromkeys(c for text, _ in rules for char in text for c in both_cases(char))
        missing = [char for text, _ in rules for char in text if ord(char) not in cmap]
        if missing:
            raise ValueError("This font has no letter for: " + " ".join(dict.fromkeys(missing)))
        codes = [ord(c) for c in needed if ord(c) in cmap]
    else:
        codes = range(0x20, 0x7F)
    mono = len({metrics[cmap[c]][0] for c in range(0x20, 0x7F) if c in cmap}) == 1

    def add(name, width, draw):
        pen = TTGlyphPen(None)
        draw(pen)
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        metrics[name] = (width, getattr(glyf[name], "xMin", 0))
        order.append(name)

    def box(width):  # wound against the letters, so they show as holes without colour support
        # A little overlap, so no gaps show between boxes. In normal fonts it only goes to the
        # right, where the next box is drawn over it, so it never covers a letter.
        left, right = (-round(width * 0.02), round(width * 0.02)) if mono else (0, round(font["head"].unitsPerEm * 0.05))

        def draw(pen):
            pen.moveTo((left, bottom))
            pen.lineTo((width + right, bottom))
            pen.lineTo((width + right, top))
            pen.lineTo((left, top))
            pen.closePath()
        return draw

    red, layers, boxes = {}, {}, {}
    for code in codes:
        name = cmap[code]
        if name in red:
            continue
        width = metrics[name][0]
        if width not in boxes:
            boxes[width] = "uhoh.box%s" % (len(boxes) or "")
            add(boxes[width], width, box(width))
        letter = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(letter)
        add(name + ".uhoh", width, lambda pen: (box(width)(pen), letter.replay(pen)))
        add(name + ".fg", width, letter.replay)
        red[name] = name + ".uhoh"
        layers[red[name]] = [(boxes[width], 0), (name + ".fg", 1)]

    # VS Code draws its editor with non-breaking spaces. Make both spaces one glyph.
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[0xA0] = cmap[0x20]
    cmap[0xA0] = cmap[0x20]

    order = list(dict.fromkeys(order))
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    font["maxp"].numGlyphs = len(order)
    for tag in ("GSUB", "DSIG", "hdmx", "VDMX", "LTSH"):
        if tag in font:
            del font[tag]
    addOpenTypeFeaturesFromString(font, feature_code(rules, cmap, red, any_case), tables=["GSUB"])
    font["COLR"] = buildCOLR(layers)
    font["CPAL"] = buildCPAL([[color, text_on(color)]])
    rename(font, family, style)
    font.save(target)
    print(f"{target}: {len(order)} glyphs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--name", default="Uh-Oh Mono", help="font family name (check your font's licence for naming rules)")
    parser.add_argument("--style", default="Regular", choices=sorted(STYLES))
    parser.add_argument("--words", help="your own words, separated by commas, instead of rules.txt")
    parser.add_argument("--color", default=None, help='colour for the marks, for example "#ffd60a"')
    args = parser.parse_args()
    try:
        build(args.source, args.target, args.name, args.style, args.words, hex_color(args.color) if args.color else RED)
    except ValueError as error:
        raise SystemExit(str(error))
