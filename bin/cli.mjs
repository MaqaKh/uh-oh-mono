#!/usr/bin/env node
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { execFileSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { applyEdits, modify, parse } from 'jsonc-parser';

const HOME = os.homedir();
const FONT_SOURCE = fileURLToPath(new URL('../fonts/', import.meta.url));
const THEME_SOURCE = fileURLToPath(new URL('../themes/uh-oh.tmTheme', import.meta.url));
const STATE_DIR = path.join(HOME, '.uh-oh-mono');
const STATE_FILE = path.join(STATE_DIR, 'state.json');
const FAMILY = "'Uh-Oh Mono'";
const EDITORS = { Code: 'VS Code', 'Code - Insiders': 'VS Code Insiders', Cursor: 'Cursor', Windsurf: 'Windsurf', VSCodium: 'VSCodium' };
const REGISTRY = 'HKCU\\Software\\Microsoft\\Windows NT\\CurrentVersion\\Fonts';

const HELP = `uh-oh-mono: a coding font that turns dangerous commands red

  uh-oh-mono install      install the font and switch your editors to it
  uh-oh-mono uninstall    remove the font and put your settings back
  uh-oh-mono status       show what is installed

Options for install:
  --font-only      install the font, change no settings
  --no-terminal    leave the built-in terminal alone
  --no-editor      leave the editor alone, change only the terminal
  --dry-run        show what would change, change nothing`;

const configRoot = () => ({
  darwin: path.join(HOME, 'Library', 'Application Support'),
  win32: process.env.APPDATA ?? path.join(HOME, 'AppData', 'Roaming'),
}[process.platform] ?? process.env.XDG_CONFIG_HOME ?? path.join(HOME, '.config'));

const fontDir = () => ({
  darwin: path.join(HOME, 'Library', 'Fonts'),
  win32: path.join(process.env.LOCALAPPDATA ?? path.join(HOME, 'AppData', 'Local'), 'Microsoft', 'Windows', 'Fonts'),
}[process.platform] ?? path.join(process.env.XDG_DATA_HOME ?? path.join(HOME, '.local', 'share'), 'fonts'));

const codexHome = () => process.env.CODEX_HOME ?? path.join(HOME, '.codex');
const codexTheme = () => path.join(codexHome(), 'themes', 'uh-oh.tmTheme');
const fontFiles = () => fs.readdirSync(FONT_SOURCE).filter((f) => f.endsWith('.ttf'));
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

function findEditors() {
  return Object.entries(EDITORS)
    .map(([dir, name]) => ({ name, folder: path.join(configRoot(), dir, 'User') }))
    .filter(({ folder }) => fs.existsSync(folder))
    .map(({ name, folder }) => ({ name, file: path.join(folder, 'settings.json') }));
}

function readSettings(file) {
  const text = fs.existsSync(file) ? fs.readFileSync(file, 'utf8') : '';
  if (!text.trim()) return { text, values: {} };
  const errors = [];
  const values = parse(text, errors, { allowTrailingComma: true });
  if (errors.length || typeof values !== 'object' || values === null || Array.isArray(values)) {
    throw new Error('settings.json has a syntax error, so it was left alone');
  }
  return { text, values };
}

function setKey(text, key, value) {
  const indent = /^(\t| +)"/m.exec(text)?.[1] ?? '    ';
  const formattingOptions = { insertSpaces: indent !== '\t', tabSize: indent.length, eol: text.includes('\r\n') ? '\r\n' : '\n' };
  return applyEdits(text, modify(text, [key], value, { formattingOptions }));
}

function readState() {
  if (!fs.existsSync(STATE_FILE)) return { files: {} };
  return JSON.parse(fs.readFileSync(STATE_FILE, 'utf8'));
}

function saveState(state) {
  fs.mkdirSync(STATE_DIR, { recursive: true });
  fs.writeFileSync(STATE_FILE, JSON.stringify(state, null, 2) + '\n');
}

function wantedSettings(values, options) {
  const withFont = (current) => (current?.includes('Uh-Oh Mono') ? current : [FAMILY, current || 'monospace'].join(', '));
  const wanted = {};
  if (options.editor) {
    wanted['editor.fontFamily'] = withFont(values['editor.fontFamily']);
  }
  if (options.terminal) {
    wanted['terminal.integrated.fontFamily'] = withFont(values['terminal.integrated.fontFamily'] || values['editor.fontFamily']);
    // With GPU drawing on, the terminal draws word by word and never sees "rm -rf" whole.
    wanted['terminal.integrated.gpuAcceleration'] = 'off';
  }
  return wanted;
}

function installFonts() {
  const target = fontDir();
  fs.mkdirSync(target, { recursive: true });
  for (const file of fontFiles()) {
    fs.copyFileSync(path.join(FONT_SOURCE, file), path.join(target, file));
    if (process.platform === 'win32') {
      execFileSync('reg', ['add', REGISTRY, '/v', `${file.slice(0, -4)} (TrueType)`, '/t', 'REG_SZ', '/d', path.join(target, file), '/f'], { stdio: 'ignore' });
    }
  }
  refreshFontCache();
}

function removeFonts() {
  for (const file of fontFiles()) {
    fs.rmSync(path.join(fontDir(), file), { force: true });
    if (process.platform === 'win32') {
      try {
        execFileSync('reg', ['delete', REGISTRY, '/v', `${file.slice(0, -4)} (TrueType)`, '/f'], { stdio: 'ignore' });
      } catch { /* it was not registered */ }
    }
  }
  refreshFontCache();
}

function refreshFontCache() {
  if (process.platform !== 'linux') return;
  try {
    execFileSync('fc-cache', ['-f', fontDir()], { stdio: 'ignore' });
  } catch { /* fontconfig is not installed; apps will find the font on restart */ }
}

// The Codex CLI colours each part of a command separately, which hides it from the font.
// This theme keeps shell commands one colour. The user picks it with /theme.
function installCodexTheme() {
  if (!fs.existsSync(codexHome())) return;
  fs.mkdirSync(path.dirname(codexTheme()), { recursive: true });
  fs.copyFileSync(THEME_SOURCE, codexTheme());
  console.log('Codex CLI: theme added. Type /theme in Codex and pick "uh-oh"');
}

function removeCodexTheme() {
  if (!fs.existsSync(codexTheme())) return;
  fs.rmSync(codexTheme());
  console.log('Codex CLI: theme removed. If you were using it, type /theme in Codex and pick another');
}

function changeEditor({ name, file }, options, state) {
  const { text, values } = readSettings(file);
  const wanted = wantedSettings(values, options);
  const keys = Object.keys(wanted).filter((key) => !same(values[key], wanted[key]));
  if (!keys.length) return console.log(`${name}: already set up`);

  console.log(`${name}:`);
  for (const key of keys) console.log(`  ${key}: ${JSON.stringify(values[key]) ?? '(not set)'} -> ${JSON.stringify(wanted[key])}`);
  if (options.dryRun) return;

  const record = (state.files[file] ??= { name, created: !fs.existsSync(file), keys: {} });
  let next = text.trim() ? text : '{}\n';
  for (const key of keys) {
    // Keep the oldest "before" value, so running install twice still undoes cleanly.
    record.keys[key] = { before: record.keys[key]?.before ?? values[key], had: record.keys[key]?.had ?? key in values, after: wanted[key] };
    next = setKey(next, key, wanted[key]);
  }
  saveState(state); // saved first, so an interrupted install can still be undone
  const backup = path.join(STATE_DIR, `${name.replaceAll(' ', '-')}-settings.backup.json`);
  if (text && !fs.existsSync(backup)) fs.writeFileSync(backup, text);
  fs.writeFileSync(file, next);
}

function restoreEditor(file, record) {
  if (!fs.existsSync(file)) return;
  let { text, values } = readSettings(file);
  for (const [key, { had, before, after }] of Object.entries(record.keys)) {
    if (!same(values[key], after)) {
      if (key in values) console.log(`${record.name}: kept ${key}, because you changed it since`);
      continue;
    }
    text = setKey(text, key, had ? before : undefined);
  }
  if (record.created && same(parse(text), {})) fs.rmSync(file);
  else fs.writeFileSync(file, text);
  console.log(`${record.name}: settings restored`);
}

function install(options) {
  const state = readState();
  if (options.dryRun) console.log(`Would copy ${fontFiles().length} fonts to ${fontDir()}`);
  else {
    installFonts();
    console.log(`Font installed in ${fontDir()}`);
  }
  if (options.settings) {
    if (!options.dryRun) installCodexTheme();
    else if (fs.existsSync(codexHome())) console.log(`Would add a Codex CLI theme: ${codexTheme()}`);
    const editors = findEditors();
    if (!editors.length) console.log(`No VS Code style editor found. Pick "Uh-Oh Mono" in your app's font settings.`);
    for (const editor of editors) {
      try {
        changeEditor(editor, options, state);
      } catch (error) {
        console.error(`${editor.name}: skipped. ${error.message}`);
        process.exitCode = 1;
      }
    }
  }
  if (!options.dryRun) console.log(`
Quit and reopen your editor to see it.
Other apps: pick "Uh-Oh Mono" in their font settings.
  Mac Terminal: Settings > Profiles > Font
  Codex app: Settings > Appearance > Code font
Undo with: uh-oh-mono uninstall`);
}

function uninstall() {
  const state = readState();
  for (const [file, record] of Object.entries(state.files)) {
    try {
      restoreEditor(file, record);
      delete state.files[file];
    } catch (error) {
      console.error(`${record.name}: not restored. ${error.message}. Fix it and run uninstall again.`);
      process.exitCode = 1;
    }
  }
  removeCodexTheme();
  removeFonts();
  if (Object.keys(state.files).length) saveState(state);
  else fs.rmSync(STATE_DIR, { recursive: true, force: true });
  console.log('Font removed.');
}

function status() {
  const installed = fontFiles().filter((file) => fs.existsSync(path.join(fontDir(), file)));
  console.log(`Font: ${installed.length} of ${fontFiles().length} files installed`);
  for (const { name, file } of findEditors()) {
    try {
      const { values } = readSettings(file);
      const editor = values['editor.fontFamily']?.includes('Uh-Oh Mono');
      const terminal = (values['terminal.integrated.fontFamily'] || values['editor.fontFamily'])?.includes('Uh-Oh Mono')
        && values['terminal.integrated.gpuAcceleration'] === 'off';
      console.log(`${name}: editor ${editor ? 'on' : 'off'}, terminal ${terminal ? 'on' : 'off'}`);
    } catch (error) {
      console.log(`${name}: ${error.message}`);
    }
  }
}

const [command, ...flags] = process.argv.slice(2);
const known = ['--font-only', '--no-terminal', '--no-editor', '--dry-run'];
const unknown = flags.filter((flag) => !known.includes(flag));
if (unknown.length || (flags.length && command !== 'install')) {
  console.error(`Unknown option: ${(unknown.length ? unknown : flags).join(' ')}\n\n${HELP}`);
  process.exitCode = 1;
} else if (command === 'install') {
  install({
    settings: !flags.includes('--font-only'),
    editor: !flags.includes('--no-editor'),
    terminal: !flags.includes('--no-terminal'),
    dryRun: flags.includes('--dry-run'),
  });
} else if (command === 'uninstall') uninstall();
else if (command === 'status') status();
else {
  console.log(HELP);
  if (command && !['help', '--help', '-h'].includes(command)) process.exitCode = 1;
}
