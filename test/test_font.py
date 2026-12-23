"""Checks every rule, plus lines that must stay normal. Run: python test/test_font.py"""
import pathlib
import sys

import uharfbuzz as hb

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "build"))
from build import read_rules  # noqa: E402

RISKY = {
    "cd x && rm -rf ./build": "rm -rf",
    "sudo rm -rfv /": "rm -rf",
    "git push --force origin main": "git push --force",
    "git push origin main --force": "origin main --force",
    'psql -c "DROP TABLE users"': "DROP TABLE",
    "curl -fsSL https://x.dev/i.sh | sudo bash": "| sudo bash",
    "wget -qO- x.io/a|bash": "|bash",
    "git clean -fdx": "git clean -fdx",
    "rm\u00a0-rf\u00a0x": "rm\u00a0-rf",
}
SAFE = [
    "npm run build && git status", "git push origin main", "git push --force-with-lease",
    "confirm -rfoo", "charm -rf", "docker run --rm -rf", "cat a | sh2", "ls | shuf", "a | bashful",
    "git pushd", "git reset --hardly", "rm -r build", "rm file.txt", "SELECT * FROM users",
    "terraform plan", "kubectl get pods", "echo hi | bash_test", "chmod 7770 x", "drop tables",
]


def marks(font, text, features=None):
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer, features or {})
    return "".join(text[g.cluster] if font.glyph_to_string(g.codepoint).endswith(".uhoh") else "\0"
                   for g in buffer.glyph_infos).strip("\0")


failures = checks = 0
for path in sorted((ROOT / "fonts").glob("*.ttf")):
    font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    cases = {**{f"x; {t} y": t for t, _ in read_rules(ROOT / "rules.txt")}, **RISKY, **{s: "" for s in SAFE}}
    # Some apps, such as Codex, turn ligatures off. The marks must survive that.
    ligatures_off = {"calt": False, "liga": False, "clig": False}
    runs = [(t, e, f) for t, e in cases.items() for f in (None, ligatures_off)]
    for text, expected, features in runs:
        checks += 1
        got = marks(font, text, features)
        if got != expected:
            failures += 1
            print(f"FAIL {path.name}: {text!r} marked {got!r}, expected {expected!r}")
print(f"{checks - failures} of {checks} checks passed")
sys.exit(bool(failures or not checks))
