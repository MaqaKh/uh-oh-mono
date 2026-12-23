#!/usr/bin/env python3
"""Writes themes/uh-oh.tmTheme for the Codex CLI: normal colours, except that shell
commands use one plain colour, so the font can see "rm -rf" as one piece."""
import pathlib
import plistlib

PLAIN = "#D4D4D4"
COLOURS = {
    "comment, punctuation.definition.comment": "#7F848E",
    "string, punctuation.definition.string": "#98C379",
    "constant, constant.numeric, constant.language, constant.character.escape": "#D19A66",
    "keyword, storage, storage.type, storage.modifier": "#C678DD",
    "entity.name.function, support.function, variable.function": "#61AFEF",
    "entity.name.type, entity.name.class, support.type, support.class": "#E5C07B",
    "entity.name.tag, variable.parameter, variable.other.member": "#E06C75",
    "entity.other.attribute-name": "#D19A66",
    "keyword.operator, punctuation": "#ABB2BF",
    "markup.inserted": "#98C379",
    "markup.deleted": "#E06C75",
    "markup.heading": "#61AFEF",
}
scopes = [scope.strip() for group in COLOURS for scope in group.split(",")]
rules = [{"settings": {"foreground": PLAIN, "background": "#1E1E1E"}}]
rules += [{"scope": scope, "settings": {"foreground": colour}} for scope, colour in COLOURS.items()]
rules.append({"name": "Shell commands stay one colour",
              "scope": ", ".join(["source.shell", "source.shell variable", "source.shell meta"] + [f"source.shell {s}" for s in scopes]),
              "settings": {"foreground": PLAIN, "fontStyle": ""}})
target = pathlib.Path(__file__).resolve().parent.parent / "themes" / "uh-oh.tmTheme"
target.write_bytes(plistlib.dumps({"name": "Uh-Oh", "settings": rules}, sort_keys=False))
print(target)
