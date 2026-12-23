import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { parse } from 'jsonc-parser';

const CLI = fileURLToPath(new URL('../bin/cli.mjs', import.meta.url));
const skip = process.platform === 'win32' && 'would write to the real Windows registry';

function sandbox(t, settings) {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'uhoh-'));
  t.after(() => fs.rmSync(home, { recursive: true, force: true }));
  const config = process.platform === 'darwin' ? path.join(home, 'Library/Application Support') : path.join(home, '.config');
  const fonts = path.join(home, process.platform === 'darwin' ? 'Library/Fonts' : '.local/share/fonts');
  const file = path.join(config, 'Code/User/settings.json');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  if (settings !== undefined) fs.writeFileSync(file, settings);
  const env = { PATH: process.env.PATH, HOME: home };
  const run = (...args) => spawnSync(process.execPath, [CLI, ...args], { env, encoding: 'utf8' });
  const read = () => fs.readFileSync(file, 'utf8');
  return { home, file, fonts, run, read };
}

const USER = `{
  // my settings
  "editor.fontFamily": "Fira Code, monospace",
  "editor.fontLigatures": "'ss01'",
  "files.autoSave": "off", // keep
}
`;

test('install keeps comments and puts the font first; uninstall restores the exact file', { skip }, (t) => {
  const s = sandbox(t, USER);
  assert.equal(s.run('install').status, 0);
  const now = parse(s.read());
  assert.equal(now['editor.fontFamily'], "'Uh-Oh Mono', Fira Code, monospace");
  assert.equal(now['terminal.integrated.fontFamily'], "'Uh-Oh Mono', Fira Code, monospace");
  assert.equal(now['terminal.integrated.gpuAcceleration'], 'off');
  assert.match(s.read(), /\/\/ my settings/);
  assert.equal(fs.readdirSync(s.fonts).filter((f) => f.endsWith('.ttf')).length, 4);
  assert.match(s.run('status').stdout, /VS Code: editor on, terminal on/);
  assert.equal(s.run('uninstall').status, 0);
  assert.deepEqual(parse(s.read()), parse(USER));
  assert.match(s.read(), /\/\/ my settings[\s\S]*\/\/ keep/);
  assert.equal(fs.readdirSync(s.fonts).filter((f) => f.endsWith('.ttf')).length, 0);
  assert.equal(fs.existsSync(path.join(s.home, '.uh-oh-mono')), false);
});

test('installing twice still undoes to the original', { skip }, (t) => {
  const s = sandbox(t, USER);
  s.run('install', '--no-terminal');
  s.run('install');
  s.run('install');
  s.run('uninstall');
  assert.deepEqual(parse(s.read()), parse(USER));
});

test('a setting changed after install is kept', { skip }, (t) => {
  const s = sandbox(t, USER);
  s.run('install');
  fs.writeFileSync(s.file, s.read().replace('"off"\n', '"on"\n').replace('"terminal.integrated.gpuAcceleration": "off"', '"terminal.integrated.gpuAcceleration": "on"'));
  assert.match(s.run('uninstall').stdout, /kept terminal\.integrated\.gpuAcceleration/);
  assert.equal(parse(s.read())['terminal.integrated.gpuAcceleration'], 'on');
});

test('missing settings file is created, then removed again', { skip }, (t) => {
  const s = sandbox(t);
  assert.equal(s.run('install').status, 0);
  assert.equal(parse(s.read())['editor.fontFamily'], "'Uh-Oh Mono', monospace");
  s.run('uninstall');
  assert.equal(fs.existsSync(s.file), false);
});

test('broken settings are left alone', { skip }, (t) => {
  const broken = '{ "a": 1, "b" ';
  const s = sandbox(t, broken);
  const result = s.run('install');
  assert.equal(result.status, 1);
  assert.match(result.stderr, /syntax error/);
  assert.equal(s.read(), broken);
});

test('dry run changes nothing', { skip }, (t) => {
  const s = sandbox(t, USER);
  assert.match(s.run('install', '--dry-run').stdout, /gpuAcceleration: \(not set\) -> "off"/);
  assert.equal(s.read(), USER);
  assert.equal(fs.existsSync(s.fonts), false);
});

test('a linked settings file stays a link', { skip }, (t) => {
  const s = sandbox(t);
  const real = path.join(s.home, 'dotfiles.json');
  fs.writeFileSync(real, USER);
  fs.symlinkSync(real, s.file);
  s.run('install');
  s.run('uninstall');
  assert.ok(fs.lstatSync(s.file).isSymbolicLink());
  assert.deepEqual(parse(fs.readFileSync(real, 'utf8')), parse(USER));
});

test('the Codex theme is added only when Codex is there, and removed again', { skip }, (t) => {
  const s = sandbox(t, USER);
  const theme = path.join(s.home, '.codex/themes/uh-oh.tmTheme');
  s.run('install');
  assert.equal(fs.existsSync(path.join(s.home, '.codex')), false);
  fs.mkdirSync(path.join(s.home, '.codex'));
  s.run('install');
  assert.ok(fs.existsSync(theme));
  s.run('uninstall');
  assert.equal(fs.existsSync(theme), false);
});
