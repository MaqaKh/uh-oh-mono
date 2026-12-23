#!/usr/bin/env python3
"""Add the red marks to a monospaced TrueType font.

    python build/build.py Input.ttf Output.ttf --name "Uh-Oh Mono" --style Regular
"""
import argparse
import pathlib

from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
RED, WHITE = (0.80, 0.16, 0.18, 1), (1, 1, 1, 1)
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


def is_word(char):
    return char.isalnum() or char in "_-"


def feature_code(rules, cmap, red):
    glyph = lambda char: cmap[ord(char)]
    ascii_chars = [chr(c) for c in range(0x20, 0x7F)]
    out = ["@WORD = [%s];" % " ".join(glyph(c) for c in ascii_chars if is_word(c))]
    out.append("lookup RED { %s } RED;" % " ".join(f"sub {a} by {b};" for a, b in red.items()))
    # One lookup per command. The ligature reader in VS Code's terminal (xterm.js)
    # silently skips other layouts, so keep this shape.
    for i, (text, open_end) in enumerate(rules):
        plain = " ".join(glyph(c) + "'" for c in text)
        parts = []
        if is_word(text[0]):
            parts.append(f"ignore sub @WORD {plain};")
        if is_word(text[-1]) and not open_end:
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


def build(source, target, family, style):
    font = TTFont(source)
    if "glyf" not in font:
        raise SystemExit("Only TrueType fonts (.ttf with outlines) are supported.")
    cmap, glyphs = font.getBestCmap(), font.getGlyphSet()
    glyf, metrics, order = font["glyf"], font["hmtx"].metrics, list(font.getGlyphOrder())
    for tag in ("GPOS", "GDEF"):  # read these before the glyph list grows
        if tag in font:
            font[tag].ensureDecompiled()
    top, bottom, width = font["hhea"].ascent, font["hhea"].descent, metrics[cmap[0x20]][0]
    edge = round(width * 0.02)  # a little overlap, so no gaps show between boxes

    def add(name, draw):
        pen = TTGlyphPen(None)
        draw(pen)
        glyf[name] = pen.glyph()
        glyf[name].recalcBounds(glyf)
        metrics[name] = (width, getattr(glyf[name], "xMin", 0))
        order.append(name)

    def box(pen):  # wound against the letters, so they show as holes without colour support
        pen.moveTo((-edge, bottom))
        pen.lineTo((width + edge, bottom))
        pen.lineTo((width + edge, top))
        pen.lineTo((-edge, top))
        pen.closePath()

    add("uhoh.box", box)
    red, layers = {}, {}
    for code in range(0x20, 0x7F):
        name = cmap[code]
        if metrics[name][0] != width:
            raise SystemExit("This font is not monospaced.")
        letter = DecomposingRecordingPen(glyphs)
        glyphs[name].draw(letter)
        add(name + ".uhoh", lambda pen: (box(pen), letter.replay(pen)))
        add(name + ".fg", letter.replay)
        red[name] = name + ".uhoh"
        layers[red[name]] = [("uhoh.box", 0), (name + ".fg", 1)]

    # VS Code draws its editor with non-breaking spaces. Make both spaces one glyph.
    for table in font["cmap"].tables:
        if table.isUnicode():
            table.cmap[0xA0] = cmap[0x20]

    order = list(dict.fromkeys(order))
    font.setGlyphOrder(order)
    glyf.glyphOrder = order
    font["maxp"].numGlyphs = len(order)
    for tag in ("GSUB", "DSIG", "hdmx", "VDMX", "LTSH"):
        if tag in font:
            del font[tag]
    addOpenTypeFeaturesFromString(font, feature_code(read_rules(ROOT / "rules.txt"), cmap, red), tables=["GSUB"])
    font["COLR"] = buildCOLR(layers)
    font["CPAL"] = buildCPAL([[RED, WHITE]])
    rename(font, family, style)
    font.save(target)
    print(f"{target}: {len(order)} glyphs")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("source")
    parser.add_argument("target")
    parser.add_argument("--name", default="Uh-Oh Mono", help="font family name (check your font's licence for naming rules)")
    parser.add_argument("--style", default="Regular", choices=sorted(STYLES))
    args = parser.parse_args()
    build(args.source, args.target, args.name, args.style)
