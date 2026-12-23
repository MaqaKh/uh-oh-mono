# Uh-Oh Mono

**A coding font that turns dangerous commands red, so you notice before you press Yes.**

![The same agent prompts side by side. In a normal font they all look alike. In Uh-Oh Mono, rm -rf, git push --force and curl piped to sudo bash are red](docs/demo.gif)

AI agents ask you to approve commands all day. After the fiftieth "Do you want to proceed?", they all look the same. Uh-Oh Mono makes the bad ones look different.

There is no extension and nothing running in the background. The red is part of the font.

This is a real Claude Code prompt in VS Code:

![Claude Code asking to run rm -rf, with the command in red](docs/prompt.png)

And some of the commands it knows:

![A list of commands: the dangerous ones are red, the safe ones are not](docs/commands.png)

## Install

You need [Node.js](https://nodejs.org) 20 or newer. So far it has only been used on a Mac. Windows and Linux are supported by the installer, but not tested in real editors yet.

```sh
npx github:MaqaKh/uh-oh-mono install
```

Then quit and reopen your editor. To see what would change first, add `--dry-run`.

To remove the font and put your settings back:

```sh
npx github:MaqaKh/uh-oh-mono uninstall
```

The installer sets these in VS Code, Cursor, Windsurf and VSCodium:

| Setting | Value | Why |
|---|---|---|
| `editor.fontFamily` | Uh-Oh Mono first, then your own | |
| `terminal.integrated.fontFamily` | Uh-Oh Mono first, then your own | |
| `terminal.integrated.gpuAcceleration` | `off` | With it on, the terminal draws one word at a time and never sees `rm -rf` whole |

Turning GPU drawing off makes the terminal work harder. On an M3 Pro Mac, VS Code stayed at 120 frames a second in every test, but:

| Test | GPU drawing on | Off, with Uh-Oh Mono |
|---|---|---|
| Print 9.3 MB of coloured text | 0.9 s | 1.3 s |
| Redraw the whole screen 30 times a second | 6% busy | 34% busy |
| 200 log lines a second | 4% busy | 17% busy |

"Busy" is VS Code's main thread. Slower computers may notice the difference. Use `--no-terminal` to skip the terminal settings, `--no-editor` to skip the editor ones, or `--font-only` to change no settings.

For other apps, install the font and pick **Uh-Oh Mono** yourself:

- **Mac Terminal:** Settings > Profiles > Font
- **Codex app:** Settings > Appearance > Code font

### Codex CLI

Codex gives each part of a command its own colour, which hides it from the font. The installer adds a theme that keeps shell commands one colour and leaves other code coloured. To switch it on, type `/theme` in Codex and pick **uh-oh**. It is made for dark terminals.

## Make your own

Your own words, your own font: **[maqakh.github.io/uh-oh-mono/make](https://maqakh.github.io/uh-oh-mono/make/)**

![A web page where the words never, prod and password are red everywhere they appear](docs/make.png)

Type any words, pick a colour and download the font. It finds them in any letter case, as whole words only: "prod" is marked, "product" is not. Use Inter, JetBrains Mono or your own `.ttf` file. Your words and fonts stay in your browser.

So far, these fonts show their marks in Safari, Chromium, TextEdit and Pages on a Mac. Microsoft Word has not been tested yet.

Or make one from the command line:

```sh
pip install -r build/requirements.txt
python build/build.py make/fonts/Inter-Regular.ttf MyWords.ttf --name "My Words" --words "prod, api key, token*" --color "#ffd60a"
```

## Where it works

| App | Status |
|---|---|
| VS Code editor and terminal (macOS) | Works |
| Claude Code in the VS Code terminal (macOS) | Works |
| Mac Terminal | Works |
| Codex app: terminal and message box (macOS) | Works |
| Cursor editor and terminal (macOS) | Works |
| Codex CLI approval prompt (macOS) | Works with our [Codex theme](#codex-cli) |
| Gemini CLI, IntelliJ, iTerm2, Ghostty, Kitty | Not tested yet |
| Windows and Linux | Not tested yet |

The marks stay on even in apps that turn ligatures off. An app does need to support colour fonts and draw whole lines, not single words or letters. Without colour support, the command should appear as a solid block instead of red.

## What it can't do

**This is a highlighter, not a guard.** It does not block anything, and a command that isn't red is not proven safe.

- It only knows the exact text in [`rules.txt`](rules.txt). `rm -r -v -f` or a command hidden in a script will not turn red.
- In a terminal, it misses commands whose words have different colours, such as a green `rm` and a yellow `-rf`. The Codex CLI does this too, unless you use our theme.
- It can't help when nobody is looking, for example when the agent runs without asking.
- It sometimes marks harmless text, such as a tutorial that mentions `rm -rf`.

## Add a command

Add a line to [`rules.txt`](rules.txt) and rebuild:

```sh
pip install -r build/requirements.txt
sh build/build-all.sh path/to/JetBrainsMono-2.304/fonts/ttf
python test/test_font.py
python test/test_words.py
npm install && npm test
```

You can also add the red marks for these commands to your own `.ttf` font, if its licence allows changes:

```sh
python build/build.py MyFont.ttf MyFont-UhOh.ttf --name "My Uh-Oh Font"
```

Your font's own ligatures are replaced by the red marks.

## Licence

The fonts are based on [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) and use the [SIL Open Font License 1.1](fonts/OFL.txt). The font maker also uses [Inter](https://github.com/rsms/inter), under the [same licence](make/fonts/Inter-OFL.txt). The code is [MIT](LICENSE). This project is not connected to JetBrains or Inter.
