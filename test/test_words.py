"""Checks fonts made from people's own words. Run: python test/test_words.py"""
import pathlib
import sys
import tempfile

import uharfbuzz as hb

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
from build import RED, build, parse_words, text_on  # noqa: E402

WORDS = "prod, customer data\napi key, token*, İstanbul, şəhər, C++, really really,, PROD"
CASES = {  # text: the letters that should be marked
    "deploy to prod now": "prod", "Prod. PROD, prod!": "ProdPRODprod", "prod_db prod-eu": "prodprod",
    "product reprod prod2 2prod": "", "our Customer Data here": "Customer Data", "customer database": "",
    "customer\u00a0data": "customer\u00a0data", "tokens Tokenize a_token": "tokenTokentoken", "atoken": "",
    "istanbul ISTANBUL İSTANBUL": "istanbulISTANBULİSTANBUL", "Şəhər ŞƏHƏR şəhərə": "ŞəhərŞƏHƏR",
    "C++ and c++": "C++c++", "really really good": "really really", "plain text": "",
}
OFF = {"calt": False, "liga": False, "clig": False}


def marked(font, plain_count, text, features):
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, features)
    assert len(buffer.glyph_infos) == len(text), "letters and shapes must stay one to one"
    return "".join(text[g.cluster] for g in buffer.glyph_infos if g.codepoint >= plain_count)


failures = checks = 0


def check(name, got, expected):
    global failures, checks
    checks += 1
    if got != expected:
        failures += 1
        print(f"FAIL {name}: got {got!r}, expected {expected!r}")


with tempfile.TemporaryDirectory() as folder:
    for source in sorted((ROOT / "make/fonts").glob("*.ttf")):
        target = f"{folder}/{source.name}"
        build(source, target, "My Words", words=WORDS)
        plain = hb.Face(hb.Blob.from_file_path(str(source))).glyph_count
        font = hb.Font(hb.Face(hb.Blob.from_file_path(target)))
        for text, expected in CASES.items():
            for features in ({}, OFF):
                check(f"{source.name} {text!r}", marked(font, plain, text, features), expected)

    source = ROOT / "make/fonts/Inter-Regular.ttf"
    for words, message in {" ,\n* ": "Add at least one word.", "日本": "This font has no letter for: 日 本"}.items():
        try:
            build(source, f"{folder}/x.ttf", "My Words", words=words)
            check(words, "no error", message)
        except ValueError as error:
            check(words, str(error), message)

check("same word twice", parse_words("Prod, prod*, prod"), [("prod", True)])
check("text on red", text_on(RED), (1, 1, 1, 1))
check("text on yellow", text_on((1, 0.84, 0.04, 1)), (0, 0, 0, 1))
print(f"{checks - failures} of {checks} checks passed")
sys.exit(bool(failures))
